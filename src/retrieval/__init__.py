from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from src.embedding.embedder import Embedder
from src.ranking import rank
from src.ranking.schema import RankedResult, RankingConfig, RankingFilter, RankingRequest
from src.storage.schema import IndexSearchRequest, StoredChunk


@dataclass(frozen=True)
class RetrievalFailure:
    rank: int
    chunk_id: str
    error_type: str
    module: str
    reason: str


@dataclass(frozen=True)
class RetrievalChunkResult:
    rank: int
    chunk: StoredChunk
    ranking: RankedResult
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class RetrievalResult:
    query: str
    embedding_config_id: str
    results: list[RetrievalChunkResult]
    failed_results: list[RetrievalFailure]
    candidate_count: int
    debug: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class RetrievalRequest:
    query: str
    top_k: int | None = None
    dense_limit: int | None = None
    sparse_limit: int | None = None
    metadata_filters: dict[str, Any] | None = None
    ranking_config: RankingConfig = field(default_factory=RankingConfig)
    ranking_filters: list[RankingFilter] = field(default_factory=list)
    request_metadata: dict[str, Any] = field(default_factory=dict)


class RetrievalWorkflow:
    def __init__(self, repository: Any, embedder: Embedder) -> None:
        self.repository = repository
        self.embedder = embedder

    def run(self, request: RetrievalRequest) -> RetrievalResult:
        if not request.query.strip():
            raise ValueError("query must not be empty")

        query_embedding = self.embedder.embed_query(request.query)
        top_k = request.top_k or request.ranking_config.default_top_k or 5
        dense_limit = request.dense_limit or max(top_k * 5, top_k)
        sparse_limit = request.sparse_limit or max(top_k * 5, top_k)
        index_request = IndexSearchRequest(
            embedding_config_id=query_embedding.embedding_config_id,
            query_dense_vector=query_embedding.dense_vector,
            query_lexical_weights=query_embedding.lexical_weights,
            dense_metric="cosine",
            dense_limit=dense_limit,
            sparse_limit=sparse_limit,
            metadata_filters=request.metadata_filters,
        )
        candidates = self.repository.search_index(index_request)
        ranked = rank(
            RankingRequest(
                candidates=candidates,
                config=request.ranking_config,
                top_k=top_k,
                filters=request.ranking_filters,
                request_metadata=request.request_metadata,
            )
        )

        chunks_by_id = {chunk.chunk_id: chunk for chunk in self.repository.get_chunks([item.chunk_id for item in ranked])}
        results: list[RetrievalChunkResult] = []
        failed: list[RetrievalFailure] = []
        for item in ranked:
            chunk = chunks_by_id.get(item.chunk_id)
            if chunk is None:
                failed.append(
                    RetrievalFailure(
                        rank=item.rank,
                        chunk_id=item.chunk_id,
                        error_type="not_found",
                        module="storage",
                        reason="ranked chunk could not be hydrated",
                    )
                )
                continue
            results.append(RetrievalChunkResult(rank=item.rank, chunk=chunk, ranking=item, metadata=item.metadata))

        return RetrievalResult(
            query=request.query,
            embedding_config_id=query_embedding.embedding_config_id,
            results=results,
            failed_results=failed,
            candidate_count=len(candidates),
            debug={
                "ranked_count": len(ranked),
                "hydrated_count": len(results),
                "failed_count": len(failed),
            },
        )

__all__ = [
    "RetrievalChunkResult",
    "RetrievalFailure",
    "RetrievalRequest",
    "RetrievalResult",
    "RetrievalWorkflow",
]

