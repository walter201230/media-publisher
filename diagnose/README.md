# diagnose/

各平台**连通性诊断脚本**：加载已保存的 cookie，打开发布页，截图，停留几秒供肉眼确认，退出。

**不实际发布**，纯验证：
- cookie 是否还有效
- 发布页能不能加载
- 关键元素能不能找到

## 用法

```bash
# 先激活 venv
source ~/.venvs/mp/bin/activate

# 从项目根目录运行
python extensions/diagnose/xiaohongshu.py [account_name]  # 默认 creator
python extensions/diagnose/tencent.py    [account_name]   # 默认 account
```

截图保存到 `cookies/<对应路径>/*-publish-page-diagnose.png`。

## 待补充

- `douyin.py` / `kuaishou.py` / `bilibili.py` — 抖音/快手/B 站的诊断
- 未来 fork 后注册成 `mp diagnose <platform>` 子命令
