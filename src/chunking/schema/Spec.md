# 摘要
- 本 spec 定義 chunking 層使用的 document、chunk set 與 chunk schema。
- Document schema 代表已解析完成、可交給 chunking 的文件內容版本。
- Document schema 是 chunking-facing input contract，未來需與 storage / ingest schema 同步。
- Chunk set schema 代表某個 document hash 經某個 chunking config 產生的一批 chunks。
- Chunk schema 代表 chunk set 內單一可檢索文字片段。
- 文件來源、hash、type、title、labels 與 chunking config 放在 chunk set，避免每個 chunk 重複。
- Chunk 只保留自身識別、所屬 chunk set、順序與內容。
- 本 spec 不定義 parsing、embedding、儲存或搜尋 schema。

# 目的
定義 chunking contract 所需的資料形狀，讓上游 parser、chunking implementation 與下游 embedding/indexing 能用一致欄位交換資料。

# Document Schema

| 欄位 | 型別 | 必填 | 說明 |
|---|---|---:|---|
| `document_id` | string | 是 | 文件穩定識別碼。相同文件更新後仍應可被追蹤。 |
| `document_hash` | string | 是 | 文件內容 hash。與 `document_id` 一起定義文件內容版本。 |
| `content` | string | 是 | 已解析完成、可供 chunking 使用的完整文字內容。 |
| `document_type` | string | 是 | 文件類型，用於選擇 chunking config 或 split priority。 |
| `metadata` | object | 是 | 文件層 metadata。 |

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
- Doc 相關欄位應放在 chunk set，不應在每個 chunk 重複。
- `title`、`labels`、`document_type` 是 chunk set 上的輕量 debug/search/display 欄位；其他 document metadata 應透過 document 反查。

# 驗收檢查
- 給定一個 document 與 chunking config，可以產出一個 schema 合法的 chunk set。
- 給定一個 chunk set，可以產出一組 schema 合法且有序的 chunks。
- 每個 chunk 都能透過 `chunk_set_id` 追溯到 chunk set。
- 每個 chunk 都能透過 chunk set 追溯到 `document_id + document_hash`。
- 文件內容或 chunking config 改變時，可以判斷既有 chunk set 是否需要重建。
- 每個 chunk 都能透過 `chunk_index` 還原 chunk set 內順序。
- 同樣的 `document_id + document_hash + chunking_config_id` 會產生同樣的 `chunk_set_id`。
- 同樣的 `chunk_set_id + chunk_index` 會產生同樣的 `chunk_id`。

# 開放問題
- 是否需要在未來加入 character offset 或 token offset？
- Storage / ingest document schema 定案後，需同步本 spec 的 document 欄位語意與轉換責任。
