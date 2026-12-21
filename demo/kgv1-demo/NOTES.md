# 待办 / 交接说明

更新时间：2026-12-21

## 位置变更（2026-12-21）

本项目已从仓库内被忽略的 `artifacts/kgv1-demo/` 迁移到受版本控制的 `demo/kgv1-demo/`。
纳入 Git 的只有代码、文档与打包文件（见 `.gitignore`）；`.env`、`.venv/`、`.uv-cache/`、
`dumps/`、`index/`、`notebooks/` 仍是本机文件，不会提交。迁移后首次运行前：

1. 在本目录执行 `uv sync` 重建虚拟环境（旧 `.venv` 内的绝对路径已失效）。
2. 已存在的容器 `kgv1-demo-neo4j` 的 `/dumps` 挂载仍指向旧路径；需要重新加载 dump 时运行
   `powershell -ExecutionPolicy Bypass -File scripts\setup_neo4j.ps1 -Recreate`（保留数据卷）。

## 明天需要你提供

1. **可选文档模式**：仅将获准展示的文档复制到本项目 `corpus/` 目录（支持 txt / md / json / csv / xlsx / pdf / docx），
   然后在演示界面 RAG 页点击“重建 RAG 索引”（或运行 `uv run python -m kgv1demo.build_index`）。
   本机上的候选目录（我尚未读取内容）：
   - `data/processed/serving/unstructured`（4 个 serving-safe JSON：SOP V1.2、DFM、HIVE Error Code、合成演示文档）
   - `data/processed/masked/unstructured`（3 个已脱敏 JSON，2.8 MB）
   - `data/raw/C1STN_error_data`（原始 Excel：Trouble shooting / Error code / Repair SOP，246 MB，未脱敏）
2. ~~Nicole 的 GraphRAG 数据库~~ **✅ 已完成（2026-12-17）**：到达的是 `.cypher` 导出（非 `.dump`）
   `dumps/route_b_graphrag_v1.cypher`（11.3 MB，sha256 与项目登记的受控副本一致）。已加载为数据库
   `routeb-graphrag-v1`：4,941 节点 / 12,276 关系，与文档记载的 v1 导出完全一致；`.env` 的
   `GRAPHRAG_DATABASE` 已设置。剩余：首次演示前重建索引并彩排问题（见 `DEMO_PROMPTS.md`）。
   手动加载命令（`setup_neo4j.ps1` 只自动加载 `*.dump`，`.cypher` 必须手动；容器 `-Fresh` 重建后同样）：

   ```powershell
   docker exec kgv1-demo-neo4j cypher-shell -u neo4j -p <pw> -d system 'CREATE DATABASE `routeb-graphrag-v1` IF NOT EXISTS'
   docker exec kgv1-demo-neo4j cypher-shell -u neo4j -p <pw> -d routeb-graphrag-v1 -f /dumps/route_b_graphrag_v1.cypher
   ```

   注意：Neo4j 数据库名不能用下划线（只能字母、数字、点、横线）；`CREATE DATABASE` 语句中带横线的
   名字必须加反引号（`setup_neo4j.ps1` 对名字加反引号就是这个原因）。密码 `<pw>` 见 `.env`。

## 当前状态

| 模块 | 状态 | 说明 |
|---|---|---|
| Text2Cypher | ✅ 可用 | `kgv1` 已加载到容器 `kgv1-demo-neo4j`（`bolt://127.0.0.1:17687`）；10 个示例问题全部可执行，示例见 `prompts/` |
| RAG | 本机案例索引已构建，界面待验证 | 205 组候选案例，共享 119 个现象向量。重建步骤见 README。文档模式使用独立的 corpus/ |
| GraphRAG | ✅ 已加载 | 数据库 `routeb-graphrag-v1`（4,941 节点 / 12,276 关系，文档证据图，`evidence_only`）；`.env` 已配置；首次演示前重建索引 |

## 日常启动

1. 启动 Docker Desktop（Engine running）。
2. 在本项目目录运行 `powershell -ExecutionPolicy Bypass -File scripts\start_demo.ps1`，打开 http://localhost:8501 。
3. 演示用提示词、准备清单与应急预案见 `DEMO_PROMPTS.md`。
