# Summary
- Retrieval 是 workflow module，串接 embedding、storage 與 ranking，回傳與 query 相關的 top-k chunks。
- Retrieval 在 MVP interactive process 中重用啟動時載入的 shared `Embedder`。
- Retrieval 使用 `embed_query` 產生 query dense vector 與 lexical sparse weights。
- Retrieval 建立 storage `IndexSearchRequest`，取得 raw `IndexCandidate` records。
- Retrieval 呼叫 ranking 將 candidates 轉成 ordered `RankedResult` records。
- Retrieval 使用 repository lookup hydrate chunks，並依 ranking order 回傳結果。
- MVP hydration 採 partial success；單一 chunk hydrate 失敗不使整個 retrieval request 失敗。
- MVP 並行規則採簡單一致 snapshot，單一 retrieval request 內 search 與 hydration 應使用一致 read view。
- Retrieval 不負責 indexing、storage backend 實作、reranker model、LLM prompt assembly 或 final answer generation。
- Process 結束時由 caller/runtime 釋放 embedder 與 storage resources。

# 目的
定義 retrieval workflow 的能力邊界與預期流程。這一層描述 query 如何透過 embedding、storage index search、ranking 與 hydration 變成 final top-k chunk results；不描述 embedding provider、storage backend、ranking fusion 細節、server API 或 LLM generation。

# 使用情境
MVP 使用一個 interactive process：

```text
process startup
-> load config
-> open storage repository
-> load shared Embedder
-> handle indexing requests and retrieval requests
-> process shutdown
-> release Embedder and storage resources
```

Retrieval request 可以在 process 存活期間多次執行，並重用同一個 shared `Embedder`。Retrieval workflow 不應為每次 query 重複載入模型。

# 預期流程
概念流程：

```text
query text
-> embedding.embed_query
-> build IndexSearchRequest
-> repository.search_index
-> ranking.rank
-> repository.get_chunks
-> reorder hydrated chunks by ranking result
-> RetrievalResult
```

規則：
- Query embedding 的 `embedding_config_id` 必須作為 storage index search scope。
- MVP dense search default metric 使用 cosine，對應 candidate metric `dense_cosine`。
- MVP 應同時支援 dense vector 與 lexical sparse weights；若任一 signal 不可用，request 仍必須符合 storage schema 的至少一種 signal rule。
- `dense_limit` 與 `sparse_limit` 是 candidate retrieval limits，不是 final `top_k`。
- Final `top_k` 由 ranking request 決定，並優先使用 caller/request 提供的值。
- Repository `get_chunks(chunk_ids)` 不保證順序；retrieval 必須依 `RankedResult.rank` 或 ranked `chunk_id` order 重排 hydrated chunks。
- Hydration 採 partial success：若部分 ranked chunks 找不到，retrieval 應回傳已成功 hydrate 的 results，並在 `failed_results` 或 `debug` 中記錄缺失項目。
- 單一 retrieval request 應使用一致 snapshot；若 indexing 同時更新資料，該 request 的 search candidates 與 hydration 不應混用彼此矛盾的資料版本。

# 輸入
Retrieval request 的概念輸入：

| 欄位 | 型別 | 必填 | 說明 |
|---|---|---:|---|
| `query` | string | 是 | 原始 query text。 |
| `top_k` | integer | 否 | Final ranked chunks count。優先於 ranking config default。 |
| `dense_limit` | integer | 否 | Dense index candidate limit。 |
| `sparse_limit` | integer | 否 | Sparse index candidate limit。 |
| `metadata_filters` | object | 否 | Storage domain filters，例如 document_id、document_type、labels。 |
| `ranking_config` | RankingConfig | 是 | Ranking policy config。 |
| `ranking_filters` | array[RankingFilter] | 否 | Post-retrieval ranking filters。MVP 可 no-op。 |
| `request_metadata` | object | 否 | Retrieval/debug metadata。 |

Runtime/session 依賴：
- Shared `Embedder`。
- Opened storage repository。
- Ranking capability。

規則：
- `query` 不應為空字串。
- `top_k` 若存在，必須是 positive integer 或 ranking schema 允許的值。
- `dense_limit` 與 `sparse_limit` 應大於或等於 `top_k`，除非 caller 明確接受較少 candidates。
- `metadata_filters` 交給 storage repository/search，不應在 retrieval 以 raw SQL 或 backend-specific filter 表達。

# 輸出
Retrieval output 是 `RetrievalResult` concept。

MVP 欄位：

| 欄位 | 型別 | 必填 | 說明 |
|---|---|---:|---|
| `query` | string | 是 | 原始 query text。 |
| `embedding_config_id` | string | 是 | Query embedding 與 index search 使用的 scope。 |
| `results` | array[RetrievalChunkResult] | 是 | 已 hydrate 且依 ranking 排序的 chunk results。 |
| `failed_results` | array[object] | 是 | Ranking 已選出但 hydrate 失敗的 result 摘要。 |
| `candidate_count` | integer | 是 | Storage 回傳的 raw candidates 數量。 |
| `debug` | object | 否 | 輕量 retrieval/ranking debug trace。 |

`RetrievalChunkResult` concept：

| 欄位 | 型別 | 必填 | 說明 |
|---|---|---:|---|
| `rank` | integer | 是 | Zero-based final rank，來自 `RankedResult.rank`。 |
| `chunk` | StoredChunk | 是 | Repository hydrate 的 stored chunk。 |
| `ranking` | RankedResult | 是 | Ranking evidence 與 score breakdown。 |
| `metadata` | object | 否 | Optional chunk set/document metadata，MVP 可缺省。 |

規則：
- `results` 應依 ascending `rank` order 回傳。
- `failed_results` 可為 empty list。
- Hydrate 失敗的 ranked item 不應出現在 `results`，但應保留 rank/chunk identity/error reason 供 debug。
- Retrieval result 是 RAG retrieval output，不是 LLM prompt 或 answer。
- MVP 可只 hydrate chunks；chunk set/document metadata hydration 可作為 debug extension。

Hydration 失敗摘要使用簡化 error shape：

| 欄位 | 型別 | 必填 | 說明 |
|---|---|---:|---|
| `rank` | integer | 是 | Ranking 給出的 zero-based rank。 |
| `chunk_id` | string | 是 | Hydrate 失敗的 chunk identity。 |
| `error_type` | string | 是 | 少量錯誤類型。MVP 建議 `not_found` 或 `storage_failed`。 |
| `module` | string | 是 | 固定為 `retrieval` 或主要失敗來源 `storage`。 |
| `reason` | string | 是 | 可讀的主要失敗原因。 |

# Index Search Request Mapping
Retrieval 使用 query embedding 建立 storage `IndexSearchRequest`。

Mapping：
- `query_embedding.embedding_config_id` -> `IndexSearchRequest.embedding_config_id`。
- `query_embedding.dense_vector` -> `IndexSearchRequest.query_dense_vector`。
- `query_embedding.lexical_weights` -> `IndexSearchRequest.query_lexical_weights`。
- Retrieval default dense metric -> `dense_metric=cosine`，candidate metric 應為 `dense_cosine`。
- Request `dense_limit` -> `IndexSearchRequest.dense_limit`。
- Request `sparse_limit` -> `IndexSearchRequest.sparse_limit`。
- Request `metadata_filters` -> `IndexSearchRequest.metadata_filters`。

規則：
- Retrieval 不應直接呼叫 dense index 或 sparse index；只能依 repository `search_index` entrypoint。
- Retrieval 不解讀 storage backend physical layout。
- Retrieval 應把 storage candidates 原樣交給 ranking，除非需要補充 request-level debug metadata。

# Ranking And Hydration
Retrieval 呼叫 ranking 後，再 hydrate chunks。

Flow：

```text
IndexCandidate[]
-> RankingRequest(candidates, top_k, ranking_config, ranking_filters)
-> RankedResult[]
-> repository.get_chunks(ranked chunk_ids)
-> reorder by RankedResult.rank
-> RetrievalChunkResult[]
```

規則：
- Ranking 決定 final order；retrieval 不應用 storage candidate order 覆蓋 ranking order。
- Hydration 找不到 chunk 時，MVP 採 partial success：保留可 hydrate results，並把失敗項目放入 `failed_results`。
- Debug output 應保留 candidate count、ranked count、score breakdown 與 applied filters 摘要。

# Snapshot Policy
MVP retrieval 採簡單一致 snapshot。

規則：
- 單一 retrieval request 應在 logical snapshot 內完成 `search_index`、ranking 與 hydration。
- 若 storage/backend 支援 read transaction 或 snapshot isolation，repository 應優先使用該機制。
- 若 MVP backend 尚未提供明確 snapshot isolation，retrieval 至少應在 request 內使用一致的 repository/session view，並避免 search 使用新版本、hydration 卻讀到已被同時刪除的舊版本而不回報。
- 若 snapshot 無法完全保證，partial success 與 debug trace 必須揭露 missing hydrated chunks。
- 並行策略目標是規則一致；可接受更保守的 implementation，例如 retrieval 與 document update delete 階段互斥，只要 contract 對 caller 穩定。

# Lifecycle
MVP lifecycle 由 caller/runtime 管理。

Retrieval workflow 期望：
- Process startup 時已 open repository。
- Process startup 時已 load shared `Embedder`。
- Retrieval request 執行期間重用 shared `Embedder`。
- Process shutdown 時 caller/runtime 負責釋放 embedder/model memory 與 storage resources。

規則：
- Retrieval workflow 不定義 daemon、CLI argument parsing、server loop 或 UI。
- Retrieval workflow 不應在每次 query 後 unload model。
- Retrieval workflow 可和 indexing workflow 在同一 process 中交替執行；MVP 使用簡單一致 snapshot 或等價一致性規則。

# 邊界
Retrieval 負責：
- 呼叫 shared embedder 產生 query embedding。
- 建立 storage `IndexSearchRequest`。
- 呼叫 repository `search_index`。
- 呼叫 ranking 產生 final ranked chunk identities。
- Hydrate chunks 並依 ranking order 回傳 results。
- 提供 retrieval/ranking debug 摘要。

Retrieval 不負責：
- 寫入或更新 index records。
- Parsing 或 chunking documents。
- Storage backend/index implementation。
- Ranking fusion/filter 內部演算法。
- Reranker model in MVP。
- 組裝 LLM prompt/context。
- 呼叫 LLM 或格式化 final answer。
- Model/resource lifecycle 的實體釋放細節。

# 依賴
- `../embedding/Spec.md`、`../embedding/embedder/Spec.md` 與 `../embedding/schema/Spec.md`。
- `../storage/repository/Spec.md`、`../storage/indexes/Spec.md` 與 `../storage/schema/Spec.md`。
- `../ranking/Spec.md` 與 `../ranking/schema/Spec.md`。

# 驗收檢查
- 給定合法 query 與 shared `Embedder`，retrieval 可以產生 query embedding。
- Retrieval 可以建立符合 storage schema 的 `IndexSearchRequest`。
- Retrieval 可以透過 repository `search_index` 取得 raw candidates。
- Retrieval 可以透過 ranking 取得 final top-k `RankedResult` records。
- Retrieval 可以 hydrate ranked chunks，並依 zero-based rank order 回傳。
- 單一 ranked chunk hydrate 失敗時，retrieval 可回傳 partial success，失敗項目出現在 `failed_results`。
- 同一 retrieval request 中 search 與 hydration 遵守一致 snapshot 或等價一致性規則。
- Retrieval 不把 storage raw candidate order 當成 final order。
- Retrieval 不呼叫 indexing 或 LLM。

# 決策
- MVP process 可同時處理 indexing 與 retrieval requests，並共用啟動時載入的 embedder。
- Model memory release 由 caller/runtime 在 process shutdown 負責，不由 retrieval request 負責。
- MVP dense search default metric 使用 cosine。
- Candidate retrieval limits (`dense_limit`、`sparse_limit`) 與 final `top_k` 必須分開。
- MVP final ordering 交給 ranking，ranking default 使用 RRF。
- MVP hydration 採 partial success。
- MVP 並行規則採簡單一致 snapshot；其他更保守或更強的一致性方式可接受，但對 caller 的規則必須一致。

# 開放問題
- Retrieval debug result 的 minimum required fields 是否需要與 ranking open issue 一起定案？
