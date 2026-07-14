from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class EmbeddingConfig:
    embedding_config_id: str | None = None
    provider: str = "flag_embedding"
    model_name: str = "BAAI/bge-m3"
    batch_size: int = 12
    max_length: int = 8192
    use_fp16: bool = True
    normalize: bool = False
    dimension: int = 1024
    cache_dir: str | None = "embeddings/huggingface"

    def resolved_id(self) -> str:
        if self.embedding_config_id:
            return self.embedding_config_id
        identity = {
            "provider": self.provider,
            "model_name": self.model_name,
            "max_length": self.max_length,
            "use_fp16": self.use_fp16,
            "normalize": self.normalize,
            "dimension": self.dimension,
            "capabilities": ["dense", "lexical_sparse"],
        }
        payload = json.dumps(identity, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class DocumentEmbedding:
    chunk_id: str
    chunk_set_id: str
    chunk_index: int
    embedding_config_id: str
    dense_vector: list[float]
    lexical_weights: dict[str, float]
    model_name: str
    provider: str
    dimension: int
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class QueryEmbedding:
    query: str
    embedding_config_id: str
    dense_vector: list[float]
    lexical_weights: dict[str, float]
    model_name: str
    provider: str
    dimension: int
