from __future__ import annotations

import hashlib
import math
import re
from collections import Counter
from dataclasses import dataclass
from typing import Protocol

from src.embedding.schema import EmbeddingConfig

TOKEN_RE = re.compile(r"\w+", re.UNICODE)


@dataclass(frozen=True)
class ProviderEmbedding:
    dense_vector: list[float]
    lexical_weights: dict[str, float]


class EmbeddingProvider(Protocol):
    provider: str
    model_name: str
    dimension: int

    @classmethod
    def load(cls, config: EmbeddingConfig) -> "EmbeddingProvider":
        ...

    def validate_ready(self) -> None:
        ...

    def encode_docs(self, texts: list[str]) -> list[ProviderEmbedding]:
        ...

    def encode_query(self, query: str) -> ProviderEmbedding:
        ...


class HashEmbeddingProvider:
    provider = "hash_embedding"

    def __init__(self, config: EmbeddingConfig) -> None:
        self.config = config
        self.model_name = config.model_name
        self.dimension = config.dimension

    @classmethod
    def load(cls, config: EmbeddingConfig) -> "HashEmbeddingProvider":
        return cls(config)

    def validate_ready(self) -> None:
        self.encode_query("smoke test")

    def encode_docs(self, texts: list[str]) -> list[ProviderEmbedding]:
        return [self._encode(text) for text in texts]

    def encode_query(self, query: str) -> ProviderEmbedding:
        return self._encode(query)

    def _encode(self, text: str) -> ProviderEmbedding:
        return ProviderEmbedding(dense_vector=self._dense(text), lexical_weights=self._lexical(text))

    def _dense(self, text: str) -> list[float]:
        vector = [0.0] * self.config.dimension
        for token in tokenize(text)[: self.config.max_length]:
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            bucket = int.from_bytes(digest[:4], "big") % self.config.dimension
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vector[bucket] += sign
        if self.config.normalize:
            vector = normalize_dense(vector)
        return vector

    def _lexical(self, text: str) -> dict[str, float]:
        counts = Counter(tokenize(text)[: self.config.max_length])
        return {token: float(count) for token, count in counts.items()}


def tokenize(text: str) -> list[str]:
    return [match.group(0).lower() for match in TOKEN_RE.finditer(text)]


def normalize_dense(vector: list[float]) -> list[float]:
    norm = math.sqrt(sum(value * value for value in vector))
    if not norm:
        return vector
    return [value / norm for value in vector]


PROVIDER_REGISTRY: dict[str, type[EmbeddingProvider]] = {
    "hash_embedding": HashEmbeddingProvider,
}


def register_provider(name: str, provider_cls: type[EmbeddingProvider]) -> None:
    PROVIDER_REGISTRY[name] = provider_cls


def load_provider(config: EmbeddingConfig) -> EmbeddingProvider:
    if config.provider not in PROVIDER_REGISTRY:
        if config.provider == "flag_embedding":
            from src.embedding.providers.flag_embedding import FlagEmbeddingProvider

            register_provider("flag_embedding", FlagEmbeddingProvider)
        else:
            raise ValueError(f"unsupported embedding provider: {config.provider}")
    provider = PROVIDER_REGISTRY[config.provider].load(config)
    provider.validate_ready()
    return provider


__all__ = [
    "EmbeddingProvider",
    "HashEmbeddingProvider",
    "ProviderEmbedding",
    "load_provider",
    "normalize_dense",
    "register_provider",
    "tokenize",
]
