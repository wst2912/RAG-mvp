# 摘要
- 本專案的目標是建立一個專注於 RAG 本身的系統。
- 系統應支援資料寫入、文件切分、索引建立、搜尋與品質檢查。
- 系統應能回傳與 query 相關的 top-k chunks。
- 系統應提供 MVP runtime/session 與 local UI，讓使用者能啟動一次模型後互動式 indexing/retrieval。
- 系統不負責把 chunks 與 prompt 組合後交給 LLM 產生格式化回答。
- 系統應支援向量搜尋與關鍵字搜尋，並保留足夠 metadata 支援混合搜尋。
- 系統應能追蹤文件與 chunks 的雙向關係，支援文件修改後重新處理。
- 系統應提供簡單 debug 能力，讓使用者檢視搜尋正確性與品質。
- MVP retrieval final ranking 使用 ranking module 的 RRF；candidate retrieval limits 與 final `top_k` 分開。

# 目的
定義 RAG 專案的 top-level 能力邊界。這一層描述系統應該能做什麼、不能做什麼，以及哪些目標必須被下層 spec 保留；不描述具體模組設計、資料結構、API、儲存實作或演算法細節。

# 使用情境
這份 spec 用於判斷新需求是否屬於本 RAG 專案範圍，也用於約束後續 implementation specs。當下層 spec 討論 chunking、embedding、indexing、search、debug 等細節時，必須回到這份 top-level spec 確認能力邊界。

# 目標
本專案應提供一個可寫入文件、建立檢索資料、執行混合搜尋、回傳 top-k chunks，並可檢查搜尋品質的 RAG 基礎系統。

# 能力
- 接收並儲存輸入文件。
- 將文件切分為可檢索的 chunks。
- 為 chunks 建立 embedding 並儲存到向量資料庫或等價索引。
- 支援使用者 query，並回傳相關的 top-k chunks。
- 支援向量相似度搜尋。
- 支援關鍵字搜尋。
- 支援混合搜尋所需的 labels、metadata 或等價資訊。
- 支援從文件找到其 chunks。
- 支援從 chunk 追溯其來源文件。
- 支援文件修改後重新產生相關 chunks 與 embeddings。
- 提供簡單 debug 能力，用於檢視搜尋結果、正確性與品質。

# 非目標
- 不負責將 prompt、query 與 chunks 組合成 LLM 輸入。
- 不負責呼叫 LLM 產生最終格式化回答。
- 不定義應用層聊天流程、agent 行為或回答格式。
- 不在本層固定 chunking 演算法、資料庫 schema、API 形狀或模組拆分。
- 不在本層展開 embedding pipeline 的實作細節。

# 約束
- 系統必須保留足夠 metadata，使混合搜尋、debug、文件與 chunk 追溯成為可能。
- MVP embedding 預設為 `BAAI/bge-m3`；具體載入、呼叫、快取與替換策略由下層 implementation spec 定義。

# 模組角色
`src/` 內的模組可先維持平行目錄，但應區分 capability modules 與 workflow modules。

Capability modules 是可被多個 workflow 使用的能力：
- `parsing`：將輸入文件轉為 chunking 可使用的 parsed document。
- `chunking`：將 parsed document 轉為 chunk set 與 chunks。
- `embedding`：為 chunks 或 query 產生 embeddings。
- `storage`：保存與讀取 documents、chunks、embeddings、metadata 或索引資料。
- `ranking`：對 retrieval candidates 進行排序或重排。

Workflow modules 負責串接 capability modules 完成使用場景：
- `indexing`：串接 parsing、chunking、embedding、storage，建立可搜尋資料。
- `retrieval`：串接 embedding、storage、ranking，回傳與 query 相關的 top-k chunks。

Runtime/interface modules 負責 process lifecycle 與使用者入口：
- `runtime`：在 process 啟動時建立 shared repository/embedder/session，並提供 indexing/retrieval 的 session API。
- `runtime/cli`：提供 local command-line interface，讓使用者在同一 session 中互動式 index 與 retrieve。
- `runtime/web`：提供 MVP local web UI，讓使用者檢視 indexing chunks 與 retrieval results。

目前不需要用目錄強制分成 `capabilities/` 與 `workflows/`；若未來模組數量增加，再考慮目錄分組。

# 橫切能力規劃
以下能力不是 RAG 主要功能流程，但應在系統規劃中保留位置：

- `config`：統一管理 workflow、model、storage、runtime 等設定來源與解析結果。MVP 可先由 indexing、retrieval 或 main/runtime 層載入並傳入各模組，之後若設定重複或跨 workflow 增加，再獨立成模組。
- `error`：統一 not found、invalid input、unsupported capability、backend failure 等錯誤語意。MVP 可先使用可讀 exception/message，但需要保留未來錯誤碼或 typed error 的擴充空間。
- `log`：記錄 indexing、retrieval、debug 等操作的 request/job log、錯誤、耗時與追溯摘要。MVP 可先使用標準 logging，完整 audit log 或 DB log table 留待後續 spec 定義。

規則：
- 橫切能力不應取代 parsing、chunking、embedding、storage、ranking、indexing、retrieval 的主要責任。
- 主要 workflow 應避免把 config/error/log 的實作細節寫死在單一 capability module 內。
- 目前不要求為 `config`、`error`、`log` 建立獨立目錄；需要落地時再補對應 spec。

# 成功條件
- 使用者可以寫入文件並讓系統建立可搜尋資料。
- 使用者可以輸入 query 並取得 top-k chunks。
- 搜尋可同時利用向量相似度與關鍵字訊號。
- 文件修改後，系統可以定位受影響 chunks 並重新處理相關 embeddings。
- 任一 chunk 都能追溯回來源文件。
- 使用者可以透過 debug 能力檢查搜尋結果是否合理。

# MVP 決策
- `indexing` 與 `retrieval` 是 workflow modules，整合 capability modules 完成主要使用情境。
- MVP process 可在啟動時載入 shared `Embedder`，過程中交替處理 indexing/retrieval requests，結束時由 caller/runtime 釋放資源。
- MVP CLI 與 web UI 使用 runtime session 作為唯一入口，不直接繞過 session 操作 indexing/retrieval internals。
- Retrieval candidate limits，例如 `dense_limit`、`sparse_limit`，與 final `top_k` 必須分開。
- MVP final ranking 由 ranking module 負責，預設使用 RRF。
- MVP dense retrieval metric 使用 cosine。
- MVP 文件更新後刪除同一 document 舊版本 records，避免 retrieval 命中 stale chunks。
- MVP embedding 預設 provider/model 是 `flag_embedding` / `BAAI/bge-m3`。

# 開放問題
- debug 系統最低限度需要呈現哪些資訊？
- 系統是否需要對 indexing、retrieval、debug 等操作建立 request/job log；若需要，應記錄哪些輸入、輸出摘要、錯誤、耗時與追溯資訊？
