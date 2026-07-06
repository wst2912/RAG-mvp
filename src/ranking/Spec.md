# Summary
- Ranking 是 retrieval candidate ordering 與 post-processing 的 capability module。
- Ranking 接收 storage `IndexCandidate` records，回傳有序的 `RankedResult` records。
- Ranking 必須區分 candidate retrieval limits 與 final `top_k` output。
- MVP ranking 應支援 dense、sparse、hybrid candidates，但不假設 raw scores 可直接比較。
- MVP 預設 fusion 使用 RRF；score-based ordering 只在 ranking 能安全解讀 metric 時使用。
- Ranking filters 是 post-retrieval rules，不取代 storage metadata filters。
- Ranking 必須保留 score breakdown 與 decision trace，支援 retrieval/debug。
- Ranking 不負責 embed query、search index、hydrate chunks、呼叫 LLM 或組 prompt。

# 目的
定義 ranking 模組的 capability boundary 與預期行為。這一層描述 retrieval candidates 如何變成 final ranked chunk identities、哪些責任屬於 ranking、哪些細節下放到 schema 或未來 lower-level specs。

本 spec 不定義 storage index behavior、embedding behavior、retrieval workflow lifecycle、具體 Python class names，或 final generation context assembly。

# 預期行為
Ranking 接收 storage 回傳的 raw retrieval candidates，並產生 deterministic ranked results。

概念流程：

```text
IndexCandidate[]
-> validate ranking request/config
-> group or merge candidates by chunk identity
-> interpret source rank and known score metrics
-> fuse dense/sparse/hybrid evidence
-> apply ranking-stage filters
-> truncate to final top_k
-> RankedResult[]
```

規則：
- Ranking 必須把 storage candidates 視為 raw evidence，而不是 final top-k results。
- Ranking 必須區分 upstream candidate limits，例如 `dense_limit`、`sparse_limit`，以及 final `top_k`。
- Ranking 應保留足夠 trace data，讓 debug 能解釋某個 chunk 為何被納入、排除或排序。
- 相同 input candidates 與 config 必須產生 stable output order。
- 若 ranking 無法解讀必要 metric 或 filter，MVP 應 fail fast。

# 輸入
主要輸入是 `schema/Spec.md` 定義的 ranking request。

Request 包含：
- `candidates`：storage `IndexCandidate` records list。
- `config`：resolved ranking config object。
- `top_k`：retrieval 或 caller 要求的 final ranked result count。
- Optional per-query ranking filters。

若 storage 提供 source-specific scores，ranking 可使用 candidate metadata，例如 `metadata.score_components`。

# 輸出
主要輸出是 `schema/Spec.md` 定義的 ordered `RankedResult` records list。

每個 ranked result 應包含：
- `chunk_id`。
- `embedding_config_id`。
- final rank。
- final ranking score。
- matched candidate sources。
- score breakdown 或 decision trace。
- debug 有用的 lightweight metadata。

Ranking 回傳 chunk identities 與 ranking evidence。Retrieval 負責 hydrate chunk content，並在 repository lookup 後維持 ranked order。

# Fusion
Fusion 負責合併多個 candidate sources，或同一 chunk 的多筆 candidate records。

MVP 建議：
- Default strategy：Reciprocal Rank Fusion (`rrf`)。
- Optional future strategy：`weighted_score`，但只在 ranking 能安全解讀 score direction 與 metric semantics 時使用。

RRF 會產生 ranking-owned fusion score，但它不是把 dense、sparse 或 backend-native raw scores 直接相加。RRF 先看 candidate 在各 source list 的 rank，再用 `1 / (rrf_k + rank)` 轉成 contribution 並加總。

MVP hybrid ranking 使用 RRF，因為 dense、sparse 與 backend-native scores 可能不在同一個可比較尺度。

Fusion 屬於 ranking，不屬於 storage。Storage 可以回傳 dense、sparse、hybrid 或 backend-native candidates，但不定義 final merge policy。

# Filters
Ranking filters 是 post-retrieval candidate 或 ranked-result rules。

例子：
- Minimum final score。
- Required matched source count。
- Maximum results per document 或 chunk set。
- Drop candidates from unknown score metrics。
- Final top-k truncation。

規則：
- Ranking filters 不取代 storage metadata filters。
- Ranking pipeline 必須保留 filter phase；MVP filter implementation 可以先是 no-op，除了 final `top_k` truncation。
- MVP filters 預設為 `post_fusion`。
- 能減少 index search work 的 domain filters，例如 `document_type`、`document_id`、`labels`，應保留在 storage `metadata_filters`。
- Ranking filters 只有在 retrieval 已把 hydrated metadata 放進 ranking request 時，才可使用該 metadata；MVP 應優先使用 candidate metadata，避免 ranking 依賴 repository lookup。

# 邊界
Ranking 負責：
- 與 ranking 相關的 candidate validation。
- 依 `chunk_id` 與 `embedding_config_id` grouping candidates。
- 解讀 ranking decision 需要的 score metric。
- Dense/sparse/hybrid fusion policy。
- Ranking-stage filtering phase 與 final `top_k` truncation。
- 回傳 stable ordered ranked results 與 debug evidence。

Ranking 不負責：
- 產生 query embeddings。
- 呼叫 storage index search。
- 執行 storage metadata filters。
- Hydrate full chunks、chunk sets 或 documents。
- 讀寫 storage records。
- MVP 呼叫 reranker models。
- 組裝 LLM generation context。
- 呼叫 LLM 或格式化 final answers。

# 依賴
Ranking 依賴：
- `../storage/schema/Spec.md` 的 storage `IndexCandidate` contract。
- `schema/Spec.md` 的 ranking schema contract。
- Retrieval workflow 提供 candidates，並在 ranking 後 hydrate ranked chunk ids。

Ranking 不應依賴 storage backend details、vector DB vendor behavior 或 embedding provider internals。

# 驗收檢查
- 給定 dense-only candidates，ranking 可以產生 stable top-k ranked results。
- 給定 sparse-only candidates，ranking 可以產生 stable top-k ranked results。
- 給定 dense 與 sparse candidates 且 chunk overlap，ranking 可以依 chunk identity merge evidence。
- 遇到 incompatible 或 unknown metrics 時，MVP ranking 會回傳 clear error，而不是 silently sorting incorrectly。
- Ranking 不需要 chunk content 就能排序 candidates。
- Ranking output 保留足夠 score breakdown 供 retrieval/debug 檢查。
- Retrieval 可以使用 ranked `chunk_id` values hydrate chunks，並恢復 final ranked order。

# 決策
- `RankingRequest.top_k` 優先於 `RankingConfig.default_top_k`；若兩者都不存在，ranking 應 validation error。
- MVP required strategy 是 `rrf`；`weighted_score` 可留在 schema 作為 future/optional strategy。
- Retrieval dense search default metric 應使用 cosine，也就是 storage candidate metric `dense_cosine`。
- MVP `unknown_metric_policy` 是 `error`。
- Ranking pipeline 保留 filter phase；MVP filter 可 no-op，除了 final `top_k` truncation。
- 同一 `(embedding_config_id, chunk_id, score_source, score_metric)` 出現 duplicate candidates 視為 suspicious backend/retrieval bug，MVP 應 fail fast。
- `RankedResult.rank` 使用 zero-based rank，讓 top result 的 rank 是 `0`。

# 開放問題
- MVP 是否需要支援 document-level diversification，例如每份 document 最多幾個 chunks？
- 第一版 retrieval quality inspection workflow 需要哪些 minimum debug trace？
