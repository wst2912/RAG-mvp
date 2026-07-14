# Summary
- Web UI 是 runtime 的 child layer，提供 local browser interface 操作單一 RAG session。
- Web UI 啟動 server 時建立 `RAGSession`，讓 indexing/retrieval 共用同一個 loaded model。
- MVP Web UI 支援 index inline text 與 directory batch txt files，並顯示切分後的 chunks。
- MVP Web UI 支援 retrieve query，並顯示命中的 ranked chunks、score、來源與內容。
- Web UI 不呼叫 LLM，不組 prompt，不輸出 final answer。
- Web UI API 只做 command-to-request mapping，不直接操作 lower-level modules，例外是讀取 chunks 供 inspection。
- MVP 使用 local HTTP server 與內嵌 HTML/CSS/JS，避免新增前端 build chain。
- Web UI 只定位 local developer workflow，不是 production multi-user server。

# 目的
定義 RAG MVP 的 local web interface。這一層讓使用者能在瀏覽器中觀察 indexing 後 chunk 如何切分，以及 retrieval 實際抓出哪些 chunks 與內容；不新增核心 RAG algorithm 或 storage backend behavior。

# 預期行為
Startup：
- Parse web server/runtime options。
- 建立 `RAGSession`。
- 啟動 local HTTP server。
- 首頁回傳可操作的 web UI。

Indexing：
- Browser 送出 source/content/document metadata，或送出 directory path、file type 與 recursive option。
- Server 建立 `IndexingRequest` 並呼叫 `session.index`。
- Server 回傳 indexing summary 與 chunk list。
- UI 顯示 chunk index、chunk id、char range 與 content。

Retrieval：
- Browser 送出 query、top-k 與 candidate limits。
- Server 建立 `RetrievalRequest` 並呼叫 `session.retrieve`。
- Server 回傳 retrieval summary 與 ranked chunks。
- UI 顯示 rank、score、matched sources、document id、chunk id 與 content。

# 輸入
Server options：
- `--host`。
- `--port`。
- `--storage`。
- `--provider`。
- `--model`。
- `--cache-dir`。
- `--batch-size`。
- `--fp16` / `--no-fp16`。
- `--normalize` / `--no-normalize`。

HTTP API：
- `GET /`：回傳 web UI。
- `GET /api/status`：回傳 session/model/storage status。
- `POST /api/index`：index inline text 或 directory batch。
- `POST /api/retrieve`：retrieve ranked chunks。

`/api/index` 支援 modes：

| Mode | 說明 |
|---|---|
| `text` | 使用 inline `content` 建立單一 `DocumentSource`。 |
| `directory` | 掃描 server 本機目錄，為每個支援檔案建立一個 `DocumentSource`。 |

Directory mode fields：
- `directory_path`：server 本機目錄。
- `file_types`：file type list；MVP 只支援 `txt`。
- `recursive`：是否遞迴掃描子目錄。
- `metadata`：附加到每個 source，server 會補 `source_path`、`relative_path`、`file_type`。

# 輸出
`/api/index` output：
- `ok`。
- `result`：indexing result summary。
- `chunks`：剛建立的 chunks，依 `chunk_index` 排序。
- `error`：若有 failed document，回傳第一筆簡化錯誤。

`/api/retrieve` output：
- `ok`。
- `result`：retrieval result summary。
- `results`：ranked chunk summaries，包含 score、sources、metadata 與 chunk content。

規則：
- Web UI 不應輸出完整 dense vectors 或 lexical weights。
- Error response 應包含 `reason`，方便 UI 顯示。
- Unsupported file type 應回傳 `invalid_input` 或等價可讀錯誤，不應默默忽略。

# 邊界
Web UI 負責：
- Local HTTP server。
- Browser UI。
- Request JSON parsing。
- Mapping API payload to `IndexingRequest` / `RetrievalRequest`。
- Presenting chunk inspection and retrieval inspection results。

Web UI 不負責：
- Multi-user auth。
- Production server deployment。
- Background job queue。
- LLM generation。
- Storage schema/index implementation。
- Ranking algorithm。

# 依賴
- `../Spec.md`。
- `../../indexing/Spec.md`。
- `../../retrieval/Spec.md`。
- `../../storage/repository/Spec.md`。

# 驗收檢查
- `python -m src.runtime.web --storage PATH` 可以啟動 local web server。
- 首頁可在 browser 中操作 indexing 與 retrieval。
- Indexing 後 UI 顯示 chunks 與內容。
- Directory indexing 可批量讀取 `.txt` files，並回傳每份文件的 chunks。
- Retrieval 後 UI 顯示 ranked chunks、score、sources 與內容。
- 多次操作共用同一 session/model。
- API 不回傳完整 embedding vectors。

# 決策
- MVP 使用 Python standard library HTTP server，不新增 Flask/FastAPI 或 frontend build chain。
- MVP UI 放在 `src/runtime/web`，因為它是 runtime session 的 local interface。
- MVP Web UI 只做 retrieval inspection，不做 final answer generation。
- MVP file type support 僅包含 `txt`；`pdf` 等格式保留 UI/config extension point。

# 開放問題
- 是否要支援 browser file upload，或保留 server-side path / inline text 即可？
- PDF parser 要落在哪個 parsing child spec，是否需要 OCR 或只抽文字？
- 是否需要保存最近幾次 query history？
- 是否需要在 UI 中顯示 score breakdown details？
