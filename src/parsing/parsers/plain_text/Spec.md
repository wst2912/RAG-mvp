# 摘要
- Plain text parser 是 MVP parser。
- Plain text parser 將 text source 轉成 `ParsedDocument`。
- Plain text parser 必須產生 required common fields。
- MVP 不要求產生 `blocks`、`sections` 或 `source_spans`。
- Plain text parser 不負責 chunking、embedding、storage 或 retrieval。

# 目的
定義 MVP plain text parser 的 expected behavior。這一層描述 plain text source 如何轉成 parsing schema，不描述 indexing orchestration 或 chunking split rules。

# Input
Plain text parser 接收 `DocumentSource`。

MVP source types：
- `path`：`uri` 表示 local file path。
- `text`：source 或 workflow 可提供 raw text content；具體承載欄位由實作決定。

MVP config：
- `encoding` 預設 `utf-8`。
- `errors` 預設 `strict`。

# Output
Plain text parser 回傳 `ParsedDocument`。

Required output：
- `document_id`
- `document_hash`
- `content`
- `document_type`
- `metadata`

MVP output rules：
- `document_type` 應為 `text`，除非 caller 明確指定其他相容 type。
- `content` 是完整 plain text。
- `metadata.title` 可由 source metadata 或 filename 推導。
- `metadata.source_ref` 可使用 source uri/path。
- MVP 可不產生 `blocks`、`sections` 或 `source_spans`。

# Identity
- 若 caller 已提供 document identity，parser 應使用 caller 提供值。
- 若 caller 未提供，MVP 可由 source policy 產生穩定 `document_id`。
- `document_hash` 應代表 parsed `content` 的內容版本。
- MVP 可對完整 parsed `content` 產生 stable hash。
- 具體 hash 演算法與 canonicalization 由實作決定，但必須穩定。

# 邊界
Plain text parser 負責：
- 讀取 plain text source。
- 產生 normalized content string。
- 填入 required `ParsedDocument` fields。

Plain text parser 不負責：
- 判斷整個 indexing job 要處理哪些 files。
- 切 chunks。
- 建立 chunk set。
- 計算 embeddings。
- 儲存 parsed document。

# 驗收檢查
- 給定合法 plain text source，可回傳 schema 合法的 `ParsedDocument`。
- Output `content` 可被 chunking fallback string split 使用。
- Output required fields 不因 optional structured fields 缺失而失效。
