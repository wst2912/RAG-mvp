# 摘要
- Split 負責依照 chunking config 將 document content 切成有序片段。
- Split 使用 pipeline + rule set + fallback order 組裝切分策略，避免把所有文件類型寫成單一大型 if-else。
- Chunking config 先以 character 為 size 單位。
- Split 需要產生或參與產生 `chunking_config_id`，讓 schema 層可用它建立 chunk set identity。
- Chunk set 與 chunk ID 規則由 `../schema/Spec.md` 定義，本 spec 不重複定義。
- Split pipeline 只產出 span descriptors；chunking orchestrator 負責組裝 chunk set 與 chunks。

# 目的
定義 split 層的預期行為、輸入輸出、chunking config 與切分規則模型。這一層描述如何根據 config 取得可排序的切分結果，但不定義 document/chunk schema、embedding、儲存或搜尋。

# 輸入
- Parsed document content。
- Document identity fields：`document_id`、`document_hash`。
- Document classification fields：`document_type`。
- Document metadata 中 split 需要直接使用的輕量欄位，例如 `title`、`labels`。
- Chunking config。

# 輸出
Split pipeline 輸出 ordered span descriptors。

Span descriptor 是切分範圍描述，不是暫存 chunk content，也不是最終 chunk object。

Expected span descriptor fields:
- `chunk_index`
- `start_char`
- `end_char`
- `split_rule`

Chunking orchestrator 負責：
- 使用 span descriptors 從 document content 取出 chunk content。
- 建立 chunk set。
- 建立 chunks。
- 使用 `../schema/Spec.md` 定義的 ID 規則建立 `chunk_set_id` 與 `chunk_id`。

# Chunking Config
Chunking config 指已解析的 config object，不是檔案 path。Config 可由 caller 從檔案、DB、預設值或 API request 建立，但 split 層不負責載入 config 來源。

| 欄位 | 型別 | 必填 | 說明 |
|---|---|---:|---|
| `document_type` | string | 是 | 適用的文件類型。允許值由 `../schema/Spec.md` 定義。 |
| `max_chunk_size` | integer | 否 | chunk 最大大小，單位為 character。預設 `1000`，合法範圍 `100..2000`。 |
| `min_chunk_size` | integer | 否 | 避免產生過小 chunk 的合併門檻，單位為 character。預設 `0.5 * max_chunk_size`，合法範圍 `0..0.8 * max_chunk_size`。 |
| `overlap_size` | integer | 否 | 可供 overlap rule 或 stage 使用的最大 overlap，單位為 character。預設 `0.2 * max_chunk_size`，合法範圍 `0..0.5 * max_chunk_size`。此欄位不代表所有相鄰 chunks 都必須 overlap。 |
| `preserve_structure` | boolean | 否 | 是否盡量保留文件結構邊界，例如 heading、paragraph 或 code block。 |

Config validation：
- `max_chunk_size` 必須在 `100..2000`。
- `min_chunk_size` 必須在 `0..0.8 * max_chunk_size`。
- `overlap_size` 必須在 `0..0.5 * max_chunk_size`。
- 當使用比例預設值產生非整數時，應取整數 character 數。
- Config object 應使用 Pydantic model 表達 default 與 validation。
- Pipeline 接收前，config 應已套用預設值並完成 validation。

# Chunking Config ID
Split 層應提供產生 `chunking_config_id` 的能力。

規則：
- `chunking_config_id` 代表會影響 chunk 結果的 config。
- 影響輸出 chunks 的 config 欄位改變時，`chunking_config_id` 必須改變。
- 不影響 chunk 結果的描述性欄位不應影響 `chunking_config_id`。
- 具體 hash 演算法與字串格式尚未固定，但同一份 canonical config 必須產生同一個 `chunking_config_id`。

# Split Rule Model
Split 使用 pipeline 作為外層流程，rule set 作為 rule 組合單位，fallback order 作為切分嘗試順序。

Pipeline 負責：
- 接收 document content 與 chunking config。
- 使用由 `split_rules/Spec.md` 定義的 `RuleSetResolver` 取得適用 rule set。
- 執行 rule set 產生切分結果。
- 執行必要的後處理，例如合併過小 spans 或套用 overlap。
- 輸出 ordered span descriptors。

Rule set 負責：
- 組合多個獨立 split rules。
- 定義 rules 的 fallback order。
- 讓不同 document type 可以使用不同 rule 組合。
- Rule set mapping 是系統能力，不是 user-editable config。

Split rule 負責：
- 辨識一種候選切分邊界。
- 回報該 rule 是否能在目前 span 中產生合適切分。
- 不直接負責 schema object 或 ID 生成。

Overlap rule / stage：
- `overlap_size` 是供 overlap rule 或 stage 使用的最大值。
- 是否套用 overlap 由 rule set 或 pipeline 決定。
- 實際 overlap 可以小於 `overlap_size`。
- 自然邊界切分成功時，不一定需要 overlap。
- Hard split 或可能切斷局部語意時，可以使用 overlap。
- Overlap 不應無條件跨越 heading、paragraph 或 code block 等結構邊界。

Fallback order：
- 當高優先級 rule 無法產生合適切分時，才使用較低優先級 rule。
- 最後應有 fallback rule，確保超過 `max_chunk_size` 的內容仍可被切分。

候選 rule 類型：
- heading boundary
- paragraph boundary
- sentence boundary
- line boundary
- character limit fallback
- code block boundary
- markdown list boundary

# 邊界
Split 負責：
- 根據 chunking config 切分 document content。
- 使用 rule-based 準則產生可排序的切分結果。
- 控制 chunk size 單位與大小限制。
- 提供或支援 `chunking_config_id` 生成。
- 定義 split edge cases 的穩定行為。

Split 不負責：
- 解析 raw files。
- 定義 document、chunk set 或 chunk schema。
- 定義 chunk set 或 chunk ID 的生成規則。
- 組裝最終 chunk set 或 chunk objects。
- 計算 embeddings。
- 寫入儲存層或 vector DB。
- 執行 retrieval 或 ranking。

# Edge Cases
需要定義穩定行為的情境：
- 空文件。
- 很短文件。
- 單段超長文字。
- 沒有自然分隔符的文字。
- markdown 或 code block 不完整。
- overlap 大於或接近 chunk size。
- config 欄位缺失或不合法。
- `document_type` 為 `unknown`。

# 驗收檢查
- 給定 document content 與合法 chunking config，可以產生有序切分結果。
- 每個切分結果都有穩定且連續的 `chunk_index`。
- 正常情況下，每個 chunk content 不應超過 `max_chunk_size`。
- 不同 `document_type` 可以使用不同 config，而不需要改變 split contract。
- `chunking_config_id` 會隨影響 chunk 結果的 config 變更而改變。
- Split 不重複定義 schema 層的 chunk set 或 chunk ID 規則。
- 已列出的 edge cases 在實作前都有明確行為。

# 開放問題
- Character size 與未來 token size 差異變大時，是否需要引入 tokenizer-aware config？
