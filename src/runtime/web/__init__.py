from __future__ import annotations

import argparse
import json
from dataclasses import asdict, is_dataclass
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from src.embedding import EmbeddingConfig
from src.indexing import IndexingRequest
from src.parsing.schema import DocumentSource
from src.retrieval import RetrievalRequest
from src.runtime import RAGSession, RAGSessionConfig


HTML = """<!doctype html>
<html lang="zh-Hant">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>RAG Workbench</title>
  <style>
    :root {
      color-scheme: light;
      --ink: #202124;
      --muted: #65707d;
      --line: #d8dee6;
      --panel: #ffffff;
      --band: #f3f6f8;
      --accent: #176b87;
      --accent-2: #6b5b95;
      --good: #217a4b;
      --bad: #a23b3b;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      color: var(--ink);
      background: var(--band);
    }
    header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 16px;
      padding: 16px 22px;
      border-bottom: 1px solid var(--line);
      background: var(--panel);
    }
    h1 {
      margin: 0;
      font-size: 22px;
      line-height: 1.2;
      letter-spacing: 0;
    }
    main {
      display: grid;
      grid-template-columns: minmax(320px, 420px) minmax(0, 1fr);
      min-height: calc(100vh - 65px);
    }
    aside {
      border-right: 1px solid var(--line);
      background: #fbfcfd;
      padding: 18px;
      overflow: auto;
    }
    section.workspace {
      padding: 18px;
      overflow: auto;
    }
    h2 {
      margin: 0 0 12px;
      font-size: 16px;
      line-height: 1.3;
      letter-spacing: 0;
    }
    label {
      display: block;
      margin: 12px 0 6px;
      font-size: 13px;
      color: var(--muted);
    }
    input, textarea, select {
      width: 100%;
      border: 1px solid var(--line);
      border-radius: 6px;
      padding: 9px 10px;
      font: inherit;
      background: #ffffff;
      color: var(--ink);
    }
    textarea {
      min-height: 150px;
      resize: vertical;
      line-height: 1.45;
    }
    button {
      border: 1px solid transparent;
      border-radius: 6px;
      padding: 9px 12px;
      font: inherit;
      font-weight: 650;
      cursor: pointer;
      color: #ffffff;
      background: var(--accent);
    }
    button.secondary {
      color: var(--accent);
      border-color: var(--accent);
      background: #ffffff;
    }
    button:disabled {
      opacity: 0.55;
      cursor: progress;
    }
    .row {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 10px;
    }
    .toolbar {
      display: flex;
      align-items: center;
      flex-wrap: wrap;
      gap: 8px;
      margin-top: 12px;
    }
    .status {
      font-size: 13px;
      color: var(--muted);
    }
    .status strong { color: var(--ink); }
    .message {
      min-height: 28px;
      margin-top: 12px;
      font-size: 13px;
      color: var(--muted);
    }
    .message.error { color: var(--bad); }
    .summary {
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 10px;
      margin-bottom: 14px;
    }
    .metric {
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 10px;
      background: var(--panel);
    }
    .metric span {
      display: block;
      font-size: 12px;
      color: var(--muted);
    }
    .metric strong {
      display: block;
      margin-top: 5px;
      font-size: 18px;
    }
    .grid {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 16px;
      align-items: start;
    }
    .panel {
      border: 1px solid var(--line);
      border-radius: 8px;
      background: var(--panel);
      min-width: 0;
    }
    .panel > header {
      padding: 12px 14px;
      border-bottom: 1px solid var(--line);
      border-radius: 8px 8px 0 0;
    }
    .panel-body {
      padding: 12px 14px;
    }
    .chunk {
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 10px;
      margin-bottom: 10px;
      background: #ffffff;
    }
    .chunk mark {
      background: #e7f4f1;
      color: var(--ink);
      padding: 1px 4px;
      border-radius: 4px;
    }
    .chunk-meta {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin-bottom: 8px;
      font-size: 12px;
      color: var(--muted);
    }
    .chunk-text {
      white-space: pre-wrap;
      overflow-wrap: anywhere;
      line-height: 1.48;
      font-size: 14px;
    }
    .score {
      color: var(--accent-2);
      font-weight: 700;
    }
    .empty {
      padding: 14px;
      color: var(--muted);
      border: 1px dashed var(--line);
      border-radius: 8px;
      background: #fbfcfd;
    }
    @media (max-width: 900px) {
      main { grid-template-columns: 1fr; }
      aside { border-right: 0; border-bottom: 1px solid var(--line); }
      .grid { grid-template-columns: 1fr; }
      .summary { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    }
  </style>
</head>
<body>
  <header>
    <h1>RAG Workbench</h1>
    <div class="status" id="status">session loading</div>
  </header>
  <main>
    <aside>
      <h2>Indexing</h2>
      <label for="indexMode">index mode</label>
      <select id="indexMode">
        <option value="text">Text</option>
        <option value="directory">Directory</option>
      </select>
      <div id="textInputs">
        <label for="sourceRef">source_ref</label>
        <input id="sourceRef" value="inline-demo">
        <label for="documentId">document_id</label>
        <input id="documentId" value="demo-doc">
      </div>
      <div id="directoryInputs" hidden>
        <label for="directoryPath">directory path</label>
        <input id="directoryPath" value="docs">
        <div class="row">
          <div>
            <label for="fileType">file type</label>
            <select id="fileType">
              <option value="txt">txt</option>
              <option value="pdf" disabled>pdf</option>
            </select>
          </div>
          <div>
            <label for="recursive">recursive</label>
            <select id="recursive">
              <option value="true">true</option>
              <option value="false">false</option>
            </select>
          </div>
        </div>
      </div>
      <label for="content" id="contentLabel">文字內容</label>
      <textarea id="content">Python uses sqlite for local storage.

SQLite keeps data in a small local database file.

Tea leaves need hot water and a quiet cup.</textarea>
      <label for="metadata">metadata JSON</label>
      <input id="metadata" value="{&quot;topic&quot;:&quot;demo&quot;}">
      <div class="toolbar">
        <button id="indexBtn">Index</button>
        <button class="secondary" id="clearBtn">Clear</button>
      </div>
      <div class="message" id="indexMsg"></div>

      <h2 style="margin-top:24px">Retrieval</h2>
      <label for="query">query</label>
      <input id="query" value="sqlite storage">
      <div class="row">
        <div>
          <label for="topK">top_k</label>
          <input id="topK" type="number" min="1" value="5">
        </div>
        <div>
          <label for="candidateLimit">candidate limit</label>
          <input id="candidateLimit" type="number" min="1" value="25">
        </div>
      </div>
      <div class="toolbar">
        <button id="retrieveBtn">Retrieve</button>
      </div>
      <div class="message" id="retrieveMsg"></div>
    </aside>
    <section class="workspace">
      <div class="summary">
        <div class="metric"><span>documents</span><strong id="metricDocs">0</strong></div>
        <div class="metric"><span>chunks</span><strong id="metricChunks">0</strong></div>
        <div class="metric"><span>candidates</span><strong id="metricCandidates">0</strong></div>
        <div class="metric"><span>results</span><strong id="metricResults">0</strong></div>
      </div>
      <div class="grid">
        <article class="panel">
          <header><h2>Indexed Chunks</h2></header>
          <div class="panel-body" id="indexedChunks"><div class="empty">尚未 index 文件。</div></div>
        </article>
        <article class="panel">
          <header><h2>Retrieved Chunks</h2></header>
          <div class="panel-body" id="retrievedChunks"><div class="empty">尚未 retrieve。</div></div>
        </article>
      </div>
    </section>
  </main>
  <script>
    const $ = (id) => document.getElementById(id);

    async function api(path, body) {
      const response = await fetch(path, {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify(body)
      });
      const payload = await response.json();
      if (!response.ok || !payload.ok) {
        throw new Error(payload.error?.reason || response.statusText);
      }
      return payload;
    }

    function setBusy(isBusy) {
      $("indexBtn").disabled = isBusy;
      $("retrieveBtn").disabled = isBusy;
    }

    function syncIndexMode() {
      const mode = $("indexMode").value;
      $("textInputs").hidden = mode !== "text";
      $("directoryInputs").hidden = mode !== "directory";
      $("content").hidden = mode !== "text";
      $("contentLabel").hidden = mode !== "text";
    }

    function parseJsonInput(id) {
      const raw = $(id).value.trim();
      if (!raw) return {};
      return JSON.parse(raw);
    }

    function escapeHtml(value) {
      return String(value)
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;");
    }

    function renderChunks(target, chunks, mode) {
      if (!chunks.length) {
        $(target).innerHTML = `<div class="empty">${mode === "indexed" ? "沒有 chunks。" : "沒有 retrieval results。"}</div>`;
        return;
      }
      $(target).innerHTML = chunks.map((item) => {
        const chunk = item.chunk || item;
        const rank = item.rank !== undefined ? `<mark>#${item.rank}</mark>` : `<mark>${chunk.chunk_index}</mark>`;
        const score = item.score !== undefined ? `<span class="score">score ${Number(item.score).toFixed(5)}</span>` : "";
        const sources = item.sources ? `<span>${escapeHtml(item.sources.join(", "))}</span>` : "";
        const document = item.document_id ? `<span>doc ${escapeHtml(item.document_id)}</span>` : "";
        return `<div class="chunk">
          <div class="chunk-meta">
            ${rank}
            ${score}
            ${sources}
            ${document}
            <span>${escapeHtml(chunk.start_char)}-${escapeHtml(chunk.end_char)}</span>
            <span>${escapeHtml(chunk.chunk_id)}</span>
          </div>
          <div class="chunk-text">${escapeHtml(chunk.content)}</div>
        </div>`;
      }).join("");
    }

    async function refreshStatus() {
      const response = await fetch("/api/status");
      const payload = await response.json();
      $("status").innerHTML = `<strong>${escapeHtml(payload.provider)}</strong> ${escapeHtml(payload.model_name)} · ${escapeHtml(payload.storage)}`;
    }

    $("indexBtn").addEventListener("click", async () => {
      $("indexMsg").className = "message";
      $("indexMsg").textContent = "indexing...";
      setBusy(true);
      try {
        const mode = $("indexMode").value;
        const payload = await api("/api/index", {
          mode,
          source_ref: $("sourceRef").value.trim() || "inline",
          document_id: $("documentId").value.trim() || null,
          content: $("content").value,
          directory_path: $("directoryPath").value.trim(),
          file_types: [$("fileType").value],
          recursive: $("recursive").value === "true",
          metadata: parseJsonInput("metadata")
        });
        $("metricDocs").textContent = payload.result.counts.documents;
        $("metricChunks").textContent = payload.result.counts.chunks;
        renderChunks("indexedChunks", payload.chunks, "indexed");
        $("indexMsg").textContent = `indexed ${payload.result.counts.documents} document(s), ${payload.result.counts.chunks} chunk(s), failed ${payload.result.failed_documents.length}`;
      } catch (error) {
        $("indexMsg").className = "message error";
        $("indexMsg").textContent = error.message;
      } finally {
        setBusy(false);
      }
    });

    $("retrieveBtn").addEventListener("click", async () => {
      $("retrieveMsg").className = "message";
      $("retrieveMsg").textContent = "retrieving...";
      setBusy(true);
      try {
        const limit = Number($("candidateLimit").value || "25");
        const payload = await api("/api/retrieve", {
          query: $("query").value,
          top_k: Number($("topK").value || "5"),
          dense_limit: limit,
          sparse_limit: limit
        });
        $("metricCandidates").textContent = payload.result.candidate_count;
        $("metricResults").textContent = payload.results.length;
        renderChunks("retrievedChunks", payload.results, "retrieved");
        $("retrieveMsg").textContent = `retrieved ${payload.results.length} chunk(s)`;
      } catch (error) {
        $("retrieveMsg").className = "message error";
        $("retrieveMsg").textContent = error.message;
      } finally {
        setBusy(false);
      }
    });

    $("clearBtn").addEventListener("click", () => {
      $("content").value = "";
      $("indexMsg").textContent = "";
    });

    $("indexMode").addEventListener("change", syncIndexMode);
    syncIndexMode();
    refreshStatus();
  </script>
</body>
</html>
"""


class RAGWebApp:
    def __init__(self, session: RAGSession) -> None:
        self.session = session

    def status(self) -> dict[str, Any]:
        return {
            "ok": True,
            "provider": self.session.embedder.provider.provider,
            "model_name": self.session.embedder.provider.model_name,
            "embedding_config_id": self.session.embedder.embedding_config_id,
            "storage": getattr(self.session.repository, "db_path", "unknown"),
        }

    def index(self, payload: dict[str, Any]) -> dict[str, Any]:
        sources = _document_sources_from_payload(payload)
        result = self.session.index(IndexingRequest(sources=sources))
        chunks: list[dict[str, Any]] = []
        for summary in result.indexed_documents:
            if hasattr(self.session.repository, "list_chunks"):
                for chunk in self.session.repository.list_chunks(summary.chunk_set_id):
                    chunk_payload = _dataclass_to_dict(chunk)
                    chunk_payload["document_id"] = summary.document_id
                    chunk_payload["document_hash"] = summary.document_hash
                    chunks.append(chunk_payload)
        return {
            "ok": bool(result.indexed_documents) or not result.failed_documents,
            "result": _dataclass_to_dict(result),
            "chunks": chunks,
            "error": _first_error(result.failed_documents),
        }

    def retrieve(self, payload: dict[str, Any]) -> dict[str, Any]:
        request = RetrievalRequest(
            query=str(payload.get("query") or ""),
            top_k=_optional_int(payload.get("top_k")),
            dense_limit=_optional_int(payload.get("dense_limit")),
            sparse_limit=_optional_int(payload.get("sparse_limit")),
            metadata_filters=payload.get("metadata_filters"),
        )
        result = self.session.retrieve(request)
        return {
            "ok": True,
            "result": _dataclass_to_dict(result),
            "results": [_retrieval_item(item) for item in result.results],
        }


def create_handler(app: RAGWebApp) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            path = urlparse(self.path).path
            if path == "/":
                self._send_html(HTML)
            elif path == "/api/status":
                self._send_json(app.status())
            else:
                self._send_json({"ok": False, "error": {"reason": "not found"}}, HTTPStatus.NOT_FOUND)

        def do_POST(self) -> None:
            path = urlparse(self.path).path
            try:
                payload = self._read_json()
                if path == "/api/index":
                    response = app.index(payload)
                    status = HTTPStatus.OK if response["ok"] else HTTPStatus.BAD_REQUEST
                    self._send_json(response, status)
                elif path == "/api/retrieve":
                    self._send_json(app.retrieve(payload))
                else:
                    self._send_json({"ok": False, "error": {"reason": "not found"}}, HTTPStatus.NOT_FOUND)
            except Exception as exc:
                error_type = "invalid_input" if isinstance(exc, (ValueError, json.JSONDecodeError)) else "processing_failed"
                self._send_json(
                    {"ok": False, "error": {"error_type": error_type, "module": "web", "reason": str(exc)}},
                    HTTPStatus.BAD_REQUEST,
                )

        def log_message(self, format: str, *args: Any) -> None:
            return

        def _read_json(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0:
                return {}
            return json.loads(self.rfile.read(length).decode("utf-8"))

        def _send_html(self, content: str, status: HTTPStatus = HTTPStatus.OK) -> None:
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(content.encode("utf-8"))))
            self.end_headers()
            self.wfile.write(content.encode("utf-8"))

        def _send_json(self, payload: dict[str, Any], status: HTTPStatus = HTTPStatus.OK) -> None:
            content = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)

    return Handler


def run_server(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Run the RAG MVP web UI.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--storage", default="rag.sqlite3")
    parser.add_argument("--provider", default="flag_embedding")
    parser.add_argument("--model", default="BAAI/bge-m3")
    parser.add_argument("--cache-dir", default="embeddings/huggingface")
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--dimension", type=int, default=1024)
    parser.add_argument("--fp16", dest="use_fp16", action="store_true", default=True)
    parser.add_argument("--no-fp16", dest="use_fp16", action="store_false")
    parser.add_argument("--normalize", action="store_true", default=True)
    parser.add_argument("--no-normalize", dest="normalize", action="store_false")
    args = parser.parse_args(argv)

    embedding = EmbeddingConfig(
        provider=args.provider,
        model_name=args.model,
        batch_size=args.batch_size,
        use_fp16=args.use_fp16,
        normalize=args.normalize,
        dimension=args.dimension,
        cache_dir=args.cache_dir,
    )
    session = RAGSession(RAGSessionConfig(storage=args.storage, embedding=embedding))
    server = HTTPServer((args.host, args.port), create_handler(RAGWebApp(session)))
    print(f"RAG web UI running at http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    finally:
        session.close()
        server.server_close()


def _optional_int(value: Any) -> int | None:
    if value in (None, ""):
        return None
    return int(value)


def _document_sources_from_payload(payload: dict[str, Any]) -> list[DocumentSource]:
    mode = payload.get("mode") or "text"
    metadata = payload.get("metadata") or {}
    if mode == "text":
        return [
            DocumentSource(
                source_ref=str(payload.get("source_ref") or "inline"),
                content=payload.get("content"),
                document_id=payload.get("document_id") or None,
                document_type=payload.get("document_type") or "text",
                metadata=metadata,
            )
        ]
    if mode == "directory":
        return _directory_sources(payload, metadata)
    raise ValueError(f"unsupported index mode: {mode}")


def _directory_sources(payload: dict[str, Any], metadata: dict[str, Any]) -> list[DocumentSource]:
    directory = Path(str(payload.get("directory_path") or "")).expanduser()
    if not directory.exists() or not directory.is_dir():
        raise ValueError(f"directory not found: {directory}")

    file_types = payload.get("file_types") or ["txt"]
    normalized_types = sorted({str(item).lower().lstrip(".") for item in file_types})
    unsupported = [item for item in normalized_types if item != "txt"]
    if unsupported:
        raise ValueError(f"unsupported file types for MVP: {', '.join(unsupported)}")

    pattern = "**/*.txt" if payload.get("recursive", True) else "*.txt"
    files = sorted(path for path in directory.glob(pattern) if path.is_file())
    if not files:
        raise ValueError(f"no txt files found under: {directory}")

    sources: list[DocumentSource] = []
    for path in files:
        relative = path.relative_to(directory)
        source_metadata = {
            **metadata,
            "source_path": str(path),
            "relative_path": str(relative),
            "file_type": "txt",
        }
        sources.append(
            DocumentSource(
                source_ref=str(path),
                document_id=str(relative),
                document_type="text",
                metadata=source_metadata,
            )
        )
    return sources


def _dataclass_to_dict(value: Any) -> Any:
    if is_dataclass(value):
        return asdict(value)
    if isinstance(value, list):
        return [_dataclass_to_dict(item) for item in value]
    if isinstance(value, dict):
        return {key: _dataclass_to_dict(item) for key, item in value.items()}
    return value


def _retrieval_item(item: Any) -> dict[str, Any]:
    payload = _dataclass_to_dict(item)
    payload["score"] = item.ranking.final_score
    payload["sources"] = item.ranking.matched_sources
    payload["document_id"] = item.ranking.metadata.get("document_id")
    return payload


def _first_error(errors: list[Any]) -> dict[str, Any] | None:
    if not errors:
        return None
    return _dataclass_to_dict(errors[0])


__all__ = ["RAGWebApp", "create_handler", "run_server"]
