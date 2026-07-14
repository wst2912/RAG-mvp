from __future__ import annotations

from src.parsing.schema import ParsedDocument

from ..schema import Chunk, ChunkSet, ChunkingConfig
from ..schema.id_generation import make_chunk_id, make_chunk_set_id


class ChunkingOrchestrator:
    def __init__(self, config: ChunkingConfig | None = None) -> None:
        self.config = config or ChunkingConfig()

    def run(self, document: ParsedDocument) -> tuple[ChunkSet, list[Chunk]]:
        metadata = document.metadata or {}
        chunk_set_id = make_chunk_set_id(
            document.document_id,
            document.document_hash,
            self.config.chunking_config_id,
        )
        chunk_set = ChunkSet(
            chunk_set_id=chunk_set_id,
            document_id=document.document_id,
            document_hash=document.document_hash,
            chunking_config_id=self.config.chunking_config_id,
            document_type=document.document_type,
            title=metadata.get("title"),
            labels=list(metadata.get("labels", [])),
        )
        chunks = self._split(document.content, chunk_set_id)
        return chunk_set, chunks

    def _split(self, content: str, chunk_set_id: str) -> list[Chunk]:
        if content == "":
            return []

        chunks: list[Chunk] = []
        start = 0
        index = 0
        step = self.config.chunk_size - self.config.chunk_overlap
        while start < len(content):
            end = min(len(content), start + self.config.chunk_size)
            chunks.append(
                Chunk(
                    chunk_id=make_chunk_id(chunk_set_id, index),
                    chunk_set_id=chunk_set_id,
                    chunk_index=index,
                    content=content[start:end],
                    start_char=start,
                    end_char=end,
                )
            )
            if end == len(content):
                break
            start += step
            index += 1
        return chunks

