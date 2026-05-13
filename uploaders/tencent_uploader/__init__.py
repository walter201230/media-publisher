from pathlib import Path

from conf import BASE_DIR

Path(BASE_DIR / "cookies" / "tencent_uploader").mkdir(exist_ok=True)

from uploaders.tencent_uploader.main import TENCENT_PUBLISH_STRATEGY_IMMEDIATE
from uploaders.tencent_uploader.main import TENCENT_PUBLISH_STRATEGY_SCHEDULED
from uploaders.tencent_uploader.main import TencentBaseUploader
from uploaders.tencent_uploader.main import TencentNote
from uploaders.tencent_uploader.main import TencentVideo
from uploaders.tencent_uploader.main import cookie_auth
from uploaders.tencent_uploader.main import format_str_for_short_title
from uploaders.tencent_uploader.main import get_tencent_cookie
from uploaders.tencent_uploader.main import tencent_cookie_gen
from uploaders.tencent_uploader.main import tencent_setup
from uploaders.tencent_uploader.main import weixin_setup

__all__ = [
    "TENCENT_PUBLISH_STRATEGY_IMMEDIATE",
    "TENCENT_PUBLISH_STRATEGY_SCHEDULED",
    "TencentBaseUploader",
    "TencentNote",
    "TencentVideo",
    "cookie_auth",
    "format_str_for_short_title",
    "get_tencent_cookie",
    "tencent_cookie_gen",
    "tencent_setup",
    "weixin_setup",
]
