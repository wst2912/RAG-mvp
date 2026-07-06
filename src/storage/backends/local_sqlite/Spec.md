# 摘要
- Local SQLite backend 是 storage MVP 的本地實作。
- SQLite 保存 documents、chunk sets、chunks 與 embedding records。
- sqlite-vec 保存 dense vector index，並保持 table 輕量。
- `embedding_config_id` 是 dense vector index scope/partition，不使用模糊的 `hash` 命名。
- `chunk_id` 是 public identity；local SQLite 可另用 integer primary key 作 join/index。
- Lexical weights MVP 先存於 embeddings table 的 JSON 欄位。
- Repository CRUD 會在本 backend 實作成 SQL operations。

# 目的
定義 storage MVP local backend 的 physical persistence 決策。這一層描述 SQLite tables、sqlite-vec table、key mapping 與 MVP sparse handling；不改變 repository API、storage schema 或 retrieval/ranking policy。

# Backend Choice
MVP local backend 使用：
- SQLite：保存一般 records 與 embedding metadata。
- sqlite-vec：保存 dense vector index。

理由：
- 讓 RAG 模組可以本地獨立運作。
- Record lookup、metadata filters 與 idempotency constraints 可用 SQL 清楚實作。
- Dense vector search 可由 sqlite-vec 承接。
- Sparse lexical weights 可先以 JSON 保留，日後再加 inverted index table。

# Logical To Physical Mapping
Repository operations 在 local backend 會落成 SQL 或 sqlite-vec query。

Examples：
- `save_document` -> `INSERT ... ON CONFLICT ...`
- `save_chunk_set` -> `INSERT ... ON CONFLICT ...`
- `save_chunks` -> batch `INSERT ... ON CONFLICT ...`
- `save_embeddings` -> 寫入 `embeddings`，並同步寫入 `vec_embeddings`
- `get_chunks` -> `SELECT ... FROM chunks WHERE chunk_id IN (...)`
- `search_index` dense path -> sqlite-vec KNN query，再 join/lookup embedding 與 chunk identity
- `search_index` sparse path -> MVP 可從 `embeddings.lexical_weights_json` 計算候選；未來可改由 sparse index table 加速
- `delete_document_version` -> 依 `(document_id, document_hash)` 找到 chunk sets、chunks、embeddings 與 vec rows 後刪除

規則：
- SQL 是 backend implementation detail，不暴露給 repository caller。
- Repository public API 與 storage schema 不因 SQLite 實作而改名。

# Physical Tables
MVP local backend 使用三個主要 table/group 保存 chunk 與 embedding 查詢核心。

`chunks`：
- 保存 chunk 本體。
- Public identity 是 `chunk_id`。
- 可包含 local integer primary key 供 SQLite join 使用。
- 欄位對齊 `StoredChunk`：`chunk_id`、`chunk_set_id`、`chunk_index`、`content`、`start_char`、`end_char`。

`embeddings`：
- 保存 embedding metadata 與 lexical weights。
- Public identity 是 `(embedding_config_id, chunk_id)`。
- 可包含 local integer primary key，例如 `id INTEGER PRIMARY KEY`。
- 欄位對齊 `StoredEmbedding`，但 `dense_vector` 可只保存在 sqlite-vec table。
- `lexical_weights` MVP 以 JSON 欄位保存，例如 `lexical_weights_json`。
- `model_name`、`provider`、`dimension` 保存在此 table。

`vec_embeddings`：
- sqlite-vec table。
- 保存 dense vector index 所需的最小資料。
- `rowid` 對應 `embeddings.id`，而不是直接代表 public `chunk_id`。
- 使用 `embedding_config_id` 作為 scope/partition key。
- 保存 dense vector 欄位。

概念關係：

```text
chunks.chunk_id
  -> embeddings.chunk_id
      -> vec_embeddings.rowid = embeddings.id
```

規則：
- 不使用單獨命名為 `hash` 的欄位表示 embedding scope，避免與 `document_hash` 混淆。
- 若需要 index scope 欄位，命名為 `embedding_config_id`。
- `document_hash` 只屬於 document/chunk set 內容版本，不進入 vec table 作為 dense index scope。
- `vec_embeddings` 不保存完整 chunk content 或完整 embedding metadata。
- Dense vector 可以物理上只存在 `vec_embeddings`；logical `StoredEmbedding` 仍可透過 `embeddings + vec_embeddings` 組回。

# Additional Record Tables
除上述三個核心表外，local backend 仍需保存 storage schema 中的其他 records：
- `documents`
- `chunk_sets`

這些表對齊 `StoredDocument` 與 `StoredChunkSet`，並與 `chunks` 透過 `chunk_set_id`、`document_id`、`document_hash` 建立追溯。

# Delete Document Version
Local SQLite backend 應實作 repository 的 `delete_document_version(document_id, document_hash)`。

概念流程：

```text
document_id + document_hash
-> chunk_sets
-> chunks
-> embeddings
-> vec_embeddings
-> delete embeddings / vec rows / chunks / chunk_sets / document
```

規則：
- Delete scope 必須只包含指定 `(document_id, document_hash)`。
- 刪除後 dense search 不應再透過 `vec_embeddings` 回傳該版本 chunks。
- 刪除後 sparse search 不應再透過 `embeddings.lexical_weights_json` 回傳該版本 chunks。
- 重複刪除同一 document version 應是 safe no-op 或明確 idempotent success。
- 若 SQLite transaction 可用，應在同一 transaction 中刪除 record tables 與 vec table rows，避免 partial delete。

# Dense Search
Dense search 使用 sqlite-vec。

規則：
- Request 必須指定 `embedding_config_id` scope。
- sqlite-vec search 只應在指定 `embedding_config_id` scope 內執行。
- sqlite-vec 回傳的 row identity 應能對回 `embeddings.id`，再取得 `chunk_id`。
- Candidate 回傳 `chunk_id`、`embedding_config_id`、`score`、`score_source` 與 `score_metric`。
- Backend 不解讀 score 方向。

# Sparse Search
MVP sparse search 使用 `embeddings.lexical_weights_json` 作為 storage source。

規則：
- Lexical weights 仍是 embedding output，不放在 `chunks` table。
- MVP 小量測試可用 JSON decode 後在 backend 內計算 lexical dot score。
- 若資料量或效能需求增加，可新增 `sparse_index` table：

```text
sparse_index
  embedding_config_id
  token_id
  embedding_id
  weight
```

- 新增 sparse index table 不應改變 repository public API 或 `IndexSearchRequest`。

# Metadata Filters
Structured metadata filters 由 local backend 轉譯為 SQL predicate。

規則：
- Filter 只表達 domain metadata，例如 `document_id`、`document_type`、`labels`。
- Filter 不取代 `embedding_config_id` scope。
- MVP 不支援 nested filter groups。
- Unsupported filter operator 應報錯。

# Idempotency And Conflicts
Local SQLite backend 應用 SQL unique constraints 支援 idempotency。

Recommended unique keys：
- `documents`: `(document_id, document_hash)`
- `chunk_sets`: `chunk_set_id`
- `chunks`: `chunk_id`
- `embeddings`: `(embedding_config_id, chunk_id)`

規則：
- 相同 key + 相同 payload 重跑應成功且不新增 duplicate。
- 相同 key + 不同 payload 應 fail fast，不能 silent overwrite。
- `vec_embeddings` 寫入應與 `embeddings` 寫入保持一致；若 transaction 可用，應在同一 transaction 中完成。

# 邊界
Local SQLite backend 負責：
- SQL table persistence。
- sqlite-vec dense index persistence/search。
- JSON lexical weights persistence。
- Document version deletion。
- Structured filters 到 SQL 的轉譯。
- Repository/indexes contract 的 local 實作。

Local SQLite backend 不負責：
- 定義 public repository API。
- 產生 embeddings。
- 決定 final ranking。
- 長期 server lifecycle。
- 支援所有未來 DB backend 的能力。

# 驗收檢查
- 可以用 SQLite 保存 documents、chunk sets、chunks、embeddings。
- 可以用 sqlite-vec 在單一 `embedding_config_id` scope 內做 dense search。
- 可以從 dense candidate row 找回 `chunk_id`。
- 可以保存與讀回 lexical weights JSON。
- Sparse search MVP 可以在小量資料上運作，即使尚未建立獨立 sparse index table。
- 可以刪除指定 document version，且 search 不再回傳該版本 chunks。
- `embedding_config_id` 命名清楚，不與 `document_hash` 混淆。

# 開放問題
- sqlite-vec table 的最終 DDL syntax 需在實作時依安裝版本確認。
- Sparse search 何時由 JSON 計算升級為 `sparse_index` table 尚未定義。
- SQLite transaction boundary 與 vec table 寫入失敗 rollback 細節需在實作時確認。
