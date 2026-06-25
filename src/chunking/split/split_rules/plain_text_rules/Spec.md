# 摘要
- PlainTextRules 定義目前預設的 `PlainTextRuleSet`。
- `PlainTextRuleSet` 用於 `text`、`unknown`，以及尚未實作專用 rule set 的 document type。
- Rule set 使用 ordered span array，不建立 span tree。
- Rule set 依序嘗試 paragraph、sentence、line、character limit。
- Character limit 是保底 rule，必須能切開任何超過 `max_chunk_size` 的 span。

# Fallback Order
1. `ParagraphBoundaryRule`
2. `SentenceBoundaryRule`
3. `LineBoundaryRule`
4. `CharacterLimitRule`

# Span Model
- 輸入是一個 ordered span array。
- 每個 rule 只處理仍超過 `max_chunk_size` 的 spans。
- Rule 成功時，以較小 spans 取代原 span。
- Rule 失敗時，保留原 span 給下一個 fallback rule。
- Rule set 不保存 parent/child tree。

# Rules
`ParagraphBoundaryRule`：
- 使用空行或連續換行作為段落邊界。
- 優先保留完整段落。
- 單一段落超過 `max_chunk_size` 時，交給下一個 fallback rule。

`SentenceBoundaryRule`：
- 用於段落仍過長時。
- 嘗試以中文 `。！？` 與英文 `.?!` 作為句子邊界。
- MVP 不處理所有縮寫或語言例外。

`LineBoundaryRule`：
- 用於句子切分仍不足時。
- 使用單一換行作為候選邊界。
- 適合列表、短行與半結構 plain text。

`CharacterLimitRule`：
- 最後保底 rule。
- 依 `max_chunk_size` 使用 character range 硬切。
- 不得失敗。

# 不負責
- 不處理 markdown heading、HTML tag、PDF layout 或程式語法結構。
- 不套用 overlap；overlap 由 pipeline stage 決定。
- 不合併過小 spans；合併由 pipeline stage 決定。
- 不建立 chunk set 或 chunks。
