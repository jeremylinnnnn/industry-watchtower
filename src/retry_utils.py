"""Small retry helper for external HTTP API calls."""

import logging
import time
from typing import Any, Iterable, Optional

import requests


DEFAULT_RETRY_STATUSES = {408, 429, 500, 502, 503, 504}


def request_with_retries(
    method: str,
    url: str,
    *,
    logger: logging.Logger,
    service_name: str,
    max_attempts: int = 3,
    backoff_seconds: float = 1.0,
    retry_statuses: Optional[Iterable[int]] = None,
    **kwargs: Any,
) -> requests.Response:
    """
    Send an HTTP request with simple exponential backoff.

    Retries network errors and transient HTTP statuses such as 429/5xx.
    Non-transient HTTP errors, for example 400 or 401, fail immediately.
    """
    statuses = set(retry_statuses or DEFAULT_RETRY_STATUSES)
    last_error: Optional[requests.RequestException] = None

    for attempt in range(1, max_attempts + 1):
        try:
            resp = requests.request(method, url, **kwargs)
            if resp.status_code in statuses and attempt < max_attempts:
                delay = backoff_seconds * (2 ** (attempt - 1))
                logger.warning(
                    "%s returned HTTP %s, retrying in %.1fs (%d/%d)",
                    service_name,
                    resp.status_code,
                    delay,
                    attempt,
                    max_attempts,
                )
                time.sleep(delay)
                continue

            resp.raise_for_status()
            return resp
        except requests.RequestException as e:
            last_error = e
            response = getattr(e, "response", None)
            if response is not None and response.status_code not in statuses:
                raise

            if attempt >= max_attempts:
                break

            delay = backoff_seconds * (2 ** (attempt - 1))
            logger.warning(
                "%s request failed, retrying in %.1fs (%d/%d): %s",
                service_name,
                delay,
                attempt,
                max_attempts,
                e,
            )
            time.sleep(delay)

    assert last_error is not None
    raise last_error
