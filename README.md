# my-first-agent

第一个交付物：一个带超时、重试、JSON 校验、流式输出的命令行对话脚本。

## 解决什么问题

验证"能稳定调用大模型"这条最小链路：网络断了会重试、模型慢了会超时、输出格式不对能被发现、key 配错了能立刻停下而不是傻等。后续的 RAG 和 Agent 都建立在这条链路之上。

## 快速开始

```bash
python -m pip install -r requirements.txt

# Windows PowerShell
copy .env.example .env
# macOS / Linux
cp .env.example .env
```

打开 `.env`，把 `DEEPSEEK_API_KEY` 换成你自己的 key（在 https://platform.deepseek.com/api_keys 创建），然后：

```bash
python chat.py
```

对话中输入 `quit` 退出，输入 `/reset` 清空历史。

## 配置项

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `DEEPSEEK_API_KEY` | 无 | 必填 |
| `DEEPSEEK_BASE_URL` | `https://api.deepseek.com` | 兼容 OpenAI 格式的接口地址 |
| `DEEPSEEK_MODEL` | `deepseek-flash` | 以官方价格页为准 |
| `REQUEST_TIMEOUT` | `30` | 单次请求超时（秒） |
| `MAX_RETRIES` | `3` | 重试次数，间隔 1s / 2s / 4s |
| `STREAM` | `true` | 是否逐字输出 |
| `JSON_MODE` | `false` | 是否要求 JSON 输出并校验 |

## 做了哪些工程处理

- **超时**：客户端级 `timeout`，避免请求卡死。
- **重试**：只对 429、5xx、网络超时重试，采用指数退避；401（key 错）、400（参数错）、404（模型不存在）立即失败并给出明确原因。
- **流式**：`STREAM=true` 时逐字打印，`false` 时一次性返回，用于对比两种模式的体验差异。
- **JSON 校验**：`JSON_MODE=true` 时使用 `response_format={"type": "json_object"}`，并对返回内容做 `json.loads` 校验。
- **历史管理**：失败的请求会把用户消息弹出，不污染上下文；`/reset` 可清空历史。
- **密钥安全**：`.env` 已写入 `.gitignore`，不会进入仓库。

## 实验记录

跑完后自己填这张表，面试时这就是你的"我测过什么"。

| 实验 | 操作 | 观察结果 |
| --- | --- | --- |
| 流式 vs 非流式 | 切换 `STREAM` | 待填：首字延迟、总耗时差异 |
| 超时是否生效 | `REQUEST_TIMEOUT=1` | 待填：是否出现重试日志 |
| 错误 key | 改成无效 key | 待填：是否立即失败、提示是否清晰 |
| JSON 模式 | `JSON_MODE=true` | 待填：校验通过率、失败时原始输出长什么样 |

## 注意

- 模型名和 base_url 会变，以官方文档为准：https://api-docs.deepseek.com/zh-cn/quick_start/pricing/
- key 只放在 `.env` 里，永远不要提交到 GitHub。
