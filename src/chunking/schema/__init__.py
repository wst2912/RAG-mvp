from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ChunkingConfig:
    chunk_size: int = 1000
    chunk_overlap: int = 100
    chunking_config_id: str = "plain_text_v1"

    def __post_init__(self) -> None:
        if self.chunk_size <= 0:
            raise ValueError("chunk_size must be positive")
        if self.chunk_overlap < 0:
            raise ValueError("chunk_overlap must be non-negative")
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError("chunk_overlap must be smaller than chunk_size")


@dataclass(frozen=True)
class ChunkSet:
    chunk_set_id: str
    document_id: str
    document_hash: str
    chunking_config_id: str
    document_type: str
    title: str | None = None
    labels: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Chunk:
    chunk_id: str
    chunk_set_id: str
    chunk_index: int
    content: str
    start_char: int
    end_char: int

