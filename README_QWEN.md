# Qwen 与模型接入说明

学无止境支持离线演示、云端免费额度、本机模型及通义千问在线 API。普通 `start.bat` 默认使用 `offline`，不会因为环境文件中存在密钥就自动调用在线服务。

## 展示时如何选择

- **展示完整教学流程**：使用默认离线模式，可体验资料检索、模板课件、编辑、课堂演练与导出，无需模型密钥。
- **展示模型生成与对话**：可接入魔搭 API-Inference 或 OpenRouter 免费路由，无需下载模型；需提前确认账号额度、模型可用性和网络连接。
- **使用已准备好的本机模型**：连接本机 OpenAI 兼容服务，所需模型与硬件配置见 [本机模型指南](docs/FREE_LOCAL_MODELS.md)。
- **继续使用已有通义千问 API**：配置 Qwen 密钥并显式启用传统在线模式，可能产生供应商费用。

网页账户菜单 →“模型与运行”可查看当前状态和配置指引，页面只显示令牌是否配置，不显示令牌内容。

## 云端免费额度

推荐先阅读 [免费 API 接入](docs/FREE_API.md)，其中包含令牌申请、ModelScope / OpenRouter 配置和完整启动命令。

以魔搭为例，复制 `.env.free-api.example` 为 `.env.free-api`，在本机填写自己的令牌后，停止原服务并运行：

```powershell
.\start.bat --mode free-api --env-file .env.free-api --data-dir .runtime/demo-data --free-api-provider modelscope --free-api-model Qwen/Qwen3-8B
```

`Qwen/Qwen3-8B` 是模型示例，实际权限以提供方为准。免费额度可能受限或发生变更；项目不会自动切换到付费模型，额度不足时会停止请求。

## 已有本机模型

先启动已有的本机模型服务，在 `.env` 中设置 `LOCAL_LLM_BASE_URL` 和 `LOCAL_LLM_MODEL`，再运行：

```powershell
.\start.bat --mode local --data-dir .runtime/demo-data
```

本机模型接口仅允许回环地址；项目不自动下载模型权重。模型安装与 GGUF 导入步骤见 [本机模型指南](docs/FREE_LOCAL_MODELS.md)。

## 通义千问在线 API

已有通义千问 API 的用户，可在本机 `.env` 中设置：

```dotenv
QWEN_API_KEY=填写你自己的密钥
QWEN_MODEL=qwen-plus
```

停止原服务，显式启用在线模式：

```powershell
.\start.bat --mode api --data-dir .runtime/demo-data
```

此模式可能产生供应商费用，模型访问权限和计费以提供方为准。云端免费额度请使用前面的 `free-api` 接入路径。

## 数据目录与资料使用

以上命令统一以 `.runtime/demo-data` 为例。已有资料保存在其他目录时，请替换为原目录；也可复制“模型与运行”页面提供的命令，保留当前数据配置。

在线模式会发送用户输入、对话历史和课件生成需求。知识库或附件的检索原文，仅在对话设置中打开“允许发送检索原文”后发送；直接粘贴到输入框中的资料仍属于用户输入。令牌只由后端读取，保存在本机私密环境文件中。

返回离线模式时，先停止服务，再使用原数据目录启动：

```powershell
.\start.bat --mode offline --data-dir .runtime/demo-data
```

返回 [项目介绍](README.md) · [快速开始](QUICKSTART.md)。
