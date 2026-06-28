# 摘要
- Providers 是 embedding module 內部的模型 API adapters。
- Provider 封裝不同模型、library 或遠端服務的載入與 encode 呼叫差異。
- Embedder 使用 provider；indexing/retrieval 不直接使用 provider。
- Provider 接收 text inputs，回傳 dense vectors 與 lexical sparse weights。
- Provider 不知道 chunk identity、chunk set metadata、storage 或 retrieval ranking。
- MVP 只有 `flag_embedding` provider。
- Provider 應透過 registry 註冊，讓 embedder 不需要 hard-code provider branching。
- Provider 可提供 startup smoke test，在 workflow 正式執行前驗證模型/API 可用。

# 目的
定義所有 embedding providers 必須滿足的共同 contract，讓 `Embedder` 可以在不改公開 API 的情況下切換底層模型實作。

# Provider Contract
概念入口：

```python
provider = Provider.load(config)

provider.validate_ready()

doc_outputs = provider.encode_docs(texts)
query_output = provider.encode_query(query)
```

規則：
- `config` 是已解析的 `EmbeddingConfig` object。
- `encode_docs(texts)` 接收 text list，回傳 embedding output list。
- `encode_query(query)` 接收單一 query string，回傳單一 embedding output。
- `encode_docs` output order 必須與 input order 一致。
- Provider 必須能提供 `provider`、`model_name` 與 `dimension` metadata 給 embedder 包裝 result。
- Provider 可以在內部共用同一個 lower-level encode 方法。
- 每個 embedding output 必須包含 dense vector 與 lexical sparse weights。
- `validate_ready()` 是 startup-time smoke test，用於確認 provider/model/API 可以正常 encode 短文字。
- `validate_ready()` 不應在每次 `encode_docs` 或 `encode_query` 時自動執行。
- Provider 不應 silent truncate inputs。
- 若任一 input 超過 `config.max_length`，provider 應在 encode 前或 encode 時以 tokenizer-accurate 檢查拒絕，並提供可讀錯誤訊息。
- Indexing/retrieval workflow 可做更早的粗略檢查，但 provider 負責最終 token length validation。

# 邊界
Provider 負責：
- 載入 tokenizer/model/client。
- 封裝外部模型 API。
- 套用 provider 支援的 batch size、max length、fp16、normalize 等設定。
- 使用 provider/tokenizer 檢查 input token length。
- 將 provider-specific output 轉成 dense vector 與 lexical weights representation。

Provider 不負責：
- 建立 `DocumentEmbedding` 或 `QueryEmbedding` records。
- 讀取 chunk objects。
- 保存 chunk metadata。
- 讀取 config source。
- 儲存 vectors。
- 執行 vector search。

# Provider Selection
Embedder 根據 `EmbeddingConfig.provider` 從 provider registry 選擇 provider。

概念 registry：

```python
PROVIDER_REGISTRY = {
    "flag_embedding": FlagEmbeddingProvider,
}
```

規則：
- Provider registry 是 provider name 到 provider class/factory 的映射。
- Embedder 應透過 registry 建立 provider，不應散落 hard-coded branching。
- 新增 provider 時，應新增 provider implementation 並更新 registry。
- Registry key 必須與 `EmbeddingConfig.provider` 可接受值一致。
- Registry 不保存 provider runtime instance；provider instance 由 `Embedder.load(config)` 建立並持有。

MVP 支援：

| provider | 說明 |
|---|---|
| `flag_embedding` | 使用 `FlagEmbedding` library 與 `BAAI/bge-m3`。 |

未來可新增：
- `sentence_transformers`
- `remote_api`
- 其他 local model provider

# 驗收檢查
- Provider 可以從 config 載入。
- Embedder 可以透過 registry 找到 `EmbeddingConfig.provider` 對應的 provider。
- Provider 可以在 workflow 正式處理資料前執行 startup smoke test。
- Provider 可以將 text list 轉為 embedding output list。
- Provider 可以將 query string 轉為 embedding output。
- Provider output 不暴露 provider-specific raw result shape 給 embedder 之外的上層 workflow。
- 新增 provider 不應要求修改 indexing/retrieval workflow contract。
- 新增 provider 時，除 provider implementation 與 registry 外，不應要求修改 embedder 主流程。

# 開放問題
- Provider error 是否需要 typed error；MVP 可先直接拋出 exception，並依賴 startup smoke test 盡早暴露設定或 API 問題。
