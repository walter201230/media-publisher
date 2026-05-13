"""把公众号文章 HTML 解析成带 frontmatter 的 Markdown。

输出形式：
- `<output_dir>/article.md` — 主文件
- `<output_dir>/images/<sha>.jpg` — 抓下来的图（替换原 URL）
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

import requests
from bs4 import BeautifulSoup
from markdownify import markdownify

from .fetcher import fetch_article_html

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36"
)
REQUEST_HEADERS = {
    "User-Agent": USER_AGENT,
    "Referer": "https://mp.weixin.qq.com/",
}


@dataclass(slots=True)
class WechatArticle:
    title: str
    author: str
    publish_time: str
    content_md: str
    image_paths: list[Path]
    source_url: str


def _extract_meta(soup: BeautifulSoup) -> tuple[str, str, str]:
    title_node = soup.select_one("#activity-name") or soup.select_one("h1.rich_media_title")
    title = (title_node.get_text(strip=True) if title_node else "").strip()

    author_node = soup.select_one("#js_name") or soup.select_one(".rich_media_meta_nickname")
    author = (author_node.get_text(strip=True) if author_node else "").strip()

    time_node = soup.select_one("#publish_time")
    publish_time = (time_node.get_text(strip=True) if time_node else "").strip()

    return title, author, publish_time


def _download_image(url: str, output_dir: Path) -> Path | None:
    if not url:
        return None
    if not url.startswith("http"):
        return None
    try:
        resp = requests.get(url, headers=REQUEST_HEADERS, timeout=15)
        resp.raise_for_status()
    except Exception:
        return None

    content_type = resp.headers.get("Content-Type", "")
    if "jpeg" in content_type or "jpg" in content_type:
        ext = ".jpg"
    elif "png" in content_type:
        ext = ".png"
    elif "gif" in content_type:
        ext = ".gif"
    elif "webp" in content_type:
        ext = ".webp"
    else:
        ext = ".jpg"

    sha = hashlib.sha1(resp.content).hexdigest()[:12]
    output_dir.mkdir(parents=True, exist_ok=True)
    out_path = output_dir / f"{sha}{ext}"
    out_path.write_bytes(resp.content)
    return out_path


def _replace_image_srcs(content_root: BeautifulSoup, image_dir: Path, md_dir: Path) -> list[Path]:
    """把公众号 <img data-src=...> 全部下载到 image_dir，并把 src 改成相对 md_dir 的路径。"""
    downloaded: list[Path] = []
    for img in content_root.find_all("img"):
        url = img.get("data-src") or img.get("src") or ""
        if not url or url.startswith("data:"):
            img.decompose()
            continue
        local = _download_image(url, image_dir)
        if local is None:
            img.decompose()
            continue
        downloaded.append(local)
        img["src"] = str(local.relative_to(md_dir))
        for attr in ("data-src", "data-w", "data-ratio", "data-type", "data-s"):
            if attr in img.attrs:
                del img.attrs[attr]
    return downloaded


def _clean_md(md: str) -> str:
    """markdownify 输出后做一轮收敛：去多余空行、统一引用块。"""
    md = re.sub(r"\n{3,}", "\n\n", md)
    md = re.sub(r"^\s*\|\s*\|\s*$", "", md, flags=re.MULTILINE)  # markdownify 偶尔产空 table row
    return md.strip() + "\n"


def html_to_markdown(html: str, output_dir: Path, source_url: str = "") -> WechatArticle:
    """主入口：HTML → WechatArticle + 文件落盘。

    output_dir 下会产生：
    - article.md (带 frontmatter)
    - images/<sha>.<ext>
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    image_dir = output_dir / "images"

    soup = BeautifulSoup(html, "html.parser")
    title, author, publish_time = _extract_meta(soup)

    content_root = soup.select_one("#js_content")
    if content_root is None:
        raise ValueError("未找到 #js_content，可能不是合法的公众号文章页")

    image_paths = _replace_image_srcs(content_root, image_dir, output_dir)
    body_html = str(content_root)
    body_md = markdownify(
        body_html,
        heading_style="ATX",
        bullets="-",
        strip=["script", "style"],
    )
    body_md = _clean_md(body_md)

    md_path = output_dir / "article.md"
    frontmatter_lines = [
        "---",
        f"title: {title or '未命名'}",
        "type: article",
        f"author: {author}" if author else None,
        f"publish_time: {publish_time}" if publish_time else None,
        f"source_url: {source_url}" if source_url else None,
        "publish_to: []   # TODO: 填目标平台，如 [xiaohongshu, douyin]",
        "tags: []",
        "---",
        "",
    ]
    frontmatter = "\n".join(line for line in frontmatter_lines if line is not None)
    md_path.write_text(frontmatter + "\n" + body_md, encoding="utf-8")

    return WechatArticle(
        title=title or "未命名",
        author=author,
        publish_time=publish_time,
        content_md=body_md,
        image_paths=image_paths,
        source_url=source_url,
    )


async def fetch_to_markdown(url: str, output_dir: Path) -> WechatArticle:
    """便利方法：抓取 + 解析 + 落盘一步走。"""
    html = await fetch_article_html(url)
    return html_to_markdown(html, Path(output_dir), source_url=url)
