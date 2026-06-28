# 摘要
- Schema 定義 embedding 模組的 config 與輸出資料形狀。
- `EmbeddingConfig` 描述 provider、模型與可調 embedding 策略。
- Config 不保存模型 API 呼叫邏輯；呼叫邏輯由 providers 實作。
- `DocumentEmbedding` 對應一個 chunk 的 dense vector 與 lexical sparse weights。
- `QueryEmbedding` 對應一個 query 的 dense vector 與 lexical sparse weights。
- Document embedding 沿用 chunking 給的 `chunk_id`、`chunk_set_id` 與 `chunk_index`。
- MVP 不定義獨立 `embedding_id`。
- 本 spec 不定義 storage schema 或 vector DB collection schema。

# 目的
定義 embedding 模組內部與下游 workflow 可依賴的資料 contract。這一層描述欄位語意、必要追溯資訊與基本約束，不描述外部模型 library 的呼叫方式或儲存實作。

# Embedding Config
`EmbeddingConfig` 是已解析且通過 validation 的 config object，不是檔案 path。Config source loading 由 caller/workflow 負責。

MVP 欄位：

| 欄位 | 型別 | 必填 | 說明 |
|---|---|---:|---|
| `embedding_config_id` | string | 否 | 代表會影響 embedding output 的 config identity；可由 canonical config deterministic 產生。 |
| `provider` | string | 否 | Provider 名稱。MVP 預設 `flag_embedding`。 |
| `model_name` | string | 否 | 模型名稱。MVP 預設 `BAAI/bge-m3`。 |
| `batch_size` | integer | 否 | Provider 一次 encode 的 text/chunk 數量。MVP 預設 `12`。 |
| `max_length` | integer | 否 | Tokenization/model input 最大長度。MVP 預設 `8192`。 |
| `use_fp16` | boolean | 否 | Provider 是否以 fp16 載入或推論。MVP 預設 `true`。 |
| `normalize` | boolean | 否 | 是否 L2 normalize dense vectors。MVP 預設 `false`。 |

Config 規則：
- `provider` 必須是 embedding 模組支援的 provider。
- `model_name` 必須是該 provider 支援或可載入的模型。
- `batch_size` 計算單位是 text inputs/chunks，不是 documents 或 chunk sets。
- `batch_size` 不應改變 embedding 語意；它是效能與資源使用設定。
- `max_length`、`use_fp16`、`normalize` 會影響或可能影響 output，應納入 config identity。
- `normalize=false` 表示保留 provider 原始 dense vector；retrieval/storage 可選擇 dot product 或 cosine metric。
- `normalize=true` 表示 document/query dense vectors 都先做 L2 normalization；此時 dot product 與 cosine similarity 等價。
- `use_fp16=true` 是 `flag_embedding` MVP 的建議預設；若執行環境不支援，caller 可改為 `false`，provider startup smoke test 應盡早暴露不相容問題。
- Config 不應包含 method names、result keys 或任意程式呼叫規則。

# Embedding Config ID
`embedding_config_id` 代表一組會影響 embedding output 與相容性的 config。

規則：
- 相同 canonical embedding config 必須得到相同 `embedding_config_id`。
- 會改變 dense vector 或 lexical weights 的設定改變時，`embedding_config_id` 必須改變。
- `provider`、`model_name`、`max_length`、`use_fp16`、`normalize` 與 output capabilities 應納入 identity。
- `batch_size` 不應納入 identity，因為它只描述一次 encode 的 text 數量。
- 具體 hash 演算法與 ID 字串格式由實作決定，但必須穩定。
- 若 caller 提供人工維護的 `embedding_config_id`，它仍必須符合上述語意。
- Storage/retrieval 可使用 `embedding_config_id` 判斷 query embedding 是否與 indexed document embeddings 相容。

# Reuse Identity
MVP 不在 embedding record 內加入 `content_hash`。

原因：
- Chunking schema 的 `chunk_id` 已由 `chunk_set_id + chunk_index` deterministic 產生。
- `chunk_set_id` 已代表 `document_id + document_hash + chunking_config_id`。
- 文件內容版本或 chunking config 改變時，`chunk_set_id` 與 `chunk_id` 應改變。
- 因此 `(chunk_id, embedding_config_id)` 足以識別一筆 embedding 是否可被安全重用。
- Storage 可用 `(chunk_id, embedding_config_id)` 避免重複寫入或誤用不相容 embeddings。

MVP 不做跨文件版本、跨文件或跨 chunk set 的 content-level embedding deduplication。

# Document Embedding
`DocumentEmbedding` 代表一個 chunk 的 embedding representation。MVP representation 包含 dense vector 與 lexical sparse weights。

| 欄位 | 型別 | 必填 | 說明 |
|---|---|---:|---|
| `chunk_id` | string | 是 | 來源 chunk 的穩定識別碼。 |
| `chunk_set_id` | string | 是 | 來源 chunk set 識別碼。 |
| `chunk_index` | integer | 是 | chunk 在 chunk set 中的順序。 |
| `embedding_config_id` | string | 是 | 產生此 embedding 的 config identity。 |
| `dense_vector` | array[number] | 是 | Dense embedding vector。 |
| `lexical_weights` | object | 是 | Sparse lexical weights，key 為 provider/tokenizer token id，value 為 token weight。 |
| `model_name` | string | 是 | 產生 vector 的模型名稱。 |
| `provider` | string | 是 | 產生 vector 的 provider 名稱。 |
| `dimension` | integer | 是 | Dense vector 維度。 |

規則：
- `chunk_id`、`chunk_set_id` 與 `chunk_index` 必須來自 input chunk。
- Embedding 不重新產生或修改 chunk identity。
- `dense_vector` 長度必須等於 `dimension`。
- `lexical_weights` 應只包含非零或 provider 回傳的有效 token weights。
- 同一 token 在同一 chunk 內若有多個位置權重，provider 應依模型規則聚合成單一 token weight。
- 同一次 `embed_docs` 的輸出順序必須對應輸入 chunks 順序。

# Query Embedding
`QueryEmbedding` 代表 query text 的 embedding representation。MVP representation 包含 dense vector 與 lexical sparse weights。

| 欄位 | 型別 | 必填 | 說明 |
|---|---|---:|---|
| `query` | string | 是 | 原始 query text。 |
| `embedding_config_id` | string | 是 | 產生此 embedding 的 config identity。 |
| `dense_vector` | array[number] | 是 | Dense embedding vector。 |
| `lexical_weights` | object | 是 | Sparse lexical weights，key 為 provider/tokenizer token id，value 為 token weight。 |
| `model_name` | string | 是 | 產生 vector 的模型名稱。 |
| `provider` | string | 是 | 產生 vector 的 provider 名稱。 |
| `dimension` | integer | 是 | Dense vector 維度。 |

規則：
- `dense_vector` 長度必須等於 `dimension`。
- `lexical_weights` 應只包含非零或 provider 回傳的有效 token weights。
- Query embedding 必須使用與 indexed document embeddings 相容的 provider/config。

# Lexical Weights
Lexical weights 是 sparse representation，不是 BM25 corpus statistics。

概念形狀：

```text
{
  token_id: weight,
  ...
}
```

規則：
- `token_id` 由 provider/tokenizer 定義。
- `weight` 是非負數。
- Document lexical weights 應在 indexing time 產生並交給 storage/sparse index 保存。
- Query lexical weights 應在 query time 產生並交給 retrieval 使用。
- Sparse scoring、inverted index、score normalization 與 dense/sparse hybrid merge 由 storage/retrieval/ranking specs 定義。

# 邊界
Schema 負責：
- 定義 embedding config 與 result 欄位。
- 定義欄位來源與基本約束。
- 保留 chunk identity 到 vector 的對應。

Schema 不負責：
- 讀取 config file、env、CLI args 或 DB。
- 載入模型。
- 呼叫 tokenizer 或 model。
- 定義 vector DB record id、collection 名稱或 index schema。
- 定義 retrieval scoring。

# 驗收檢查
- 合法 config 可以被 embedding module 用來建立 embedder。
- Document embedding 可透過 `chunk_id` 找回來源 chunk。
- Document embedding 可透過 `chunk_set_id` join 回 chunk set/document metadata。
- Document/query embeddings 可透過 `embedding_config_id` 判斷彼此是否相容。
- Query embedding 可以交給 retrieval dense vector search 與 sparse lexical search 使用。
- Schema 不要求 caller 知道 provider-specific output shape。
