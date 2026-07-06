# Summary
- Ranking schema 定義 request、config、filter、score breakdown 與 ranked result contracts。
- `RankingRequest` 是 per-query object，接收 storage `IndexCandidate` records。
- `RankingConfig` 描述 ranking policy defaults，不描述 storage index search limits。
- `top_k` 是 final ranked output size，必須和 storage `dense_limit`、`sparse_limit` 區分。
- `RankingFilter` 描述 post-retrieval filtering，不是 storage metadata filtering。
- `RankedResult` 是有序的 chunk identity，包含 final score 與 debug evidence。
- Score breakdown 保留 zero-based source ranks、raw scores、metrics 與 fusion contributions。
- 本 schema 不定義 concrete model classes、storage records 或 LLM context objects。

# 目的
定義 ranking module 使用的 data contract。這一層描述 ranking inputs 與 outputs 的 fields、validation rules 與 data ownership；不定義 fusion algorithms、repository APIs、storage backend behavior 或 retrieval workflow orchestration。

# Upstream Sources
Ranking 消費 `../../storage/schema/Spec.md` 定義的 storage `IndexCandidate` records。

相關 upstream candidate fields：
- `chunk_id`。
- `embedding_config_id`。
- `score`。
- `score_source`。
- `score_metric`。
- `metadata`。

Ranking 不應 mutate upstream candidates。若 ranking 增加 evidence，應放在 ranking-owned result fields。

# Ranking Config
`RankingConfig` 是 ranking policy defaults 的 resolved config object。

MVP fields：

| Field | Type | Required | Description |
|---|---|---:|---|
| `strategy` | string | No | Fusion/ranking strategy。MVP default 是 `rrf`。 |
| `default_top_k` | integer | No | Request 未提供 `top_k` 時使用的 default final result count。 |
| `rrf_k` | integer | No | RRF smoothing constant。MVP 建議 default 是 `60`。 |
| `dense_weight` | number | No | Dense evidence weight。MVP default 是 `1.0`。 |
| `sparse_weight` | number | No | Sparse evidence weight。MVP default 是 `1.0`。 |
| `hybrid_weight` | number | No | Backend hybrid evidence weight。MVP default 是 `1.0`。 |
| `unknown_metric_policy` | string | No | Unknown metrics 的處理方式。MVP default 是 `error`。 |
| `tie_breakers` | array[string] | No | Ordered tie-break rules。 |

規則：
- `strategy` values 可擴充。MVP required value 是 `rrf`；`weighted_score` 可保留為 future/optional strategy。
- `default_top_k` 若存在，必須是 positive integer。
- `rrf_k` 必須是 positive integer。
- Weights 必須是 non-negative numbers。
- 至少一個 source weight 應大於 zero。
- MVP default `unknown_metric_policy` 是 fail-fast `error`。
- Tie breakers 應產生 deterministic ordering。MVP 建議順序是 `final_score`、`best_source_rank`、`chunk_id`。

# Ranking Request
`RankingRequest` 是每次 query 傳入 ranking 的 per-query object。

MVP fields：

| Field | Type | Required | Description |
|---|---|---:|---|
| `candidates` | array[IndexCandidate] | Yes | Storage index search 回傳的 raw candidates。 |
| `config` | RankingConfig | Yes | Resolved ranking policy object。 |
| `top_k` | integer | No | Final ranked results count。 |
| `filters` | array[RankingFilter] | No | Post-retrieval ranking filters。 |
| `request_metadata` | object | No | Optional caller/debug metadata。 |

規則：
- `candidates` 可以是 empty list；ranking 應回傳 empty result list。
- `top_k` 若存在，必須是 positive integer。
- Effective `top_k` 由 `request.top_k ?? config.default_top_k` 決定；若兩者都不存在，ranking 應回傳 clear validation error。
- `top_k` 不等於 storage `dense_limit` 或 `sparse_limit`。
- 單一 request 內所有 candidates 應屬於同一個 `embedding_config_id`，除非未來 retrieval workflow 明確支援 cross-config ranking。

# Ranking Filter
`RankingFilter` 描述 post-retrieval filtering。

Conceptual fields：

| Field | Type | Required | Description |
|---|---|---:|---|
| `filter_type` | string | Yes | Filter kind。 |
| `phase` | string | No | `pre_fusion` 或 `post_fusion`。MVP default 是 `post_fusion`。 |
| `params` | object | Yes | Filter-specific parameters。 |

MVP filter concepts：
- `min_final_score`：移除 final score 低於門檻的 ranked results。
- `required_sources`：要求一種或多種 source types 提供 evidence。
- `max_per_chunk_set`：metadata 可用時，限制同一 chunk set 的 repeated chunks。
- `max_per_document`：metadata 可用時，限制同一 document 的 repeated chunks。
- `allow_score_metrics`：只允許 known 或 explicit accepted score metrics。

規則：
- Ranking filters 應作用於 candidates、ranking evidence 或 request 提供的 metadata。
- Ranking filters 不應執行 repository lookups。
- 能減少 search space 的 storage-domain filters 應保留在 storage `metadata_filters`。
- Ranking pipeline 必須保留 filter phase；MVP filter implementation 可以先是 no-op，除了 final `top_k` truncation。
- MVP filters 預設在 `post_fusion` 執行。
- 若 filter 需要 metadata 但該 metadata 缺失，行為必須明確定義：error、ignore filter，或 treat missing as non-match。

Hydration 前，MVP ranking filters 可依賴：
- `chunk_id`。
- `embedding_config_id`。
- `score_source`。
- `score_metric`。
- `metadata.score_components`。
- `metadata.chunk_set_id`。
- `metadata.document_id`。
- `metadata.document_type`。
- `metadata.labels`。

# Score Breakdown
`ScoreBreakdown` 記錄 ranking 使用的 evidence。

Conceptual fields：

| Field | Type | Required | Description |
|---|---|---:|---|
| `strategy` | string | Yes | Final score 使用的 ranking strategy。 |
| `final_score` | number | Yes | Ranking 指派的 score。 |
| `sources` | object | Yes | 依 source 分組的 evidence，例如 dense、sparse 或 hybrid。 |
| `best_source_rank` | integer | No | Source lists 中最佳 zero-based rank。 |
| `notes` | array[string] | No | Optional debug notes。 |

每個 source entry 可以包含：
- `source`。
- `rank`。
- `raw_score`。
- `score_metric`。
- `normalized_score`。
- `weight`。
- `contribution`。

規則：
- `raw_score` 應保留 storage candidate score。
- `score_metric` 應保留 storage candidate metric。
- RRF 的 `final_score` 是 ranking-owned fusion score，由 zero-based source ranks 轉換成 contributions 後加總；它不是 dense/sparse raw scores 的直接加總。
- 當 strategy 能揭露 contribution 時，`contribution` 應描述該 source 對 final ranking score 的貢獻。
- Debug notes 應保持 lightweight，並盡量 machine-readable，以支援未來 quality checks。

# Ranked Result
`RankedResult` 是 ranking 的 final output item。

MVP fields：

| Field | Type | Required | Description |
|---|---|---:|---|
| `chunk_id` | string | Yes | Ranked chunk identity。 |
| `embedding_config_id` | string | Yes | Result 對應的 embedding/index scope。 |
| `rank` | integer | Yes | Zero-based final rank。 |
| `final_score` | number | Yes | Ranking-assigned final score。 |
| `matched_sources` | array[string] | Yes | 貢獻 evidence 的 source types。 |
| `score_breakdown` | ScoreBreakdown | Yes | Ranking evidence 與 debug trace。 |
| `metadata` | object | No | 從 candidates 或 ranking filters 複製的 lightweight metadata。 |

規則：
- `rank` 從 `0` 開始，依 final output order 遞增。
- `final_score` 由 ranking 擁有，不應和 storage candidate raw `score` 混淆。
- `matched_sources` 應盡量使用 storage candidates 的 source vocabulary：`dense`、`sparse`、`hybrid` 或 backend-defined values。
- MVP `metadata` 不得包含 full chunk content。
- Ranked results 應依 ascending `rank` order 回傳。

# Candidate Grouping
Ranking 在產生 final results 前，依 chunk identity group candidates。

Grouping key：

```text
(embedding_config_id, chunk_id)
```

規則：
- 同一 grouping key 的多筆 candidates 代表同一 chunk 的多個 evidence sources。
- 若 backend 回傳 hybrid candidate 且包含 `metadata.score_components`，ranking 可將 components 作為 source evidence。
- 若 duplicate candidates 對同一 chunk 有相同 source 與 metric，代表同一 `(embedding_config_id, chunk_id, score_source, score_metric)` 重複出現；MVP 視為 suspicious backend/retrieval bug，應 fail fast。

# Metric Interpretation
Ranking 可能需要解讀 score direction。

Known similarity-like metrics，通常 larger is better：
- `dense_dot`
- `dense_cosine`
- `dense_inner_product`
- `sparse_lexical_dot`
- `sparse_bm25`
- `sparse_tfidf`
- `hybrid_weighted_sum`
- `hybrid_rrf`

Known distance-like metrics，通常 smaller is better：
- `dense_l2_distance`

規則：
- Retrieval dense search default metric 應使用 cosine，也就是 storage candidate metric `dense_cosine`。
- RRF 可依 source ranks 運作，不要求 raw scores 在 sources 之間可比較。
- Score-based strategies 在排序或 normalization 前，必須知道每個 metric 是 ascending 還是 descending。
- Backend-specific metrics 應依 `unknown_metric_policy` 處理。

# 驗收檢查
- 合法 request 且 candidates 為 empty list 時，回傳 empty result list。
- 合法 request 且只有 dense candidates 時，回傳最多 `top_k` 個 ranked results。
- 合法 request 有 dense 與 sparse candidates 時，可 merge 共享 `(embedding_config_id, chunk_id)` 的 candidates。
- Ranked results 在 `score_breakdown` 保留 storage raw scores。
- `top_k` validation 與 storage candidate limit validation 分離。
- `unknown_metric_policy=error` 時遇到 unknown metrics，會產生 clear validation 或 ranking error。
- Final scores tie 時，依 configured tie breakers 產生 deterministic output order。

# 決策
- `RankingRequest.top_k` 優先於 `RankingConfig.default_top_k`。
- Schema 保留 `weighted_score` 作為 future/optional strategy；MVP required strategy 是 `rrf`。
- MVP `unknown_metric_policy` 是 `error`。
- MVP 保留 filter phase，預設 `post_fusion`；filter implementation 可先 no-op，除了 final `top_k` truncation。
- 同一 `(embedding_config_id, chunk_id, score_source, score_metric)` duplicate candidates 視為 suspicious bug，MVP fail fast。
- Hydration 前可依賴的 filter metadata keys 以本 spec 的 `Ranking Filter` section 為準。
- `RankedResult.rank` 使用 zero-based rank。

# 開放問題
- MVP 是否需要 document-level diversification，例如每份 document 最多幾個 chunks？
- 第一版 retrieval quality inspection workflow 需要哪些 minimum debug trace？
