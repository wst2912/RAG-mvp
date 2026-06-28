# 摘要
- Indexes 定義 storage 的 index search 語意。
- Indexes 位於 repository 下方，專注於 dense/sparse candidate retrieval。
- Repository 對外暴露單一 `search_index(request)` entrypoint。
- Index search 使用 `embedding_config_id` 作為 index scope。
- Dense 與 sparse search 可由 backend 存在同一 physical record 或不同 physical indexes。
- Indexes 回傳 raw candidates，不做 final ranking 或 score merge policy。
- Metadata filters 是 per-query domain filters，不取代 embedding scope。

# 目的
定義 index search 的抽象行為，讓 retrieval 可以用同一個 request 同時或分別使用 dense vector 與 lexical sparse weights 取得候選 chunks。這一層不固定 vector DB vendor、ANN algorithm、inverted index format 或 final ranking policy。

# Entry Point
Repository 暴露：

```python
candidates = repository.search_index(request)
```

其中 `request` 符合 `../schema/Spec.md` 的 `IndexSearchRequest`。

# Request Semantics
`IndexSearchRequest` 是 per-query request。

規則：
- 必須提供 `embedding_config_id`。
- 必須至少提供 `query_dense_vector` 或 `query_lexical_weights`。
- 若提供 `query_dense_vector`，indexes 可執行 dense search。
- 若提供 `query_lexical_weights`，indexes 可執行 sparse search。
- 若兩者都提供，indexes 可執行 dense 與 sparse candidate retrieval。
- `dense_limit` 與 `sparse_limit` 分別控制各 search source 取回多少 candidates。
- `dense_limit` 與 `sparse_limit` 的 default 由 retrieval 提供。
- Dense metric 由 request parameter 指定。

# Index Scope
`embedding_config_id` 是 index scope。

規則：
- Index search 必須只在指定 `embedding_config_id` scope 內查詢。
- Backend 應以 collection、namespace、partition 或等價機制隔離不同 scopes。
- Metadata filter 實作 scope 只允許作為 backend fallback。
- 同一 scope 內 `chunk_id` 是 dense/sparse representation 的對齊 key。
- 不同 scope 中可以存在相同 `chunk_id`，但它們代表不同 embedding config 下的 records。

# Dense Search
Dense search 使用 `query_dense_vector`。

規則：
- Dense search 回傳 `score_source=dense` 的 candidates。
- Dense score 由 backend 回傳；storage/indexes 不解讀分數方向。
- Dense metric，例如 `dot` 或 `cosine`，由 `IndexSearchRequest` 指定。
- Backend 不支援 request 指定的 dense metric 時應報錯。
- Candidate 必須包含 `score_metric`，例如 `dense_dot`、`dense_cosine` 或 backend-specific metric name。

# Sparse Search
Sparse search 使用 `query_lexical_weights`。

規則：
- Sparse search 回傳 `score_source=sparse` 的 candidates。
- Sparse score 由 backend 回傳；storage/indexes 不解讀分數方向。
- Sparse index 可用 inverted index、vector DB sparse vector feature 或等價方式實作。
- Lexical weights 的 token id 與 weight 語意由 embedding provider/tokenizer 定義。
- Storage/indexes 不負責 BM25 corpus statistics；MVP 使用 embedding lexical weights。
- MVP bge-m3 lexical sparse score 可使用 `sparse_lexical_dot`。

# Dense + Sparse Search
若 request 同時包含 dense 與 sparse signal：
- Index search 仍是一個 logical search operation，不在 repository/indexes contract 中拆成兩個 public operations。
- Backend 可使用原生 hybrid API、單一 mixed index API，或在 backend 內部用多個 physical indexes 完成；這些細節不暴露給 workflow。
- Candidate 可使用 `score_source=hybrid`、`dense`、`sparse` 或 backend-defined source。
- Candidate 必須包含 `score_metric`，例如 `hybrid_backend_native`、`hybrid_weighted_sum` 或 `hybrid_rrf`。
- 若 backend 回傳 combined candidates，retrieval/ranking 可直接使用 candidates 進一步排序。
- 若 backend 保留 source-specific score details，可放入 `metadata.score_components`。

# Metadata Filters
Metadata filters 是 per-query domain filters。

MVP filter concepts：
- `document_id`
- `document_type`
- `labels`

規則：
- Metadata filters 應作用於 document/chunk metadata。
- Metadata filters 不應用來取代 `embedding_config_id` scope。
- MVP 建議使用 structured filter object，不直接暴露 raw SQL string。
- Structured filter 可由 SQL backend 轉譯成 SQL predicate，也可由 vector DB backend 轉譯成 backend filter。
- Backend 不支援 request 指定的 metadata filter 時應報錯；錯誤格式尚未統一定義。
- MVP filter operators 是 `operator`、`equals`、`in`、`labels_any`。
- `operator` 可為 `and` 或 `or`，MVP 預設 `and`。
- `operator` 只套用於同一層 filter object 內的條件組合。
- MVP 不支援 nested filter groups。

# Candidate Output
Index search 回傳 `IndexCandidate` list。

規則：
- Candidate 必須包含 `chunk_id`、`embedding_config_id`、`score`、`score_source`、`score_metric`。
- Candidate 可包含輕量 metadata 供 debug 或 ranking 使用。
- Candidate 不應包含完整 chunk content；chunk content 由 record lookup hydration。
- Candidate 不代表 final top-k。

# Backend Freedom
Backend 可以用不同方式實作 indexes：
- 同一 physical record 同時保存 dense vector 與 sparse vector。
- Dense 與 sparse 分別存在不同 physical indexes。
- Sparse 使用 inverted index。
- Dense 使用 vector DB / ANN index / brute force。

不論 physical layout，repository/indexes API 必須保持：
- 單一 `search_index` entrypoint。
- `embedding_config_id` scope isolation。
- `chunk_id` candidate identity。

# 邊界
Indexes 負責：
- 定義 dense/sparse index search 語意。
- 定義 embedding scope isolation。
- 定義 candidate source semantics。
- 定義 metadata filters 的抽象位置。

Indexes 不負責：
- 保存 record tables。
- Hydrate full chunks/documents。
- Produce query embeddings。
- Final ranking 或 score merge。
- 解讀 candidate score 方向。
- Backend-specific DB/index calls。

# 驗收檢查
- Request 只有 dense signal 時可回傳 dense candidates。
- Request 只有 sparse signal 時可回傳 sparse candidates。
- Request 同時有 dense/sparse signal 時可透過單一 logical search operation 回傳 candidates。
- Search 不會跨 `embedding_config_id` scope。
- Candidate 可透過 `chunk_id` 交給 repository record lookup。

# 開放問題
- Backend capability error 的統一 error code/message 或 result shape。
- 是否需要支援 `labels_all` 或 range filters。
