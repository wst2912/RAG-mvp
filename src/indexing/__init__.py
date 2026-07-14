from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from src.chunking.orchestrator import ChunkingOrchestrator
from src.chunking.schema import ChunkingConfig
from src.embedding.embedder import Embedder
from src.embedding.schema import EmbeddingConfig
from src.parsing import parse
from src.parsing.schema import DocumentSource, ParsingConfig
from src.storage.schema import StoredChunk, StoredChunkSet, StoredDocument, StoredEmbedding


@dataclass(frozen=True)
class IndexingError:
    error_type: str
    module: str
    reason: str
    source_ref: str | None = None
    document_id: str | None = None


@dataclass(frozen=True)
class IndexedDocumentSummary:
    document_id: str
    document_hash: str
    chunk_set_id: str
    chunk_count: int
    embedding_count: int


@dataclass(frozen=True)
class IndexingResult:
    indexed_documents: list[IndexedDocumentSummary] = field(default_factory=list)
    failed_documents: list[IndexingError] = field(default_factory=list)
    embedding_config_id: str = ""
    counts: dict[str, int] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class IndexingRequest:
    sources: list[DocumentSource]
    parsing_config: ParsingConfig = field(default_factory=ParsingConfig)
    chunking_config: ChunkingConfig = field(default_factory=ChunkingConfig)
    embedding_config: EmbeddingConfig = field(default_factory=EmbeddingConfig)
    job_metadata: dict[str, Any] = field(default_factory=dict)


class IndexingWorkflow:
    def __init__(self, repository: Any, embedder: Embedder) -> None:
        self.repository = repository
        self.embedder = embedder

    def run(self, request: IndexingRequest) -> IndexingResult:
        indexed: list[IndexedDocumentSummary] = []
        failed: list[IndexingError] = []
        warnings: list[str] = []
        counts = {"documents": 0, "chunk_sets": 0, "chunks": 0, "embeddings": 0}

        for source in request.sources:
            try:
                parsed = parse(source, request.parsing_config)
                orchestrator = ChunkingOrchestrator(request.chunking_config)
                chunk_set, chunks = orchestrator.run(parsed)
                embeddings = self.embedder.embed_docs(chunks)

                if embeddings and embeddings[0].embedding_config_id != self.embedder.embedding_config_id:
                    raise ValueError("embedding config mismatch")

                old_versions = [
                    existing
                    for existing in self.repository.list_chunk_sets(parsed.document_id)
                    if existing.document_hash != parsed.document_hash
                ]

                self.repository.save_document(
                    StoredDocument(
                        document_id=parsed.document_id,
                        document_hash=parsed.document_hash,
                        content=parsed.content,
                        document_type=parsed.document_type,
                        metadata=parsed.metadata,
                    )
                )
                self.repository.save_chunk_set(
                    StoredChunkSet(
                        chunk_set_id=chunk_set.chunk_set_id,
                        document_id=chunk_set.document_id,
                        document_hash=chunk_set.document_hash,
                        chunking_config_id=chunk_set.chunking_config_id,
                        document_type=chunk_set.document_type,
                        title=chunk_set.title,
                        labels=chunk_set.labels,
                    )
                )
                self.repository.save_chunks([StoredChunk(**chunk.__dict__) for chunk in chunks])
                self.repository.save_embeddings(
                    [
                        StoredEmbedding(
                            embedding_config_id=embedding.embedding_config_id,
                            chunk_id=embedding.chunk_id,
                            chunk_set_id=embedding.chunk_set_id,
                            chunk_index=embedding.chunk_index,
                            dense_vector=embedding.dense_vector,
                            lexical_weights=embedding.lexical_weights,
                            model_name=embedding.model_name,
                            provider=embedding.provider,
                            dimension=embedding.dimension,
                        )
                        for embedding in embeddings
                    ]
                )

                for old in old_versions:
                    self.repository.delete_document_version(old.document_id, old.document_hash)

                indexed.append(
                    IndexedDocumentSummary(
                        document_id=parsed.document_id,
                        document_hash=parsed.document_hash,
                        chunk_set_id=chunk_set.chunk_set_id,
                        chunk_count=len(chunks),
                        embedding_count=len(embeddings),
                    )
                )
                counts["documents"] += 1
                counts["chunk_sets"] += 1
                counts["chunks"] += len(chunks)
                counts["embeddings"] += len(embeddings)
            except Exception as exc:
                failed.append(
                    IndexingError(
                        error_type=_error_type(exc),
                        module=_error_module(exc),
                        reason=str(exc),
                        source_ref=source.source_ref,
                        document_id=source.document_id,
                    )
                )

        return IndexingResult(
            indexed_documents=indexed,
            failed_documents=failed,
            embedding_config_id=self.embedder.embedding_config_id,
            counts=counts,
            warnings=warnings,
        )


def _error_type(exc: Exception) -> str:
    if isinstance(exc, (ValueError, TypeError)):
        return "invalid_input"
    if isinstance(exc, OSError):
        return "processing_failed"
    return "processing_failed"


def _error_module(exc: Exception) -> str:
    if isinstance(exc, OSError):
        return "parsing"
    return "indexing"

__all__ = [
    "IndexedDocumentSummary",
    "IndexingError",
    "IndexingRequest",
    "IndexingResult",
    "IndexingWorkflow",
]
