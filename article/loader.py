from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import frontmatter

from .model import Article

ALLOWED_TYPES = {"note", "video", "article"}
SCHEDULE_FORMAT = "%Y-%m-%d %H:%M"


def _normalize_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [item.strip() for item in value.split(",") if item.strip()]
    if isinstance(value, (list, tuple)):
        return [str(item).strip() for item in value if str(item).strip()]
    raise TypeError(f"期望 list 或 string，得到 {type(value)}")


def _resolve_path(value: Any, base: Path) -> Path:
    p = Path(str(value)).expanduser()
    if not p.is_absolute():
        p = (base / p).resolve()
    return p


def _parse_schedule(value: Any) -> datetime | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        return datetime.strptime(value.strip(), SCHEDULE_FORMAT)
    raise TypeError(f"schedule 字段不支持的类型: {type(value)}")


def load_from_markdown(path: Path | str) -> Article:
    md_path = Path(path).expanduser().resolve()
    if not md_path.exists():
        raise FileNotFoundError(f"找不到 Markdown 文件: {md_path}")

    post = frontmatter.load(md_path)
    meta = dict(post.metadata or {})

    title = meta.get("title")
    if not title:
        raise ValueError(f"frontmatter 缺少 title: {md_path}")

    article_type = str(meta.get("type") or "note").strip()
    if article_type not in ALLOWED_TYPES:
        raise ValueError(f"type 必须是 {sorted(ALLOWED_TYPES)} 之一，得到: {article_type}")

    base = md_path.parent
    media = [_resolve_path(m, base) for m in _normalize_list(meta.get("media"))]
    cover_raw = meta.get("cover")
    cover = _resolve_path(cover_raw, base) if cover_raw else None

    publish_to = _normalize_list(meta.get("publish_to"))
    tags = _normalize_list(meta.get("tags"))

    if article_type == "video" and not media:
        raise ValueError(f"video 类型必须 media 至少一个文件: {md_path}")

    return Article(
        title=str(title),
        type=article_type,
        content_md=post.content,
        tags=tags,
        media=media,
        cover=cover,
        publish_to=publish_to,
        schedule=_parse_schedule(meta.get("schedule")),
        account=str(meta.get("account") or "creator"),
        desc=str(meta.get("desc") or ""),
        source_path=md_path,
    )
