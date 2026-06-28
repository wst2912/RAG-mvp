# 摘要
- Embedder 是 embedding 模組對 indexing/retrieval 暴露的穩定 API。
- Embedder 根據 `EmbeddingConfig` 建立並持有 provider。
- Embedder 提供 `embed_docs` 與 `embed_query` 兩個公開能力。
- `embed_docs` 接收 chunks，不接收 chunk set。
- `embed_docs` 將 chunk content 交給 provider encode，再包成 document embedding records。
- `embed_query` 將 query text 交給 provider encode，再包成 query embedding。
- Embedder 不直接呼叫 provider 以外的外部模型 API。
- Embedder 不管理 process/server/job lifecycle。

# 目的
定義 embedding module 對上層 workflow 的穩定使用方式。這一層負責將系統內的 chunk/query contract 轉接到 provider text encoding contract，並將 provider outputs 包回 schema 定義的輸出。

# 入口
概念入口：

```python
embedder = Embedder.load(config)

doc_embeddings = embedder.embed_docs(chunks)
query_embedding = embedder.embed_query(query)
```

`config` 必須是已解析且通過 validation 的 `EmbeddingConfig` object，不是檔案 path。

# Flow
`Embedder.load(config)`：
1. 驗證 config 的 provider 是否受支援。
2. 從 provider registry 找到對應 provider class/factory。
3. 根據 config 建立 provider。
4. 視 workflow 需要執行 provider startup smoke test。
5. 回傳持有 provider 與 config metadata 的 embedder。

`embed_docs(chunks)`：
1. 接收 chunk objects。
2. 依輸入順序抽取 `chunk.content` 成 text list。
3. 呼叫 provider encode document texts。
4. 將 provider outputs 與原 chunks 的 `chunk_id`、`chunk_set_id`、`chunk_index` 對齊。
5. 將 embedder 持有的 `embedding_config_id` 寫入每個 result。
6. 回傳 `DocumentEmbedding` list。

`embed_query(query)`：
1. 接收 query string。
2. 呼叫 provider encode query text。
3. 將 embedder 持有的 `embedding_config_id` 寫入 result。
4. 回傳 `QueryEmbedding`。

# Input Contract
`embed_docs` 需要的 chunk 欄位：

| 欄位 | 型別 | 必填 | 說明 |
|---|---|---:|---|
| `chunk_id` | string | 是 | 來源 chunk identity。 |
| `chunk_set_id` | string | 是 | 所屬 chunk set identity。 |
| `chunk_index` | integer | 是 | chunk 順序。 |
| `content` | string | 是 | 送入模型的文字。 |

Embedder 不需要 chunk set object。Chunk set metadata 應由 storage 保存，retrieval/debug 可透過 `chunk_set_id` join。

# Empty Input Policy
- 空 chunk list 應回傳空 `DocumentEmbedding` list。
- 空字串或 whitespace-only chunk content 不應進入 embedding，也不可進入 storage/vector/sparse index。
- Indexing workflow 或 CLI entrypoint 應在最外層先過濾或阻擋空 chunk content；未來可在該層輸出 log 或 machine-readable skip summary。
- Embedder 仍應防守性拒絕空 chunk content，避免上游漏檢造成無意義 embedding。
- 空字串或 whitespace-only query 應視為 invalid input。
- Retrieval workflow 或 CLI entrypoint 應在最外層先阻擋空 query。
- MVP 暫不為空 query/chunk 定義專用 typed error；應回傳或拋出可讀的相關錯誤訊息。

# Provider Usage
- Embedder 應透過 provider contract encode texts。
- Embedder 應透過 provider registry 選擇 provider。
- Provider 對外部 library 的差異應對 embedder 隱藏。
- Embedder 可以區分 doc/query mode 呼叫 provider，讓 provider 支援模型需要的 document/query encoding 差異。
- MVP provider 可共用同一底層 model encode。

# 邊界
Embedder 負責：
- 建立 provider。
- 對 indexing/retrieval 提供穩定 API。
- 抽取 chunk content。
- 將 provider outputs 包裝成 schema result。
- 保證輸出順序與輸入順序對應。

Embedder 不負責：
- 讀取 config source。
- 管理 CLI、server 或 worker lifecycle。
- 儲存 embeddings。
- 建立 vector DB id 或 collection。
- 執行 vector search 或 ranking。
- 實作 provider-specific model calls。

# 驗收檢查
- `Embedder.load(config)` 可以建立支援 provider 的 embedder。
- `embed_docs` 回傳筆數必須等於 input chunks 筆數。
- 每個 document embedding 必須保留對應 input chunk 的 identity 欄位。
- 每個 document/query embedding 必須包含 `embedding_config_id`。
- `embed_query` 回傳一個 query embedding。
- Caller 不需要直接 import 或呼叫 `FlagEmbedding`。

# 開放問題
- 空 chunk 被 workflow 過濾時，log 與 machine-readable skip summary 的格式。
