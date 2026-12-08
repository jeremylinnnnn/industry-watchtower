"""Load configuration from environment variables (via .env in development)."""

import logging
import os
import re
from pathlib import Path
from typing import Optional

_logger = logging.getLogger(__name__)

from dotenv import load_dotenv

# Load .env from project root when present
_env_path = Path(__file__).resolve().parent / ".env"
load_dotenv(_env_path)


def _get(key: str, default: Optional[str] = None) -> Optional[str]:
    v = os.getenv(key)
    if v is not None and v.strip() != "":
        return v.strip()
    return default


NEWS_API_KEY = _get("NEWS_API_KEY")
DEEPSEEK_API_KEY = _get("DEEPSEEK_API_KEY")
FEISHU_WEBHOOK_URL = _get("FEISHU_WEBHOOK_URL")

DEEPSEEK_BASE_URL = _get("DEEPSEEK_BASE_URL", "https://api.deepseek.com").rstrip("/")
DEEPSEEK_MODEL = _get("DEEPSEEK_MODEL", "deepseek-v4-pro")

NEWS_QUERY = _get("NEWS_QUERY", "artificial intelligence OR generative AI")
NEWS_PAGE_SIZE = int(_get("NEWS_PAGE_SIZE", "8") or "8")
NEWS_LANGUAGE = _get("NEWS_LANGUAGE", "en")

def _normalize_schedule_time(raw: Optional[str]) -> str:
    """Normalize SCHEDULE_TIME to HH:MM for the schedule library."""
    value = (raw or "08:00").strip().strip('"').strip("'")
    value = value.replace("：", ":").split("#", 1)[0].strip()
    match = re.match(r"^(\d{1,2}):(\d{2})(?::(\d{2}))?$", value)
    if not match:
        _logger.warning("Invalid SCHEDULE_TIME %r, using 08:00", raw)
        return "08:00"
    hour, minute = int(match.group(1)), int(match.group(2))
    second = match.group(3)
    if hour > 23 or minute > 59:
        _logger.warning("SCHEDULE_TIME out of range %r, using 08:00", raw)
        return "08:00"
    if second is not None:
        sec = int(second)
        if sec > 59:
            return "08:00"
        return f"{hour:02d}:{minute:02d}:{sec:02d}"
    return f"{hour:02d}:{minute:02d}"


SCHEDULE_TIME = _normalize_schedule_time(_get("SCHEDULE_TIME", "08:00"))

_feishu_card = (_get("FEISHU_USE_CARD", "true") or "true").lower()
FEISHU_USE_CARD = _feishu_card in ("1", "true", "yes", "on")

_feishu_append = (_get("FEISHU_APPEND_FULL_TEXT", "false") or "false").lower()
FEISHU_APPEND_FULL_TEXT = _feishu_append in ("1", "true", "yes", "on")
