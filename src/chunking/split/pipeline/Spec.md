# 摘要
- Pipeline 是 split 的執行流程。
- Pipeline 接收 document、chunking config 與 resolved rule set。
- Pipeline 輸出 ordered span descriptors。
- Pipeline 不建立 chunk set 或 chunk objects。

# 入口
概念入口：

```python
pipeline = SplitPipeline(config=config, rule_set=rule_set)
span_descriptors = pipeline.run(document)
```

`run(document)` 應回傳 ordered span descriptors。

# Span Descriptor
Pipeline final output 是 ordered span descriptors。

| 欄位 | 型別 | 必填 | 說明 |
|---|---|---:|---|
| `chunk_index` | integer | 是 | 最終 chunk 順序。 |
| `start_char` | integer | 是 | 實際 chunk content 的起始位置。 |
| `end_char` | integer | 是 | 實際 chunk content 的結束位置。 |
| `overlap_size` | integer | 是 | 此 span 實際向前 overlap 的 character 數。未套用時為 `0`。 |
| `split_rule` | string | 是 | 產生原始切分邊界的主要 rule。 |

Descriptor 規則：
- `start_char` / `end_char` 是 orchestrator 實際用來 slice content 的範圍。
- Overlap 使用 backward overlap：目前 span 可以向前包含前一段尾端內容。
- 不考慮 forward overlap 或雙向 overlap。
- 第一個 span 的 `overlap_size` 必須是 `0`。
- 實際 `overlap_size` 不得超過 config 的 `overlap_size`。

# Internal Span State
Pipeline 在 final output 前可維護 internal span state。

Internal span state 可包含：
- `start_char`
- `end_char`
- `split_rule`
- `overlap_eligible`

Rules：
- Split rules 可以標記 `overlap_eligible`。
- Overlap stage 只對仍標記為 `overlap_eligible` 的 spans 考慮 backward overlap。
- 合併相鄰 spans 時，合併後 span 的 `overlap_eligible` 繼承自合併範圍中的第一個 span。
- 因為 overlap 只向上文延伸，後續 spans 原本需要的上文已被合併內容滿足。
- Final span descriptor 不輸出 `overlap_eligible`，只輸出實際 `overlap_size`。

# Dependencies
- `config` 由 caller 提供，且必須是已解析的 config object，不是檔案 path。
- Config loading、default construction 與來源查找由 caller 負責。
- `rule_set` 由 `RuleSetResolver` 根據 `document_type` 解析，並在 pipeline 建立前提供。
- Pipeline 假設 `rule_set` 已符合 config 與 document type。
- Pipeline 不負責 rule discovery、rule registration 或 document-type routing。

# Stages
1. Validate config。
2. Initialize root span。
3. Apply rule set。
4. Merge small spans。
5. Apply overlap stage。
6. Assign `chunk_index`。
7. Return span descriptors。

# Stage Boundaries
- Validate config：檢查 config 是否可執行。
- Initialize root span：建立覆蓋整份 document content 的初始 span。
- Apply rule set：使用 rule set 的 fallback order 找切點。
- Merge small spans：以 `min_chunk_size` 作為目標，合併低於門檻且合併後不超過 `max_chunk_size` 的 spans；預設合併衝突以不超過 `max_chunk_size` 為優先，進階合併策略未來再定義。
- Apply overlap stage：依 rule set 或 pipeline 決定是否使用 backward overlap；`overlap_size` 是最大值，不代表必定套用。若套用，應從前一段尾端往前收集完整句子，總長不超過 `overlap_size`；可收集多句，下一個完整句子會超過上限時停止。若沒有任何完整句子能放入上限，則不套用 overlap。
- Assign `chunk_index`：產生連續順序，不產生 `chunk_id`。

# 不負責
- 不定義 individual split rules。
- 不解析 document type 到 rule set。
- 不建立 chunk set。
- 不建立 chunk objects。
- 不產生 `chunk_set_id` 或 `chunk_id`。
- 不處理 embedding、儲存或 retrieval。
