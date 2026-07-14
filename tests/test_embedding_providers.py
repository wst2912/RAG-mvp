from __future__ import annotations

import unittest

from src.chunking.schema import Chunk
from src.embedding import Embedder, EmbeddingConfig


class EmbeddingProviderTests(unittest.TestCase):
    def test_default_config_targets_bge_m3(self) -> None:
        config = EmbeddingConfig()

        self.assertEqual(config.provider, "flag_embedding")
        self.assertEqual(config.model_name, "BAAI/bge-m3")

    def test_hash_provider_uses_same_embedder_contract(self) -> None:
        embedder = Embedder.load(
            EmbeddingConfig(
                provider="hash_embedding",
                model_name="local-hash-mvp",
                use_fp16=False,
                normalize=True,
                dimension=16,
            )
        )
        chunk = Chunk(
            chunk_id="chunk-1",
            chunk_set_id="chunk-set-1",
            chunk_index=0,
            content="provider contract",
            start_char=0,
            end_char=17,
        )

        doc_embeddings = embedder.embed_docs([chunk])
        query_embedding = embedder.embed_query("provider")

        self.assertEqual(len(doc_embeddings), 1)
        self.assertEqual(doc_embeddings[0].provider, "hash_embedding")
        self.assertEqual(len(doc_embeddings[0].dense_vector), 16)
        self.assertEqual(len(query_embedding.dense_vector), 16)


if __name__ == "__main__":
    unittest.main()

