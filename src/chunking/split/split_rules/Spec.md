# 摘要
- SplitRules 定義 split 可用的 rule set 與 split rules。
- RuleSetResolver 根據 `document_type` 選擇 rule set。
- Config 不直接指定 individual rules 或 `split_priority`。
- Rule set 是系統能力，會隨開發新增、移除或調整。
- 目前只實作 `PlainTextRuleSet`；尚未實作的 document type 都對應到此預設 rule set。
- `PlainTextRuleSet` 的細節定義於 `plain_text_rules/Spec.md`。

# RuleSetResolver
`RuleSetResolver` 根據 document type 回傳對應 rule set。

概念入口：

```python
rule_set = RuleSetResolver.resolve(document_type)
```

Resolver 規則：
- `document_type` 必須來自 `../../schema/Spec.md` 定義的允許值。
- 找不到對應 rule set 時，應使用 `unknown` 的預設 rule set。
- Resolver 不讀取 user-editable rule names。
- Resolver 不產生 span descriptors，只回傳 rule set。

# Document Type Mapping

| document_type | rule_set |
|---|---|
| `text` | `PlainTextRuleSet` |
| `markdown` | `MarkdownRuleSet` |
| `html` | `HtmlRuleSet` |
| `pdf` | `PlainTextRuleSet` |
| `program` | `ProgramRuleSet` |
| `unknown` | `PlainTextRuleSet` |

目前尚未實作的 rule set 都應先對應到 `PlainTextRuleSet`。

# Rule Set Contract
Rule set 負責：
- 組合多個 split rules。
- 定義 fallback order。
- 提供 pipeline 可執行的切分策略。

Rule set 不負責：
- 驗證完整 chunking config。
- 建立 chunk set 或 chunks。
- 產生 `chunking_config_id`、`chunk_set_id` 或 `chunk_id`。

# Split Rule Contract
所有 split rules 應使用同一個介面，讓不同 rule set 可以用相同方式組裝與執行。

概念介面：

```python
class SplitRule:
    name: str

    def split(self, span, document, config) -> SplitRuleResult:
        ...
```

`SplitRuleResult` 應表達：
- 是否成功切分。
- 切分後的 ordered spans。
- 使用的 rule name。
- 必要的 debug reason。

Split rule 負責：
- 辨識一種候選切分邊界。
- 嘗試在目前 span 中產生更小 spans。
- 回報是否成功切分。

Split rule 不負責：
- 選擇其他 rules。
- 組裝 schema objects。
- 寫入儲存層或執行 retrieval。
