# Git 安全提交规则

> ⚠️ 这个仓库会跑账号自动化，目录里随时可能落下 cookie / token / 本机配置等敏感物料。push 之前必须先按这个清单自查一遍。

## 一句话原则

**任何让别人能"以你的身份发文/登录"的东西，都不能进 commit。**

## 绝对禁止入库的内容

| 类别 | 例子 | 已被 `.gitignore` |
|---|---|---|
| 平台 cookie | `cookies/xiaohongshu_creator.json`, `cookies/x_main.json`, `cookies/tencent_uploader/*.json` | ✅ `cookies` 整目录 + `*cookie*.json` / `*account*.json` 通配兜底 |
| 本机配置 | `conf.py`（含 `LOCAL_CHROME_PATH`、debug 端口等） | ✅ `conf.py`；用 `conf.py.example` 提供样板 |
| 扫码二维码 | 各平台登录时缓存的 `qrcode.png` | ✅ `qrcode.png` |
| 运行日志 | `logs/*.log`（含发文失败的截图、URL、账号 ID 等） | ✅ `logs/` |
| 上传素材 | `videos/`、`inbox/` 下的 md / 视频 / 图片 | ✅ `videos/` `inbox/` |
| 运行时状态 | `state/publish_history.jsonl`（含历史发文记录） | ✅ `state/` |
| 环境变量 | `.env`, `.env.development`, `.env.production` | ✅ `.env`, `.env.*` |
| 本机数据库 | `*.sqlite`, `*.db`（dashboard 未来若改 sqlite 落地） | ✅ `*.sqlite` `*.sqlite3` `*.db` |

## push 前 5 步自检

1. **看 status**：`git status` —— 别有 `cookies/`、`conf.py`、`*.env`、`*.log`、`qrcode.png` 出现在 untracked / staged 列表里
2. **看 staged diff**：`git diff --cached` —— 一行一行扫，重点搜 `cookie`、`token`、`password`、`sk-`、`secret`、`/Users/`（本机路径）、邮箱
3. **看新建文件名**：`git diff --cached --name-only` —— 任何叫 `*account*.json` `*cookie*.json` `*credential*.json` 的都要警惕
4. **看历史是否补漏**：如果发现敏感文件之前漏屏蔽了，**不要简单 `git rm`**，要用 `git filter-repo` / BFG 把历史里的也清掉，然后 `--force-with-lease` 推（注意 push 前同步团队）
5. **看远程**：`git remote -v` 确认推往哪里；公开仓库（GitHub public）和私有仓库的容忍度完全不同

## 已知"看起来像但其实不是"的文件

| 文件 | 是什么 | 处理 |
|---|---|---|
| `examples/get_*_cookie.py` | 上游 dreammis 提供的"登录脚本"，纯代码，不是真实 cookie | 可入库 ✅ |
| `conf.py.example` | 配置模板（不含本机数据） | 可入库 ✅ |
| `templates/sample/*.png` | 视觉回归测试基线图 | 可入库 ✅ |

## 万一不小心 push 了敏感数据

1. **立即**到对应平台（小红书 / 微博 / X / 抖音 / 视频号 / B 站 …）退出该会话 / 重置密码 → cookie 立即作废
2. 用 `git filter-repo --invert-paths --path <敏感文件>` 从历史里抹除（不要用 `git filter-branch`，已弃用）
3. `git push --force-with-lease origin main`
4. 通知所有 collaborator 重新 clone（旧 clone 仍含敏感数据）
5. 评估 GitHub 是否已经被爬虫抓取（公开仓库就当已泄）

## 自动化辅助

仓库已配置：

- `.gitignore` 含 cookie/token/account/credential 等关键词通配兜底
- 跑 `mp publish` 后的运行时产物会落到 `BASE_DIR/state/` 和 `BASE_DIR/logs/`，都已屏蔽

可以加但还没加：
- `pre-commit` hook 用 `git-secrets` 或 `detect-secrets` 扫描 staged 内容（待考虑）
- GitHub Actions 跑 [Gitleaks](https://github.com/gitleaks/gitleaks) 做 push-time 二次拦截（待考虑）

## 历史审查结论（2026-05-14）

- 全历史 `git log --all --diff-filter=A` 搜索 `cookies/`、`.env*`、含 `cookie/token/secret/credential` 的文件：**无任何真实凭证被 commit 过**
- `conf.py` 曾在 `61fbd42` 之前被 tracked，但内容是上游 dreammis fork 来的样板（`LOCAL_CHROME_PATH` 是 Windows 占位路径），**不含本机用户信息**
- 当前 `HEAD == origin/main`，本地新增重构尚未 push
