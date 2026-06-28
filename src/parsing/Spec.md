# 摘要
- Parsing 負責將已定位的 document source 解析成 `ParsedDocument`。
- `ParsedDocument` 是 parsing 輸出的 source of truth，也是 chunking 消費的 document contract。
- Parsing 對外提供單一主入口，並依 source/document type routing 到 type-specific parser。
- MVP 只需要 plain text parser。
- Parsing 不負責 indexing job batching、目錄掃描、embedding、storage 或 retrieval。
- Parsing output 使用單一 document object；不同文件類型透過 optional structured fields 擴充。
- Optional structured fields 可被下游特定 rule/config 動態要求，但 shared schema 層保持 optional。

# 目的
定義 parsing 模組的能力邊界、主入口與分層。這一層描述 parsing 如何接收由 workflow 定位好的 source，如何選擇 type-specific parser，以及如何產出可交給 chunking 的 `ParsedDocument`；不描述 chunking、embedding、storage 或 indexing orchestration 的實作細節。

# 使用情境
Indexing workflow 會先決定要處理哪些 source，再呼叫 parsing：

```python
parsed_document = parse(source, config)
```

Parsing 回傳的 `ParsedDocument` 可直接交給 chunking：

```python
chunk_set, chunks = ChunkingOrchestrator(config=chunking_config).run(parsed_document)
```

# 子規格
- `schema/Spec.md`：定義 `DocumentSource`、`ParsedDocument`、metadata 與 optional structured fields。
- `parsers/Spec.md`：定義 type-specific parser contract 與 parser registry。
- `parsers/plain_text/Spec.md`：定義 MVP plain text parser。

# 預期行為
- 接收已解析且通過 validation 的 parsing config。
- 接收由 workflow 建立的 `DocumentSource`。
- 根據 source type、document type hint 或 parser registry 選擇 type-specific parser。
- 產出 schema 合法的 `ParsedDocument`。
- 對 MVP plain text source，產出 required common fields 與 `content` string。
- 保留足夠 metadata，使 chunking、storage 與 debug 可以追溯 document identity 與來源。

# 邊界
Parsing 負責：
- 定義 `DocumentSource` 與 `ParsedDocument` schema。
- 讀取 caller 指定的 source。
- 將 source 內容轉成 normalized `content` string。
- 判斷或填入 `document_type`。
- 產生或使用 caller 提供的 document identity fields。
- 產生 optional structured fields，例如 blocks、sections 或 source spans。
- 透過 parser registry 封裝不同 document type 的解析差異。

Parsing 不負責：
- 掃描目錄、決定 job batch 或處理排程。
- 管理 CLI/server lifecycle。
- 將 parsed document 切成 chunks。
- 計算 embeddings。
- 儲存 documents、chunks 或 embeddings。
- 執行 retrieval、ranking 或 LLM 回答。

# Orchestration 分工
Indexing workflow 負責：
- source discovery，例如 paths、uploads、DB rows 或 object storage keys。
- 決定 source metadata 與 job-level config。
- 建立或取得 stable document identity。
- 呼叫 parsing、chunking、embedding 與 storage。

Parsing module 負責：
- 解析單一 source。
- 產出 `ParsedDocument`。
- 不知道整個 indexing job 有多少 documents。

# MVP 決策
- 主入口放在 `src/parsing/Spec.md`，不再拆 `parser/Spec.md`。
- MVP 使用單一 `ParsedDocument` schema。
- MVP 使用 `ParsingConfig`，保持與 chunking、embedding config pattern 一致。
- MVP parser registry 只需要 `plain_text` / `text` parser。
- MVP 可只產出 `content` 與 document-level metadata，不要求 blocks 或 sections。
- `DocumentSource` 可以表示 path-based source，但 parsing contract 不綁定 OS file handle。
- MVP 預設 encoding 為 `utf-8`。
- MVP `document_hash` 可由完整 parsed `content` 的 stable hash 產生。

# 驗收檢查
- Caller 可以用合法 source 與 config 呼叫 parsing 主入口。
- Parsing 可以將 plain text source 轉成 `ParsedDocument`。
- `ParsedDocument` 必須含有 chunking 需要的 required common fields。
- Type-specific parser 不應改變 parsing 主入口 contract。
- Chunking 可以消費 parsing output，而不需要知道 source 是 path、upload 或其他來源。
