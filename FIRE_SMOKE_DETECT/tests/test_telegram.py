"""Test canh bao Telegram voi Bot API gia - khong can token, khong goi mang."""

from __future__ import annotations

import json

import pytest

from firesmoke.alert.telegram import TelegramAlerter, TelegramClient, TelegramError

TOKEN = "123:SECRET-TOKEN"
CHAT = "555"


class _Resp:
    def __init__(self, status=200, body=None):
        self.status_code = status
        self._body = body if body is not None else {"ok": True, "result": {}}

    def json(self):
        return self._body


class FakeSession:
    def __init__(self, responses=None):
        self.calls = []
        self.responses = list(responses or [])

    def post(self, url, data=None, files=None, params=None, timeout=None):
        self.calls.append({"method": url.rsplit("/", 1)[1], "url": url, "data": data, "files": files,
                           "params": params})
        r = self.responses.pop(0) if self.responses else _Resp()
        if isinstance(r, Exception):
            raise r
        return r

    def methods(self):
        return [c["method"] for c in self.calls]


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def make(responses=None, **kw):
    sess = FakeSession(responses)
    client = TelegramClient(TOKEN, CHAT, session=sess, sleep=lambda s: None)
    clock = Clock()
    controls = []
    al = TelegramAlerter(client, camera_name="bep", clock=clock, send_control=controls.append,
                         get_snapshot=lambda: b"jpg", get_status=lambda: {"state": "running", "level": "danger",
                                                                           "latched": True, "camera_ip": "192.168.1.11", "fps": 20},
                         is_allowed_ip=lambda ip: ip.startswith("192.168.1."), **kw)
    return al, sess, clock, controls


def msg(text, chat=CHAT, uid=1):
    return {"update_id": uid, "message": {"chat": {"id": int(chat)}, "text": text}}


# ---------------- client ----------------

def test_client_retries_then_raises_without_leaking_token():
    import requests

    sess = FakeSession([requests.ConnectionError(f"https://api.telegram.org/bot{TOKEN}/x down")] * 4)
    client = TelegramClient(TOKEN, CHAT, session=sess, sleep=lambda s: None)
    with pytest.raises(TelegramError) as ei:
        client.send_message("hi")
    assert len(sess.calls) == 4  # 1 lan + 3 lan thu lai (2/5/15 s)
    assert TOKEN not in str(ei.value) and "SECRET" not in str(ei.value)


def test_client_retries_on_429_and_succeeds():
    sess = FakeSession([_Resp(429, {"ok": False}), _Resp(200, {"ok": True, "result": {"message_id": 1}})])
    client = TelegramClient(TOKEN, CHAT, session=sess, sleep=lambda s: None)
    assert client.send_message("hi") == {"message_id": 1}


def test_client_4xx_no_retry():
    sess = FakeSession([_Resp(400, {"ok": False, "description": "Bad Request: chat not found"})])
    client = TelegramClient(TOKEN, CHAT, session=sess, sleep=lambda s: None)
    with pytest.raises(TelegramError, match="chat not found"):
        client.send_message("hi")
    assert len(sess.calls) == 1


# ---------------- chinh sach ----------------

def test_danger_sends_photo_with_buttons_and_repeats_until_seen():
    al, sess, clock, _ = make()
    al.on_level("danger", b"img", "lua 80%")
    al.flush()
    first = sess.calls[0]
    assert first["method"] == "sendPhoto" and "NGUY HIỂM" in first["data"]["caption"]
    assert "seen" in first["data"]["reply_markup"]
    al.on_level("danger", b"img")          # van Nguy hiem -> khong gui lap
    clock.t += 10
    al.tick()
    al.flush()
    assert len(sess.calls) == 1
    clock.t += 25                          # 35 s -> nhac lai
    al.tick()
    al.flush()
    assert len(sess.calls) == 2 and "NHẮC LẠI" in sess.calls[1]["data"]["caption"]
    al.handle_update({"update_id": 2, "callback_query": {"id": "c1", "data": "seen",
                                                         "message": {"chat": {"id": int(CHAT)}}}})
    clock.t += 100
    al.tick()
    al.flush()
    assert sess.methods() == ["sendPhoto", "sendPhoto", "answerCallbackQuery"]


def test_suspicious_cooldown_and_mute_never_blocks_danger():
    al, sess, clock, _ = make(suspicious_cooldown_sec=120)
    al.on_level("suspicious", b"a")
    clock.t += 60
    al.on_level("suspicious", b"b")        # trong cooldown -> bo
    al.handle_update(msg("/tamtat 10"))
    clock.t += 100
    al.on_level("suspicious", b"c")        # het cooldown nhung dang tat
    al.on_level("danger", b"d")            # Nguy hiem van gui
    al.flush()
    caps = [c["data"].get("caption") or c["data"].get("text") for c in sess.calls]
    assert sum("Nghi ngờ cháy" in c for c in caps) == 1
    assert any("Tạm tắt báo Nghi ngờ 10 phút" in c for c in caps)
    assert any("NGUY HIỂM" in c for c in caps)


def test_camera_lost_always_sent_even_when_muted():
    al, sess, clock, _ = make()
    al.handle_update(msg("/tamtat 60"))
    al.camera_lost("192.168.1.11")
    al.camera_back("192.168.1.12")
    al.flush()
    texts = [c["data"]["text"] for c in sess.calls]
    assert any("MẤT CAMERA" in t for t in texts) and any("kết nối lại" in t for t in texts)


def test_ack_button_sends_control_and_on_ack_stops_repeats():
    al, sess, clock, controls = make()
    al.on_level("danger", b"x")
    al.handle_update({"update_id": 3, "callback_query": {"id": "c", "data": "ack",
                                                         "message": {"chat": {"id": int(CHAT)}}}})
    assert controls == [{"cmd": "ack"}]
    al.on_ack()                             # worker bao da bo chot
    clock.t += 100
    al.tick()
    al.flush()
    assert [c["method"] for c in sess.calls].count("sendPhoto") == 1
    assert "xác nhận an toàn" in sess.calls[-1]["data"]["text"]


def test_ignores_other_chats():
    al, sess, clock, controls = make()
    al.handle_update(msg("/camera 192.168.1.20", chat="999"))
    al.handle_update({"update_id": 5, "callback_query": {"id": "c", "data": "ack",
                                                         "message": {"chat": {"id": 999}}}})
    al.flush()
    assert controls == [] and sess.calls == []


def test_commands_status_photo_camera():
    al, sess, clock, controls = make()
    al.handle_update(msg("/status"))
    al.handle_update(msg("/anh@firewatch_bot"))
    al.handle_update(msg("/camera 8.8.8.8"))
    al.handle_update(msg("/camera 192.168.1.20"))
    al.handle_update(msg("/xyz"))
    al.flush()
    assert controls == [{"cmd": "set_ip", "ip": "192.168.1.20"}]
    assert "Mức: Nguy hiểm (đã chốt)" in sess.calls[0]["data"]["text"]
    assert sess.calls[1]["method"] == "sendPhoto"
    assert "không thuộc mạng nhà" in sess.calls[2]["data"]["text"]
    assert "/tamtat" in sess.calls[4]["data"]["text"]


def test_skip_backlog_sets_offset():
    sess = FakeSession([_Resp(200, {"ok": True, "result": [{"update_id": 41}]})])
    al = TelegramAlerter(TelegramClient(TOKEN, CHAT, session=sess, sleep=lambda s: None))
    al.skip_backlog()
    assert al._offset == 42 and sess.calls[0]["params"]["offset"] == -1
    assert json.loads(sess.calls[0]["params"]["allowed_updates"]) == ["message", "callback_query"]


def test_danger_repeats_stop_when_level_drops_without_latch():
    al, sess, clock, _ = make()
    al.on_level("danger", b"x")
    al.on_level("safe", None)
    clock.t += 100
    al.tick()
    al.flush()
    assert [c["method"] for c in sess.calls] == ["sendPhoto", "sendMessage"]
    assert "hạ khỏi Nguy hiểm" in sess.calls[1]["data"]["text"]
