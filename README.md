# 学无止境 · 本地教学演示

Vue 3 + FastAPI 的教学助手，包含资料检索、对话、PPT/Word 生成与导出、互动习题、课堂模拟和虚拟实验。

当前按学生团队的条件优化：**无需自己的服务器、默认不调用付费模型、本机单端口运行、数据可备份迁移。**

## 启动

首次安装运行 `setup.bat`（Python 3.10+、Node.js 20.19+ 或 22.12+，下载开源依赖），日常运行 `start.bat`，打开 <http://127.0.0.1:8004>。

本机已有依赖和构建时也可以：

```powershell
python scripts/run_demo.py --check
python scripts/run_demo.py --data-dir .runtime/demo-data
```

`--data-dir` 创建独立演示数据；不传则使用原数据配置。启动器默认固定 `offline`，不因旧 `.env` 的密钥自动开启在线调用。需要真实推理时，可[接入免费云端 API](docs/FREE_API.md)，申请令牌后显式以 `--mode free-api --env-file .env.free-api` 启动，无需下载模型。也保留已有本机模型服务的 `--mode local` 备选方式。

## 现在能演示什么

- 注册登录、签名游客、账号资料隔离。
- 上传 txt/md/csv/docx/pptx/可提取文本的 PDF，检索正文并显示来源；支持表格。
- 离线回答展示真实资料摘录，课件/教案采用规则和模板，可导出 PPT/Word/整包。
- 现有虚拟实验与课堂流程模拟；互动 HTML 使用隔离预览。
- 单机 SQLite 持久化，备份恢复与明确的历史资料归属迁移。

默认检索是 BM25+词项哈希向量+RRF，属于词法基线；可选已有本地语义模型，CrossEncoder 重排器保留在离线评估脚本中。离线演示不等于大模型推理，扫描件 OCR、真实数字人/视频生成尚未提供。

## 验证

安装 `requirements-dev.txt` 中的测试依赖后，在已激活的 Python 环境中运行以下 PowerShell 命令。UTF-8 设置用于统一 Windows 下测试子进程的中文输出编码。

```powershell
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"
python -m unittest discover -s tests
npm --prefix frontend run build
python scripts/run_demo.py --check
```

## 文档

- [快速开始](QUICKSTART.md)
- [离线模式、可选模型、RAG、隐私、数据备份与迁移](docs/LOCAL_DEMO.md)
- [免费云端 API 接入：魔搭 / OpenRouter，无需下载模型](docs/FREE_API.md)
- [免费本机模型接入、GGUF 导入和启动方法](docs/FREE_LOCAL_MODELS.md)
- [本次优化内容与保留限制](docs/OPTIMIZATION_NOTES.md)
- [小型合成检索回归结果](docs/rag-regression-2026-10-19.json)

分享请用 `python scripts/package_demo.py --output .runtime/teaching-demo-source.zip`，不要直接压缩整个文件夹；本地目录仍含私密数据库和环境配置，这些文件已通过 `.gitignore` 排除。数据迁移命令见维护文档，数据备份本身未加密。

当前适合本机受控演示。公网正式运行还需 HTTPS、容量/恢复验证和进一步安全验收；无需现在采购这些服务。
