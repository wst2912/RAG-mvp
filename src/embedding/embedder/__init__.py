from __future__ import annotations

from src.chunking.schema import Chunk
from src.embedding.providers import EmbeddingProvider, load_provider
from src.embedding.schema import DocumentEmbedding, EmbeddingConfig, QueryEmbedding


class Embedder:
    def __init__(self, config: EmbeddingConfig, provider: EmbeddingProvider) -> None:
        self.config = config
        self.provider = provider
        self.embedding_config_id = config.resolved_id()

    @classmethod
    def load(cls, config: EmbeddingConfig | None = None) -> "Embedder":
        resolved_config = config or EmbeddingConfig()
        return cls(resolved_config, load_provider(resolved_config))

    def embed_docs(self, chunks: list[Chunk]) -> list[DocumentEmbedding]:
        outputs = self.provider.encode_docs([chunk.content for chunk in chunks])
        return [
            DocumentEmbedding(
                chunk_id=chunk.chunk_id,
                chunk_set_id=chunk.chunk_set_id,
                chunk_index=chunk.chunk_index,
                embedding_config_id=self.embedding_config_id,
                dense_vector=output.dense_vector,
                lexical_weights=output.lexical_weights,
                model_name=self.provider.model_name,
                provider=self.provider.provider,
                dimension=len(output.dense_vector),
            )
            for chunk, output in zip(chunks, outputs, strict=True)
        ]

    def embed_query(self, query: str) -> QueryEmbedding:
        output = self.provider.encode_query(query)
        return QueryEmbedding(
            query=query,
            embedding_config_id=self.embedding_config_id,
            dense_vector=output.dense_vector,
            lexical_weights=output.lexical_weights,
            model_name=self.provider.model_name,
            provider=self.provider.provider,
            dimension=len(output.dense_vector),
        )
