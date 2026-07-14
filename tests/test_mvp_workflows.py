from __future__ import annotations

import unittest

from src.embedding import Embedder, EmbeddingConfig
from src.indexing import IndexingRequest, IndexingWorkflow
from src.parsing.schema import DocumentSource
from src.retrieval import RetrievalRequest, RetrievalWorkflow
from src.runtime import RAGSession, RAGSessionConfig
from src.storage.repository import StorageRepository


class RAGMVPWorkflowTests(unittest.TestCase):
    def setUp(self) -> None:
        self.repository = StorageRepository.open()
        self.embedding_config = EmbeddingConfig(
            provider="hash_embedding",
            model_name="local-hash-mvp",
            use_fp16=False,
            normalize=True,
            dimension=32,
        )
        self.embedder = Embedder.load(self.embedding_config)

    def tearDown(self) -> None:
        self.repository.close()

    def test_index_and_retrieve(self) -> None:
        indexing = IndexingWorkflow(self.repository, self.embedder)
        result = indexing.run(
            IndexingRequest(
                sources=[
                    DocumentSource("doc-python", content="Python uses sqlite for local storage.", document_id="doc-python"),
                    DocumentSource("doc-tea", content="Tea leaves need hot water.", document_id="doc-tea"),
                ]
            )
        )

        self.assertEqual(result.failed_documents, [])
        self.assertEqual(result.counts["documents"], 2)

        retrieval = RetrievalWorkflow(self.repository, self.embedder)
        retrieved = retrieval.run(RetrievalRequest(query="sqlite storage", top_k=2))

        self.assertEqual(retrieved.failed_results, [])
        self.assertGreaterEqual(len(retrieved.results), 1)
        self.assertIn("sqlite", retrieved.results[0].chunk.content.lower())

    def test_document_update_deletes_old_version(self) -> None:
        indexing = IndexingWorkflow(self.repository, self.embedder)
        indexing.run(
            IndexingRequest(
                sources=[
                    DocumentSource("doc", content="old stale text", document_id="doc"),
                ]
            )
        )
        indexing.run(
            IndexingRequest(
                sources=[
                    DocumentSource("doc", content="new fresh text", document_id="doc"),
                ]
            )
        )

        retrieval = RetrievalWorkflow(self.repository, self.embedder)
        retrieved = retrieval.run(RetrievalRequest(query="stale", top_k=5))

        self.assertTrue(all("old stale text" not in item.chunk.content for item in retrieved.results))

    def test_session_reuses_shared_components(self) -> None:
        with RAGSession(RAGSessionConfig(embedding=self.embedding_config)) as session:
            index_result = session.index(
                IndexingRequest(
                    sources=[
                        DocumentSource("doc", content="shared session retrieval", document_id="doc"),
                    ]
                )
            )
            self.assertEqual(index_result.failed_documents, [])

            retrieved = session.retrieve(RetrievalRequest(query="session", top_k=1))
            self.assertEqual(len(retrieved.results), 1)


if __name__ == "__main__":
    unittest.main()
