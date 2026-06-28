# 摘要
- 本 spec 定義 chunking 層使用的 parsed document contract、chunk set 與 chunk schema。
- Parsed document schema 的 source of truth 由 `../../parsing/schema/Spec.md` 定義。
- Chunking 消費 parsing 產出的 `ParsedDocument` required common fields。
- Chunk set schema 代表某個 document hash 經某個 chunking config 產生的一批 chunks。
- Chunk schema 代表 chunk set 內單一可檢索文字片段。
- 文件來源、hash、type、title、labels 與 chunking config 放在 chunk set，避免每個 chunk 重複。
- Chunk 只保留自身識別、所屬 chunk set、順序與內容。
- 本 spec 不重複定義 parsing、embedding、儲存或搜尋 schema。

# 目的
定義 chunking contract 所需的資料形狀，讓上游 parsing、chunking implementation 與下游 embedding/indexing 能用一致欄位交換資料。`ParsedDocument` 的完整 schema 由 parsing 層維護；本 spec 只列出 chunking 會直接消費的欄位。

# Parsed Document Input

| 欄位 | 型別 | 必填 | 說明 |
|---|---|---:|---|
| `document_id` | string | 是 | 文件穩定識別碼。相同文件更新後仍應可被追蹤。 |
| `document_hash` | string | 是 | 文件內容 hash。與 `document_id` 一起定義文件內容版本。 |
| `content` | string | 是 | 已解析完成、可供 chunking 使用的完整文字內容。 |
| `document_type` | string | 是 | 文件類型，用於選擇 chunking config 或 split priority。 |
| `metadata` | object | 是 | 文件層 metadata。 |

上述欄位必須與 `../../parsing/schema/Spec.md` 的 `ParsedDocument` required common fields 保持一致。

# Document Type Values

`document_type` 允許值：

- `text`
- `markdown`
- `html`
- `pdf`
- `program`
- `unknown`

定義允許值不代表全部類型都必須立即實作。尚未支援或無法判斷的文件類型可以使用 `unknown`。

# Document Metadata

| 欄位 | 型別 | 必填 | 說明 |
|---|---|---:|---|
| `title` | string | 否 | 文件標題。 |
| `labels` | array[string] | 否 | 混合搜尋、分類或 debug 使用的標籤。 |
| `created_at` | string | 否 | 文件建立時間，建議使用 ISO 8601。 |
| `updated_at` | string | 否 | 文件更新時間，建議使用 ISO 8601。 |

# Parsed Structure Consumption
MVP 的 chunking input 使用 parsing 產出的單一 `ParsedDocument` schema，並以 `content` string 作為切分來源。

未來若 parsing layer 能保留更完整的文件結構，應優先在同一個 `ParsedDocument` schema 上加入 optional structured fields，而不是改成多種 public document object。

可擴充欄位類型：
- `blocks`：依來源順序排列的 parsed blocks，例如 heading、paragraph、list、table、code block。
- `sections`：由 parser 或 chunking 前處理推導出的 section ranges，例如 heading path 對應的內容範圍。
- `source_spans`：可追溯到原始 content、頁面、行號、HTML node 或其他來源位置的 span metadata。

結構化欄位應保留足夠位置資訊，例如：
- `start_char`
- `end_char`
- `block_index`
- `heading_level`
- `heading_path`
- `page_number`
- `source_ref`

規則：
- `content` 仍是 required field，讓 plain text 與 fallback split rules 可穩定運作。
- Structured fields 是 optional，chunking rules 可依 `document_type` 與欄位存在與否選擇使用。
- 特定 chunking rule 可把 optional structured field 動態要求為 required，但必須在執行前 validation。
- Document-level `metadata` 應保留 title、labels、created_at、updated_at 等文件層資訊，不應承載主要分段結構。
- Heading 文字本身不足以作為分段依據；若要讓 chunking 使用 heading，應提供 heading block 的順序與範圍，或提供 section range。
- 若 structured fields 缺失，chunking 應可回退到 `content` string-based splitting。

# Chunk Set Schema

| 欄位 | 型別 | 必填 | 說明 |
|---|---|---:|---|
| `chunk_set_id` | string | 是 | 一批 chunks 的穩定識別碼。 |
| `document_id` | string | 是 | 來源文件識別碼。 |
| `document_hash` | string | 是 | 來源文件內容 hash。 |
| `chunking_config_id` | string | 是 | 本批 chunks 使用的 chunking config 識別碼。 |
| `document_type` | string | 是 | 來源文件類型。 |
| `title` | string | 否 | 顯示或 debug 使用的文件標題。 |
| `labels` | array[string] | 否 | 搜尋、分類或 debug 會直接使用的標籤。 |

# Chunk Schema

| 欄位 | 型別 | 必填 | 說明 |
|---|---|---:|---|
| `chunk_id` | string | 是 | chunk 穩定識別碼。 |
| `chunk_set_id` | string | 是 | 所屬 chunk set 識別碼。 |
| `chunk_index` | integer | 是 | chunk 在 chunk set 中的順序，從 `0` 開始。 |
| `content` | string | 是 | chunk 文字內容。 |
| `start_char` | integer | 是 | chunk content 在來源 document `content` 中的起始 character offset。 |
| `end_char` | integer | 是 | chunk content 在來源 document `content` 中的結束 character offset。 |

# ID 規則
可呼叫的 ID generation 入口定義於 `id_generation/Spec.md`。

`document_id`：
- 代表同一份文件的穩定身份，文件內容更新後不應改變。
- 由上游 document identity / ingest 層提供。
- Chunking 層只使用此欄位建立追溯關係，不定義其格式或生成方式。

`document_hash`：
- 代表文件內容版本。
- 由上游 document identity / ingest 層提供。
- Chunking 層只使用此欄位判斷來源內容版本，不定義其格式、hash 演算法或 canonicalization 規則。

`chunking_config_id`：
- 代表產生 chunk set 的 chunking config。
- 可以是人工維護的穩定名稱，也可以由 config 內容 deterministic 產生。
- config 改變且會影響 chunk 結果時，`chunking_config_id` 應改變。

`chunk_set_id`：
- 代表同一份文件內容用同一個 chunking config 產生的一批 chunks。
- 應由 `document_id + document_hash + chunking_config_id` deterministic 產生。
- 同樣的 `document_id + document_hash + chunking_config_id` 必須產生同樣的 `chunk_set_id`。
- 不同的 `document_hash` 或 `chunking_config_id` 必須產生不同的 `chunk_set_id`。

`chunk_id`：
- 代表 chunk set 內的單一 chunk。
- 應由 `chunk_set_id + chunk_index` deterministic 產生。
- 同樣的 `chunk_set_id + chunk_index` 必須產生同樣的 `chunk_id`。
- 同一個 chunk set 內不同 `chunk_index` 必須產生不同的 `chunk_id`。

# 約束
- `chunk_set.document_id` 必須能對應到來源 `document.document_id`。
- `chunk_set.document_hash` 必須能對應到來源 `document.document_hash`。
- `chunk_set.chunking_config_id` 必須能識別產生該批 chunks 的 chunking config。
- `chunk_set.document_type` 必須是允許的 document type 值。
- 每個 chunk 必須屬於一個 chunk set。
- 同一個 chunk set 內的 `chunk_index` 必須唯一且可排序。
- `chunk.content` 應等於來源 parsed document `content[start_char:end_char]`。
- Doc 相關欄位應放在 chunk set，不應在每個 chunk 重複。
- `title`、`labels`、`document_type` 是 chunk set 上的輕量 debug/search/display 欄位；其他 document metadata 應透過 document 反查。

# 驗收檢查
- 給定一個 document 與 chunking config，可以產出一個 schema 合法的 chunk set。
- 給定一個 chunk set，可以產出一組 schema 合法且有序的 chunks。
- 每個 chunk 都能透過 `chunk_set_id` 追溯到 chunk set。
- 每個 chunk 都能透過 chunk set 追溯到 `document_id + document_hash`。
- 每個 chunk 都保留 `start_char` 與 `end_char`，可回到來源 document content range。
- 文件內容或 chunking config 改變時，可以判斷既有 chunk set 是否需要重建。
- 每個 chunk 都能透過 `chunk_index` 還原 chunk set 內順序。
- 同樣的 `document_id + document_hash + chunking_config_id` 會產生同樣的 `chunk_set_id`。
- 同樣的 `chunk_set_id + chunk_index` 會產生同樣的 `chunk_id`。

# 開放問題
- 是否需要在未來加入 token offset？
- Storage / ingest document schema 定案後，需同步本 spec 的 document 欄位語意與轉換責任。
