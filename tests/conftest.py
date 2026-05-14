"""pytest 配置：把项目根加进 sys.path，让 tests 可以直接 import 顶层包。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
