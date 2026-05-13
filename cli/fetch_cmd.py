"""mp fetch 子命令：从外部源抓取内容生成 mp publish 能吃的 Markdown。"""
from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any


def register_parser(subparsers: Any) -> None:
    fetch = subparsers.add_parser(
        "fetch",
        help="从外部源抓取内容生成 Markdown（公众号、知乎等）",
    )
    sources = fetch.add_subparsers(dest="source", required=True)

    wechat = sources.add_parser("wechat", help="抓取微信公众号文章")
    wechat.add_argument("url", help="公众号文章 URL（mp.weixin.qq.com/s/...）")
    wechat.add_argument(
        "-o",
        "--output-dir",
        type=Path,
        default=None,
        help="输出目录，默认 ./fetched/<sha8>/",
    )


async def run(args: argparse.Namespace) -> int:
    if args.source == "wechat":
        return await _run_wechat(args)
    raise RuntimeError(f"Unsupported fetch source: {args.source}")


async def _run_wechat(args: argparse.Namespace) -> int:
    from ingest.wechat import fetch_to_markdown

    output_dir = args.output_dir
    if output_dir is None:
        import hashlib

        sha = hashlib.sha1(args.url.encode()).hexdigest()[:8]
        output_dir = Path("fetched") / sha
    output_dir = Path(output_dir).resolve()

    print(f"抓取: {args.url}")
    print(f"输出: {output_dir}")

    article = await fetch_to_markdown(args.url, output_dir)

    md_path = output_dir / "article.md"
    print()
    print(f"✅ 标题: {article.title}")
    if article.author:
        print(f"   作者: {article.author}")
    if article.publish_time:
        print(f"   时间: {article.publish_time}")
    print(f"   图片: {len(article.image_paths)} 张")
    print(f"   Markdown: {md_path}")
    print()
    print(f"下一步：编辑 {md_path} 的 publish_to，然后跑")
    print(f"  mp publish {md_path} --dry-run")
    return 0
