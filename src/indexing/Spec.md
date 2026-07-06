# Summary
- Indexing 是 workflow module，串接 parsing、chunking、embedding 與 storage，建立可搜尋資料。
- Indexing 接收 caller 已定位的 document sources 與已解析 configs，不負責模型 provider 或 storage backend 細節。
- MVP interactive process 應在啟動時載入 shared `Embedder`，indexing 過程重用該 embedder。
- Indexing 將 `ParsedDocument`、chunk set、chunks 與 document embeddings 轉成 storage records 並寫入 repository。
- Storage writes 必須依 repository idempotency contract 安全重跑。
- Indexing 不負責 retrieval、ranking、LLM prompt assembly 或 final answer generation。
- MVP 多文件 request 採 partial success；單一文件失敗不阻止其他文件繼續 indexing。
- 文件更新後，MVP 刪除同一 document 舊版本的 document、chunk sets、chunks 與 embeddings。
- Process 結束時由 caller/runtime 釋放 embedder 與 storage resources。

# 目的
定義 indexing workflow 的能力邊界與預期流程。這一層描述如何整合既有 capability modules，讓輸入文件成為可被 retrieval 搜尋的 storage records；不描述 parsing parser 細節、chunking split 演算法、embedding provider 呼叫方式、storage table/index layout 或 background job scheduler。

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

Indexing request 可以在 process 存活期間多次執行，並重用同一個 shared `Embedder`。Indexing workflow 不應為每份文件或每次 request 重複載入模型。

# 預期流程
概念流程：

```text
DocumentSource[]
-> source metadata / document identity resolution
-> parsing
-> chunking
-> embedding.embed_docs
-> map to storage records
-> repository.save_document
-> repository.save_chunk_set
-> repository.save_chunks
-> repository.save_embeddings
-> IndexingResult
```

規則：
- Workflow 應依序處理 parsing、chunking、embedding 與 storage writes。
- Workflow 應使用 caller/runtime 提供的 resolved configs，不在 indexing 內部讀取 config files。
- Workflow 應使用 shared `Embedder`，並確保 document embeddings 的 `embedding_config_id` 與 storage index scope 一致。
- Workflow 應保留 document -> chunk set -> chunks -> embeddings 的 traceability。
- Workflow 應尊重 repository idempotent writes；相同 records 重跑應成功，不一致 payload 應 fail fast。
- 多文件 request 採 partial success：單一 document 失敗時，該 document 進入 `failed_documents`，workflow 繼續處理後續 documents。
- 空文件、chunking edge cases 與 parser 支援範圍由 parsing/chunking specs 定義；indexing 只負責傳遞錯誤與結果摘要。

# 輸入
Indexing request 的概念輸入：

| 欄位 | 型別 | 必填 | 說明 |
|---|---|---:|---|
| `sources` | array[DocumentSource] | 是 | Caller 已定位的 document sources。 |
| `parsing_config` | object | 是 | 已解析且通過 validation 的 parsing config。 |
| `chunking_config` | object | 是 | 已解析且通過 validation 的 chunking config。 |
| `embedding_config` | EmbeddingConfig | 是 | Shared `Embedder` 使用的 embedding config。 |
| `job_metadata` | object | 否 | Indexing request/debug metadata。 |

Runtime/session 依賴：
- Shared `Embedder`。
- Opened storage repository。
- Parsing entrypoint。
- Chunking orchestrator。

規則：
- `sources` 可以是一筆或多筆。
- `DocumentSource` 的詳細 schema 由 `../parsing/schema/Spec.md` 定義。
- `embedding_config` 必須與 shared `Embedder` 相容；不相容時 indexing 應 fail fast。

# 輸出
Indexing output 是 `IndexingResult` concept。

MVP 欄位：

| 欄位 | 型別 | 必填 | 說明 |
|---|---|---:|---|
| `indexed_documents` | array[object] | 是 | 每份成功處理文件的摘要。 |
| `failed_documents` | array[object] | 是 | 每份失敗文件的錯誤摘要。 |
| `embedding_config_id` | string | 是 | 本次寫入使用的 embedding/index scope。 |
| `counts` | object | 是 | documents、chunk_sets、chunks、embeddings 的寫入數量摘要。 |
| `warnings` | array[string] | 否 | 可讀 warning 或 debug notes。 |

成功文件摘要應至少包含：
- `document_id`。
- `document_hash`。
- `chunk_set_id`。
- `chunk_count`。
- `embedding_count`。

規則：
- `IndexingResult` 是 workflow result，不是 storage record。
- 若單一 request 包含多份 documents，MVP 採 per-document partial success。
- Output 應足以支援 debug 與 machine-readable summary。

失敗文件摘要使用簡化 error shape，目的只是看得出錯在哪個模組與主要原因：

| 欄位 | 型別 | 必填 | 說明 |
|---|---|---:|---|
| `source_ref` | string | 否 | Caller 可辨識的來源，例如 path、URI 或 source id。 |
| `document_id` | string | 否 | 若已解析或可推得 document identity，應填入。 |
| `error_type` | string | 是 | 少量錯誤類型。MVP 建議值見下方。 |
| `module` | string | 是 | 發生錯誤的主要模組。 |
| `reason` | string | 是 | 可讀的主要失敗原因。 |

MVP `error_type` 建議先保持少量：
- `invalid_input`。
- `unsupported`。
- `processing_failed`。
- `storage_failed`。
- `config_mismatch`。

規則：
- `module` 應使用主要失敗來源，例如 `indexing`、`parsing`、`chunking`、`embedding`、`storage`。
- `reason` 應可讀且簡短，不要求穩定錯誤碼。
- MVP 不要求 nested cause chain、stack trace 或完整 typed error hierarchy。

# Storage Mapping
Indexing 使用 storage schema 保存上游 outputs。

Mapping：
- `ParsedDocument` -> `StoredDocument`。
- Chunking output chunk set -> `StoredChunkSet`。
- Chunking output chunks -> `StoredChunk[]`。
- `DocumentEmbedding[]` -> `StoredEmbedding[]`。

規則：
- Mapping 不應改寫上游 identity 語意。
- `chunk_id`、`chunk_set_id`、`chunk_index` 必須來自 chunking/embedding outputs。
- `embedding_config_id` 必須來自 embedding output，並作為 storage index scope。
- Storage physical table、sqlite-vec layout 或 sparse index layout 不屬於 indexing。

# Document Update Policy
MVP 文件更新策略為刪除舊版本。

規則：
- 當同一 `document_id` 出現新的 `document_hash`，indexing 應將新的 document、chunk set、chunks 與 embeddings 寫入 storage。
- 新版本成功寫入後，MVP 刪除同一 `document_id` 舊 `document_hash` 相關的 document record、chunk sets、chunks 與 embeddings。
- 刪除舊版本應透過 storage repository delete API 執行，不由 indexing 直接操作 backend。
- 若刪除舊版本失敗，indexing 應在 result 中回報 warning 或 failure，避免 silent stale index。
- MVP 不保留舊 document record 作 history/audit；以避免 retrieval 命中 stale chunks 為優先。

# Lifecycle
MVP lifecycle 由 caller/runtime 管理。

Indexing workflow 期望：
- Process startup 時已 open repository。
- Process startup 時已 load shared `Embedder`。
- Indexing request 執行期間重用 shared `Embedder`。
- Process shutdown 時 caller/runtime 負責釋放 embedder/model memory 與 storage resources。

規則：
- Indexing workflow 不定義 daemon、CLI argument parsing、server loop 或 UI。
- Indexing workflow 不應在每次 request 後自動 unload model。
- 若 indexing 被用於短期 batch job，caller 仍可用相同 contract：啟動、載入 embedder、執行 indexing、釋放。

# 邊界
Indexing 負責：
- Source batch orchestration。
- 呼叫 parsing、chunking、embedding 與 storage repository。
- 把 capability outputs 對齊 storage write records。
- 保留 traceability 與 indexing result summary。
- 傳遞或整理 per-document errors。

Indexing 不負責：
- Type-specific parsing implementation。
- Chunk split rules 或 chunk ID generation details。
- Embedding provider/model API。
- Storage backend/index implementation。
- Query-time search。
- Ranking 或 reranking。
- LLM context assembly 或 final answer generation。
- Model/resource lifecycle 的實體釋放細節。

# 依賴
- `../parsing/Spec.md` 與 `../parsing/schema/Spec.md`。
- `../chunking/Spec.md` 與 `../chunking/schema/Spec.md`。
- `../embedding/Spec.md`、`../embedding/embedder/Spec.md` 與 `../embedding/schema/Spec.md`。
- `../storage/repository/Spec.md` 與 `../storage/schema/Spec.md`。

# 驗收檢查
- 給定合法 document source 與 configs，indexing 可以寫入 document、chunk set、chunks 與 embeddings。
- Indexing 使用 shared `Embedder`，不為每個 request 重複載入模型。
- 寫入 records 可透過 storage repository lookup 追溯 document -> chunk set -> chunks -> embeddings。
- 重跑相同 indexing request 不會產生 duplicate records。
- Embedding output 的 `embedding_config_id` 與 storage record scope 一致。
- Indexing result 提供成功/失敗摘要與 counts。
- 多文件 request 中單一文件失敗時，其他文件仍可成功 indexing，失敗文件會出現在 `failed_documents`。
- Failed document error summary 至少包含 `error_type`、`module` 與 `reason`。
- Indexing 不呼叫 retrieval、ranking 或 LLM。

# 決策
- MVP process 可同時處理 indexing 與 retrieval requests，並共用啟動時載入的 embedder。
- Model memory release 由 caller/runtime 在 process shutdown 負責，不由 indexing request 負責。
- MVP indexing 使用 repository idempotent writes 作為重跑安全基礎。
- MVP 多文件 request 採 partial success。
- 文件更新後，MVP 刪除同一 document 舊版本 document record、chunks 與 embeddings，避免 retrieval 命中 stale chunks。
- MVP error shape 只要求 `error_type`、`module` 與 `reason`，錯誤類型保持少量且可讀。

# 開放問題
- 刪除舊版本與寫入新版本是否需要由 storage 提供單一 atomic reindex operation，或由 indexing 先寫新版本再呼叫 delete API？
