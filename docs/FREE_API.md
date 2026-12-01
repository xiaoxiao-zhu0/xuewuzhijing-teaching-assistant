# 免费云端 API 接入

不需要下载大模型，也不需要自己的服务器。项目在电脑上运行，通过后端调用云端接口。网页账户菜单 →「模型与运行」→「免费 API」可查看当前模式和复制保留当前数据目录的命令。

## ModelScope 魔搭

1. 在 [魔搭 API-Inference 文档](https://www.modelscope.cn/docs/model-service/API-Inference/intro)了解账号认证、令牌申请及免费额度。模型示例为 [Qwen/Qwen3-8B](https://www.modelscope.cn/models/Qwen/Qwen3-8B)，实际权限和模型是否可用以官网为准。
2. 复制项目根目录 `.env.free-api.example` 为 `.env.free-api`，在本机编辑：

```dotenv
FREE_API_PROVIDER=modelscope
FREE_API_MODEL=Qwen/Qwen3-8B
FREE_API_KEY=填写你自己的令牌
FREE_API_TIMEOUT_SECONDS=90
```

3. 停止原项目进程，在项目目录运行：

```powershell
.\start.bat --mode free-api --env-file .env.free-api --data-dir .runtime/demo-data --free-api-provider modelscope --free-api-model Qwen/Qwen3-8B
```

这里的 `.runtime/demo-data` 是当前演示目录；迁移到其他电脑或使用其他数据目录时，应替换成原目录或直接复制网页生成的命令。启动器合并原 `.env` 与独立密钥文件，保留已有签名配置；命令行和进程环境变量优先。

## OpenRouter 备选

在 [API Keys](https://openrouter.ai/settings/keys) 申请令牌，将配置改为：

```dotenv
FREE_API_PROVIDER=openrouter
FREE_API_MODEL=openrouter/free
FREE_API_KEY=填写这个提供方的令牌
```

```powershell
.\start.bat --mode free-api --env-file .env.free-api --data-dir .runtime/demo-data --free-api-provider openrouter --free-api-model openrouter/free
```

`openrouter/free` 是[专用免费路由](https://openrouter.ai/openrouter/free)，实际模型可能变化。也可使用当前目录确实存在的 `:free` 模型；只加后缀不保证模型存在。项目拒绝不符合免费名称规则的 OpenRouter 模型，并在请求中限制 prompt/completion 单价为 0，不配置付费模型回退。免费路由可能不支持某些结构化生成，失败时会显示错误。

## 额度、隐私与验证范围

- 免费有每日额度、并发和速率限制，可能排队、暂时不可用或变更；以提供方当前控制台为准，不承诺永久无限调用。项目不自动重试、不切换付费模型或另一个提供方。普通对话不再额外触发后台教学要素提取以节省额度。
- 魔搭只连接固定的 API-Inference 地址，不连接付费 API-Provider。OpenRouter 仅使用免费路由规则。免费额度不足时请求停止；不要使用传统 `--mode api` 代替，它是另一条可能收费的接入路径。
- Key 只由后端读取，不存浏览器、不回传网页、不放命令行；`.env.free-api` 已被忽略且不包含在项目分享包内。不要将 Key 发到聊天、截图或版本仓库。填写的文件是本机明文配置，需自行控制文件访问权限。
- 开启后，输入、对话历史、课件生成需求会外发；检索原文默认不发，只有明确允许后才发送。手动粘贴到输入框的资料属于输入，仍会外发。请先使用脱敏或合成教学资料，服务商的数据处理规则仍需自行核对。
- 自动测试使用合成令牌和模拟 HTTP 响应，覆盖流式、结构化生成、额度错误和费用回退限制；没有真实令牌时无法验证账号权限、真实推理质量和网络可达性。

返回离线模式：停止服务，运行原数据目录的 `start.bat --mode offline --data-dir .runtime/demo-data`。默认启动保持离线，不因配置了密钥就自动外发。
