"""Send messages to Feishu via custom bot webhook (text or interactive card)."""

import logging
from typing import Any, Dict, Optional

import requests

import config
from retry_utils import request_with_retries

logger = logging.getLogger(__name__)


def _post_to_feishu(body: Dict[str, Any]) -> bool:
    if not config.FEISHU_WEBHOOK_URL:
        logger.error("FEISHU_WEBHOOK_URL is not set")
        return False

    try:
        resp = request_with_retries(
            "POST",
            config.FEISHU_WEBHOOK_URL,
            logger=logger,
            service_name="Feishu webhook",
            json=body,
            headers={"Content-Type": "application/json"},
            timeout=30,
        )
        resp.raise_for_status()
        try:
            data = resp.json()
        except ValueError:
            logger.error("Feishu webhook returned invalid JSON: %s", resp.text[:500])
            return False
    except requests.RequestException as e:
        logger.exception("Feishu webhook request failed: %s", e)
        return False

    code = data.get("code")
    if code is not None and code != 0:
        logger.error("Feishu API error: %s", data)
        return False

    logger.info("Message sent to Feishu successfully")
    return True


def send_to_feishu(content: str) -> bool:
    """Post a plain-text message."""
    text = (content or "").strip()
    if not text:
        logger.error("Cannot send empty content to Feishu")
        return False

    body: Dict[str, Any] = {
        "msg_type": "text",
        "content": {"text": text},
    }
    return _post_to_feishu(body)


def send_interactive_card(card: Dict[str, Any]) -> bool:
    """Post an interactive message card (msg_type=interactive)."""
    if not card:
        logger.error("Cannot send empty card to Feishu")
        return False

    body: Dict[str, Any] = {
        "msg_type": "interactive",
        "card": card,
    }
    return _post_to_feishu(body)
