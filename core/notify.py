import requests

from core.config import BotConfig
from core.logger import logger


def notify(cfg: BotConfig, message: str) -> bool:
    if not (cfg.telegram_bot_token and cfg.telegram_chat_id):
        return False

    try:
        url = f"https://api.telegram.org/bot{cfg.telegram_bot_token}/sendMessage"
        resp = requests.post(
            url,
            json={"chat_id": cfg.telegram_chat_id, "text": message},
            timeout=10,
        )
        # Telegram trả HTTP 200 kèm {"ok": false} khi token sai
        payload = resp.json() if resp.content else {}
        if resp.ok and payload.get("ok"):
            return True
        logger.warning(
            "Telegram từ chối thông báo [HTTP %s]: %s",
            resp.status_code,
            (payload.get("description") or resp.text[:200] or "không rõ lý do"),
        )
    except Exception as exc:
        logger.warning("Không gửi được thông báo Telegram: %s", exc)

    return False
