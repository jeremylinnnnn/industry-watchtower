"""Build Feishu interactive message cards from digest content."""

import re
from typing import Any, Dict, List, Optional

import config

SECTION_NAMES = ("今日重点", "关键信息", "趋势判断", "关注建议")

# Feishu lark_md per element is limited; keep chunks conservative.
_LARK_MD_CHUNK = 1800
_MAX_BUTTON_TITLE = 18
_MAX_CARD_BODY_CHARS = 6000


def parse_summary_sections(summary: str) -> Dict[str, str]:
    """Split model output by the four expected Chinese section headings."""
    result = {name: "" for name in SECTION_NAMES}
    text = (summary or "").strip()
    if not text:
        return result

    for i, name in enumerate(SECTION_NAMES):
        if i + 1 < len(SECTION_NAMES):
            next_names = "|".join(re.escape(n) for n in SECTION_NAMES[i + 1 :])
            pattern = rf"{re.escape(name)}\s*[：:]\s*(.*?)(?={next_names}\s*[：:]|$)"
        else:
            pattern = rf"{re.escape(name)}\s*[：:]\s*(.*)$"
        match = re.search(pattern, text, re.DOTALL)
        if match:
            result[name] = match.group(1).strip()

    if not any(result.values()):
        result["今日重点"] = text
    return result


def _truncate(text: str, limit: int) -> str:
    text = (text or "").strip()
    if len(text) <= limit:
        return text
    return text[: limit - 1] + "…"


def _chunk_text(text: str, size: int) -> List[str]:
    text = (text or "").strip()
    if not text:
        return []
    return [text[i : i + size] for i in range(0, len(text), size)]


def _summary_to_markdown(summary: str) -> str:
    sections = parse_summary_sections(summary)
    parts: List[str] = []
    for name in SECTION_NAMES:
        body = sections.get(name, "").strip()
        if body:
            parts.append(f"**{name}**\n{body}")
    if parts:
        return "\n\n".join(parts)
    return (summary or "").strip()


def _lark_md_div(content: str) -> Dict[str, Any]:
    return {
        "tag": "div",
        "text": {"tag": "lark_md", "content": content},
    }


def _body_elements(markdown_body: str) -> List[Dict[str, Any]]:
    """Split long markdown into multiple div elements for Feishu limits."""
    markdown_body = _truncate(markdown_body, _MAX_CARD_BODY_CHARS)
    chunks = _chunk_text(markdown_body, _LARK_MD_CHUNK)
    if not chunks:
        return []
    elements: List[Dict[str, Any]] = [_lark_md_div(chunks[0])]
    for chunk in chunks[1:]:
        elements.append({"tag": "hr"})
        elements.append(_lark_md_div(chunk))
    if len(markdown_body) >= _MAX_CARD_BODY_CHARS:
        elements.append(
            _lark_md_div("*(正文过长，已在卡片中截断)*")
        )
    return elements


def _button_actions(news_list: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    actions: List[Dict[str, Any]] = []
    for item in news_list[:3]:
        url = (item.get("url") or "").strip()
        title = (item.get("title") or "阅读原文").strip()
        if not url:
            continue
        label = _truncate(title, _MAX_BUTTON_TITLE) or "阅读原文"
        actions.append(
            {
                "tag": "button",
                "text": {"tag": "plain_text", "content": label},
                "type": "primary" if not actions else "default",
                "url": url,
            }
        )
    if not actions:
        return None
    return {"tag": "action", "actions": actions}


def _reference_links_element(news_list: List[Dict[str, Any]], limit: int = 5) -> Optional[Dict[str, Any]]:
    lines: List[str] = []
    for item in news_list[:limit]:
        title = _truncate((item.get("title") or "链接").strip(), 60)
        url = (item.get("url") or "").strip()
        if title and url:
            lines.append(f"- [{title}]({url})")
    if not lines:
        return None
    return _lark_md_div("**参考新闻**\n" + "\n".join(lines))


def build_digest_card(
    summary: str,
    news_list: List[Dict[str, Any]],
    generated_at: str,
    query: str,
) -> Dict[str, Any]:
    """Assemble a Feishu interactive card with full brief in one or more lark_md blocks."""
    elements: List[Dict[str, Any]] = [
        _lark_md_div(
            f"**生成时间**：{generated_at}\n**检索关键词**：{_truncate(query, 120)}"
        ),
        {"tag": "hr"},
    ]

    elements.extend(_body_elements(_summary_to_markdown(summary)))

    ref = _reference_links_element(news_list)
    if ref:
        elements.append({"tag": "hr"})
        elements.append(ref)

    action = _button_actions(news_list)
    if action:
        elements.append(action)

    elements.append(
        {
            "tag": "note",
            "elements": [
                {
                    "tag": "plain_text",
                    "content": "数据来源：NewsAPI · 摘要生成：DeepSeek",
                }
            ],
        }
    )

    return {
        "config": {"wide_screen_mode": True},
        "header": {
            "title": {"tag": "plain_text", "content": "行业瞭望哨 · AI 简报"},
            "template": "blue",
        },
        "elements": elements,
    }


def should_append_full_text() -> bool:
    """Whether to send a follow-up plain-text message with the full digest."""
    return config.FEISHU_APPEND_FULL_TEXT
