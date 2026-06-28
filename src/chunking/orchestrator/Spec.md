# 摘要
- Orchestrator 是 chunking 模組的組裝入口。
- Orchestrator 接收 document 與已解析的 chunking config object。
- Chunking config 應使用 Pydantic model 表達 default 與 validation。
- Orchestrator 呼叫 `RuleSetResolver` 與 `SplitPipeline`。
- Orchestrator 將 span descriptors 組裝成 schema 定義的 chunk set 與 chunks。
- Orchestrator 不負責 split rules、embedding、storage 或 retrieval。

# 入口
概念入口：

```python
chunk_set, chunks = ChunkingOrchestrator(config=config).run(document)
```

`config` 必須是已解析且通過 validation 的 Pydantic config object，不是檔案 path。

# Flow
1. 接收 document 與 resolved config。
2. 使用 document type 透過 `split/split_rules/Spec.md` 的 `RuleSetResolver` 取得 rule set。
3. 建立 `SplitPipeline(config=config, rule_set=rule_set)`。
4. 執行 pipeline 取得 ordered span descriptors。
5. 依 `schema/Spec.md` 與 ID generator 建立 chunk set。
6. 依 span descriptors 從 document content slice 出 chunk content。
7. 依 `schema/Spec.md` 與 ID generator 建立 chunks。
8. 依 `chunk_index` 升序回傳 chunk set 與 chunks。

# Schema Mapping
- Chunk set 的 `document_id`、`document_hash`、`document_type` 來自 document。
- Chunk set 的 `chunking_config_id` 來自 resolved config object；此 ID 通常由 config 內容 deterministic 產生。
- Chunk set 的 `title`、`labels` 來自 document metadata。
- Chunk 的 `chunk_set_id` 來自建立完成的 chunk set。
- Chunk 的 `chunk_index` 來自 span descriptor。
- Chunk 的 `content` 來自 `document.content[start_char:end_char]`。
- Chunk 的 `start_char` 與 `end_char` 來自 span descriptor。
- Span descriptor 的 `overlap_size` 與 `split_rule` 可用於 assembly/debug，但不進入目前 chunk schema。

# Boundaries
Orchestrator 負責：
- 串接 config、rule set resolver、split pipeline 與 schema assembly。
- 建立 chunk set。
- 建立 chunks。
- 使用 `schema/id_generation/Spec.md` 定義的 ID generator 產生 `chunk_set_id` 與 `chunk_id`。

Orchestrator 不負責：
- 載入 config path 或查找 config 來源。
- 定義 split rules。
- 執行 split pipeline 內部 stage。
- 計算 embeddings。
- 寫入 storage 或 vector DB。
- 執行 retrieval 或 ranking。

# Acceptance Checks
- 給定 document 與合法 config，可以回傳一個 chunk set 與 ordered chunks。
- 每個 chunk 的 content 來自 pipeline span descriptor 指定的 document content range。
- 每個 chunk 的 `start_char` 與 `end_char` 對應該 content range。
- 每個 chunk 都屬於回傳的 chunk set。
- Chunk set 與 chunks 的 ID 符合 `schema/Spec.md`。
- 回傳 chunks 必須依 `chunk_index` 升序排列。
