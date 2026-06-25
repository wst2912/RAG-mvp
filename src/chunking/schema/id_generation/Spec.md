# 摘要
- ID generation 定義 chunking schema 產物的 deterministic ID 生成。
- ID generation 可被 orchestrator 呼叫。
- ID generation 不定義或產生 `document_id` 與 `document_hash`。
- ID generation 產生 `chunk_set_id` 與 `chunk_id`。

# 入口
概念入口：

```python
chunk_set_id = generate_chunk_set_id(
    document_id=document_id,
    document_hash=document_hash,
    chunking_config_id=chunking_config_id,
)

chunk_id = generate_chunk_id(
    chunk_set_id=chunk_set_id,
    chunk_index=chunk_index,
)
```

# 規則
- 相同 `document_id + document_hash + chunking_config_id` 必須產生相同 `chunk_set_id`。
- 不同 `document_hash` 或 `chunking_config_id` 必須產生不同 `chunk_set_id`。
- 相同 `chunk_set_id + chunk_index` 必須產生相同 `chunk_id`。
- 同一個 chunk set 內不同 `chunk_index` 必須產生不同 `chunk_id`。
- 具體 hash 演算法與 ID 字串格式由實作決定，但必須穩定。

# 不負責
- 不產生 document identity。
- 不計算 document hash。
- 不建立 chunk set 或 chunks。
- 不讀取或驗證 chunking config body。
