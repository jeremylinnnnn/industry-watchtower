"""Industry Watchtower: daily artificial intelligence digest to Feishu."""

import argparse
import logging
import sys
import time
from datetime import datetime
from typing import Any, Dict, List

import schedule

import config
from card_builder import build_digest_card, should_append_full_text
from fetcher import fetch_news
from notifier import send_interactive_card, send_to_feishu
from summarizer import summarize_news

logger = logging.getLogger(__name__)


def _format_source_links(news_list: List[Dict[str, Any]], limit: int = 5) -> str:
    links = []
    for item in news_list[:limit]:
        title = (item.get("title") or "").strip()
        url = (item.get("url") or "").strip()
        if title and url:
            links.append(f"- {title}\n  {url}")
        elif url:
            links.append(f"- {url}")
    return "\n".join(links)


def _format_digest(summary: str, news_list: List[Dict[str, Any]]) -> str:
    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M")
    source_links = _format_source_links(news_list)
    parts = [
        "【行业瞭望哨】人工智能行业简报",
        f"生成时间：{generated_at}",
        f"检索关键词：{config.NEWS_QUERY}",
        "",
        summary.strip(),
    ]
    if source_links:
        parts.extend(["", "参考新闻：", source_links])
    parts.append("\n数据来源：NewsAPI；摘要生成：DeepSeek")
    return "\n".join(parts)


def _format_error_message(message: str) -> str:
    text = (message or "").strip()
    if len(text) > 300:
        text = text[:297] + "..."
    return "【行业瞭望哨】本次运行失败\n\n" + text


def run_daily_job() -> None:
    """Fetch news, summarize, and notify. Logs errors; sends brief Feishu alert on failure."""
    logger.info("Starting daily job")

    news_list = fetch_news()
    if not news_list:
        err = "未获取到新闻（请检查 NEWS_API_KEY 与网络）"
        logger.error(err)
        send_to_feishu(_format_error_message(err))
        return

    try:
        summary = summarize_news(news_list)
    except RuntimeError as e:
        logger.error("Summarization failed: %s", e)
        send_to_feishu(_format_error_message(str(e)))
        return
    except Exception as e:
        logger.exception("Unexpected error during summarization: %s", e)
        send_to_feishu(_format_error_message(str(e)))
        return

    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M")
    body = _format_digest(summary, news_list)

    if config.FEISHU_USE_CARD:
        card = build_digest_card(summary, news_list, generated_at, config.NEWS_QUERY)
        card_sent = send_interactive_card(card)
        if not card_sent:
            logger.warning("Interactive card failed, falling back to text message")
            if not send_to_feishu(body):
                logger.error("Failed to send digest to Feishu")
        elif should_append_full_text():
            logger.info("Sending full digest as follow-up text message")
            if not send_to_feishu(body):
                logger.warning("Follow-up text message failed")
        return

    if not send_to_feishu(body):
        logger.error("Failed to send digest to Feishu")


def main() -> None:
    parser = argparse.ArgumentParser(description="Industry Watchtower daily digest")
    parser.add_argument(
        "--run-once",
        action="store_true",
        help="Run the job once and exit (for local testing)",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    if args.run_once:
        run_daily_job()
        return

    schedule_time = config.SCHEDULE_TIME
    schedule.every().day.at(schedule_time).do(run_daily_job)
    logger.info("Scheduled daily job at %s (server local time)", schedule_time)

    while True:
        schedule.run_pending()
        time.sleep(60)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        logger.info("Interrupted, exiting")
        sys.exit(0)
