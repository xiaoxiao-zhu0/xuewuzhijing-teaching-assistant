# 本地演示优化记录

## 2026-11-24 · 证据门槛转为离线实验

- **调整前**。日常检索默认使用 BM25、向量相似度和 RRF，也能通过环境变量开启 CrossEncoder 重排和证据门槛。
- **调整后**。日常检索直接返回 RRF 排序后的去重片段。CrossEncoder 前 10 条重排、证据门槛和首段延迟测量由离线评测脚本执行。原环境变量 `RERANKER_MODEL_PATH` 和 `RAG_EVIDENCE_MIN_SCORE` 已退出应用配置，评测继续使用 `--reranker` 和 `--evidence-min-score`。PPT 图片预览继续由后台任务转换。[检索服务](../app/services/retrieval_service.py) · [评测脚本](../scripts/evaluate_rag_experiment.py)
- **调整原因**。固定门槛在留出组把库外返回从 5/5 降到 2/5，也把可答题前五命中从 6/6 降到 4/6。在本机 CPU 上，加入重排和门槛后，离线 HTTP 首个文本片段中位耗时从 21.13 ms 增至 628.14 ms。生成答案的最终误引率尚无实测。原对照结果和复现命令见下一节，[本地演示指南](LOCAL_DEMO.md) 已同步当前配置。
- **迁移后复跑**。同一份课程 PDF 和 22 道题的首条命中、前五命中、库外片段和证据标注结果均与原实验一致。RRF、加重排、加重排及门槛三组的本地离线 HTTP 首个文本片段中位耗时分别为 23.52、537.52、553.84 ms。57 项后端测试通过，6 道词法回归题均首条命中。

## 2026-11-24 · RAG 证据筛选与 PPT 图片预览后台化

以下证据筛选的实现和指标记录首次实验状态，日常检索以本页顶部的调整为准。

### 改动前后与原因

- **RAG 证据筛选。** BM25 和向量检索通过 RRF 合并名次。实验先对 RRF 候选按正文去重，再用 CrossEncoder 对原始问题和前 10 条唯一候选逐条打分重排。结果保留原 RRF 分数，另带 `evidence_score`。评测设置 `--evidence-min-score` 后，仅将达到该模型原始 logit 门槛的候选纳入上下文。实验覆盖知识库候选，显式附件仍走原有的 BM25 链路。[检索服务](../app/services/retrieval_service.py) · [评测脚本](../scripts/evaluate_rag_experiment.py)
- **PDF 分块。** 原先独占一行的页码也可能进入段落正文。现在将页码用作引用定位，保留行内引用与原文偏移，同时更新切分策略版本，使旧索引在下次检查时按新规则重建。[文本切分](../app/services/text_chunker.py)
- **在线模式的资料读取。** 原先在处理禁止外传的请求时仍可能先读取或检索资料。现在在线模式在未获得资料外传授权时，仅检查显式附件归属并跳过知识库检索及附件正文读取，减少无用工作，也让授权判断发生在读取正文之前。[对话接口](../app/api/llm.py)
- **PPT 图片预览。** 原先发起图片预览的请求要等待 Office 转换。现在备课对话和模拟课堂复用同一套预览请求和状态处理。缓存命中时直接返回图片和 HTTP 200，其余请求返回 HTTP 202 与任务 ID，前端先展示文字预览，随后通过现有任务接口查看排队、转换、成功或失败状态。使用单进程单工作线程，最多容纳 4 个活跃预览任务，按账号、课件和版本合并重复提交。转换先写暂存目录，核对版本后按页序发布，转换失败时保留已发布的图片。服务重启会把中断任务标记为失败。原同步预览接口继续兼容，课件文件生成仍同步。[课件接口](../app/api/ppt.py) · [预览任务](../app/services/ppt_preview_tasks.py) · [预览转换](../app/services/ppt_preview_service.py) · [前端预览](../frontend/src/config/pptPreview.js)

### 课程语料对照

同一份 26 页数据结构课程 PDF 解析为 26 块。题集包含 12 道根据课程材料人工编写的可答题、10 道同领域库外题。校准组和留出组各有 6 道可答题和 5 道库外题。使用本机 CPU、512 维 `BAAI/bge-small-zh-v1.5` 和 `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1`，只用校准组选择门槛 `-2`，固定后检查留出组。

- **BM25 + BGE + RRF**。首条 8/12，前五 12/12，库外返回片段 10/10。返回的 110 个片段中 98 个缺少标注的直接答题证据。热检索中位 16.67 ms，本地离线 HTTP 首个文本片段中位 21.13 ms。
- **加 CrossEncoder 重排**。首条 10/12，前五 12/12，库外返回片段 10/10。返回的 110 个片段中 98 个缺少标注的直接答题证据。热检索中位 650.28 ms，本地离线 HTTP 首个文本片段中位 591.41 ms。
- **加门槛 `-2`**。首条 8/12，前五 9/12，库外返回片段 2/10。返回的 20 个片段中 11 个缺少标注的直接答题证据。热检索中位 659.15 ms，本地离线 HTTP 首个文本片段中位 628.14 ms。
- **校准与留出**。门槛在校准组保留 5/6 道可答题的直接证据，拦住 5/5 道库外题。留出组的前五命中从 6/6 降到 4/6，库外返回从 5/5 降到 2/5。留出组有正确证据被过滤，也仍有库外题通过。首次实验后曾将 CrossEncoder 和证据门槛设为默认关闭的应用配置，随后移入评测脚本。

片段指标按人工标注的直接证据统计，可能将可用于推算答案的上下文计入未命中。首个文本片段耗时来自离线模板模式的真实 SSE 接口。生成答案的最终误引率和在线模型的首字延迟尚无实测。

### 回归与复现

- 57 项后端测试通过，前端生产构建通过。6 道词法回归题均在第一条命中。模拟转换测试覆盖预览任务提交、状态查询、账号隔离、失败和缓存命中。
- 本机 Windows 用实际 PowerPoint 转换三页测试课件。提交约 122 ms 返回 HTTP 202 和任务 ID，约 9.2 秒内走完整个状态查询、图片验读和缓存验证流程。按页序读取到 3 张 1280 × 720 PNG，再次请求返回 HTTP 200 和同一组图片。强制走 LibreOffice 备用路径时，本机收到 PDF 写入错误，任务进入失败状态。
- 10、100、400 篇合成文档的热查询仍各执行 2 条 `SELECT`，本轮服务层中位耗时分别为 1.40、3.35、12.65 ms。
- 题集与复现入口见 [课程证据题集](../examples/rag-course-evidence.json) 和 [评测脚本](../scripts/evaluate_rag_experiment.py)。本机完整结果位于 `.runtime/rag-experiment/course-rrf.json`、`course-rerank.json`、`course-gate.json`。

在装有本地模型依赖的 Python 环境运行以下命令。评测使用隔离数据库，`--http-sse` 只监听本机。

```powershell
$env:PYTHONUTF8 = '1'
$env:OMP_NUM_THREADS = '4'
$env:MKL_NUM_THREADS = '4'
$coursePdf = (Get-ChildItem data/uploads -Filter '*数据结构复习题.pdf' | Select-Object -First 1).FullName
$modelDir = '.runtime/rag-experiment/bge-small-zh-v1.5'
$rerankerDir = '.runtime/rag-experiment/mmarco-mMiniLMv2-L12-H384-v1'
$commonArgs = @('--mode', 'semantic', '--dataset', 'examples/rag-course-evidence.json',
    '--course-pdf', $coursePdf, '--model', $modelDir, '--http-sse')
python scripts/evaluate_rag_experiment.py @commonArgs --output .runtime/rag-experiment/course-rrf.json
python scripts/evaluate_rag_experiment.py @commonArgs --reranker $rerankerDir --output .runtime/rag-experiment/course-rerank.json
python scripts/evaluate_rag_experiment.py @commonArgs --reranker $rerankerDir --evidence-min-score=-2 --output .runtime/rag-experiment/course-gate.json
```

## 2026-11-24 · 批量检查 RAG 文档索引

检索原先先读取授权范围内的文档，再逐篇读取分块版本。提交事务后 SQLAlchemy 会将 ORM 对象标记为过期，随后逐篇读取文档 ID 又触发刷新。每次命中已建索引的 N 篇文档时，这段流程合计执行 `2N + 2` 条 `SELECT`。

现在用一次 `LEFT JOIN` 读取授权文档的正文及其第 0 个分块的索引版本。正文与切分策略的摘要或 Embedding 版本发生变化时，只重建相应文档的索引。候选查询复用账号和文档筛选条件，只返回本次已检查的文档，读取完候选后统一提交。本次改动复用现有索引表、切分及 BM25/RRF 排序逻辑。上传和维护脚本继续通过同一个单文档索引入口写入。

### 改动文件

- [检索服务](../app/services/retrieval_service.py) 中的 `retrieve` 批量检查索引版本。它与上传入口使用的 `index_document` 共用摘要计算和索引重建逻辑，沿用现有数据库表结构，可直接读取已有索引。
- [集成测试](../tests/test_local_demo.py) 新增 `test_retrieval_checks_indexes_in_bulk_and_rebuilds_only_in_scope`，覆盖有效索引复用、缺失和过期索引重建、账号隔离，以及热查询执行两条 `SELECT`。
- [性能基准](../scripts/benchmark_rag_index_checks.py) 生成独立的合成文档，通过真实 `retrieve` 入口统计每次检索的 SQL 查询次数和耗时。

### 优化前后实测

在同一台机器上，用同一脚本分别跑优化前后的 `retrieve`。采用内存 SQLite、1536 维词项哈希向量、结构化切分，开启 `PRAGMA temp_store=MEMORY`。每篇合成文档一个分块，先建完索引并预热一次，每组连续检索 7 次，取单次调用的中位耗时。

- 10 篇文档：`SELECT` 从 22 条降到 2 条，中位耗时从 16.88 ms 降到 5.70 ms。
- 100 篇文档：`SELECT` 从 202 条降到 2 条，中位耗时从 132.02 ms 降到 7.87 ms。
- 400 篇文档：`SELECT` 从 802 条降到 2 条，中位耗时从 556.12 ms 降到 25.94 ms。

这组数据衡量本机服务层的热查询。正文摘要计算和候选评分仍随文档及分块数量增长。首次建索引、变更后的重建、真实课程语料和 HTTP 并发延迟需另行测量。

项目复盘摘要：通过 SQLAlchemy 批量读取索引版本，消除检索时逐文档查询和事务提交后的逐条刷新。在本机 400 篇合成文档的热查询基准中，每次检索的 `SELECT` 从 802 条降至 2 条，中位耗时从 556.12 ms 降至 25.94 ms。

### 回归验证

- 52 项单元和集成测试通过。新增测试确认仅重建授权范围内缺失或过期的索引，有效索引直接复用，热查询执行两条 `SELECT`。
- 词法检索的 6 道合成回归题均首条命中，无匹配和其他账号资料标记均返回空。
- 本地 `BAAI/bge-small-zh-v1.5` 在 15 道合成题上复测。结构化分块首条命中 13 题、前 5 条命中 15 题，段落分块分别命中 13 题和 14 题，与此前实验一致。两种模式均排除其他账号资料，在默认语义阈值 `0.15` 下均对 5 道无答案题返回了候选。

### 复现命令

从项目根目录运行以下 PowerShell 命令。测试与基准使用隔离数据库。

```powershell
$env:PYTHONUTF8 = '1'
./.venv-demo/Scripts/python.exe scripts/benchmark_rag_index_checks.py --documents 10 100 400 --repeats 7
./.venv-demo/Scripts/python.exe -m unittest discover -s tests
./.venv-demo/Scripts/python.exe scripts/evaluate_rag.py
```

在已安装本地模型依赖的 Python 环境中，还可使用 `scripts/evaluate_rag_experiment.py --mode semantic --model <模型目录>` 和 `--mode paragraph` 复测两种分块方式。本机使用已有的 `.runtime/rag-experiment/bge-small-zh-v1.5` 模型目录。

## 2026-10-19 · 本地演示优化

目标：无需新增付费服务，在现有 Vue/FastAPI 项目上补齐资料权限、可靠存储、可验证检索和迁移方式。

本次实现：

- 默认离线，显式区分模板/资料摘录、本机模型、在线模型；已有 API 密钥不触发默认付费调用。在线备用供应商需单独启用。
- 注册账号与签名游客会话分离；不再信任 URL token 和客户端 guest 名称。检查账号状态、凭证撤销与密码版本，旧 SHA256 密码在登录时升级到加盐 PBKDF2。
- 课程、对话、任务、课件、资料、互动资源和导出按账号授权。历史无归属资源默认隔离；有明确认领和备份工具。
- 上传由随机资源 ID 引用，阻止任意路径复制；上传类型、大小、解压尺寸和配额受限。生成 HTML 以无同源权限的 sandbox/CSP 隔离。
- SQLite 使用 WAL、外键和超时，数据库故障停止启动；去掉静默内存降级。资料与切块索引采用同库事务；JSON 元数据原子替换。
- 检索前做账号筛选，BM25+词项哈希向量+RRF，支持可选本地 embedding/reranker。新文档不再截前 12000 字，保留来源定位；删除同时删除索引。
- 对话支持知识库和已上传附件检索；本机/在线接口使用真实 SSE 增量读取。中途失败不保存成完整对话，禁用正文调试日志。
- 单端口本机启动，自动跳过已损坏旧虚拟环境；首次安装与日常运行分开，核心依赖不强制安装 FAISS/深度学习/多媒体包。
- 迁移包独立于分享包；恢复校验、目录保护、相对资源键和重登录；固定远程服务器脚本已停用。
- 前端区分未解析状态，展示来源与排序分，取消失败时伪造检索/收藏成功；图表按需导入并拆分依赖包。

保留的真实限制：默认离线不做开放式大模型推理；模板课件不代表学科内容准确性；没有 OCR/真实数字人视频；本地语义与生成模型均未安装或实测；数据不做应用层加密；单进程小规模精确检索，没有分布式任务/限流；图片级 PPT 预览有可选 Office 依赖。前端 UI 构建和后端集成测试通过不等于完成全部浏览器端到端、跨平台或公网安全验收。

修改前源码及 SQLite 快照保存在本机 `.runtime/backups/before-local-optimization-20261019-153752`，私密数据不要分享。原审查目录 `docs/audit-2026-10-19/` 是修改前证据，不是当前漏洞状态。后续运行程序会进行兼容字段升级；本次验证使用临时数据库，未自动认领历史资料。

运行与维护命令见 [LOCAL_DEMO.md](LOCAL_DEMO.md)。

### 本机验证结果

- 隔离集成/维护测试：20 passed（23.48 秒）。覆盖完整离线生成、资料与附件权限、真实全文检索、失败保存、备份恢复后重新登录、越权阻断与导出 HTML 转义。
- 前端：Vite 7.3.7 构建成功；更新后的 npm 锁文件审计为 0 个已知漏洞。Element Plus 和图表依赖仍有大分包警告，不影响本机演示；没有通过提高警告阈值隐藏它。
- 启动器：普通检查及带独立数据目录参数检查均通过，不启动业务服务。
- 原 SQLite 与修改前快照逐表内容一致：14 个账号、58 条对话、8 份知识资料。未对其运行兼容升级或归属认领。
- 合成检索回归 6 题首位命中均通过，无匹配/他人资料标记返回空；这不是实际用户语料准确率。

未验证真实在线 API、本机模型质量、Linux 运行和完整浏览器端到端；没有购买或部署外部服务。
