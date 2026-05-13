"""用 patchright 抓公众号文章页面 HTML。"""
from __future__ import annotations

from patchright.async_api import async_playwright

# 正文容器；公众号文章页结构稳定，#js_content 是正文 div
ARTICLE_SELECTOR = "#js_content"


async def fetch_article_html(url: str, timeout_ms: int = 30000) -> str:
    """加载公众号文章 URL，返回完整 HTML。

    不需要登录态（普通图文 mp.weixin.qq.com/s/xxx 公开可读）。
    """
    if not url.startswith("http"):
        raise ValueError(f"非法 URL: {url}")

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True)
        try:
            ctx = await browser.new_context(viewport={"width": 1280, "height": 800})
            page = await ctx.new_page()
            await page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
            await page.wait_for_selector(ARTICLE_SELECTOR, timeout=timeout_ms)
            # 等懒加载图片就位（data-src → src 切换有时延）
            await page.wait_for_load_state("networkidle", timeout=timeout_ms)
            return await page.content()
        finally:
            await browser.close()
