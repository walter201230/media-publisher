# article/

**职责**：定义 `Article` 标准数据结构 + 从 Markdown 文件（含 frontmatter）解析出 Article。

## 待实现

- `model.py` — `@dataclass Article`
  - `title: str`
  - `type: Literal["note", "video", "article"]`
  - `content_md: str`
  - `tags: list[str]`
  - `media: list[Path]`
  - `cover: Path | None`
  - `publish_to: list[str]`
  - `schedule: datetime | None`
  - `account: str`
- `loader.py` — `load_from_markdown(path: Path) -> Article`
  - 用 `python-frontmatter` 解析 frontmatter
  - 校验必填字段
  - 解析相对路径（media/cover 相对于 .md 文件位置）

## Markdown 文件格式

参考 `docs/mp/markdown-format.md`（待写）。
