from __future__ import annotations

import json
import math
import sqlite3
from dataclasses import asdict
from pathlib import Path
from typing import Any, Iterable

from src.storage.schema import (
    IndexCandidate,
    IndexSearchRequest,
    StoredChunk,
    StoredChunkSet,
    StoredDocument,
    StoredEmbedding,
)


class StorageConflictError(RuntimeError):
    pass


class LocalSQLiteRepository:
    def __init__(self, db_path: str | Path = ":memory:") -> None:
        self.db_path = str(db_path)
        self.connection = sqlite3.connect(self.db_path)
        self.connection.row_factory = sqlite3.Row
        self._init_schema()

    @classmethod
    def open(cls, config: dict[str, Any] | str | Path | None = None) -> "LocalSQLiteRepository":
        if config is None:
            return cls(":memory:")
        if isinstance(config, (str, Path)):
            return cls(config)
        return cls(config.get("db_path", ":memory:"))

    def close(self) -> None:
        self.connection.close()

    def _init_schema(self) -> None:
        self.connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS documents (
                document_id TEXT NOT NULL,
                document_hash TEXT NOT NULL,
                content TEXT NOT NULL,
                document_type TEXT NOT NULL,
                metadata_json TEXT NOT NULL,
                PRIMARY KEY (document_id, document_hash)
            );
            CREATE TABLE IF NOT EXISTS chunk_sets (
                chunk_set_id TEXT PRIMARY KEY,
                document_id TEXT NOT NULL,
                document_hash TEXT NOT NULL,
                chunking_config_id TEXT NOT NULL,
                document_type TEXT NOT NULL,
                title TEXT,
                labels_json TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS chunks (
                chunk_id TEXT PRIMARY KEY,
                chunk_set_id TEXT NOT NULL,
                chunk_index INTEGER NOT NULL,
                content TEXT NOT NULL,
                start_char INTEGER NOT NULL,
                end_char INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS embeddings (
                embedding_config_id TEXT NOT NULL,
                chunk_id TEXT NOT NULL,
                chunk_set_id TEXT NOT NULL,
                chunk_index INTEGER NOT NULL,
                dense_vector_json TEXT NOT NULL,
                lexical_weights_json TEXT NOT NULL,
                model_name TEXT NOT NULL,
                provider TEXT NOT NULL,
                dimension INTEGER NOT NULL,
                PRIMARY KEY (embedding_config_id, chunk_id)
            );
            """
        )
        self.connection.commit()

    def save_document(self, document: StoredDocument) -> None:
        payload = {
            "content": document.content,
            "document_type": document.document_type,
            "metadata_json": _dump(document.metadata),
        }
        existing = self.connection.execute(
            "SELECT content, document_type, metadata_json FROM documents WHERE document_id=? AND document_hash=?",
            (document.document_id, document.document_hash),
        ).fetchone()
        if existing:
            _assert_same("document", payload, dict(existing))
            return
        self.connection.execute(
            "INSERT INTO documents VALUES (?, ?, ?, ?, ?)",
            (
                document.document_id,
                document.document_hash,
                document.content,
                document.document_type,
                _dump(document.metadata),
            ),
        )
        self.connection.commit()

    def save_chunk_set(self, chunk_set: StoredChunkSet) -> None:
        payload = {
            "document_id": chunk_set.document_id,
            "document_hash": chunk_set.document_hash,
            "chunking_config_id": chunk_set.chunking_config_id,
            "document_type": chunk_set.document_type,
            "title": chunk_set.title,
            "labels_json": _dump(chunk_set.labels),
        }
        existing = self.connection.execute(
            "SELECT document_id, document_hash, chunking_config_id, document_type, title, labels_json FROM chunk_sets WHERE chunk_set_id=?",
            (chunk_set.chunk_set_id,),
        ).fetchone()
        if existing:
            _assert_same("chunk_set", payload, dict(existing))
            return
        self.connection.execute(
            "INSERT INTO chunk_sets VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                chunk_set.chunk_set_id,
                chunk_set.document_id,
                chunk_set.document_hash,
                chunk_set.chunking_config_id,
                chunk_set.document_type,
                chunk_set.title,
                _dump(chunk_set.labels),
            ),
        )
        self.connection.commit()

    def save_chunks(self, chunks: list[StoredChunk]) -> None:
        for chunk in chunks:
            payload = {
                "chunk_set_id": chunk.chunk_set_id,
                "chunk_index": chunk.chunk_index,
                "content": chunk.content,
                "start_char": chunk.start_char,
                "end_char": chunk.end_char,
            }
            existing = self.connection.execute(
                "SELECT chunk_set_id, chunk_index, content, start_char, end_char FROM chunks WHERE chunk_id=?",
                (chunk.chunk_id,),
            ).fetchone()
            if existing:
                _assert_same("chunk", payload, dict(existing))
                continue
            self.connection.execute(
                "INSERT INTO chunks VALUES (?, ?, ?, ?, ?, ?)",
                (
                    chunk.chunk_id,
                    chunk.chunk_set_id,
                    chunk.chunk_index,
                    chunk.content,
                    chunk.start_char,
                    chunk.end_char,
                ),
            )
        self.connection.commit()

    def save_embeddings(self, embeddings: list[StoredEmbedding]) -> None:
        for embedding in embeddings:
            payload = {
                "chunk_set_id": embedding.chunk_set_id,
                "chunk_index": embedding.chunk_index,
                "dense_vector_json": _dump(embedding.dense_vector),
                "lexical_weights_json": _dump(embedding.lexical_weights),
                "model_name": embedding.model_name,
                "provider": embedding.provider,
                "dimension": embedding.dimension,
            }
            existing = self.connection.execute(
                """
                SELECT chunk_set_id, chunk_index, dense_vector_json, lexical_weights_json, model_name, provider, dimension
                FROM embeddings WHERE embedding_config_id=? AND chunk_id=?
                """,
                (embedding.embedding_config_id, embedding.chunk_id),
            ).fetchone()
            if existing:
                _assert_same("embedding", payload, dict(existing))
                continue
            self.connection.execute(
                "INSERT INTO embeddings VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    embedding.embedding_config_id,
                    embedding.chunk_id,
                    embedding.chunk_set_id,
                    embedding.chunk_index,
                    _dump(embedding.dense_vector),
                    _dump(embedding.lexical_weights),
                    embedding.model_name,
                    embedding.provider,
                    embedding.dimension,
                ),
            )
        self.connection.commit()

    def get_document(self, document_id: str, document_hash: str) -> StoredDocument:
        row = self.connection.execute(
            "SELECT * FROM documents WHERE document_id=? AND document_hash=?",
            (document_id, document_hash),
        ).fetchone()
        if row is None:
            raise KeyError(f"document not found: {document_id}:{document_hash}")
        return _document(row)

    def get_chunk_set(self, chunk_set_id: str) -> StoredChunkSet:
        row = self.connection.execute("SELECT * FROM chunk_sets WHERE chunk_set_id=?", (chunk_set_id,)).fetchone()
        if row is None:
            raise KeyError(f"chunk set not found: {chunk_set_id}")
        return _chunk_set(row)

    def get_chunks(self, chunk_ids: list[str]) -> list[StoredChunk]:
        if not chunk_ids:
            return []
        placeholders = ",".join("?" for _ in chunk_ids)
        rows = self.connection.execute(f"SELECT * FROM chunks WHERE chunk_id IN ({placeholders})", chunk_ids).fetchall()
        return [_chunk(row) for row in rows]

    def list_chunks(self, chunk_set_id: str) -> list[StoredChunk]:
        rows = self.connection.execute(
            "SELECT * FROM chunks WHERE chunk_set_id=? ORDER BY chunk_index ASC",
            (chunk_set_id,),
        ).fetchall()
        return [_chunk(row) for row in rows]

    def list_chunk_sets(self, document_id: str, document_hash: str | None = None) -> list[StoredChunkSet]:
        if document_hash is None:
            rows = self.connection.execute("SELECT * FROM chunk_sets WHERE document_id=?", (document_id,)).fetchall()
        else:
            rows = self.connection.execute(
                "SELECT * FROM chunk_sets WHERE document_id=? AND document_hash=?",
                (document_id, document_hash),
            ).fetchall()
        return [_chunk_set(row) for row in rows]

    def get_embeddings(self, chunk_ids: list[str], embedding_config_id: str) -> list[StoredEmbedding]:
        if not chunk_ids:
            return []
        placeholders = ",".join("?" for _ in chunk_ids)
        rows = self.connection.execute(
            f"SELECT * FROM embeddings WHERE embedding_config_id=? AND chunk_id IN ({placeholders})",
            [embedding_config_id, *chunk_ids],
        ).fetchall()
        return [_embedding(row) for row in rows]

    def delete_document_version(self, document_id: str, document_hash: str) -> None:
        chunk_sets = self.list_chunk_sets(document_id, document_hash)
        chunk_set_ids = [chunk_set.chunk_set_id for chunk_set in chunk_sets]
        with self.connection:
            if chunk_set_ids:
                placeholders = ",".join("?" for _ in chunk_set_ids)
                chunk_rows = self.connection.execute(
                    f"SELECT chunk_id FROM chunks WHERE chunk_set_id IN ({placeholders})",
                    chunk_set_ids,
                ).fetchall()
                chunk_ids = [row["chunk_id"] for row in chunk_rows]
                if chunk_ids:
                    chunk_placeholders = ",".join("?" for _ in chunk_ids)
                    self.connection.execute(
                        f"DELETE FROM embeddings WHERE chunk_id IN ({chunk_placeholders})",
                        chunk_ids,
                    )
                    self.connection.execute(
                        f"DELETE FROM chunks WHERE chunk_id IN ({chunk_placeholders})",
                        chunk_ids,
                    )
                self.connection.execute(
                    f"DELETE FROM chunk_sets WHERE chunk_set_id IN ({placeholders})",
                    chunk_set_ids,
                )
            self.connection.execute(
                "DELETE FROM documents WHERE document_id=? AND document_hash=?",
                (document_id, document_hash),
            )

    def search_index(self, request: IndexSearchRequest) -> list[IndexCandidate]:
        request.validate()
        rows = self._embedding_rows(request.embedding_config_id, request.metadata_filters)
        candidates: list[IndexCandidate] = []
        if request.query_dense_vector is not None:
            metric = _dense_metric_name(request.dense_metric)
            scored = [
                IndexCandidate(
                    chunk_id=row["chunk_id"],
                    embedding_config_id=row["embedding_config_id"],
                    score=_dense_score(request.query_dense_vector, _loads(row["dense_vector_json"]), metric),
                    score_source="dense",
                    score_metric=metric,
                    metadata=_candidate_metadata(row),
                )
                for row in rows
            ]
            candidates.extend(_top(scored, request.dense_limit or 0, metric))
        if request.query_lexical_weights is not None:
            scored = [
                IndexCandidate(
                    chunk_id=row["chunk_id"],
                    embedding_config_id=row["embedding_config_id"],
                    score=_sparse_dot(request.query_lexical_weights, _loads(row["lexical_weights_json"])),
                    score_source="sparse",
                    score_metric="sparse_lexical_dot",
                    metadata=_candidate_metadata(row),
                )
                for row in rows
            ]
            candidates.extend(_top(scored, request.sparse_limit or 0, "sparse_lexical_dot"))
        return candidates

    def _embedding_rows(self, embedding_config_id: str, metadata_filters: dict[str, Any] | None) -> list[sqlite3.Row]:
        rows = self.connection.execute(
            """
            SELECT e.*, cs.document_id, cs.document_hash, cs.document_type, cs.title, cs.labels_json
            FROM embeddings e
            JOIN chunk_sets cs ON e.chunk_set_id = cs.chunk_set_id
            WHERE e.embedding_config_id=?
            """,
            (embedding_config_id,),
        ).fetchall()
        if not metadata_filters:
            return rows
        return [row for row in rows if _matches_filters(row, metadata_filters)]


def _dump(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def _loads(value: str) -> Any:
    return json.loads(value)


def _assert_same(kind: str, expected: dict[str, Any], actual: dict[str, Any]) -> None:
    if expected != actual:
        raise StorageConflictError(f"{kind} payload conflicts with existing record")


def _document(row: sqlite3.Row) -> StoredDocument:
    return StoredDocument(
        document_id=row["document_id"],
        document_hash=row["document_hash"],
        content=row["content"],
        document_type=row["document_type"],
        metadata=_loads(row["metadata_json"]),
    )


def _chunk_set(row: sqlite3.Row) -> StoredChunkSet:
    return StoredChunkSet(
        chunk_set_id=row["chunk_set_id"],
        document_id=row["document_id"],
        document_hash=row["document_hash"],
        chunking_config_id=row["chunking_config_id"],
        document_type=row["document_type"],
        title=row["title"],
        labels=_loads(row["labels_json"]),
    )


def _chunk(row: sqlite3.Row) -> StoredChunk:
    return StoredChunk(
        chunk_id=row["chunk_id"],
        chunk_set_id=row["chunk_set_id"],
        chunk_index=row["chunk_index"],
        content=row["content"],
        start_char=row["start_char"],
        end_char=row["end_char"],
    )


def _embedding(row: sqlite3.Row) -> StoredEmbedding:
    return StoredEmbedding(
        embedding_config_id=row["embedding_config_id"],
        chunk_id=row["chunk_id"],
        chunk_set_id=row["chunk_set_id"],
        chunk_index=row["chunk_index"],
        dense_vector=_loads(row["dense_vector_json"]),
        lexical_weights=_loads(row["lexical_weights_json"]),
        model_name=row["model_name"],
        provider=row["provider"],
        dimension=row["dimension"],
    )


def _candidate_metadata(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "chunk_set_id": row["chunk_set_id"],
        "document_id": row["document_id"],
        "document_hash": row["document_hash"],
        "document_type": row["document_type"],
        "title": row["title"],
        "labels": _loads(row["labels_json"]),
    }


def _matches_filters(row: sqlite3.Row, filters: dict[str, Any]) -> bool:
    equals = filters.get("equals", {})
    for key, value in equals.items():
        if row[key] != value:
            return False
    in_filter = filters.get("in", {})
    for key, values in in_filter.items():
        if row[key] not in values:
            return False
    labels_any = filters.get("labels_any")
    if labels_any:
        labels = set(_loads(row["labels_json"]))
        if not labels.intersection(labels_any):
            return False
    return True


def _dense_metric_name(metric: str | None) -> str:
    if metric in (None, "cosine", "dense_cosine"):
        return "dense_cosine"
    if metric in ("dot", "inner_product", "dense_dot", "dense_inner_product"):
        return "dense_dot"
    if metric in ("l2", "l2_distance", "dense_l2_distance"):
        return "dense_l2_distance"
    raise ValueError(f"unsupported dense metric: {metric}")


def _dense_score(query: list[float], vector: list[float], metric: str) -> float:
    if metric == "dense_l2_distance":
        return math.sqrt(sum((left - right) ** 2 for left, right in zip(query, vector)))
    dot = sum(left * right for left, right in zip(query, vector))
    if metric == "dense_dot":
        return dot
    q_norm = math.sqrt(sum(value * value for value in query))
    v_norm = math.sqrt(sum(value * value for value in vector))
    if not q_norm or not v_norm:
        return 0.0
    return dot / (q_norm * v_norm)


def _sparse_dot(query: dict[str, float], vector: dict[str, float]) -> float:
    return sum(weight * vector.get(token, 0.0) for token, weight in query.items())


def _top(candidates: list[IndexCandidate], limit: int, metric: str) -> list[IndexCandidate]:
    reverse = metric != "dense_l2_distance"
    return sorted(candidates, key=lambda candidate: candidate.score, reverse=reverse)[:limit]
