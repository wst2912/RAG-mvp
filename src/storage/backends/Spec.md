# 摘要
- `backends/` 是放置 storage 具體實作 specs 的目錄。
- 本 spec 只說明目錄目的，不對應任何程式碼單元。
- MVP 具體實作由 `local_sqlite/Spec.md` 定義。
- 不同 backend 不一定共享同一組抽象 class 或 interface。
- Repository 與 indexes 已定義對外 contract；backend specs 只描述如何落到特定 DB/index。

# 目的
說明 `backends/` 目錄的存在原因。這一層不是實作規格，也不要求未來程式碼中一定有 `Backend` base class、abstract backend module 或共用 adapter。

# 目錄語意
`backends/` 用來收納 storage 的具體 backend implementation specs，例如：
- `local_sqlite/Spec.md`
- 未來可能的 external vector DB backend spec
- 未來可能的 Postgres/pgvector backend spec

規則：
- 每個 backend spec 可以依自身 DB/index 特性描述 physical layout、query mapping 與限制。
- 不同 backend 若找不到有用共同抽象，不需要強行抽出共同 backend spec。
- Workflow 仍只依賴 repository/indexes contract，不直接依賴 backend spec。
- 本 spec 不定義 public API、DB schema、SQL、collection 或 vendor client。

# MVP
MVP 只有 `local_sqlite/Spec.md` 是實際 backend spec。

# 邊界
本 spec 負責：
- 解釋 `backends/` 目錄用途。
- 說明 backend specs 與 repository/indexes specs 的關係。

本 spec 不負責：
- 定義任何 callable unit。
- 定義共同 backend abstraction。
- 定義 SQLite 或 sqlite-vec 的實作細節。
