# 摘要
- Schema 定義 parsing 的 input source 與 output parsed document。
- `DocumentSource` 代表 workflow 已定位、可交給 parsing 的單一來源。
- `ParsedDocument` 是 parsing output 的 source of truth。
- Chunking 消費 `ParsedDocument` 的 required common fields。
- `ParsedDocument` 使用單一 object shape，透過 optional structured fields 支援不同文件類型。
- Optional fields 在 shared schema 層是 optional，但下游特定 rule/config 可動態要求它們存在。
- Document-level metadata 不承載主要分段結構。

# 目的
定義 parsing module 與下游 chunking/indexing 共享的資料 contract。這一層描述 source identity、parsed document identity、內容、metadata 與 optional structured fields；不描述具體 parser 實作、chunking rules 或 storage schema。

# Document Source
`DocumentSource` 是 indexing workflow 傳給 parsing 的 input object。它代表一個已定位的 source，而不是整個 indexing job。

| 欄位 | 型別 | 必填 | 說明 |
|---|---|---:|---|
| `source_id` | string | 是 | Source 的穩定識別碼或 workflow 內識別碼。 |
| `source_type` | string | 是 | Source 類型，例如 `path`、`text`、`bytes`、`url`、`db_row`、`object_key`。 |
| `uri` | string | 否 | Source 位置，例如 local path、URL 或 object storage key。 |
| `filename` | string | 否 | 顯示、type detection 或 metadata 使用的檔名。 |
| `mime_type` | string | 否 | Caller 已知的 MIME type。 |
| `document_type_hint` | string | 否 | Caller 已知或推測的 document type。 |
| `metadata` | object | 否 | Caller 提供的 source/document metadata。 |

規則：
- Indexing workflow 負責建立 `DocumentSource`。
- Parsing 可以讀取 `source_type` 對應的內容，但不負責 source discovery。
- OS file handle 不作為主要 public contract；path source 可用 `uri` 表示，實作內部再開檔。
- `source_id` 不等於最終 `document_id`；兩者可相同，但語意不同。

# Parsing Config
`ParsingConfig` 是已解析且通過 validation 的 config object，不是檔案 path。Config source loading 由 caller/workflow 負責。

MVP 欄位：

| 欄位 | 型別 | 必填 | 說明 |
|---|---|---:|---|
| `encoding` | string | 否 | 讀取 text source 時使用的 encoding。MVP 預設 `utf-8`。 |
| `errors` | string | 否 | Encoding decode error policy。MVP 預設 `strict`。 |
| `default_document_type` | string | 否 | 無法從 source hint 判斷時使用的 document type。MVP 預設 `text`。 |

規則：
- `encoding` MVP 使用 `utf-8`。
- `errors=strict` 表示 decode 失敗時應回傳或拋出可讀錯誤，不默默替換文字。
- Config 不應包含 parser implementation method names 或任意程式呼叫規則。

# Parsed Document
`ParsedDocument` 是 parsing output，也是 chunking input contract 的 source of truth。

Required common fields：

| 欄位 | 型別 | 必填 | 說明 |
|---|---|---:|---|
| `document_id` | string | 是 | 文件穩定識別碼。相同文件更新後仍應可被追蹤。 |
| `document_hash` | string | 是 | 文件內容版本 hash。 |
| `content` | string | 是 | 已解析完成、可供 chunking fallback rules 使用的完整文字內容。 |
| `document_type` | string | 是 | 文件類型。 |
| `metadata` | object | 是 | 文件層 metadata。 |

Optional structured fields：

| 欄位 | 型別 | 必填 | 說明 |
|---|---|---:|---|
| `blocks` | array[ParsedBlock] | 否 | 依來源順序排列的 parsed blocks。 |
| `sections` | array[ParsedSection] | 否 | 可供 structure-aware chunking 使用的 section ranges。 |
| `source_spans` | array[SourceSpan] | 否 | 可追溯到原始來源位置的 spans。 |

# Document Type Values
`document_type` 允許值：

- `text`
- `markdown`
- `html`
- `pdf`
- `program`
- `unknown`

尚未支援或無法判斷時可以使用 `unknown`。

# Document Metadata
Document metadata 是文件層資訊，不是主要分段結構。

| 欄位 | 型別 | 必填 | 說明 |
|---|---|---:|---|
| `title` | string | 否 | 文件標題。 |
| `labels` | array[string] | 否 | 混合搜尋、分類或 debug 使用的標籤。 |
| `created_at` | string | 否 | 文件建立時間，建議使用 ISO 8601。 |
| `updated_at` | string | 否 | 文件更新時間，建議使用 ISO 8601。 |
| `source_ref` | string | 否 | 可供 debug 顯示的來源參照，例如 path 或 URL。 |

# Parsed Block
`ParsedBlock` 表示 parser 保留下來的局部結構。

| 欄位 | 型別 | 必填 | 說明 |
|---|---|---:|---|
| `block_index` | integer | 是 | Block 在 document 中的順序。 |
| `type` | string | 是 | Block 類型，例如 `heading`、`paragraph`、`list`、`table`、`code_block`、`page_break`、`unknown`。 |
| `text` | string | 是 | Block 對應的文字。 |
| `start_char` | integer | 否 | Block 在 `content` 中的起始 character offset。 |
| `end_char` | integer | 否 | Block 在 `content` 中的結束 character offset。 |
| `metadata` | object | 否 | Block-level metadata。 |

Heading block 可在 metadata 或後續 schema refinement 中包含：
- `heading_level`
- `heading_path`

Code block 可包含：
- `language`

PDF/layout block 可包含：
- `page_number`
- `source_ref`

# Parsed Section
`ParsedSection` 表示一段可供 chunking 使用的結構範圍。

| 欄位 | 型別 | 必填 | 說明 |
|---|---|---:|---|
| `section_index` | integer | 是 | Section 在 document 中的順序。 |
| `heading_path` | array[string] | 否 | Section 所屬 heading path。 |
| `start_char` | integer | 是 | Section 在 `content` 中的起始 character offset。 |
| `end_char` | integer | 是 | Section 在 `content` 中的結束 character offset。 |
| `metadata` | object | 否 | Section-level metadata。 |

# Source Span
`SourceSpan` 表示 parsed content 與原始來源位置的對應。

| 欄位 | 型別 | 必填 | 說明 |
|---|---|---:|---|
| `start_char` | integer | 是 | Span 在 `content` 中的起始 character offset。 |
| `end_char` | integer | 是 | Span 在 `content` 中的結束 character offset。 |
| `source_ref` | string | 否 | 原始來源參照。 |
| `page_number` | integer | 否 | PDF 或 paged source 的頁碼。 |
| `line_start` | integer | 否 | 原始來源起始行。 |
| `line_end` | integer | 否 | 原始來源結束行。 |
| `metadata` | object | 否 | 其他來源定位資訊。 |

# Layer-Specific Requirements
Shared `ParsedDocument` schema 保持單一 object shape。Optional structured fields 在 schema 層是 optional。

下游 layer 或 parser-specific behavior 可以把 optional field 動態升級為 required，例如：
- Plain text chunking 只要求 `content`。
- Markdown heading-aware chunking 可要求 `blocks` 或 `sections`。
- PDF layout-aware chunking 可要求 `source_spans` 或 page metadata。

規則：
- 消費 optional field 的 layer 必須在執行前自行 validation。
- 缺少 required capability 時，該 layer 應回退到可用策略或回傳可讀錯誤。
- 不應為每個 document type 建立不同 public document object，除非 shared schema 已無法表達必要 contract。

# Identity Rules
`document_id`：
- 代表同一份文件的穩定身份，文件內容更新後不應改變。
- 可由 indexing workflow 提供，也可由 parsing 根據 source policy 產生。
- 具體格式由 document identity / ingest policy 決定。

`document_hash`：
- 代表 parsed document content version。
- MVP 可基於完整 parsed `content` 的 stable hash 產生。
- 文件內容改變且可能影響 chunks 時，`document_hash` 應改變。
- 具體 hash 演算法與 ID 字串格式由實作決定，但必須穩定。
- 若未來處理超大文件，可在 parsing/read 過程中使用 streaming hash；MVP 不需要為此複雜化。

# 邊界
Schema 負責：
- 定義 `DocumentSource` 與 `ParsedDocument` contract。
- 定義 common required fields 與 optional structured fields。
- 定義下游動態能力檢查模式。

Schema 不負責：
- 掃描 source。
- 實際讀檔或 parse。
- 決定 chunking rule。
- 儲存 document。

# 驗收檢查
- Plain text parser 可產出只含 required common fields 的 `ParsedDocument`。
- Chunking 可直接消費 `ParsedDocument` required common fields。
- Structured fields 缺失時，fallback chunking 仍可使用 `content`。
- 需要 structured fields 的下游 rule 必須能在執行前檢查欄位是否存在。
