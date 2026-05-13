from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Literal

ArticleType = Literal["note", "video", "article"]


@dataclass(slots=True)
class Article:
    title: str
    type: ArticleType
    content_md: str
    tags: list[str] = field(default_factory=list)
    media: list[Path] = field(default_factory=list)
    cover: Path | None = None
    publish_to: list[str] = field(default_factory=list)
    schedule: datetime | None = None
    account: str = "creator"
    desc: str = ""
    source_path: Path | None = None
