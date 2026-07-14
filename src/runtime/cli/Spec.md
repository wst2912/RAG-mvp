# Summary
- CLI 是 runtime 的 child layer，提供 local command-line interface 操作 RAG session。
- CLI 應在 process startup 建立一個 `RAGSession`，並在 process shutdown 關閉它。
- CLI 支援 interactive mode，讓使用者在同一 session 中多次 `index` 與 `retrieve`。
- CLI MVP 不呼叫 LLM，也不輸出 final answer；它只顯示 retrieval chunks 與 debug 摘要。
- CLI command parsing 應轉成 `IndexingRequest`、`RetrievalRequest` 與 `RAGSessionConfig`，不直接操作 lower-level modules。
- CLI 應提供 machine-readable-friendly output option，方便後續測試或 agent 讀取。
- CLI errors 應指出 command、module 與主要原因；單次 command 失敗不應自動結束 session。
- CLI 不負責 server mode、web UI、multi-user concurrency 或 long-running daemon management。

# 目的
定義 RAG MVP 的 command-line entrypoint、command contract、輸入輸出與邊界。CLI 的目的不是新增 RAG 核心能力，而是提供一個可實際操作 runtime session 的薄介面，方便手動 index 文件、執行 retrieval、查看結果與關閉 session。

# 使用情境
MVP 使用者可以啟動 interactive shell：

```text
python -m src.runtime.cli --storage rag.sqlite3
-> load model once
-> index docs/example.txt
-> retrieve "sqlite storage" --top-k 3
-> exit
```

CLI 也可支援 one-shot commands 作為後續擴充，但 MVP 優先 interactive session，因為目標是避免每次命令都重新載入 BAAI/bge-m3。

# 預期行為
Startup：
- Parse runtime-level options。
- 建立 `RAGSessionConfig`。
- 建立 `RAGSession`。
- 顯示簡短 ready/status 摘要。

Interactive loop：
- 讀取一行 command。
- Parse command 與 arguments。
- 將 command 轉成 session method call。
- 顯示 result summary。
- Command 失敗時顯示 error summary，session 保持可用。

Shutdown：
- `exit`、`quit`、EOF 或 interrupt 觸發 session close。
- close 應執行一次且可重入。

規則：
- CLI 不應繞過 `RAGSession` 直接建立 `IndexingWorkflow` 或 `RetrievalWorkflow`。
- CLI 不應為每個 command 重新載入 embedding model。
- CLI 不應在 retrieve 時組 prompt 或呼叫 LLM。
- CLI output 預設應簡潔；debug 或 JSON output 由 option 開啟。

# CLI Entry Point
MVP entrypoint 建議：

```text
python -m src.runtime.cli [runtime-options]
```

可選擴充：
- `python -m src.runtime.cli index ...`：one-shot indexing。
- `python -m src.runtime.cli retrieve ...`：one-shot retrieval。

規則：
- Interactive mode 是 MVP primary path。
- One-shot mode 若實作，必須清楚提醒每次 process 都會載入模型，除非未來有 daemon/server。

# Runtime Options
Runtime-level options 在 session startup 前解析：

| Option | 必填 | 說明 |
|---|---:|---|
| `--storage PATH` | 否 | SQLite/local repository path；缺省使用 runtime/repository default。 |
| `--model NAME` | 否 | Embedding model name，MVP default `BAAI/bge-m3`。 |
| `--provider NAME` | 否 | Embedding provider，MVP default `flag_embedding`。 |
| `--cache-dir PATH` | 否 | Hugging Face/model cache path，MVP default `embeddings/huggingface`。 |
| `--cpu` | 否 | 強制 CPU inference；主要用於 GPU 不可用或 debug。 |
| `--fp16` / `--no-fp16` | 否 | 控制 embedding config `use_fp16`。MVP default 依 embedding config。 |
| `--normalize` / `--no-normalize` | 否 | 控制 dense vector normalization。 |
| `--output text|json` | 否 | CLI output format，MVP default `text`。 |

規則：
- Runtime options 只影響 session/shared resources。
- Retrieval 的 `top_k`、`dense_limit`、`sparse_limit` 是 command-level options，不是 runtime options。

# Interactive Commands
MVP interactive commands：

| Command | 說明 |
|---|---|
| `index PATH [--id ID] [--type TYPE] [--metadata JSON]` | Index 一個 local file。 |
| `index-text TEXT [--id ID] [--metadata JSON]` | Index inline text，主要用於 smoke test。 |
| `retrieve QUERY [--top-k N] [--dense-limit N] [--sparse-limit N] [--metadata-filter JSON]` | 執行 retrieval 並顯示 ranked chunks。 |
| `status` | 顯示 session/model/storage 的輕量狀態。 |
| `help` | 顯示可用 commands。 |
| `exit` / `quit` | 關閉 session 並離開。 |

Command aliases 可後續加入，但 MVP spec 以 canonical command names 為準。

# Inputs
CLI command inputs mapping：

| CLI input | Mapping |
|---|---|
| `index PATH` | `DocumentSource(source_ref=PATH)` -> `IndexingRequest.sources` |
| `index --id ID` | `DocumentSource.document_id` |
| `index --type TYPE` | `DocumentSource.document_type` |
| `index --metadata JSON` | `DocumentSource.metadata` |
| `index-text TEXT` | `DocumentSource(source_ref=generated_ref, content=TEXT)` |
| `retrieve QUERY` | `RetrievalRequest.query` |
| `retrieve --top-k N` | `RetrievalRequest.top_k` |
| `retrieve --dense-limit N` | `RetrievalRequest.dense_limit` |
| `retrieve --sparse-limit N` | `RetrievalRequest.sparse_limit` |
| `retrieve --metadata-filter JSON` | `RetrievalRequest.metadata_filters` |

Validation rules：
- `index PATH` path 不存在或不可讀時，command 回傳 error summary，session 不結束。
- `index-text TEXT` 的 `TEXT` 不應為空。
- `retrieve QUERY` 的 `QUERY` 不應為空。
- JSON options parse 失敗時，error type 應為 `invalid_input`。
- `top_k` 與 limits 必須是 positive integers。

# Outputs
Text output 應包含 concise summary。

Index success summary：

```text
indexed documents=1 chunks=4 embeddings=4 failed=0
```

Index partial/failure summary：

```text
indexed documents=1 chunks=4 embeddings=4 failed=1
failed source=docs/bad.txt module=parsing type=processing_failed reason=...
```

Retrieve summary：

```text
query="sqlite storage" candidates=20 results=3 failed=0
[0] score=... chunk_id=... document_id=...
    ...
```

JSON output 應直接序列化 result summary，而不是任意 prose。MVP JSON 不要求完整 dataclass dump，但應至少包含：
- command。
- ok。
- counts 或 candidate/result counts。
- errors/failures。
- results summary。

規則：
- CLI output 不應包含完整 dense vectors 或大型 lexical weight maps，除非未來 debug option 明確要求。
- Text output 可以截斷 chunk content；JSON output 應保留可設定的 content preview 或 full content policy。

# Error Handling
CLI command error summary concept：

| 欄位 | 說明 |
|---|---|
| `command` | 發生錯誤的 command name。 |
| `error_type` | 少量錯誤類型，例如 `invalid_input`、`processing_failed`、`storage_failed`。 |
| `module` | `cli`、`runtime`、`indexing`、`retrieval` 或下游主要來源。 |
| `reason` | 可讀主要原因。 |

規則：
- 單次 command 失敗不應自動 close session。
- Startup 建立 session 失敗時，CLI 應以 non-zero exit 結束。
- Interrupt during command 若無法安全取消，MVP 可等待 command 完成後回到 prompt，或關閉 session；需在實作時保持一致。

# 邊界
CLI 負責：
- Runtime options parsing。
- Interactive command loop。
- Command-to-request mapping。
- Human-readable 與 machine-readable summary output。
- Command-level error reporting。
- Session shutdown coordination。

CLI 不負責：
- Runtime resource lifecycle implementation beyond calling `RAGSession`。
- Parsing/chunking/embedding/storage/ranking internals。
- LLM prompt assembly 或 final answer generation。
- Web UI、REST API、daemon lifecycle、multi-user scheduling。
- 完整 config file system；若需求增加，應新增或同步 config spec。

# 依賴
- `../Spec.md`。
- `../../indexing/Spec.md`。
- `../../retrieval/Spec.md`。
- `../../parsing/schema/Spec.md`。
- `../../embedding/schema/Spec.md`。

# 驗收檢查
- `python -m src.runtime.cli --storage PATH` 可以啟動 session 並載入 shared embedder。
- Interactive mode 中 `index PATH` 可建立可搜尋資料。
- Interactive mode 中 `retrieve QUERY --top-k N` 可回傳 ranked chunk summaries。
- 多次 retrieve 不會重複載入模型。
- 單次 command 失敗後 session 仍可接收下一個 command。
- `exit` / EOF / interrupt 可以關閉 session。
- `--output json` 產出可被程式解析的 command result summary。
- CLI 不輸出完整 embedding vectors。

# 決策
- CLI 放在 `src/runtime/cli`，因為它是 runtime session 的操作介面，不是 retrieval 或 indexing 的一部分。
- MVP primary path 是 interactive mode，避免 BAAI/bge-m3 每次 one-shot command 都重新載入。
- CLI command names 使用 `index`、`index-text`、`retrieve`、`status`、`help`、`exit`。
- CLI retrieval 只回傳 chunks/debug summary，不呼叫 LLM。

# 開放問題
- CLI 是否要支援 config file，例如 `--config rag.toml`，或先只支援 command-line options？
- `status` 應顯示哪些 storage counts；需要 repository 提供統計 API 嗎？
- Retrieve text output 的 chunk content 預設 preview 長度應是多少？
- Interrupt during long embedding/indexing 時，MVP 是等待完成、嘗試取消，還是安全 shutdown？
