# kgv1-demo — Text2Cypher / RAG / GraphRAG 本地演示

在同一张知识图谱（`kgv1`）上，用**完全本地**的大模型演示三种主流的知识问答方式：

| 方式 | 答案来自哪里 | 擅长的问题 |
|---|---|---|
| **Text2Cypher** | 把问题翻译成 Cypher，按 kgv1 返回的候选关系归纳可能原因和处理参考 | 图谱查询、计数、多跳关系 |
| **RAG** | 默认检索 SQLite 中的历史案例向量，按余弦相似度排序。也可切换至文档语料 | 相似案例、带引用的摘要 |
| **GraphRAG** | 文档构建的实体图（Nicole 的 GraphRAG 数据库，`.env` 中 `GRAPHRAG_DATABASE`）+ 社区摘要（Local / Global Search） | 全局总结、跨文档关联 |

技术栈：Neo4j 2026.04（Docker）· Ollama `qwen3:8b`（LLM）· `bge-m3`（Embedding）· Streamlit。

## 目录结构

```
kgv1-demo/
├─ app.py                 # Streamlit 演示界面（中文）
├─ src/kgv1demo/         # 核心代码：db / llm / text2cypher / rag / graphrag / viz
├─ notebooks/             # 三个讲解用 notebook（探索图谱 / 构建索引 / 三种方式对比）
├─ scripts/
│  ├─ setup_neo4j.ps1     # 启动 Neo4j 容器并加载 dumps/ 下的数据库
│  ├─ start_demo.ps1      # 一键：容器 + 模型 + 启动界面
│  ├─ eval_text2cypher.py # 用示例问题批量测试 Text2Cypher
│  ├─ inspect_kg.py       # 打印知识图谱 Schema
│  ├─ smoke_test.py       # 环境自检
│  └─ make_notebooks.py   # 重新生成 notebooks/
├─ dumps/                 # Neo4j .dump 文件（本地副本，不要提交）
├─ corpus/                # RAG 用的历史文件（txt/md/json/csv/xlsx/pdf/docx）
├─ index/                 # RAG / GraphRAG 索引缓存（自动生成）
├─ prompts/               # 示例问题、few-shot 示例（按数据库名）
└─ .env                   # 端口、密码、模型名
```

## 首次使用

1. **启动 Docker Desktop**，等待左下角显示 *Engine running*。
2. 在本目录打开 PowerShell，运行：

   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\setup_neo4j.ps1
   ```

   脚本会拉取 `neo4j:2026.04-enterprise` 镜像，创建容器 `kgv1-demo-neo4j`（HTTP `17474` / Bolt `17687`，不与本机已有的 Neo4j 冲突），
   并把 `dumps/` 下每个 `.dump` 加载为同名数据库。
3. 建立索引（首次约需几分钟；`corpus/` 为空时跳过 RAG，未配置 `GRAPHRAG_DATABASE` 时跳过 GraphRAG）：

   ```powershell
   uv run python -m kgv1demo.build_index
   ```

## 日常演示

```powershell
powershell -ExecutionPolicy Bypass -File scripts\start_demo.ps1
```

然后打开 <http://localhost:8501>。运行 `powershell -ExecutionPolicy Bypass -File scripts\start_demo.ps1 -CheckOnly` 可在打开界面前启动并检查服务、模型及已配置的两个数据库。

## 演示建议（5 分钟版）

1. 先在 **Text2Cypher** 页选一个示例问题，点“生成并执行”：展示生成的 Cypher、结果表格、关系子图，以及第 3 步的“建议根因 / 建议解决方案”。
2. 切到 **RAG** 页问同一个问题：对比它给出的是“基于文本的归纳”并带引用。
3. 配置好 GraphRAG 数据库后，在 **GraphRAG** 页：先 Local Search 看实体链接与邻域子图，再 Global Search 看社区摘要如何汇总出全局性回答。
4. 最后在 **对比** 页一键运行已配置的方式，并排展示答案与耗时。

## Route C 历史案例（本机内部演示）

在 RAG 页选「历史案例 · Route C」，输入故障现象，例如「设备默停，软件卡死」。可关闭摘要，只看命中的案例编号、余弦相似度及同一行的现象、原因和处理关键词。对比页也可选用案例。默认门槛 0.50 仅供演示，未做相关性校准。

在本目录用 PowerShell 重建，先将环境变量 FAULTDX_DATA_ROOT 设为已获准读取的 FaultDx_data 根目录。需要本机 Ollama 的 bge-m3，摘要使用 qwen3:8b。

```powershell
.\.venv\Scripts\python.exe -m kgv1demo.build_cases "$env:FAULTDX_DATA_ROOT"
```

从 0904 快照的五个工作表筛选与旧基线未匹配现象一致的行，仅保留固定词表中的技术词。三栏均有关键词才收录。按三栏关键词去重，按现象共享向量。SQLite 中的 manifest 记录摘要和计数，cases.refs 保存线别序号与工作表行号，仅供本机追溯。移走 index/route_c_demo.sqlite3 并重启即可回到文档模式。普通文档重建不会更新案例数据库。

这批候选案例仅用于本机演示，未通过正式 Route C 审核。关键词可能丢失否定、条件及先后关系。禁止将原始工作簿、基线或内部数据库放入 corpus/。

## RAG：放入历史文件

把历史文件复制到 `corpus/`（支持 txt / md / json / csv / xlsx / pdf / docx），然后：

```powershell
uv run python -m kgv1demo.build_index
```

或在演示界面 RAG 页点击“重建 RAG 索引”。语料文件发生变化后，索引会在下次使用时自动重建。

## 接入 GraphRAG 专用图谱

GraphRAG **只**在 `.env` 的 `GRAPHRAG_DATABASE` 指定的数据库上运行，不会使用 Text2Cypher 的 `kgv1`。

**已接入（2026-12-17）**：Nicole 的 Route B GraphRAG v1 导出（`.cypher`，非 `.dump`）已加载为数据库
`routeb-graphrag-v1`（4,941 节点 / 12,276 关系，与文档记载的 v1 导出完全一致），`.env` 已配置。

加载方法：`.dump` 放入 `dumps/` 后重跑 `setup_neo4j.ps1` 即自动加载；`.cypher` 文件需手动执行
（`setup_neo4j.ps1` 只识别 `*.dump`，容器 `-Fresh` 重建后同样需要）：

```powershell
docker exec kgv1-demo-neo4j cypher-shell -u neo4j -p <pw> -d system 'CREATE DATABASE `routeb-graphrag-v1` IF NOT EXISTS'
docker exec kgv1-demo-neo4j cypher-shell -u neo4j -p <pw> -d routeb-graphrag-v1 -f /dumps/route_b_graphrag_v1.cypher
```

注意：Neo4j 数据库名不能含下划线（只能字母、数字、点、横线）；`CREATE DATABASE` 语句中带横线的名字
必须加反引号（`setup_neo4j.ps1` 对名字加反引号就是这个原因）。密码 `<pw>` 见 `.env`。

加载后在 `.env` 中设置 `GRAPHRAG_DATABASE=<数据库名>` 并重建索引。
如果该图谱自带社区节点与摘要，程序会自动复用，不再重新划分社区。

## 常见问题

- **Docker 相关命令报错 / 端口打不开**：确认 Docker Desktop 已显示 *Engine running*；本机若已有 Neo4j 占用 7687/7474 不影响本演示（使用 17687/17474）。
- **Ollama 响应慢**：首次调用需要把模型加载进显存；关闭侧边栏的“深度思考”可显著加速。
- **pip 安装超时**：本脚本已通过环境变量 `UV_INDEX_URL` 使用清华镜像。
- **移动或重命名项目文件夹后**，`uv run` 报 `trampoline failed to canonicalize script path`：虚拟环境里的启动器记录了旧路径，删除 `.venv` 目录后重新运行 `uv sync` 即可（使用本地缓存，无需联网）。

## 数据安全说明

本目录仅存于本机，未纳入任何 Git 仓库（父项目 `.gitignore` 已忽略 `artifacts/`）。
`dumps/` 中的知识图谱副本来自项目受控数据，仅用于内部演示；所有模型调用均在本地 Ollama 完成，数据不会离开本机。
