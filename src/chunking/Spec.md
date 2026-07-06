# 摘要
- Chunking 負責將已解析完成的文件轉換成有順序的 chunks。
- Chunking 不負責解析原始文件、產生 embeddings、寫入資料庫或執行搜尋。
- 輸入應包含 parsed document、document metadata 與 chunking config。
- 輸出應包含 chunk set 與 chunks。
- Chunk set 記錄來源文件版本與 chunking config；chunk 只記錄自身內容與順序。
- 每個 chunk 必須能透過 chunk set 追溯來源文件，並保留可判斷順序的資訊。
- 不同文件類型可以使用不同 chunking 策略設定，但本 spec 不固定底層演算法。

# 目的
定義 chunking 層的預期 contract。這一層只描述 chunking 應接收什麼、產出什麼、承諾哪些邊界與品質；不描述具體 split 演算法、資料庫 schema、embedding 流程或搜尋排序細節。

# 預期行為
- 接收已解析完成的文件內容。
- 根據文件類型與 chunking config 產生 chunks。
- 建立代表本次 chunking 結果的 chunk set。
- 在 chunk set 保留來源文件版本與 chunking config 資訊。
- 為每個 chunk 產生可辨識順序的資訊。
- 保留足夠資訊，使 chunk 可以透過 chunk set 追溯來源文件。
- 對 chunking edge cases 定義穩定行為。

# 輸入
Parsed document schema 的 source of truth 由 `../parsing/schema/Spec.md` 定義；chunking schema 的 consumption contract 由 `schema/Spec.md` 定義。

預期輸入類別：
- `ParsedDocument` required common fields：`document_id`、`document_hash`、`content`、`document_type`、`metadata`。
- Document metadata，例如 title、labels、created_at、updated_at。
- 已解析且通過 validation 的 chunking config。

# 輸出
Chunk set 與 chunk schema 由 `schema/Spec.md` 定義。

預期輸出類別：
- Chunk set，包含 `chunk_set_id`、來源 document identity 與 `chunking_config_id`。
- Chunks，包含 `chunk_id`、`chunk_set_id`、`chunk_index`、`content`、`start_char`、`end_char`。
- 可依 `chunk_index` 還原的順序資訊。
- 可透過 chunk set 追溯來源文件的欄位。

# 邊界
Chunking 負責：
- 將文字轉換成 chunks。
- 套用 chunking config。
- 為每個文件版本與 chunking config 建立 chunk set。
- 在 chunk set 保留來源追溯欄位。
- 產生 chunk 順序資訊。
- 定義已知 edge cases 的穩定行為。

Chunking 不負責：
- 將 raw files 解析成文字。
- 計算 embeddings。
- 持久化 chunks 或 embeddings。
- Query-time retrieval。
- 關鍵字排序或向量相似度排序。
- 格式化最終 LLM 回答。

# 依賴
- 上游 parsing layer 產出的 parsed document。
- Caller 或上游 layer 提供的 document metadata。
- 依文件類型或 caller policy 選擇的 chunking config。

# 驗收檢查
- 給定 parsed document，chunking 應回傳一個或多個 chunks，除非 config 對空輸入另有定義。
- 每個 chunk 都能透過 chunk set 追溯來源文件。
- 每個 chunk 都有可判斷文件內順序的資訊。
- Chunk set 上必須保留必要的來源追溯欄位。
- 不同 document type 可以使用不同 chunking config，而不改變 chunking contract。
- Edge cases 在實作完成前必須有明確行為。

# 開放問題
- Chunk 順序只使用 `chunk_index` 是否足夠，還是需要保留未來 character/token offsets 的空間？
- 空文件、很短文件、很長段落、表格與 malformed text 應該如何處理？
- 哪些 document types 需要先定義預設 chunking config？
