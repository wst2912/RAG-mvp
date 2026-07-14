from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class StoredDocument:
    document_id: str
    document_hash: str
    content: str
    document_type: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class StoredChunkSet:
    chunk_set_id: str
    document_id: str
    document_hash: str
    chunking_config_id: str
    document_type: str
    title: str | None = None
    labels: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class StoredChunk:
    chunk_id: str
    chunk_set_id: str
    chunk_index: int
    content: str
    start_char: int
    end_char: int


@dataclass(frozen=True)
class StoredEmbedding:
    embedding_config_id: str
    chunk_id: str
    chunk_set_id: str
    chunk_index: int
    dense_vector: list[float]
    lexical_weights: dict[str, float]
    model_name: str
    provider: str
    dimension: int


@dataclass(frozen=True)
class IndexSearchRequest:
    embedding_config_id: str
    query_dense_vector: list[float] | None = None
    query_lexical_weights: dict[str, float] | None = None
    dense_metric: str | None = None
    dense_limit: int | None = None
    sparse_limit: int | None = None
    metadata_filters: dict[str, Any] | None = None

    def validate(self) -> None:
        if not self.embedding_config_id:
            raise ValueError("embedding_config_id is required")
        if self.query_dense_vector is None and self.query_lexical_weights is None:
            raise ValueError("at least one query signal is required")
        if self.query_dense_vector is not None and (self.dense_limit is None or self.dense_limit <= 0):
            raise ValueError("dense_limit must be positive when query_dense_vector is provided")
        if self.query_lexical_weights is not None and (self.sparse_limit is None or self.sparse_limit <= 0):
            raise ValueError("sparse_limit must be positive when query_lexical_weights is provided")


@dataclass(frozen=True)
class IndexCandidate:
    chunk_id: str
    embedding_config_id: str
    score: float
    score_source: str
    score_metric: str
    metadata: dict[str, Any] = field(default_factory=dict)

