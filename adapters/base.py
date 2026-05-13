"""adapter 共享类型。把 PublishResult 从 orchestrator 引到这里以避免循环 import。"""
from __future__ import annotations

from orchestrator.result import PublishResult

__all__ = ["PublishResult"]
