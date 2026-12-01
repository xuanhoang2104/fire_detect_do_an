"""Canh bao qua Telegram bot (Buoc 9, phan 4) - thay Zalo OA.

Chay TRONG worker (khong phai web app): web app sap van bao duoc. Gui tin chay o luong rieng
(hang doi) -> vong xu ly khung hinh khong bao gio bi cham vi mang.

CHINH SACH (spec muc 9):
    Nghi ngo   : 1 anh co box, cach nhau toi thieu `suspicious_cooldown_sec`; /tamtat tat duoc
    Nguy hiem  : anh + nut [Da xem] [An toan - bo chot]; NHAC LAI moi `danger_repeat_sec` toi khi bam
                 "Da xem". /tamtat KHONG BAO GIO chan Nguy hiem.
    Mat camera : luon gui (khong tat duoc), bao lai khi ket noi lai.
    Lenh       : /status /anh /tamtat <phut> /bat /camera <IP> /help
                 CHI nhan tu chat_id da cau hinh - tin tu chat khac bi bo qua.

⚠️ BAO MAT: token nam trong .env (TELEGRAM_BOT_TOKEN), KHONG o config/log. Loi cua requests chua
URL (co token) -> moi loi deu duoc boc lai chi con ten loai loi.
"""

from __future__ import annotations

import json
import logging
import queue
import threading
import time
from collections.abc import Callable

logger = logging.getLogger(__name__)

API = "https://api.telegram.org/bot{token}/{method}"


class TelegramError(Exception):
    pass


class TelegramClient:
    """Goi Bot API qua HTTPS. session: requests (that) hoac doi tuong gia trong test."""

    def __init__(self, token: str, chat_id: str | int, session=None, timeout: float = 15.0,
                 retry_backoff_sec: tuple[float, ...] = (2, 5, 15), sleep: Callable = time.sleep):
        if session is None:
            import requests

            session = requests.Session()
        self._token = token
        self.chat_id = str(chat_id)
        self._session = session
        self.timeout = timeout
        self.retry_backoff_sec = tuple(retry_backoff_sec)
        self._sleep = sleep

    def _call(self, method: str, *, data: dict | None = None, files: dict | None = None,
              params: dict | None = None, timeout: float | None = None, retry: bool = True) -> dict:
        url = API.format(token=self._token, method=method)
        delays = (0, *self.retry_backoff_sec) if retry else (0,)
        last = "?"
        for delay in delays:
            if delay:
                self._sleep(delay)
            try:
                resp = self._session.post(url, data=data, files=files, params=params,
                                          timeout=timeout or self.timeout)
            except Exception as exc:  # loi mang: KHONG dua str(exc) ra ngoai (chua URL co token)
                last = type(exc).__name__
                continue
            if resp.status_code == 429 or resp.status_code >= 500:
                last = f"HTTP {resp.status_code}"
                continue
            try:
                body = resp.json()
            except ValueError:
                raise TelegramError(f"{method}: HTTP {resp.status_code}, khong phai JSON") from None
            if not body.get("ok"):
                raise TelegramError(f"{method}: {body.get('description', resp.status_code)}")
            return body.get("result")
        raise TelegramError(f"{method}: that bai sau {len(delays)} lan ({last})")

    def send_message(self, text: str, buttons: list[list[dict]] | None = None, chat_id: str | None = None):
        data = {"chat_id": chat_id or self.chat_id, "text": text}
        if buttons:
            data["reply_markup"] = json.dumps({"inline_keyboard": buttons})
        return self._call("sendMessage", data=data)

    def send_photo(self, jpeg: bytes, caption: str, buttons: list[list[dict]] | None = None):
        data = {"chat_id": self.chat_id, "caption": caption}
        if buttons:
            data["reply_markup"] = json.dumps({"inline_keyboard": buttons})
        return self._call("sendPhoto", data=data, files={"photo": ("canh_bao.jpg", jpeg, "image/jpeg")})

    def get_updates(self, offset: int | None, timeout: int = 20) -> list[dict]:
        params = {"timeout": timeout, "allowed_updates": json.dumps(["message", "callback_query"])}
        if offset is not None:
            params["offset"] = offset
        return self._call("getUpdates", params=params, timeout=timeout + 10, retry=False) or []

    def answer_callback(self, callback_id: str, text: str):
        return self._call("answerCallbackQuery", data={"callback_query_id": callback_id, "text": text},
                          retry=False)


DANGER_BUTTONS = [[{"text": "👀 Đã xem", "callback_data": "seen"},
                   {"text": "✅ An toàn — bỏ chốt", "callback_data": "ack"}]]

HELP = ("Lệnh:\n/status — trạng thái hiện tại\n/anh — ảnh mới nhất\n"
        "/tamtat <phút> — tạm tắt báo Nghi ngờ (Nguy hiểm và MẤT CAMERA vẫn báo)\n"
        "/bat — bật lại báo Nghi ngờ\n/camera <IP> — chuyển camera sang IP khác")


class TelegramAlerter:
    """Chinh sach gui canh bao + xu ly lenh.

    Worker goi on_level / on_ack / camera_lost / camera_back (khong chan - chi xep hang doi).
    get_status / get_snapshot: doc trang thai va khung moi nhat (status.json, latest.jpg).
    send_control: gui lenh cho worker qua hang doi control-*.json (giong web app) - an toan giua cac luong.
    is_allowed_ip: kiem tra IP cho /camera (chi mang LAN hien tai, nhu web app).
    """

    def __init__(self, client: TelegramClient, *, camera_name: str = "camera",
                 get_status: Callable[[], dict | None] = lambda: None,
                 get_snapshot: Callable[[], bytes | None] = lambda: None,
                 send_control: Callable[[dict], None] = lambda cmd: None,
                 is_allowed_ip: Callable[[str], bool] = lambda ip: False,
                 suspicious_cooldown_sec: float = 120, danger_repeat_sec: float = 30,
                 clock: Callable[[], float] = time.monotonic):
        self.client = client
        self.camera_name = camera_name
        self.get_status, self.get_snapshot = get_status, get_snapshot
        self.send_control, self.is_allowed_ip = send_control, is_allowed_ip
        self.suspicious_cooldown_sec = suspicious_cooldown_sec
        self.danger_repeat_sec = danger_repeat_sec
        self.clock = clock

        self._jobs: queue.Queue = queue.Queue()
        self._lock = threading.Lock()
        self._danger_active = False
        self._danger_seen = False
        self._danger_last_sent = 0.0
        self._last_suspicious: float | None = None
        self._muted_until = 0.0
        self._offset: int | None = None
        self._stop = threading.Event()
        self._threads: list[threading.Thread] = []
        self.last_error: str | None = None

    # ------------------------------------------------ goi tu worker (khong chan)
    def on_level(self, level: str, jpeg: bytes | None, info: str = "") -> None:
        now = self.clock()
        with self._lock:
            if level != "danger" and self._danger_active:
                # chi xay ra khi TAT chot (latch.danger: false) - het Nguy hiem thi het nhac lai
                self._danger_active = False
                self._enqueue("text", None, f"Mức đã hạ khỏi Nguy hiểm ({self.camera_name}).")
            if level == "danger":
                if self._danger_active:
                    return
                self._danger_active, self._danger_seen, self._danger_last_sent = True, False, now
                self._enqueue("photo", jpeg, f"🔥 NGUY HIỂM — có thể đang cháy ({self.camera_name})\n{info}\n"
                              "Kiểm tra ngay. Cảnh báo nhắc lại đến khi bấm “Đã xem”.", DANGER_BUTTONS)
            elif level == "suspicious":
                if now < self._muted_until:
                    return
                if self._last_suspicious is not None and now - self._last_suspicious < self.suspicious_cooldown_sec:
                    return
                self._last_suspicious = now
                self._enqueue("photo", jpeg, f"⚠️ Nghi ngờ cháy/khói ({self.camera_name})\n{info}")

    def on_ack(self) -> None:
        """Nguoi dung xac nhan an toan (tu app hoac nut Telegram) - het nhac lai."""
        with self._lock:
            was = self._danger_active
            self._danger_active = False
        if was:
            self._enqueue("text", None, "✅ Đã xác nhận an toàn — bỏ chốt Nguy hiểm. Nếu vẫn còn lửa, hệ thống sẽ báo lại.")

    def camera_lost(self, ip: str | None) -> None:
        self._enqueue("text", None, f"📵 MẤT CAMERA {ip or ''} ({self.camera_name}) — hệ thống đang dò tìm lại. "
                                    "Trong lúc này KHÔNG giám sát được.")

    def note(self, text: str) -> None:
        """Tin thong bao thuong (bat dau / ngung giam sat)."""
        self._enqueue("text", None, text)

    def camera_back(self, ip: str | None) -> None:
        self._enqueue("text", None, f"📷 Đã kết nối lại camera {ip or ''} — tiếp tục giám sát.")

    # ------------------------------------------------ gui (luong rieng)
    def _enqueue(self, kind: str, jpeg: bytes | None, text: str, buttons=None) -> None:
        self._jobs.put((kind, jpeg, text, buttons))

    def _send(self, kind, jpeg, text, buttons) -> None:
        try:
            if kind == "photo" and jpeg:
                self.client.send_photo(jpeg, text, buttons)
            else:
                self.client.send_message(text, buttons)
            self.last_error = None
        except TelegramError as exc:
            self.last_error = str(exc)
            logger.warning("Telegram: %s", exc)

    def tick(self) -> None:
        """Nhac lai Nguy hiem neu chua ai bam "Da xem"."""
        now = self.clock()
        with self._lock:
            due = (self._danger_active and not self._danger_seen
                   and now - self._danger_last_sent >= self.danger_repeat_sec)
            if due:
                self._danger_last_sent = now
        if due:
            self._enqueue("photo", self.get_snapshot(), f"🔥 NHẮC LẠI: NGUY HIỂM ({self.camera_name}) — chưa ai xác nhận "
                          "đã xem.", DANGER_BUTTONS)

    def flush(self) -> None:
        """Gui het hang doi ngay (dung trong test va khi tat)."""
        while True:
            try:
                job = self._jobs.get_nowait()
            except queue.Empty:
                return
            self._send(*job)

    def _sender_loop(self) -> None:
        while not self._stop.is_set():
            self.tick()
            try:
                job = self._jobs.get(timeout=1.0)
            except queue.Empty:
                continue
            self._send(*job)

    # ------------------------------------------------ nhan lenh
    def handle_update(self, update: dict) -> None:
        self._offset = max(self._offset or 0, update.get("update_id", 0) + 1)
        cb = update.get("callback_query")
        msg = update.get("message") or (cb or {}).get("message") or {}
        chat_id = str((msg.get("chat") or {}).get("id", ""))
        if chat_id != self.client.chat_id:
            logger.warning("Telegram: bo qua tin tu chat khong duoc phep")
            return
        if cb:
            self._handle_button(cb)
        elif msg.get("text", "").startswith("/"):
            self._handle_command(msg["text"])

    def _handle_button(self, cb: dict) -> None:
        data = cb.get("data")
        if data == "seen":
            with self._lock:
                self._danger_seen = True
            reply = "Đã ghi nhận — ngừng nhắc lại. Mức Nguy hiểm vẫn được giữ."
        elif data == "ack":
            self.send_control({"cmd": "ack"})
            reply = "Đã gửi xác nhận an toàn."
        else:
            reply = "?"
        try:
            self.client.answer_callback(cb.get("id", ""), reply)
        except TelegramError as exc:
            logger.warning("Telegram: %s", exc)

    def _handle_command(self, text: str) -> None:
        parts = text.split()
        cmd, args = parts[0].split("@")[0].lower(), parts[1:]
        if cmd == "/status":
            self._enqueue("text", None, self._status_text())
        elif cmd == "/anh":
            jpeg = self.get_snapshot()
            if jpeg:
                self._enqueue("photo", jpeg, f"Ảnh mới nhất ({self.camera_name})")
            else:
                self._enqueue("text", None, "Chưa có hình (camera chưa kết nối?).")
        elif cmd == "/tamtat":
            try:
                minutes = int(args[0]) if args else 30
            except ValueError:
                minutes = 30
            minutes = max(1, min(minutes, 720))
            with self._lock:
                self._muted_until = self.clock() + minutes * 60
            self._enqueue("text", None, f"🔕 Tạm tắt báo Nghi ngờ {minutes} phút. Nguy hiểm và MẤT CAMERA vẫn báo.")
        elif cmd == "/bat":
            with self._lock:
                self._muted_until = 0.0
            self._enqueue("text", None, "🔔 Đã bật lại báo Nghi ngờ.")
        elif cmd == "/camera":
            ip = args[0] if args else ""
            if self.is_allowed_ip(ip):
                self.send_control({"cmd": "set_ip", "ip": ip})
                self._enqueue("text", None, f"Đang chuyển camera sang {ip}…")
            else:
                self._enqueue("text", None, "IP không hợp lệ hoặc không thuộc mạng nhà. Ví dụ: /camera 192.168.1.11")
        else:
            self._enqueue("text", None, HELP)

    def _status_text(self) -> str:
        st = self.get_status() or {}
        level = {"safe": "An toàn", "suspicious": "Nghi ngờ", "danger": "Nguy hiểm"}.get(st.get("level"), "chưa kết luận")
        state = {"camera_lost": "MẤT CAMERA", "connecting": "đang kết nối", "running": "đang giám sát"}.get(
            st.get("state"), st.get("state", "không chạy"))
        lines = [f"Trạng thái: {state}", f"Mức: {level}" + (" (đã chốt)" if st.get("latched") else ""),
                 f"Camera: {st.get('camera_ip') or '-'}", f"Tốc độ: {st.get('fps', '-')} fps"]
        if self.clock() < self._muted_until:
            lines.append(f"Báo Nghi ngờ đang tắt thêm {int((self._muted_until - self.clock()) // 60) + 1} phút")
        return "\n".join(lines)

    def skip_backlog(self) -> None:
        """Bo qua lenh cu con ton tren Telegram (vd /tamtat gui tu hom qua) truoc khi bat dau nghe."""
        try:
            pending = self.client.get_updates(-1, timeout=0)
        except TelegramError as exc:
            self.last_error = str(exc)
            return
        if pending:
            self._offset = pending[-1]["update_id"] + 1

    def _poll_loop(self) -> None:
        self.skip_backlog()
        while not self._stop.is_set():
            try:
                for update in self.client.get_updates(self._offset, timeout=20):
                    self.handle_update(update)
            except TelegramError as exc:
                self.last_error = str(exc)
                self._stop.wait(5)

    # ------------------------------------------------ vong doi
    def start(self) -> None:
        for target in (self._sender_loop, self._poll_loop):
            t = threading.Thread(target=target, daemon=True, name=f"telegram-{target.__name__}")
            t.start()
            self._threads.append(t)

    def stop(self, timeout: float = 10.0) -> None:
        """Dung luong, gui not cac tin con trong hang doi (vd tin bao ket thuc)."""
        self._stop.set()
        for t in self._threads:
            if t.name.endswith("_sender_loop"):
                t.join(timeout)
        self.flush()
