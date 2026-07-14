from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from src.embedding import Embedder, EmbeddingConfig
from src.indexing import IndexingRequest, IndexingResult, IndexingWorkflow
from src.retrieval import RetrievalRequest, RetrievalResult, RetrievalWorkflow
from src.storage.repository import StorageRepository


@dataclass(frozen=True)
class RAGSessionConfig:
    storage: dict[str, Any] | str | Path | None = None
    embedding: EmbeddingConfig = field(default_factory=EmbeddingConfig)


class RAGSession:
    def __init__(self, config: RAGSessionConfig | None = None) -> None:
        self.config = config or RAGSessionConfig()
        self.repository = StorageRepository.open(self.config.storage)
        self.embedder = Embedder.load(self.config.embedding)
        self.indexing = IndexingWorkflow(self.repository, self.embedder)
        self.retrieval = RetrievalWorkflow(self.repository, self.embedder)

    def __enter__(self) -> "RAGSession":
        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        self.close()

    def close(self) -> None:
        self.repository.close()

    def index(self, request: IndexingRequest) -> IndexingResult:
        return self.indexing.run(request)

    def retrieve(self, request: RetrievalRequest) -> RetrievalResult:
        return self.retrieval.run(request)


__all__ = ["RAGSession", "RAGSessionConfig"]

