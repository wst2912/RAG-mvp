# 摘要
- Storage schema 彙整 parsing、chunking、embedding 已產生且需要持久化或查詢的 records。
- Storage records 保留 pipeline identity 與 traceability，不重新定義上游 schema 的來源語意。
- `StoredDocument` 來自 parsing `ParsedDocument`。
- `StoredChunkSet` 與 `StoredChunk` 來自 chunking output。
- `StoredEmbedding` 來自 embedding `DocumentEmbedding`，包含 dense vector 與 lexical sparse weights。
- `IndexSearchRequest` 是 per-query request，不是 module config。
- `IndexCandidate` 是 storage index search 的候選輸出，不是 final top-k result。

# 目的
定義 storage module 可保存、查詢與回傳的資料形狀。這一層只描述 storage records、search request、candidate output 與 key relationship；不固定具體 DB schema、vector DB collection layout、API method names 或 score merge policy。

# Upstream Sources
Storage schema 對齊以下上游 contracts：
- `../../parsing/schema/Spec.md` 的 `ParsedDocument`。
- `../../chunking/schema/Spec.md` 的 chunk set 與 chunk。
- `../../embedding/schema/Spec.md` 的 document embedding。

Storage schema 不應改寫上游 identity 語意；若需要新增 storage-specific fields，應保持可追溯到上游 object。

# Stored Document
`StoredDocument` 保存 parsed document 的 identity、content 與 document-level metadata。

| 欄位 | 型別 | 必填 | 說明 |
|---|---|---:|---|
| `document_id` | string | 是 | 文件穩定識別碼。 |
| `document_hash` | string | 是 | 文件內容版本 hash。 |
| `content` | string | 是 | Parsed document content。 |
| `document_type` | string | 是 | 文件類型。 |
| `metadata` | object | 是 | 文件層 metadata。 |

規則：
- Primary identity 是 `(document_id, document_hash)`。
- `document_hash` 改變代表新的內容版本。
- Storage 可保存 optional structured fields，例如 `blocks`、`sections`、`source_spans`，但 MVP 不要求。

# Stored Chunk Set
`StoredChunkSet` 保存一次 chunking 結果的批次 identity。

| 欄位 | 型別 | 必填 | 說明 |
|---|---|---:|---|
| `chunk_set_id` | string | 是 | Chunk set identity。 |
| `document_id` | string | 是 | 來源文件 identity。 |
| `document_hash` | string | 是 | 來源文件內容版本。 |
| `chunking_config_id` | string | 是 | 產生此 chunk set 的 chunking config identity。 |
| `document_type` | string | 是 | 來源文件類型。 |
| `title` | string | 否 | 顯示/debug 用標題。 |
| `labels` | array[string] | 否 | 搜尋、分類或 debug 用標籤。 |

規則：
- Primary identity 是 `chunk_set_id`。
- `chunk_set_id` 必須可追溯到 `(document_id, document_hash, chunking_config_id)`。
- Storage 應支援從 document identity 找到相關 chunk sets。

# Stored Chunk
`StoredChunk` 保存可檢索文字片段。MVP 同時保存 materialized chunk content 與來源 document offset，方便 retrieval/debug 並保留可回指 parsed document 的一致性。

| 欄位 | 型別 | 必填 | 說明 |
|---|---|---:|---|
| `chunk_id` | string | 是 | Chunk identity。 |
| `chunk_set_id` | string | 是 | 所屬 chunk set identity。 |
| `chunk_index` | integer | 是 | Chunk 在 chunk set 中的順序。 |
| `content` | string | 是 | Materialized chunk text content。 |
| `start_char` | integer | 是 | Chunk content 在來源 document content 中的起始 character offset。 |
| `end_char` | integer | 是 | Chunk content 在來源 document content 中的結束 character offset。 |

規則：
- Primary identity 是 `chunk_id`。
- `chunk_id` 必須可透過 `chunk_set_id` 追溯到 source document。
- 同一 `chunk_set_id` 內 `chunk_index` 必須唯一且可排序。
- `content` 是來源 document content range 的 materialized copy。
- `content` 應等於來源 document `content[start_char:end_char]`。
- Storage MVP 保存 document content 與 chunk content；未來若 storage size 成為問題，再考慮讓 chunk content 成為 materialized cache 或 optional field。
- MVP 不要求 chunk record 保存 document-level fields；這些應透過 chunk set join。

# Stored Embedding
`StoredEmbedding` 保存一個 chunk 在一個 embedding config scope 下的 dense/sparse representation。

| 欄位 | 型別 | 必填 | 說明 |
|---|---|---:|---|
| `embedding_config_id` | string | 是 | Embedding compatibility/index scope。 |
| `chunk_id` | string | 是 | 對應 chunk identity。 |
| `chunk_set_id` | string | 是 | 對應 chunk set identity，便於 lookup/debug。 |
| `chunk_index` | integer | 是 | 對應 chunk index。 |
| `dense_vector` | array[number] | 是 | Dense vector。 |
| `lexical_weights` | object | 是 | Sparse lexical weights。 |
| `model_name` | string | 是 | 產生 embedding 的模型名稱。 |
| `provider` | string | 是 | 產生 embedding 的 provider。 |
| `dimension` | integer | 是 | Dense vector dimension。 |

規則：
- Primary identity 是 `(embedding_config_id, chunk_id)`。
- `embedding_config_id` 是 index scope，不是普通 metadata。
- 在同一 `embedding_config_id` scope 內，dense 與 sparse representation 使用 `chunk_id` 對齊。
- Storage 不產生 embedding；只保存 embedding module output。
- MVP 不保存 `content_hash`，因為 `(chunk_id, embedding_config_id)` 已足以支援基本 reuse 與避免誤用。

# Lexical Weights
Lexical weights 是 sparse representation。

概念形狀：

```text
{
  token_id: weight,
  ...
}
```

規則：
- `token_id` 由 embedding provider/tokenizer 定義。
- `weight` 是非負數。
- Storage schema 不固定 sparse physical layout；backend 可用 map、parallel arrays、inverted index 或 vector DB sparse format。

# Index Search Request
`IndexSearchRequest` 是 retrieval 每次呼叫 storage index search 時傳入的 request object，不是 config。

| 欄位 | 型別 | 必填 | 說明 |
|---|---|---:|---|
| `embedding_config_id` | string | 是 | 查詢使用的 embedding compatibility scope。 |
| `query_dense_vector` | array[number] | 否 | Query dense vector。 |
| `query_lexical_weights` | object | 否 | Query lexical sparse weights。 |
| `dense_metric` | string | 否 | Dense search metric，例如 `dot` 或 `cosine`。提供 dense vector 時必填或使用 retrieval default。 |
| `dense_limit` | integer | 否 | Dense index 要取回的候選數。 |
| `sparse_limit` | integer | 否 | Sparse index 要取回的候選數。 |
| `metadata_filters` | object | 否 | Optional metadata filters，例如 labels、document_type、document_id。 |

規則：
- Request 至少必須包含 `query_dense_vector` 或 `query_lexical_weights`。
- 若提供 `query_dense_vector`，應提供 `dense_metric` 與正整數 `dense_limit`，或使用 retrieval-defined defaults。
- 若提供 `query_lexical_weights`，應提供正整數 `sparse_limit` 或使用 retrieval-defined default。
- `embedding_config_id` 用於選擇 index scope；不應被視為普通 metadata filter。
- `metadata_filters` 只表達 domain filters，不表達 embedding compatibility。

# Index Candidate
`IndexCandidate` 是 index search 回傳的 raw retrieval candidate。

| 欄位 | 型別 | 必填 | 說明 |
|---|---|---:|---|
| `chunk_id` | string | 是 | Candidate chunk identity。 |
| `embedding_config_id` | string | 是 | Candidate 所屬 embedding scope。 |
| `score` | number | 是 | Backend 回傳的 candidate score。Storage 不解讀分數方向。 |
| `score_source` | string | 是 | `dense`、`sparse`、`hybrid` 或 backend-defined source。 |
| `score_metric` | string | 是 | Score 的算法/語意，例如 `dense_dot`、`dense_cosine`。 |
| `metadata` | object | 否 | 輕量 debug/ranking metadata。 |

規則：
- Candidate 不代表 final top-k result。
- Dense/sparse score normalization 與合併由 retrieval/ranking 定義。
- 若同一 chunk 同時被 dense 與 sparse 命中，storage 可回傳 backend combined candidate，也可在 metadata 中保留 source-specific score details。
- 下游 retrieval/ranking 負責進一步排序或合併需要的 score details。
- Storage 只保存/傳遞 `score` 與 `score_metric`，不判斷分數越大或越小是否更好。

# Score Metrics
MVP 定義常見 score metric 名稱：

Dense metrics：
- `dense_dot`
- `dense_cosine`
- `dense_inner_product`
- `dense_l2_distance`

Sparse metrics：
- `sparse_lexical_dot`
- `sparse_bm25`
- `sparse_tfidf`
- `sparse_backend_native`

Hybrid metrics：
- `hybrid_weighted_sum`
- `hybrid_rrf`
- `hybrid_backend_native`

規則：
- `score_source` 描述分數來源類型。
- `score_metric` 描述分數算法/語意。
- Storage 不解讀 `score_metric` 的排序方向；retrieval/ranking 應依 metric 名稱與 backend contract 解讀分數。
- 上述 metric names 是 recommended vocabulary，不是不可擴充 enum。
- Backend 可提供 backend-specific metric names；使用者必須確保 retrieval/ranking 能解讀該 metric。
- Hybrid candidate 可在 `metadata.score_components` 保留 source-specific scores。

Example：

```json
{
  "score_components": {
    "dense": {
      "score": 0.82,
      "metric": "dense_dot"
    },
    "sparse": {
      "score": 3.14,
      "metric": "sparse_lexical_dot"
    }
  }
}
```

# Metadata Filters
`metadata_filters` 是 per-query domain filter。MVP 建議使用 structured filter object，不直接暴露 raw SQL string。

MVP 可支援的概念欄位：
- `document_id`
- `document_type`
- `labels`

MVP filter operators：
- `operator`
- `equals`
- `in`
- `labels_any`

Conceptual shape：

```json
{
  "operator": "and",
  "equals": {
    "document_type": "markdown"
  },
  "in": {
    "document_id": ["doc_1", "doc_2"]
  },
  "labels_any": ["api", "python"]
}
```

規則：
- `metadata_filters` 的具體語法由 repository/index spec 定義。
- Filter 應作用於 document/chunk metadata，不應取代 `embedding_config_id` scope。
- SQL backend 可將 structured filter 轉譯為 SQL predicate；非 SQL backend 可轉譯為各自支援的 filter API。
- `operator` 可為 `and` 或 `or`，MVP 預設 `and`。
- `operator` 只套用於同一層 filter object 內的條件組合。
- MVP 不支援 nested filter groups。

# Key Relationships
Storage 必須維持以下關係：

```text
(document_id, document_hash)
  -> chunk_set_id
      -> chunk_id
          -> (embedding_config_id, chunk_id)
```

必須支援的追溯：
- document -> chunk sets
- chunk set -> chunks
- chunk -> chunk set
- chunk -> document
- chunk -> embeddings by `embedding_config_id`
- index candidate -> chunk -> chunk set/document metadata

# Idempotency Keys
MVP idempotency keys：
- Document：`(document_id, document_hash)`
- Chunk set：`chunk_set_id`
- Chunk：`chunk_id`
- Embedding：`(embedding_config_id, chunk_id)`

若同一 idempotency key 對應的 payload 不一致，repository layer 應定義 conflict handling。

# 邊界
Schema 負責：
- 定義 storage records。
- 定義 index search request 與 candidate output。
- 定義 key relationships。

Schema 不負責：
- 定義 DB tables、collections 或 files。
- 定義 backend vendor。
- 定義 repository method signatures。
- 定義 score normalization 或 ranking policy。
- 定義 transaction policy。

# 驗收檢查
- Storage schema 可表示 parsing/chunking/embedding 的 MVP outputs。
- `IndexSearchRequest` 可同時承載 dense 與 sparse query signals。
- `IndexCandidate` 可保留 score source。
- `(embedding_config_id, chunk_id)` 可唯一定位一筆 stored embedding。
- Candidate 可透過 `chunk_id` hydrate 成 chunk content 與 document metadata。
