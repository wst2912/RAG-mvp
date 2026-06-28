# 摘要
- Parsers 是 parsing module 內部的 type-specific adapters。
- 主入口使用 parser registry 根據 source/document type 選擇 parser。
- Parser 接收 `DocumentSource` 與 parsing config，回傳 `ParsedDocument`。
- Parser 不負責 indexing job discovery、chunking、embedding 或 storage。
- MVP 只有 plain text parser。

# 目的
定義 type-specific parsers 的共同 contract，讓 parsing 主入口可以在不改 public API 的情況下支援不同 source/document type。

# Parser Contract
概念入口：

```python
parser = ParserRegistry.resolve(source, config)
parsed_document = parser.parse(source, config)
```

規則：
- Parser input 是已定位的 `DocumentSource`。
- Parser output 必須是 `schema/Spec.md` 定義的 `ParsedDocument`。
- Parser 可以產生 optional structured fields，但 required common fields 必須存在。
- Parser-specific output 不應要求 indexing 或 chunking 使用不同 public document object。

# Parser Registry
概念 registry：

```python
PARSER_REGISTRY = {
    "text": PlainTextParser,
}
```

規則：
- Registry key 應對應 `document_type` 或 source type routing policy。
- 主入口透過 registry 選 parser，不應散落 hard-coded branching。
- 新增 parser 時，應新增 parser implementation 並更新 registry。
- Registry 不保存 parser runtime state；parser instance 由主入口或 factory 建立。

# MVP 支援
| parser | 說明 |
|---|---|
| `text` | 使用 plain text parser 產生 `ParsedDocument.content`。 |

未來可新增：
- `markdown`
- `html`
- `pdf`
- `program`

# 邊界
Parser 負責：
- 讀取或接收 source content。
- 將 source 轉成 normalized `content` string。
- 填入 `document_type`。
- 產生 required common fields。
- 視能力產生 optional structured fields。

Parser 不負責：
- 掃描目錄或選擇多個 sources。
- 建立 indexing batch。
- 切 chunks。
- 計算 embeddings。
- 寫入 storage。

# 驗收檢查
- 主入口可以透過 registry 解析 MVP plain text parser。
- Parser output 符合 `ParsedDocument` schema。
- 新增 parser 不應要求修改 parsing 主入口 public contract。
