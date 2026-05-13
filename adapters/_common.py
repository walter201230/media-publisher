"""平台 adapter 共用逻辑：cookie 路径、payload 元数据。"""
from __future__ import annotations

from pathlib import Path

from article import Article


def account_file_for(base_dir: Path, platform: str, account: str) -> Path:
    return Path(base_dir) / "cookies" / f"{platform}_{account}.json"


def build_note_text(article: Article) -> str:
    body = (article.desc or article.content_md).strip()
    if article.tags:
        body = body + "\n\n" + " ".join(f"#{t}" for t in article.tags)
    return body
