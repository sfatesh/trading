"""Telegram notification service.

Formats recommendations and reports into Telegram messages and dispatches
them via the Bot API. All messages carry an educational disclaimer -- Zentro
never places trades.
"""

from __future__ import annotations

from typing import List

import requests

from config.logging_config import get_logger
from config.settings import CURRENCY_SYMBOLS, settings
from engine.recommender import Recommendation

logger = get_logger("notifier.telegram")

_API_BASE = "https://api.telegram.org/bot{token}/sendMessage"
_MAX_LEN = 4000  # Telegram hard limit is 4096; leave headroom.
DISCLAIMER = "_Research & education only. Not financial advice. Zentro never places trades._"


def _ccy(market: str) -> str:
    return CURRENCY_SYMBOLS.get(market.upper(), "$")


def send_message(text: str) -> bool:
    """Send a Markdown message to the configured chat, splitting if too long."""
    if not settings.telegram_configured:
        logger.warning("Telegram not configured; message suppressed.")
        return False

    chunks = _split(text)
    url = _API_BASE.format(token=settings.telegram_token)
    ok = True
    for chunk in chunks:
        payload = {
            "chat_id": settings.telegram_chat_id,
            "text": chunk,
            "parse_mode": "Markdown",
            "disable_web_page_preview": True,
        }
        try:
            resp = requests.post(url, json=payload, timeout=10)
            if resp.status_code != 200:
                logger.error("Telegram error %s: %s", resp.status_code, resp.text)
                ok = False
            else:
                logger.info("Telegram message delivered (%d chars).", len(chunk))
        except requests.RequestException as exc:
            logger.error("Telegram request failed: %s", exc)
            ok = False
    return ok


def _split(text: str) -> List[str]:
    if len(text) <= _MAX_LEN:
        return [text]
    parts, current = [], ""
    for line in text.split("\n"):
        if len(current) + len(line) + 1 > _MAX_LEN:
            parts.append(current)
            current = ""
        current += line + "\n"
    if current:
        parts.append(current)
    return parts


def format_recommendation(rec: Recommendation, *, live: bool = False) -> str:
    """Format a Recommendation in the Zentro BUY SETUP layout."""
    sym = _ccy(rec.market)
    header = "🚨 *LIVE ALERT — BUY SETUP*" if live else "🟢 *BUY SETUP*"
    reasons = "\n".join(f"• {r}" for r in rec.reasons) or "• —"

    return (
        f"{header}\n"
        f"━━━━━━━━━━━━━━━\n"
        f"*Stock:* {rec.symbol}  ({rec.market})\n"
        f"*Price:* {sym}{rec.price:.2f}\n\n"
        f"*Entry:* {sym}{rec.plan.entry:.2f}\n"
        f"*Stop Loss:* {sym}{rec.plan.stop_loss:.2f}\n\n"
        f"*Target 1:* {sym}{rec.plan.target_1:.2f}\n"
        f"*Target 2:* {sym}{rec.plan.target_2:.2f}\n"
        f"*Target 3:* {sym}{rec.plan.target_3:.2f}\n\n"
        f"*Risk Reward:* {rec.plan.risk_reward_label}\n"
        f"*Confidence:* {rec.confidence}  (Score {rec.score}/100, Grade {rec.grade})\n\n"
        f"*Reason:*\n{reasons}\n\n"
        f"{DISCLAIMER}"
    )


def send_recommendation(rec: Recommendation, *, live: bool = False) -> bool:
    return send_message(format_recommendation(rec, live=live))
