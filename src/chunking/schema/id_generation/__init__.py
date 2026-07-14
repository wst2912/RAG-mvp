from __future__ import annotations

import hashlib


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def make_chunk_set_id(document_id: str, document_hash: str, chunking_config_id: str) -> str:
    return _digest(f"{document_id}:{document_hash}:{chunking_config_id}")


def make_chunk_id(chunk_set_id: str, chunk_index: int) -> str:
    return _digest(f"{chunk_set_id}:{chunk_index}")

