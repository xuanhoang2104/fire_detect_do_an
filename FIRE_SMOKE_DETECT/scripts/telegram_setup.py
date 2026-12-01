"""Cai dat bot Telegram cho FireWatch: kiem tra token, tim chat_id, gui tin thu.

    .\\.venv\\Scripts\\python.exe scripts/telegram_setup.py

Can co trong file .env (thu muc goc du an, da .gitignore):
    TELEGRAM_BOT_TOKEN=<token BotFather cap>
    TELEGRAM_CHAT_ID=<so chat_id - script nay giup tim>

Script KHONG in token ra man hinh.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from dotenv import load_dotenv  # noqa: E402

from firesmoke.alert.telegram import TelegramClient, TelegramError  # noqa: E402
from firesmoke.config import PROJECT_ROOT, load_config  # noqa: E402


def main() -> None:
    cfg = load_config("alert")["telegram"]
    load_dotenv(PROJECT_ROOT / ".env")
    token = os.environ.get(cfg["token_env"])
    chat_id = os.environ.get(cfg["chat_id_env"])
    if not token:
        raise SystemExit(f"[loi] Chua co {cfg['token_env']} trong {PROJECT_ROOT / '.env'}\n"
                         f"Them dong:  {cfg['token_env']}=<token BotFather cap>")

    client = TelegramClient(token, chat_id or "0")
    try:
        me = client._call("getMe", retry=False)
    except TelegramError as exc:
        raise SystemExit(f"[loi] Token khong dung hoac khong co mang: {exc}") from None
    print(f"[ok] Token hop le - bot: @{me.get('username')}")

    if not chat_id:
        updates = client.get_updates(None, timeout=0)
        chats = {}
        for u in updates:
            chat = (u.get("message") or {}).get("chat") or {}
            if chat.get("id") is not None:
                chats[chat["id"]] = chat.get("first_name") or chat.get("title") or ""
        if not chats:
            print(f"\nChua thay tin nhan nao. Mo Telegram, tim @{me.get('username')}, bam Start (hoac nhan /start),")
            print("roi chay lai script nay.")
            return
        print("\nCac chat da nhan tin cho bot (chon dung tai khoan cua ban):")
        for cid, name in chats.items():
            print(f"  chat_id = {cid}   ({name.encode('ascii', 'replace').decode()})")
        print(f"\nThem vao .env dong:  {cfg['chat_id_env']}=<chat_id o tren>   roi chay lai script de gui tin thu.")
        return

    try:
        client.send_message("✅ FireWatch đã kết nối Telegram. Cảnh báo cháy sẽ gửi về đây.\n"
                            "Gõ /help để xem lệnh (chỉ hoạt động khi đang giám sát).")
    except TelegramError as exc:
        raise SystemExit(f"[loi] Gui tin thu that bai: {exc}  (chat_id dung chua? da bam Start voi bot chua?)")
    print("[ok] Da gui tin thu - kiem tra Telegram tren dien thoai.")


if __name__ == "__main__":
    main()
