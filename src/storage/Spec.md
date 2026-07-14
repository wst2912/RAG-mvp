# 摘要
- Storage 是 RAG 系統的 persistence 與 index access capability module。
- Storage 保存 parsing、chunking、embedding 產出的持久化資料。
- Storage 提供 type-specific record lookup，也提供單一 index search entrypoint 給 retrieval 取得 candidates。
- Storage 必須支援 document、chunk set、chunk、dense vector 與 lexical sparse weights 的追溯關係。
- Storage MVP 應提供刪除 document version 的 repository API，供 indexing 更新文件時移除舊版本 records。
- MVP 使用 `embedding_config_id` 作為 index scope，避免不同 embedding config 的 records 混查。
- Dense 與 sparse representation 可由 backend 存在同一 record 或不同 physical index，但對上層使用同一 index search entrypoint。
- MVP local backend 使用 SQLite 保存 records，並使用 sqlite-vec 保存 dense vector index。
- Storage 不負責 parsing、chunking、embedding model 呼叫、ranking、LLM 回答或 workflow lifecycle。

# 目的
定義 storage 模組的 top-level 能力邊界。這一層描述 storage 應保存哪些資料、提供哪些 record lookup 與 index search 能力，以及如何與 indexing/retrieval workflow 互動；不固定具體資料庫、vector DB、index implementation、schema DDL 或 score merge 演算法。

# 使用情境
Indexing workflow 使用 storage 寫入 pipeline outputs：

```text
ParsedDocument
-> ChunkSet + Chunks
-> DocumentEmbeddings
-> storage writes
```

Retrieval workflow 使用 storage 取得 candidates 與追溯資料：

```text
QueryEmbedding
-> storage index search
-> candidates
-> record lookup
-> ranking/top-k
```

# 預期保存資料
Storage 應保存或能查回：
- Parsed document identity 與 document-level metadata。
- Chunk set。
- Chunks。
- Dense embedding records。
- Lexical sparse weight records。
- 追溯關係：document -> chunk set -> chunks -> embeddings。
- 搜尋/debug 所需的輕量 metadata，例如 labels、title、document_type。

# 查詢能力
Storage 提供兩類查詢能力。

Record lookup/search：
- 依 object type 提供清楚的 lookup/search API。
- 用於 indexing validation、retrieval hydration、debug 與 traceability。
- 例：get document、get chunk set、get chunks、list chunks、list chunk sets、get embeddings。

Record deletion：
- 提供 repository-level API 讓 indexing 刪除指定 document version。
- 刪除應涵蓋該 document version 相關的 document record、chunk sets、chunks 與 embeddings。
- Storage backend 必須確保刪除後 index search 不再回傳該舊版本 chunks。

Index search：
- 提供單一 index search entrypoint 給 retrieval 取得候選 chunks。
- 同一入口可使用 dense vector、lexical sparse weights 或兩者。
- 每次 search 使用 request object 表達查詢參數，不使用 module config 表達 per-query 行為。
- Storage 回傳 candidates 與 score/source/metric，不負責 final ranking 或 score merge policy。

# 分層
Storage 內部概念分三層：

Repository：
- Storage 對 indexing/retrieval workflow 暴露的對外 API。
- 包含 record save/get/list 與 index search entrypoint。
- Workflow 應依賴 repository contract，不直接依賴 backend 或具體 DB。

Indexes：
- Repository 下方針對 index search 的抽象。
- 定義 dense index、sparse/inverted index、index scope、candidate output 與 metadata filter 的語意。
- Indexes 不等同於 backend；同一 indexes contract 可由不同 backend 實作。

Backends：
- Storage 最底層的實體實作。
- 負責把 repository 與 indexes contract 對接到 local 或 external DB/index。
- Backend 可由多個實體儲存組件組成，例如 record DB、dense vector index、sparse inverted index。
- MVP local backend 由 `backends/local_sqlite/Spec.md` 定義。

概念流：

```text
indexing / retrieval workflow
  -> storage repository
      -> record operations
      -> index search operations
          -> indexes abstraction
              -> dense index
              -> sparse/inverted index
      -> backend implementation
          -> local DB / external DB / vector DB / files / in-memory store
```

# Index Search Request
Index search request 是 per-query request，不是 config file 或 module config。

欄位與 validation 規則由 `schema/Spec.md` 定義。頂層語意：
- `dense_limit` 與 `sparse_limit` 是 per-query request parameters。
- Request 至少應包含 dense 或 sparse 查詢訊號之一。
- `embedding_config_id` 是 index scope，不是普通 metadata filter。
- Storage search 必須在單一 `embedding_config_id` scope 內執行。
- 若 backend 可用 collection、namespace 或 partition 表達 scope，應優先用該機制。
- 以 metadata filter 實作 `embedding_config_id` scope 只應作為 backend fallback。

# Index Scope
Storage 必須隔離不同 `embedding_config_id` 的 dense/sparse index records。

允許的 backend 實作方式：
- collection per `embedding_config_id`
- vector namespace per `embedding_config_id`
- index partition per `embedding_config_id`
- 其他等價 isolation mechanism

規則：
- Index search 不應混查不同 `embedding_config_id` 的 records。
- 在同一 scope 內，dense 與 sparse representations 可共用 `chunk_id` 作為 record identity。
- 完整 embedding record identity 是 `(embedding_config_id, chunk_id)`。
- Dense 與 sparse 可以在同一 physical record 的不同欄位，也可以存在不同 physical indexes；storage API 必須用 `chunk_id` 對齊候選。

# Candidate Output
Index search 回傳 retrieval candidates。

欄位與 validation 規則由 `schema/Spec.md` 定義。頂層語意：
- Candidate output 不代表 final top-k。
- Dense/sparse score normalization 與合併策略由 retrieval/ranking 定義。
- 若同一 `chunk_id` 同時由 dense 與 sparse 命中，storage 可以回傳多筆 source-specific candidates；下游 retrieval/ranking 負責合併或排序。

# 寫入能力
Storage 應支援 idempotent writes，讓 indexing workflow 可安全重跑。

MVP 寫入類型：
- Save parsed document record。
- Save chunk set。
- Save chunks。
- Save document embeddings，包括 dense vector 與 lexical weights。

MVP 刪除類型：
- Delete document version records by `(document_id, document_hash)`。
- 刪除範圍包含 document、chunk sets、chunks、dense vector records 與 lexical sparse weight records。

Idempotency 規則：
- 相同 document identity 與 content version 重複寫入不應產生重複 document records。
- 相同 `chunk_set_id` 重複寫入不應產生重複 chunk set。
- 相同 `chunk_id` 重複寫入不應產生重複 chunk。
- 相同 `(embedding_config_id, chunk_id)` 重複寫入不應產生重複 embedding records。
- 若相同 identity 對應的 payload 不一致，storage 應回傳可讀錯誤或依下層 repository policy 處理。

# 邊界
Storage 負責：
- 保存與讀取 documents、chunk sets、chunks、dense vectors、lexical weights。
- 提供 record lookup/search。
- 刪除指定 document version records。
- 提供 index search candidate retrieval。
- 維護 document/chunk/embedding 追溯關係。
- 用 `embedding_config_id` 隔離 embedding index scope。

Storage 不負責：
- 掃描或解析 source。
- 產生 chunks。
- 呼叫 embedding model。
- 決定 indexing job batch 或 lifecycle。
- 執行 final ranking、hybrid score merge 或 reranking。
- 組合 prompt 或呼叫 LLM。
- 固定具體 database/vector DB vendor。

# 與其他模組的關係
Parsing：
- Parsing 產生 `ParsedDocument`。
- Storage 可保存 document identity、content 與 metadata。

Chunking：
- Chunking 產生 chunk set 與 chunks。
- Storage 保存 chunk set/chunks，並支援 chunk/document 雙向追溯。

Embedding：
- Embedding 產生 document embeddings。
- Storage 保存 dense vector 與 lexical weights。
- Storage 使用 `embedding_config_id` 作為 index scope。

Retrieval：
- Retrieval 提供 query embedding 與 index search request。
- Storage 回傳 candidates 與 record lookup data。
- Retrieval/ranking 負責 final top-k。

# MVP 決策
- Storage 頂層不固定 DB backend，但 MVP local 實作採 SQLite + sqlite-vec。
- Storage 支援 dense vector 與 lexical sparse weights。
- Storage 使用單一 index search entrypoint。
- Record lookup/search 使用 type-specific APIs。
- Repository 應支援刪除指定 document version，供 indexing 更新文件後移除舊版本。
- `embedding_config_id` 是 index scope。
- 在同一 embedding scope 內，`chunk_id` 是 dense/sparse record 對齊 key。
- Storage 不做 final ranking。

# 驗收檢查
- Indexing workflow 可以保存 parsed document、chunk set、chunks 與 document embeddings。
- Retrieval workflow 可以用 query embedding 執行 index search。
- Retrieval workflow 可以用 candidate `chunk_id` 查回 chunk content 與 chunk set/document metadata。
- 不同 `embedding_config_id` 的 embeddings 不會在同一次 index search 中混查。
- 重跑相同 indexing inputs 不會產生重複 records。
- 刪除指定 document version 後，retrieval 不會再搜尋到該版本的 chunks。
