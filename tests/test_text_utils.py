from __future__ import annotations

import pytest

from utils.text import truncate_by_visual_width, visual_width


class TestVisualWidth:
    def test_ascii_is_one(self):
        assert visual_width("a") == 1
        assert visual_width("Z") == 1
        assert visual_width("0") == 1
        assert visual_width(" ") == 1

    def test_cjk_is_two(self):
        assert visual_width("你") == 2
        assert visual_width("好") == 2

    def test_emoji_is_two(self):
        assert visual_width("✨") == 2


class TestTruncateByVisualWidth:
    def test_under_limit_keeps_original(self):
        assert truncate_by_visual_width("abc", 10) == "abc"

    def test_exact_limit_keeps_original(self):
        assert truncate_by_visual_width("hello", 5) == "hello"

    def test_ascii_over_limit_truncates_with_ellipsis(self):
        result = truncate_by_visual_width("hello world", 5)
        assert result.endswith("…")
        # 截断后总宽度不超过 max_width
        assert sum(visual_width(c) for c in result) <= 5

    def test_cjk_over_limit(self):
        # "你好世界" 宽度 8，限制 6 → 应截到 "你好…" (5 宽度)
        result = truncate_by_visual_width("你好世界", 6)
        assert result.endswith("…")
        assert sum(visual_width(c) for c in result) <= 6

    def test_mixed_cjk_ascii(self):
        # "你好 abc" 宽度 2+2+1+1+1+1 = 8
        result = truncate_by_visual_width("你好 abc", 5)
        assert sum(visual_width(c) for c in result) <= 5
        assert result.endswith("…")

    def test_empty_string(self):
        assert truncate_by_visual_width("", 10) == ""

    def test_zero_max_width(self):
        assert truncate_by_visual_width("anything", 0) == ""

    def test_negative_max_width(self):
        assert truncate_by_visual_width("anything", -5) == ""

    @pytest.mark.parametrize(
        "text,max_width",
        [
            ("hello", 10),
            ("a", 1),
            ("你", 2),
            ("hello world 你好", 50),
        ],
    )
    def test_no_truncation_for_short_text(self, text: str, max_width: int):
        assert truncate_by_visual_width(text, max_width) == text

    def test_custom_ellipsis(self):
        result = truncate_by_visual_width("hello world", 7, ellipsis="...")
        assert result.endswith("...")
        assert sum(visual_width(c) for c in result) <= 7
