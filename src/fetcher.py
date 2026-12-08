"""Fetch news from NewsAPI (topic driven by NEWS_QUERY)."""

import logging
from typing import Any, Dict, List

import requests

import config
from retry_utils import request_with_retries

logger = logging.getLogger(__name__)

NEWS_API_URL = "https://newsapi.org/v2/everything"


def fetch_news() -> List[Dict[str, Any]]:
    """
    Fetch latest articles for the configured query from NewsAPI /v2/everything.

    Returns a list of dicts with keys: title, url, description.
    On failure, returns an empty list and logs the error.
    """
    if not config.NEWS_API_KEY:
        logger.error("NEWS_API_KEY is not set")
        return []

    page_size = max(5, min(10, config.NEWS_PAGE_SIZE))

    params = {
        "q": config.NEWS_QUERY,
        "sortBy": "publishedAt",
        "pageSize": page_size,
        "language": config.NEWS_LANGUAGE,
        "apiKey": config.NEWS_API_KEY,
    }

    try:
        resp = request_with_retries(
            "GET",
            NEWS_API_URL,
            logger=logger,
            service_name="NewsAPI",
            params=params,
            timeout=30,
        )
        data = resp.json()
    except requests.RequestException as e:
        logger.exception("NewsAPI request failed: %s", e)
        return []
    except ValueError as e:
        logger.exception("NewsAPI returned invalid JSON: %s", e)
        return []

    if data.get("status") != "ok":
        logger.error("NewsAPI error: %s", data.get("message", data))
        return []

    articles = data.get("articles") or []
    out: List[Dict[str, Any]] = []
    seen = set()
    for a in articles:
        title = (a.get("title") or "").strip()
        url = (a.get("url") or "").strip()
        description = (a.get("description") or "").strip()
        if not title and not url:
            continue
        key = (url or title).lower()
        if key in seen:
            continue
        seen.add(key)
        out.append({"title": title, "url": url, "description": description})

    logger.info("Fetched %d news item(s)", len(out))
    return out
