# 免费本机大模型接入

默认离线演示使用词法检索与教学模板。连接本机模型后，对话、课件、教案和课堂生成共用该模型；互动实验不依赖模型。

## 当前电脑的选择

约 16 GB 内存、Intel Iris Xe 集成显卡，建议先试小型量化模型，速度需要在本机实测。

- `qwen2.5:3b`：官方库 Q4_K_M 权重约 1.9 GB，适合先验证接入。该版本采用 Qwen Research License。
- `qwen3:4b-instruct`：Q4_K_M 权重约 2.5 GB，Apache 2.0，可作为后续中文教学实验的候选。

权重大小不等于运行内存。免费本机推理不收模型 API 费用，但使用本机内存、电力和运行时间；不保证商业在线模型的质量。商业使用或重新分发前查看所选模型的具体许可证。

## Ollama 接入

1. 从 [Ollama 官网](https://ollama.com/download)安装并启动。项目不会代为安装或下载。
2. 首次准备模型时自行运行以下命令，会下载 GB 级权重；已有模型不必重复下载：

   ```powershell
   ollama pull qwen2.5:3b
   # 或：ollama pull qwen3:4b-instruct
   ollama list
   ```

3. 网页左下角账户菜单 → **模型与运行** → **检测本机服务**。检测只读取模型列表，不加载模型、不发送教学内容。
4. 选择已安装的模型并复制启动命令。在原终端按 Ctrl+C 停止项目，再从项目目录启动。例如当前演示数据使用：

   ```powershell
   .\start.bat --mode local --data-dir .runtime/demo-data --local-model 'qwen2.5:3b' --local-base-url 'http://127.0.0.1:11434/v1'
   ```

   已有 Python 环境也可以：

   ```powershell
   python scripts/run_demo.py --mode local --data-dir .runtime/demo-data --local-model qwen2.5:3b
   ```

5. 刷新网页，确认当前模式为“本机大模型”，再用非敏感合成资料测试提问、引用和课件生成。模型列表连通仅证明服务可访问，不能证明推理质量、流式输出或 JSON 结构能力。

**数据目录必须与原启动命令一致。** 网页复制的命令包含当前目录；换目录会看到另一套数据。恢复离线时保留 `--data-dir`，将模式改为 `--mode offline`。

## 已有 GGUF 文件

模型权重由模型工具管理，不作为教学资料上传。先新建 `Modelfile`：

```text
FROM D:/models/your-model.gguf
```

在该文件所在目录执行：

```powershell
ollama create teaching-local -f Modelfile
ollama run teaching-local
```

之后将项目 `--local-model` 指定为 `teaching-local`。架构、模板与量化格式需要被工具支持，任意 GGUF 不保证兼容。见 [官方导入说明](https://docs.ollama.com/import)。

## LM Studio 或其他兼容服务

启动工具的本机兼容服务，使用工具显示的真实模型 ID 和回环 `/v1` 地址：

```powershell
python scripts/run_demo.py --mode local --data-dir .runtime/demo-data --local-model '工具显示的模型ID' --local-base-url 'http://127.0.0.1:1234/v1'
```

本机模式只接受 HTTP/HTTPS 回环 `/v1` 地址，禁用代理和重定向，不支持 `cloud` 云端模型名称。兼容服务如果自行配置云端代理，仍可能外发内容，需在该工具中关闭云端功能。

## 行为和边界

- 对话使用真实流式输出，支持停止；中断、截断不保存为完整回复，不用模板冒充成功。
- 结构化生成请求 JSON 对象，返回无效结构时报告失败。尚未完成特定本机模型的教学质量评测。
- 本机模型默认读取超时 180 秒，可用 `LOCAL_MODEL_TIMEOUT_SECONDS` 调整；在线模式超时独立。
- 生成模型不自动升级检索。语义 Embedding 和重排器仍需按 `LOCAL_DEMO.md` 独立配置。
- SQLite 和资料文件仍未加密，账号隔离不等于磁盘加密。跨电脑迁移时，模型工具和权重需要单独准备。

## 官方资料

- [Ollama 本机兼容接口](https://docs.ollama.com/api/openai-compatibility)
- [Qwen2.5 3B 体积与许可证](https://ollama.com/library/qwen2.5:3b)
- [Qwen3 4B Instruct 体积与许可证](https://ollama.com/library/qwen3:4b-instruct)
- [LM Studio 模型列表接口](https://lmstudio.ai/docs/developer/openai-compat/models)
