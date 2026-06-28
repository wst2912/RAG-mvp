# 摘要
- Embedding 是 RAG 系統的 capability module，負責將 chunks 或 query 轉為 dense vectors 與 lexical sparse weights。
- Embedding 對外提供可被 indexing 與 retrieval workflow 持有並重用的 `Embedder`。
- Indexing 可在 batch job 生命週期內建立 embedder，處理完指定文件後結束。
- Retrieval 應在長期存在的 process 內持有 embedder，避免每次 query 重新載入模型。
- MVP 產生 dense embeddings 與 lexical sparse weights，不產生 ColBERT vectors。
- MVP 預設 provider 為 `flag_embedding`，模型為 `BAAI/bge-m3`。
- Embedding 不負責 parsing、chunking、storage、vector DB search、ranking 或 LLM 回答。
- 模型 API 差異由 providers 封裝；indexing/retrieval 不直接呼叫外部模型 API。

# 目的
定義 embedding 模組的能力邊界與分層。這一層只描述 embedding 應提供什麼穩定 contract、如何被 workflow 使用，以及哪些責任留給 schema、embedder 與 providers；不描述 storage schema、vector DB 實作、retrieval ranking 或模型內部演算法。

# 使用情境
Embedding 模組支援兩種主要使用情境：

- Indexing workflow 將 chunking 產出的 chunks 轉成可存入 dense vector index 與 sparse lexical index 的 document embeddings。
- Retrieval workflow 將使用者 query 轉成 query embedding，再交給 storage/retrieval 執行搜尋。

兩種情境應使用相同 embedding config 與相容 provider，確保 query embedding 可以與 indexed chunk embeddings 比對。

# 子規格
- `schema/Spec.md`：定義 embedding config、document embedding 與 query embedding 的資料 contract。
- `embedder/Spec.md`：定義對 indexing/retrieval 穩定暴露的 embedder API。
- `providers/Spec.md`：定義 provider adapter 的共同 contract。
- `providers/flag_embedding/Spec.md`：定義 MVP 使用的 `FlagEmbedding` / `BAAI/bge-m3` provider。

# 預期行為
- 根據已解析且通過 validation 的 embedding config 建立 embedder。
- Embedder 應持有 provider，使同一生命週期內的多次 embedding 呼叫可重用已載入模型。
- `embed_docs` 接收 chunk objects，使用 chunk `content` 產生 dense vector 與 lexical weights，並將結果綁回 `chunk_id`、`chunk_set_id` 與 `chunk_index`。
- `embed_query` 接收 query text，產生 query dense vector 與 query lexical weights。
- Provider 封裝外部模型 library/API 的載入與呼叫細節。
- 輸出順序應與輸入 chunks 順序一致。

# 邊界
Embedding 負責：
- 定義 embedding config 與 embedding result contract。
- 封裝模型 provider 的 API 差異。
- 載入可被 caller 持有的 embedder。
- 將 chunks 或 query text 轉為 dense vectors 與 lexical sparse weights。
- 保留 document embeddings 與 chunk identity 的對應關係。

Embedding 不負責：
- 解析 raw files。
- 將 parsed document 切成 chunks。
- 產生或修改 `chunk_id`、`chunk_set_id`。
- 儲存 chunks、chunk sets 或 embeddings。
- 建立 vector DB collection/index。
- 執行 vector search、keyword search、hybrid search 或 ranking。
- 管理 server process、CLI lifecycle 或 background job lifecycle。
- 呼叫 LLM 產生最終回答。

# 依賴
- 上游 chunking layer 產出的 chunk objects。
- Caller 提供的 parsed embedding config object。
- Provider 所需的外部模型套件與模型權重。

# 生命週期
- Embedding module 不定義獨立 daemon 或 server。
- `Embedder.load(config)` 應明確建立持有 provider/model 的 embedder object。
- Caller 負責 embedder 的生命週期。
- Indexing job 可以短期存在：啟動、載入 embedder、處理指定文件、寫入 storage、結束。
- Retrieval server 或 worker 應長期存在：啟動時載入 embedder，後續 query 重用 embedder。

# MVP 決策
- 支援 dense vector output。
- 支援 lexical sparse weights output。
- 預設 provider 是 `flag_embedding`。
- 預設模型是 `BAAI/bge-m3`。
- 不支援 ColBERT / multi-vector output。
- 不支援多 provider 同時載入。
- 不支援 embedding cache。
- 不支援跨文件版本或跨 chunk set 的 content-level embedding deduplication。
- 不提供獨立 tokenizer API；tokenization 是 provider/model encoding 的內部步驟。
- 不產生獨立 `embedding_id`；dense vector 與 sparse lexical record MVP 可使用 `chunk_id` 作為 record id。
- 使用 `embedding_config_id` 表示會影響 embedding output 與相容性的 config identity。
- MVP config 預設值為 `batch_size=12`、`max_length=8192`、`use_fp16=true`、`normalize=false`。

# 驗收檢查
- Caller 可以用合法 config 建立 embedder。
- Embedder 可以將 chunk list 轉成 document embedding records。
- 每個 document embedding 都保留 `chunk_id`、`chunk_set_id` 與 `chunk_index`。
- Embedder 可以將 query string 轉成 query embedding。
- Document/query embeddings 都包含 dense vector 與 lexical weights。
- Document/query embeddings 都包含 `embedding_config_id`，供 storage/retrieval 判斷相容性。
- Indexing/retrieval 不需要知道 provider 的外部 library 呼叫方式。
- 更換 provider 或模型時，應優先只修改 embedding config 與 provider 實作，不改 indexing/retrieval workflow contract。
