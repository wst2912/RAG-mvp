from __future__ import annotations

from typing import Any

from src.embedding.providers import ProviderEmbedding, normalize_dense
from src.embedding.schema import EmbeddingConfig


class FlagEmbeddingProvider:
    provider = "flag_embedding"

    def __init__(self, config: EmbeddingConfig, model: Any) -> None:
        self.config = config
        self.model = model
        self.model_name = config.model_name
        self.dimension = config.dimension

    @classmethod
    def load(cls, config: EmbeddingConfig) -> "FlagEmbeddingProvider":
        try:
            from FlagEmbedding import BGEM3FlagModel
        except ImportError as exc:
            raise RuntimeError(
                "FlagEmbedding provider requires the 'FlagEmbedding' package. "
                "Install it to use provider='flag_embedding' with BAAI/bge-m3."
            ) from exc

        model = BGEM3FlagModel(
            config.model_name,
            normalize_embeddings=config.normalize,
            use_fp16=config.use_fp16,
            cache_dir=config.cache_dir,
            batch_size=config.batch_size,
            query_max_length=config.max_length,
            passage_max_length=config.max_length,
            return_dense=True,
            return_sparse=True,
            return_colbert_vecs=False,
        )
        return cls(config=config, model=model)

    def validate_ready(self) -> None:
        self.encode_query("smoke test")

    def encode_docs(self, texts: list[str]) -> list[ProviderEmbedding]:
        return self._encode(texts)

    def encode_query(self, query: str) -> ProviderEmbedding:
        return self._encode([query])[0]

    def _encode(self, texts: list[str]) -> list[ProviderEmbedding]:
        output = self.model.encode(
            texts,
            batch_size=self.config.batch_size,
            max_length=self.config.max_length,
            return_dense=True,
            return_sparse=True,
            return_colbert_vecs=False,
        )
        dense_vectors = output["dense_vecs"]
        lexical_weights = output["lexical_weights"]
        encoded: list[ProviderEmbedding] = []
        for dense_vector, lexical_weight in zip(dense_vectors, lexical_weights, strict=True):
            dense = _to_float_list(dense_vector)
            if self.config.normalize:
                dense = normalize_dense(dense)
            self.dimension = len(dense)
            encoded.append(
                ProviderEmbedding(
                    dense_vector=dense,
                    lexical_weights={str(token): float(weight) for token, weight in dict(lexical_weight).items()},
                )
            )
        return encoded


def _to_float_list(vector: Any) -> list[float]:
    if hasattr(vector, "tolist"):
        vector = vector.tolist()
    return [float(value) for value in vector]


__all__ = ["FlagEmbeddingProvider"]
