# Summary
- Runtime 是 RAG MVP 的 process/session lifecycle layer。
- Runtime 負責在 process startup 建立 shared storage repository 與 shared `Embedder`。
- Runtime 暴露 session API，讓 caller 在同一 session 內交替執行 indexing 與 retrieval。
- Runtime 不解析 CLI arguments；CLI 是 runtime 的 child layer。
- Runtime 不實作 parsing、chunking、embedding provider、storage backend、ranking 或 LLM generation。
- Runtime 應確保模型不在每次 request 重複載入。
- Runtime close/shutdown 應釋放 repository 與可釋放的 model/provider resources。
- MVP 可用 single-process session；daemon、server、multi-user concurrency 留待後續 spec。

# 目的
定義 RAG process 啟動與 session lifecycle 的邊界。這一層描述如何組合 shared resources 與 workflow modules，讓使用者或上層介面可在同一 process 中進行 indexing/retrieval；不描述 CLI command grammar、storage table layout、embedding provider 內部呼叫或 LLM answer generation。

# 使用情境
MVP runtime 使用 long-lived session：

```text
process startup
-> load runtime config object
-> open storage repository
-> load shared Embedder
-> create indexing/retrieval workflows
-> handle multiple indexing/retrieval calls
-> session close
-> release resources
```

Runtime 的主要 caller 可以是：
- Python script。
- CLI interactive shell。
- Local web UI。
- Future server or notebook adapter。

# 預期行為
- Session 建立時，依 `RAGSessionConfig` 開啟 storage repository。
- Session 建立時，依 `EmbeddingConfig` 載入 shared `Embedder`。
- Session 建立後，建立共用同一 repository/embedder 的 `IndexingWorkflow` 與 `RetrievalWorkflow`。
- `index(request)` 將 request 轉交 indexing workflow。
- `retrieve(request)` 將 request 轉交 retrieval workflow。
- `close()` 關閉 repository，並釋放可釋放的 embedder/provider resources。
- Session 應支援 context manager usage，確保 exception 情境也會 close。

規則：
- Runtime 不應在每次 `index` 或 `retrieve` 呼叫時重新載入 embedding model。
- Runtime 不應吞掉 workflow result；indexing/retrieval 的 partial success result 應原樣回傳給 caller。
- Runtime config 應表達 shared resource policy，不應表達單次 query 的 `top_k` 或 candidate limits。
- Runtime 應允許 caller 指定 storage path/config；若 caller 未指定，MVP 可使用 repository default。

# 輸入
`RAGSessionConfig` concept：

| 欄位 | 型別 | 必填 | 說明 |
|---|---|---:|---|
| `storage` | string/path/object/null | 否 | Storage repository open config，例如 SQLite path；null 表示 repository default。 |
| `embedding` | EmbeddingConfig | 否 | Shared embedder config。MVP default 是 `flag_embedding` / `BAAI/bge-m3`。 |

Session method inputs：
- `index(request: IndexingRequest)`。
- `retrieve(request: RetrievalRequest)`。

# 輸出
Runtime session methods 不重新包裝 workflow outputs：

| Method | Output | 說明 |
|---|---|---|
| `index` | IndexingResult | Indexing workflow result，包含 indexed/failed summaries。 |
| `retrieve` | RetrievalResult | Retrieval workflow result，包含 hydrated ranked chunks 與 failed_results。 |
| `close` | none | 釋放 session resources。 |

Runtime initialization failure 應以可讀 exception 回報，MVP 不要求獨立 runtime error hierarchy。

# 邊界
Runtime 負責：
- Shared resource lifecycle。
- Storage repository open/close。
- Shared `Embedder` load/reuse/release coordination。
- Indexing/retrieval workflow construction。
- Session API。

Runtime 不負責：
- CLI argument parsing 或 interactive command loop。
- 掃描 filesystem 或解析 user command。
- Parsing、chunking、embedding provider、storage backend、ranking 內部實作。
- LLM prompt assembly 或 final answer generation。
- Multi-user auth、server API、background job scheduler。

# 依賴
- `../indexing/Spec.md`。
- `../retrieval/Spec.md`。
- `../embedding/Spec.md`、`../embedding/embedder/Spec.md` 與 `../embedding/schema/Spec.md`。
- `../storage/repository/Spec.md`。
- `cli/Spec.md` 是 runtime 的 child spec，定義 CLI-facing command behavior。

# 驗收檢查
- 建立 session 時只載入一次 shared `Embedder`。
- 同一 session 可先 `index` 再 `retrieve`，並使用同一 embedding config/index scope。
- 同一 session 可多次 retrieval，不重複載入模型。
- `close()` 後 repository 被關閉；若 embedder/provider 有 release API，runtime 會呼叫或保留 extension point。
- Context manager usage 在 exception 情境也會呼叫 close。
- Runtime 不解析 CLI command 或直接讀 stdin/stdout。

# 決策
- MVP 使用 single-process `RAGSession` 作 runtime boundary。
- Runtime session 是 Python API；CLI 另以 child spec 定義。
- Runtime config 只描述 shared resources；per-request 行為由 indexing/retrieval request 表達。
- MVP default embedding 使用 `flag_embedding` / `BAAI/bge-m3`。

# 開放問題
- `Embedder` 是否需要正式 `close()` / `unload()` API 來釋放 GPU memory，或先依 Python object lifecycle/GC 處理？
- Runtime default storage 若 caller 未指定，應使用 in-memory SQLite、local file，或 repository 現有 default？
- Runtime 是否需要提供 `status()` 回傳 loaded model、storage path、document/chunk counts？
