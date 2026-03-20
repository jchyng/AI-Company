"""Telegram Bot 연동 — 에스컬레이션 알림 + CEO 응답 수신"""

import logging
import os
import time
import urllib.request
import urllib.parse
import json

logger = logging.getLogger(__name__)

_BOT_TOKEN: str = ""
_CHAT_ID: str = ""


def configure(bot_token: str, chat_id: str):
    global _BOT_TOKEN, _CHAT_ID
    _BOT_TOKEN = bot_token
    _CHAT_ID = chat_id


def _load_from_env():
    global _BOT_TOKEN, _CHAT_ID
    if not _BOT_TOKEN:
        _BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    if not _CHAT_ID:
        _CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")


def send_message(text: str, retries: int = 3) -> bool:
    """CEO에게 Telegram 메시지 전송. 실패 시 최대 3회 재시도."""
    _load_from_env()
    if not _BOT_TOKEN or not _CHAT_ID:
        logger.warning("Telegram 미설정 (TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID)")
        return False

    url = f"https://api.telegram.org/bot{_BOT_TOKEN}/sendMessage"
    payload = json.dumps({"chat_id": _CHAT_ID, "text": text}).encode()

    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(
                url, data=payload,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                if resp.status == 200:
                    logger.info("Telegram 전송 성공")
                    return True
        except Exception as e:
            logger.warning("Telegram 전송 실패 (%d/%d): %s", attempt, retries, e)
            if attempt < retries:
                time.sleep(2 ** attempt)

    logger.error("Telegram 전송 최종 실패 (3회 시도)")
    return False


def parse_webhook(body: dict) -> dict | None:
    """Telegram 웹훅 본문에서 메시지 추출"""
    try:
        msg = body.get("message", {})
        text = msg.get("text", "").strip()
        chat_id = str(msg.get("chat", {}).get("id", ""))
        if not text or chat_id != _CHAT_ID:
            return None
        return {"text": text, "chat_id": chat_id}
    except Exception:
        return None
