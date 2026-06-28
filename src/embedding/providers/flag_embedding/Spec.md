# 摘要
- `flag_embedding` 是 MVP embedding provider。
- Provider 使用 `FlagEmbedding` library。
- MVP 模型為 `BAAI/bge-m3`。
- Provider 負責載入 `BGEM3FlagModel`。
- Provider 使用模型 encode API 產生 dense vectors 與 lexical sparse weights。
- MVP 取 `dense_vecs` 與 `lexical_weights`，不產生 `colbert_vecs`。
- Provider 不知道 chunks、chunk sets、storage 或 retrieval ranking。

# 目的
定義 MVP provider 如何把 `BAAI/bge-m3` 的 library-specific API 封裝成 embedding provider contract。這一層描述模型 API adapter 的 expected behavior，不描述 indexing/retrieval workflow 或 vector DB storage。

# Model API
概念呼叫方式：

```python
from FlagEmbedding import BGEM3FlagModel

model = BGEM3FlagModel("BAAI/bge-m3", use_fp16=config.use_fp16)

output = model.encode(
    texts,
    batch_size=config.batch_size,
    max_length=config.max_length,
    return_dense=True,
    return_sparse=True,
    return_colbert_vecs=False,
)

dense_vectors = output["dense_vecs"]
lexical_weights = output["lexical_weights"]
```

Provider 應將 `dense_vectors` 與 `lexical_weights` 轉為 schema 可使用的 embedding output list。

# Config Mapping
| EmbeddingConfig 欄位 | Provider 使用方式 |
|---|---|
| `model_name` | 傳給 `BGEM3FlagModel`。MVP 預設 `BAAI/bge-m3`。 |
| `batch_size` | 傳給 `model.encode`。 |
| `max_length` | 傳給 `model.encode`。 |
| `use_fp16` | 傳給 `BGEM3FlagModel`。 |
| `normalize` | 是否由 provider 或後處理套用 L2 normalization。MVP 預設 `false`。 |

# Encoding Behavior
- `encode_docs(texts)` 應產生每個 document/chunk text 的 dense vector 與 lexical weights。
- `encode_query(query)` 應產生 query 的 dense vector 與 lexical weights。
- MVP 可讓 docs 與 query 共用同一個底層 encode 呼叫。
- 如果未來模型需要 document/query prefix 或不同 encode mode，應在 provider 內處理，不改 embedder public API。
- Output vector dimension 預期為 `1024`，但實作應以 provider/model metadata 或實際 vector 長度驗證。
- `lexical_weights` 應依 `FlagEmbedding` output 保留 token id 到 weight 的 mapping。
- Provider 不應依賴 `FlagEmbedding` 的 silent truncation 行為。
- 若 document/chunk text 或 query 超過 `config.max_length`，provider 應拒絕該 input，而不是產生不完整 embedding。

# 不納入 MVP
- `return_colbert_vecs=True` 產生的 `colbert_vecs`。
- Hybrid retrieval score 計算。
- Sparse vector index。
- ColBERT / multi-vector retrieval。

# 邊界
`flag_embedding` provider 負責：
- 載入 `BGEM3FlagModel`。
- 呼叫 `model.encode`。
- 取出 `dense_vecs` 與 `lexical_weights`。
- 將 provider-specific output 轉成 dense vector 與 lexical weights representation。
- 回報 provider/model/dimension metadata。

`flag_embedding` provider 不負責：
- 抽取 chunk content。
- 包裝 `DocumentEmbedding` 或 `QueryEmbedding`。
- 決定 vector DB key。
- 儲存 vectors。
- 處理 retrieval ranking。

# 驗收檢查
- Provider 可以使用 `BAAI/bge-m3` config 載入模型。
- Provider 可以 encode 多筆 document texts。
- Provider 可以 encode 單筆 query text。
- Provider output vector 數量與 input text 數量一致。
- Provider 回傳 dense vectors 與 lexical weights 給 embedder。

# 開放問題
- 是否需要顯式 query/document prefix。
- 模型下載與本地 cache 路徑是否由 provider config 暴露。
