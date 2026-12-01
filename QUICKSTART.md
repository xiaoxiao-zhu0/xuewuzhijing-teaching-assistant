# 快速开始

1. 首次安装：安装 Python 3.10+ 和 Node.js 20.19+ 或 22.12+，双击 `setup.bat`。这一步下载开源依赖，不需要模型 API 密钥。
2. 日常运行：双击 `start.bat`，打开 <http://127.0.0.1:8004>。结束时按 Ctrl+C。
3. 注册账号，在“教学资源库”上传 `examples/demo-knowledge.md`。
4. 在“AI智能学习”问“标记清扫有哪些阶段？”，看到带来源的真实资料摘录。
5. 输入“生成一份垃圾回收的20分钟大学生PPT”，预览并下载，继续生成教案或互动习题。

本机已有可用依赖和构建，可直接运行 `python scripts/run_demo.py`。为了使用全新演示数据：

```powershell
python scripts/run_demo.py --data-dir .runtime/demo-data
```

默认免费离线：回答为检索摘录，课件/教案为模板，不是大模型推理。可选已经安装的本机模型，启动时显式加 `--mode local`。不要运行根目录的旧在线连接测试脚本。

换电脑、备份、历史资料不可见、本机模型与隐私细节：见 [完整说明](docs/LOCAL_DEMO.md)。
