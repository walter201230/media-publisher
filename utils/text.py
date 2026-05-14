"""通用文本工具。"""
from __future__ import annotations


def visual_width(ch: str) -> int:
    """单字符的视觉宽度：ASCII 算 1，非 ASCII（CJK/emoji）算 2。

    用于 X / 微博等"CJK 占 2"的字符上限场景。这里只是粗略近似，
    完整的 East Asian Width 处理需要 unicodedata.east_asian_width。
    """
    return 2 if ord(ch) > 0x7F else 1


def truncate_by_visual_width(text: str, max_width: int, *, ellipsis: str = "…") -> str:
    """按 visual_width 截断字符串，超出时追加省略号。

    省略号本身也按视觉宽度计入限制。
    """
    if max_width <= 0:
        return ""
    ellipsis_width = sum(visual_width(c) for c in ellipsis)
    out: list[str] = []
    width = 0
    for ch in text:
        w = visual_width(ch)
        if width + w > max_width:
            # 留出 ellipsis 的空间
            while out and width + ellipsis_width > max_width:
                width -= visual_width(out.pop())
            out.append(ellipsis)
            return "".join(out)
        out.append(ch)
        width += w
    return "".join(out)
