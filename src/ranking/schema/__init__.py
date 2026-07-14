from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from src.storage.schema import IndexCandidate


@dataclass(frozen=True)
class RankingConfig:
    strategy: str = "rrf"
    default_top_k: int | None = 5
    rrf_k: int = 60
    dense_weight: float = 1.0
    sparse_weight: float = 1.0
    hybrid_weight: float = 1.0
    unknown_metric_policy: str = "error"
    tie_breakers: list[str] = field(default_factory=lambda: ["final_score", "best_source_rank", "chunk_id"])


@dataclass(frozen=True)
class RankingFilter:
    filter_type: str
    params: dict[str, Any] = field(default_factory=dict)
    phase: str = "post_fusion"


@dataclass(frozen=True)
class RankingRequest:
    candidates: list[IndexCandidate]
    config: RankingConfig
    top_k: int | None = None
    filters: list[RankingFilter] = field(default_factory=list)
    request_metadata: dict[str, Any] = field(default_factory=dict)

    def effective_top_k(self) -> int:
        top_k = self.top_k if self.top_k is not None else self.config.default_top_k
        if top_k is None or top_k <= 0:
            raise ValueError("top_k or config.default_top_k must be positive")
        return top_k


@dataclass(frozen=True)
class SourceScore:
    source: str
    rank: int
    raw_score: float
    score_metric: str
    normalized_score: float | None = None
    weight: float = 1.0
    contribution: float = 0.0


@dataclass(frozen=True)
class ScoreBreakdown:
    strategy: str
    final_score: float
    sources: dict[str, SourceScore]
    best_source_rank: int | None = None
    notes: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class RankedResult:
    chunk_id: str
    embedding_config_id: str
    rank: int
    final_score: float
    matched_sources: list[str]
    score_breakdown: ScoreBreakdown
    metadata: dict[str, Any] = field(default_factory=dict)

