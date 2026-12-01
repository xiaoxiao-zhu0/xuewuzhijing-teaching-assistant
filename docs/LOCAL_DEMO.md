# 免费本地演示与迁移

当前目标是学生团队可维护、无需新增付费服务的演示产品。正常启动固定使用 `offline` 模式。不会因旧 `.env` 留有 API 密钥而自动请求在线模型，也不会自动下载模型权重。

## 运行

Python 3.10+；前端构建需要 Node.js 20.19+ 或 22.12+。本机旧 `.venv` 已失效，启动器会检测可用解释器并跳过它，不会删除旧环境。

首次安装或换机器时运行 `setup.bat`，创建独立 `.venv-demo`，安装核心 Python 依赖并执行 `npm ci` 和前端构建。需要联网下载开源依赖，但不购买服务、不下载大模型。日常运行 `start.bat`，访问 <http://127.0.0.1:8004>。按 Ctrl+C 停止。

当前机器已有可用 Python 与前端构建，可以先执行：

```powershell
python scripts/run_demo.py --check
python scripts/run_demo.py
```

演示时推荐新数据目录，避免与原有账号、历史文件混在一起：

```powershell
python scripts/run_demo.py --data-dir .runtime/demo-data
```

`--data-dir` 同时设置数据目录及 SQLite 地址，优先于旧 `.env`。不传该参数时，保留已有数据库配置；首次启动会添加兼容字段和新表，不会自动认领无归属资料。操作原数据前请先备份。

前后端由一个 FastAPI 进程提供，不需要同时开 Vite。开发前端可在 `frontend` 执行 `npm run dev`，它会把 API、健康检查及互动资源代理到 8004。正常运行不需要 Node.js、FAISS、PyTorch 或 Docker。

旧 `start_public.*` 和固定服务器隧道脚本已停用，防止误连历史服务器；没有连接原脚本中的服务器，也没有使用 PEM 私钥。

## 五分钟演示

1. 注册账号并登录。游客可看演示功能，但不能访问注册账号的知识库和历史记录。
2. 在“教学资源库”上传 `examples/demo-knowledge.md`。
3. 打开“AI智能学习”，保留“检索我的资料”，问“标记清扫有哪些阶段？”或“引用计数为什么无法回收循环引用？”。回答显示实际摘录和出处。
4. 输入“生成一份关于垃圾回收的20分钟大学生PPT”。预览结构，下载 PPT；继续生成教案、互动习题和整包导出。
5. 进入虚拟实验，演示现有前端实验。课堂模拟可以演示教学流程。

离线回答是资料摘录，课件和教案采用规则与模板；它们需要教师检查，不能宣称是大模型开放式理解。数字人视频、文生视频、OCR、语音转写没有作为已实现能力包装。PPT 的结构预览不依赖 Office；像素级图片预览仍需要已安装的 PowerPoint 或 LibreOffice+Poppler，未随本次自动安装。

## 三种模型模式

- `offline`：默认；关键词检索、真实资料摘录、模板式生成，不连接模型服务。
- `local`：可选；连接本机已经运行的 OpenAI 兼容接口。软件不提供模型权重，不自动下载；速度和内存取决于电脑。
- `api`：可选；明确启用后才会调用已配置的在线接口，可能产生供应商费用。

若本机已有 Ollama 等服务及模型，在 `.env` 设置 `LOCAL_LLM_BASE_URL`、`LOCAL_LLM_MODEL` 后运行：

```powershell
python scripts/run_demo.py --mode local
```

当前本机模型接口限回环地址，不跟随重定向，不使用系统 HTTP 代理；不可把外网接口伪装成本机模式。没有实际安装或评测本地生成模型。

在线模式仅为兼容保留：填写自己的 `QWEN_API_KEY`，再显式传 `--mode api`。自动切换另一在线供应商默认关闭。对话中的知识库和附件，只有打开“允许将资料用于在线模型”才作为检索参考发送；**用户输入的消息和对话历史仍会发送**，不要把私密内容直接粘贴到在线对话。生成/修改课件会发送该次输入及课件内容，应在切换在线模式前确认资料可外传。

语音输入属于浏览器能力，可能把音频交给浏览器供应商；本次已添加启用前提示。私密演示使用文字输入。浏览器下载、预览依赖 HttpOnly Cookie，同一浏览器请使用一个账号；多账号演示使用不同浏览器配置或无痕会话。

## 检索方案

默认用中文二/三字词项和英文词项，结合 BM25、词项哈希向量与 RRF 排序。哈希向量是轻量词法基线，**不是语义 embedding**。资料先按当前账号筛选，再切块、召回和排序，避免先全库 Top-K 再过滤导致漏检与串库。

正文不再截断到前 12000 字；默认切块约 700 字符、重叠 80 字符，保留页码、幻灯片编号、章节或原文字符位置。新文件保留完整解析正文，最多 200 万字符，超过时明确拒绝。旧版本已经被截掉且没有完整正文的资料需要重新上传。支持 docx/pptx 表格；扫描 PDF 和图片尚未启用 OCR。文件大小默认 20 MiB/件、个人原始上传配额 200 MiB；生成课件和导出包不计入上传配额，需要定期清理。

数据、切块、向量在 SQLite 内保存并按事务提交。删除资料同时删除对应索引；模型版本/正文变化时惰性重建当前账号索引。小规模演示采用精确检索，无需另付向量数据库费用。附件以随机资源 ID 引用，不接受客户端任意服务器路径。

若已经有兼容的本地语义模型，可以手动安装 `requirements-local-models.txt`，设置 `EMBEDDING_BACKEND=sentence-transformers`，并将 `EMBEDDING_MODEL_PATH` 指向本地模型目录。模型加载仅使用本地文件，禁用远程自定义代码。替换同一路径下的权重后增加 `EMBEDDING_MODEL_VERSION`。不同模型可能需要设置相应的查询前缀。

有 6 个合成问题的可复现回归：

```powershell
python scripts/evaluate_rag.py --output .runtime/rag-results.json
```

合成题结果见 [词法检索回归](rag-regression-2026-10-19.json)。CrossEncoder 重排和证据门槛只在 `scripts/evaluate_rag_experiment.py` 中启用，分别使用 `--reranker` 和 `--evidence-min-score`。课程 PDF 的对照结果、留出题表现和复现命令见 [优化记录](OPTIMIZATION_NOTES.md)。

## 备份与恢复

先停止程序，确保文件与数据库处在同一业务状态。维护脚本独立运行，**不读取 `.env`**。默认数据库是 `DATA_DIR/database/test.db`，如果原配置不同，用 `--database` 显式指定。备份使用 SQLite backup API，校验数据库并为文件写入 SHA256；支持最多 1 GiB/20000 个文件。迁移示例：

```powershell
python scripts/data_tool.py backup --data-dir data --output .runtime/backups/my-data.zip
python scripts/data_tool.py restore --archive .runtime/backups/my-data.zip --target .runtime/restored-data
python scripts/run_demo.py --data-dir .runtime/restored-data
```

恢复目录必须不存在，校验文件列表/大小/哈希并拒绝路径穿越和符号链接。备份会将已知资源字段转换成相对路径；原目录和数据库不变。新数据使用相对资源键，支持换磁盘与换目录；恢复后原账号密码仍可用，需重新登录。Windows 旧 `.../data/...` 绝对资源路径可重映射；其他历史目录布局会拒绝迁移，需要先人工整理，避免悄悄漏文件。

数据备份包含所有用户资料、密码哈希与无归属历史内容，是**未加密的私密档案**。校验和用于发现损坏，不提供签名或加密。不要发给评委或上传公开仓库；可放到自己控制的加密磁盘。JWT 私钥、日志和回收站不进入迁移包，恢复后生成新签名密钥，因此旧会话失效。原本已使用环境变量指定 JWT 密钥的部署，迁移时也应更换密钥。

## 无归属历史数据

旧资料没有账号信息时默认不可见，不自动把资料归给第一个登录者。需要本机维护者确认具体归属：

```powershell
python scripts/data_tool.py inventory --data-dir data
# 注册目标账号、启动一次完成兼容升级后，停止程序，再按实际 ID 认领一条：
python scripts/data_tool.py claim --data-dir data --kind knowledge --id 3 --username your_account
python scripts/data_tool.py claim --data-dir data --kind courseware --id YOUR_COURSEWARE_ID --username your_account
```

也支持 `dialogues`、`courses` 的数值 ID。只允许认领现有无归属记录，不允许转移已有归属。认领前自动生成私密备份。SQL 记录和课件分别认领；该工具是本地维护命令，未暴露成网络管理接口。本次未修改原有资料归属。

## 分享代码与日后迁移

不要直接压缩整个项目目录，根目录中仍有历史数据库、`.env` 和用户已有 PEM 文件。使用白名单打包：

```powershell
python scripts/package_demo.py --output .runtime/teaching-demo-source.zip
```

包含源代码、构建后的网页、样例和文档；排除用户资料、数据库、环境密钥、PEM、运行日志、历史审查证据和备份。不包含 Python/Node 运行时与依赖，换电脑需安装一次；这是可迁移源码包，不是完全免安装 exe。

将来有 Linux/Windows 服务器时，复制源码包、安装依赖、恢复数据目录，以相同启动命令运行即可。SQLite 可以继续作为小规模单机演示数据库，不必先买数据库服务。尚未实际在 Linux 运行验收，跨平台路径与换目录恢复已在隔离测试验证。PostgreSQL 的存量迁移脚本、滚动升级和多机索引尚未实现，不能只改数据库 URL 就认为完成迁移。

本版默认只监听 `127.0.0.1`、单进程运行。真正对公网开放前，还需 HTTPS/安全 Cookie、明确的资料授权与删除流程、独立压测、任务队列及共享限流、告警和恢复演练。当前限流为单进程内存实现，解析也未运行在独立沙箱；SQLite/文件存储没有应用层加密，同机管理员仍可读取。它适合本机或受控演示，未经过完整渗透测试，不应直接接收真实学生敏感信息。

## 验证

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest --disable-warnings
cd frontend
npm ci
npm run build
```

测试使用临时目录，覆盖身份与游客、密码迁移/撤销、跨账号权限、长文尾部召回、上传限制、表格解析、PPT/Word/习题/导出全流程、模拟流式接口、在线资料授权、数据库失败停止、备份恢复与归属迁移。测试不调用真实付费 API，不下载模型，不修改原业务数据库。根目录旧在线连接脚本不在默认 pytest 范围内。
