from __future__ import annotations

import re
from pathlib import Path

from patchright.async_api import async_playwright

DEFAULT_BODY_CHARS = 200
TEMPLATE_PATH = Path(__file__).parent / "templates" / "card.html"

_RENDER_JS = """
(data) => {
  const escapeHtml = (s) => String(s).replace(/[&<>\"']/g, c => ({
    '&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'
  }[c]));
  const root = document.getElementById('root');
  const footer = document.getElementById('footer');
  footer.textContent = data.footer || '';
  if (data.type === 'cover') {
    root.className = 'cover';
    root.innerHTML = `
      <div class="title">${escapeHtml(data.title)}</div>
      <div class="subtitle">${escapeHtml(data.subtitle || '')}</div>
    `;
  } else {
    root.className = 'body';
    root.innerHTML = `
      <div class="index">${data.index}/${data.total}</div>
      <div class="text">${escapeHtml(data.text)}</div>
    `;
  }
}
"""


def _strip_md(text: str) -> str:
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"^#{1,6}\s+", "", text, flags=re.MULTILINE)
    text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    text = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"\1", text)
    text = re.sub(r"`([^`]+)`", r"\1", text)
    text = re.sub(r"^[-*+]\s+", "• ", text, flags=re.MULTILINE)
    text = re.sub(r"^>\s+", "", text, flags=re.MULTILINE)
    return text.strip()


def split_to_chunks(text: str, max_chars: int = DEFAULT_BODY_CHARS) -> list[str]:
    paragraphs = [p.strip() for p in _strip_md(text).split("\n\n") if p.strip()]
    chunks: list[str] = []
    buf = ""

    def flush() -> None:
        nonlocal buf
        if buf.strip():
            chunks.append(buf.strip())
        buf = ""

    for para in paragraphs:
        if len(para) > max_chars:
            flush()
            for i in range(0, len(para), max_chars):
                chunks.append(para[i : i + max_chars])
            continue
        candidate = f"{buf}\n\n{para}" if buf else para
        if len(candidate) <= max_chars:
            buf = candidate
        else:
            flush()
            buf = para
    flush()
    return chunks or [""]


async def render_cards(
    title: str,
    body_text: str,
    output_dir: Path,
    subtitle: str = "",
    footer: str = "",
    max_chars_per_card: int = DEFAULT_BODY_CHARS,
) -> list[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    chunks = split_to_chunks(body_text, max_chars=max_chars_per_card)
    total = len(chunks)

    pages_data: list[dict] = [
        {"type": "cover", "title": title, "subtitle": subtitle, "footer": footer}
    ]
    for idx, chunk in enumerate(chunks, start=1):
        pages_data.append(
            {
                "type": "body",
                "index": idx,
                "total": total,
                "text": chunk,
                "footer": footer,
            }
        )

    template_html = TEMPLATE_PATH.read_text(encoding="utf-8")
    paths: list[Path] = []

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True)
        try:
            context = await browser.new_context(viewport={"width": 1080, "height": 1440})
            for i, data in enumerate(pages_data):
                page = await context.new_page()
                await page.set_content(template_html, wait_until="domcontentloaded")
                await page.evaluate(_RENDER_JS, data)
                kind = "cover" if data["type"] == "cover" else f"body-{data['index']:02d}"
                out_path = output_dir / f"{i:02d}-{kind}.png"
                await page.screenshot(path=str(out_path), full_page=False)
                await page.close()
                paths.append(out_path)
        finally:
            await browser.close()
    return paths
