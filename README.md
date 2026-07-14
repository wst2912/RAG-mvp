# RAG MVP

## Web UI

啟動 local web UI：

```bash
.venv/bin/python -m src.runtime.web --storage rag.sqlite3 --port 8765 --batch-size 1 --fp16 --normalize
```

打開：

```text
http://127.0.0.1:8765
```

Web UI 目前提供：
- `Text` indexing：直接貼文字並建立 chunks/embeddings。
- `Directory` indexing：批量讀取某個目錄下的檔案。
- Retrieval：輸入 query 後顯示命中的 chunks、score、matched sources 與內容。

MVP 目前只有 `txt` parser。UI 會保留 file type 設定位置，但 `pdf` 等格式尚未支援。

常用參數：
- `--storage rag.sqlite3`：local SQLite storage path。
- `--port 8765`：web UI port。
- `--batch-size 1`：GTX 1650 4GB VRAM 建議先用小 batch。
- `--fp16`：使用 fp16 inference。
- `--normalize`：normalize dense vectors。

開發 smoke test 可用 hash embedding 避免載入大模型：

```bash
.venv/bin/python -m src.runtime.web --provider hash_embedding --model local-hash-mvp --dimension 32 --storage /tmp/rag-web-smoke.sqlite3 --port 8766 --no-fp16
```
