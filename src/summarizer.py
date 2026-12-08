"""Summarize news via DeepSeek (OpenAI-compatible) chat API."""

import logging
from typing import Any, Dict, List

import requests

import config
from retry_utils import request_with_retries

logger = logging.getLogger(__name__)


def _build_user_prompt(news_list: List[Dict[str, Any]]) -> str:
    lines = []
    for i, item in enumerate(news_list, start=1):
        title = item.get("title") or ""
        desc = item.get("description") or ""
        url = item.get("url") or ""
        lines.append(f"{i}. 标题: {title}\n   描述: {desc}\n   链接: {url}")
    return "以下是今日抓取的人工智能相关新闻条目，请根据这些内容生成一份中文行业简报：\n\n" + "\n\n".join(lines)


def summarize_news(news_list: List[Dict[str, Any]]) -> str:
    """
    Produce a single Chinese summary (about 1000 characters) of the given news items.

    Returns the summary text, or raises RuntimeError on failure.
    """
    if not news_list:
        raise RuntimeError("没有可摘要的新闻条目")

    if not config.DEEPSEEK_API_KEY:
        raise RuntimeError("DEEPSEEK_API_KEY 未配置")

    url = f"{config.DEEPSEEK_BASE_URL}/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {config.DEEPSEEK_API_KEY}",
        "Content-Type": "application/json",
    }
    system_prompt = (
        "你是人工智能行业资讯分析师。请用简体中文生成一份适合飞书推送的每日简报，"
        "围绕 AI 行业动态提炼产业价值，包括基础模型、生成式 AI 产品、芯片算力、企业应用、监管政策、投融资与安全风险等。"
        "输出必须包含四个小标题：今日重点、关键信息、趋势判断、关注建议。"
        "今日重点用 3 条短句概括；关键信息用 3 到 5 条要点；趋势判断写一段客观分析；"
        "关注建议给出 2 条后续观察方向。整体约 800 到 1000 个汉字，不要输出字数统计。"
    )
    payload = {
        "model": config.DEEPSEEK_MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": _build_user_prompt(news_list)},
        ],
        "max_tokens": 3072,
        "temperature": 0.4,
    }

    try:
        resp = request_with_retries(
            "POST",
            url,
            logger=logger,
            service_name="DeepSeek API",
            json=payload,
            headers=headers,
            timeout=120,
        )
        data = resp.json()
    except requests.RequestException as e:
        logger.exception("DeepSeek API request failed: %s", e)
        raise RuntimeError(f"摘要接口请求失败: {e}") from e
    except ValueError as e:
        logger.exception("DeepSeek API returned invalid JSON: %s", e)
        raise RuntimeError("摘要接口返回非 JSON") from e

    try:
        content = data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as e:
        logger.error("Unexpected DeepSeek response: %s", data)
        raise RuntimeError("摘要接口返回格式异常") from e

    text = (content or "").strip()
    if not text:
        raise RuntimeError("摘要为空")

    # Soft check: warn if far from the intended display length.
    if len(text) < 600 or len(text) > 1200:
        logger.warning("Summary length %d chars is outside expected display range", len(text))

    return text
