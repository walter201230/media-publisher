# adapters/

**职责**：把统一的 `Article` 对象转换成各平台需要的 payload。

每个平台一个子目录，结构对称（参考上游 `uploader/<platform>/` 的模式）。

## 已规划

| 平台 | 子目录 | 适配规则 | 调用的上游 uploader |
|---|---|---|---|
| 小红书 | `xiaohongshu/` | `note` → HTML 模板渲染成卡片图片<br>`video` → 直接传视频 | `uploader/xiaohongshu_uploader/main.py` |
| 抖音 | `douyin/`（待建）| `video` → 标题+简介+封面 | `uploader/douyin_uploader/main.py` |
| 快手 | `kuaishou/`（待建）| 同抖音 | `uploader/ks_uploader/main.py` |
| 视频号 | `tencent/`（待建）| 仅 video | `uploader/tencent_uploader/main.py` |
| B 站 | `bilibili/`（待建）| video → 调 biliup | `uploader/bilibili_uploader/runtime.py` |

## 每个适配器约定

```python
class XPlatformAdapter:
    name: str

    def supports(self, article_type: str) -> bool:
        """这个平台支持这种内容类型吗（note/video/article）"""

    def adapt(self, article: Article) -> dict:
        """把 Article 转成调用 uploader 需要的参数 dict"""
```

## 待新加的平台

X (Twitter)、知乎、微博 这三个上游 `uploader/` 都没有，要：
1. 在 `uploader/` 下加对应目录（参照上游 uploader 模板）
2. 在 `extensions/adapters/` 下加对应适配器
