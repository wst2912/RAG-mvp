from __future__ import annotations

from collections import defaultdict

from src.ranking.schema import (
    RankedResult,
    RankingConfig,
    RankingFilter,
    RankingRequest,
    ScoreBreakdown,
    SourceScore,
)
from src.storage.schema import IndexCandidate

KNOWN_METRICS = {
    "dense_dot",
    "dense_cosine",
    "dense_inner_product",
    "dense_l2_distance",
    "sparse_lexical_dot",
    "sparse_bm25",
    "sparse_tfidf",
    "hybrid_weighted_sum",
    "hybrid_rrf",
}


def rank(request: RankingRequest) -> list[RankedResult]:
    if request.config.strategy != "rrf":
        raise ValueError(f"unsupported ranking strategy: {request.config.strategy}")
    _validate_metrics(request)
    candidates_by_source = _rank_by_source(request.candidates)
    grouped: dict[tuple[str, str], dict[str, SourceScore]] = defaultdict(dict)
    metadata_by_key: dict[tuple[str, str], dict] = {}

    for source, candidates in candidates_by_source.items():
        weight = _source_weight(source, request.config)
        for source_rank, candidate in enumerate(candidates):
            key = (candidate.embedding_config_id, candidate.chunk_id)
            source_key = f"{candidate.score_source}:{candidate.score_metric}"
            if source_key in grouped[key]:
                raise ValueError(f"duplicate candidate for {key} and {source_key}")
            contribution = weight / (request.config.rrf_k + source_rank)
            grouped[key][source_key] = SourceScore(
                source=candidate.score_source,
                rank=source_rank,
                raw_score=candidate.score,
                score_metric=candidate.score_metric,
                weight=weight,
                contribution=contribution,
            )
            metadata_by_key.setdefault(key, {}).update(candidate.metadata)

    results: list[RankedResult] = []
    for (embedding_config_id, chunk_id), sources in grouped.items():
        final_score = sum(source.contribution for source in sources.values())
        best_rank = min(source.rank for source in sources.values()) if sources else None
        matched_sources = sorted({source.source for source in sources.values()})
        breakdown = ScoreBreakdown(
            strategy="rrf",
            final_score=final_score,
            sources=sources,
            best_source_rank=best_rank,
        )
        results.append(
            RankedResult(
                chunk_id=chunk_id,
                embedding_config_id=embedding_config_id,
                rank=0,
                final_score=final_score,
                matched_sources=matched_sources,
                score_breakdown=breakdown,
                metadata=metadata_by_key.get((embedding_config_id, chunk_id), {}),
            )
        )

    results = _apply_filters(results, request.filters)
    results.sort(key=lambda result: (-result.final_score, result.score_breakdown.best_source_rank or 0, result.chunk_id))
    limited = results[: request.effective_top_k()]
    return [
        RankedResult(
            chunk_id=result.chunk_id,
            embedding_config_id=result.embedding_config_id,
            rank=index,
            final_score=result.final_score,
            matched_sources=result.matched_sources,
            score_breakdown=result.score_breakdown,
            metadata=result.metadata,
        )
        for index, result in enumerate(limited)
    ]


def _validate_metrics(request: RankingRequest) -> None:
    if request.config.unknown_metric_policy != "error":
        return
    unknown = [candidate.score_metric for candidate in request.candidates if candidate.score_metric not in KNOWN_METRICS]
    if unknown:
        raise ValueError(f"unknown score metrics: {sorted(set(unknown))}")


def _rank_by_source(candidates: list[IndexCandidate]) -> dict[str, list[IndexCandidate]]:
    groups: dict[str, list[IndexCandidate]] = defaultdict(list)
    for candidate in candidates:
        groups[f"{candidate.score_source}:{candidate.score_metric}"].append(candidate)
    for source, source_candidates in groups.items():
        metric = source.split(":", 1)[1]
        reverse = metric != "dense_l2_distance"
        groups[source] = sorted(source_candidates, key=lambda candidate: candidate.score, reverse=reverse)
    return groups


def _source_weight(source: str, config: RankingConfig) -> float:
    if source.startswith("dense:"):
        return config.dense_weight
    if source.startswith("sparse:"):
        return config.sparse_weight
    if source.startswith("hybrid:"):
        return config.hybrid_weight
    return 1.0


def _apply_filters(results: list[RankedResult], filters: list[RankingFilter]) -> list[RankedResult]:
    filtered = results
    for ranking_filter in filters:
        if ranking_filter.filter_type == "min_final_score":
            threshold = float(ranking_filter.params.get("score", 0.0))
            filtered = [result for result in filtered if result.final_score >= threshold]
        elif ranking_filter.filter_type == "required_sources":
            required = set(ranking_filter.params.get("sources", []))
            filtered = [result for result in filtered if required.issubset(result.matched_sources)]
    return filtered

__all__ = [
    "RankedResult",
    "RankingConfig",
    "RankingFilter",
    "RankingRequest",
    "ScoreBreakdown",
    "SourceScore",
    "rank",
]

