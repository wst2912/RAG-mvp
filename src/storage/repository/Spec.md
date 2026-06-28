# 摘要
- Repository 是 storage 對 indexing/retrieval workflow 暴露的穩定 API。
- Repository 包含 record write/read APIs 與單一 `search_index` entrypoint。
- Repository 使用 `schema/Spec.md` 定義的 records、request 與 candidates。
- Repository 不暴露 backend vendor、DB table、collection 或 file layout。
- Write APIs 應支援 idempotent writes，讓 indexing workflow 可安全重跑。
- Record lookup/search 採 type-specific APIs。
- `search_index` 的詳細語意由 `../indexes/Spec.md` 定義。

# 目的
定義 storage module 對上層 workflow 的 callable contract。這一層描述 indexing/retrieval 可以呼叫哪些 repository operations、輸入輸出形狀、idempotency 與 conflict expectations；不描述具體 backend、transaction implementation 或 index algorithm。

# 入口
概念入口：

```python
repository = StorageRepository.open(config)
```

`config` 是 storage backend/config object；具體欄位由 backend specs 定義。Repository public methods 不應要求 workflow 知道 backend 的實體 DB/index 細節。

# Write APIs
MVP write APIs：

```python
repository.save_document(document)
repository.save_chunk_set(chunk_set)
repository.save_chunks(chunks)
repository.save_embeddings(embeddings)
```

Input contract：
- `document` 符合 `StoredDocument`。
- `chunk_set` 符合 `StoredChunkSet`。
- `chunks` 是 `StoredChunk` list。
- `embeddings` 是 `StoredEmbedding` list。

規則：
- `save_chunks` 與 `save_embeddings` 應支援 batch input。
- 空 `chunks` list 應為 no-op。
- 空 `embeddings` list 應為 no-op。
- Write API 不負責呼叫 parsing、chunking 或 embedding。
- Write API 不負責決定何時刪除舊版本；delete/reindex policy 另行定義。

# Read APIs
MVP read APIs：

```python
repository.get_document(document_id, document_hash)
repository.get_chunk_set(chunk_set_id)
repository.get_chunks(chunk_ids)
repository.list_chunk_sets(document_id, document_hash=None)
repository.get_embeddings(chunk_ids, embedding_config_id)
```

規則：
- Read API 找不到資料時，必須明確表達 not found；整體 error code/message 格式尚未定案。
- `get_chunks(chunk_ids)` 不要求依 input order 回傳；需要特定順序時由 caller 依 `chunk_id` 或 ranking 結果重排。
- `list_chunk_sets(document_id, document_hash=None)` 用於從文件追溯 chunk sets。
- `get_embeddings(chunk_ids, embedding_config_id)` 用於 debug、validation 或 hydration，不取代 index search。
- Record lookup 不做 vector/sparse similarity search。

# Index Search API
Repository 對 retrieval 暴露單一 index search entrypoint：

```python
candidates = repository.search_index(request)
```

Input：
- `request` 符合 `IndexSearchRequest`。

Output：
- `candidates` 是 `IndexCandidate` list。

規則：
- `search_index` 是 per-query operation。
- `search_index` 不做 final top-k ranking。
- Dense/sparse search、scope、candidate score source 與 metadata filters 的語意由 `../indexes/Spec.md` 定義。

# Idempotency
Repository write APIs 應支援 idempotent writes。

Idempotency keys：
- Document：`(document_id, document_hash)`
- Chunk set：`chunk_set_id`
- Chunk：`chunk_id`
- Embedding：`(embedding_config_id, chunk_id)`

規則：
- 相同 idempotency key 與相同 payload 重複寫入應成功且不產生重複 records。
- 相同 idempotency key 但 payload 不一致表示資料不一致，應視為 bug 或 storage corruption symptom。
- MVP 應 fail fast 並回傳可讀錯誤；不應 silent overwrite。

# Ordering
- `get_chunks(chunk_ids)` 不要求依 input order 回傳。
- Repository 應保留每筆 chunk 的 `chunk_id`，讓 caller 可自行對齊 input ids、candidate order 或 ranking result。
- `save_chunks(chunks)` 不應依輸入順序推導 chunk identity；identity 由 chunk schema 提供。
- `search_index(request)` 的 candidate order 可依 candidate score 排序，但 final ranking 由 retrieval/ranking 決定。

# 邊界
Repository 負責：
- 對 workflow 提供穩定 storage API。
- 保存與查回 storage schema records。
- 執行 index search entrypoint。
- 套用 idempotency expectations。

Repository 不負責：
- 解析 source。
- 產生 chunks。
- 產生 embeddings。
- 實作 backend-specific storage。
- 定義 dense/sparse index algorithm。
- 定義 final ranking。
- 管理 indexing/retrieval lifecycle。

# 驗收檢查
- Indexing workflow 可以透過 repository 保存 document、chunk set、chunks 與 embeddings。
- Retrieval workflow 可以透過 repository 執行 `search_index`。
- Retrieval workflow 可以用 candidates 的 `chunk_id` 查回 chunks 與 chunk set/document metadata。
- 重複寫入相同 records 不會產生 duplicate records。
- Workflow 不需要知道 backend vendor 或 index physical layout。

# 開放問題
- Not found 的統一 error code/message 或 result shape。
- Document update/reindex API：指定參數後應處理舊版本共存、取代、停用或刪除策略。
- Transaction boundary：保存 chunk set、chunks、embeddings 是否需要 atomic batch transaction；此決策可能受 DB/backend 能力影響。
