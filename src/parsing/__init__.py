from __future__ import annotations

import hashlib
from pathlib import Path

from .schema import DocumentSource, ParsedDocument, ParsingConfig


def stable_document_id(source: DocumentSource) -> str:
    if source.document_id:
        return source.document_id
    return hashlib.sha256(source.source_ref.encode("utf-8")).hexdigest()


def stable_document_hash(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def parse(source: DocumentSource, config: ParsingConfig | None = None) -> ParsedDocument:
    config = config or ParsingConfig()
    content = source.read_text(config)
    metadata = dict(source.metadata)
    if "title" not in metadata and source.content is None:
        metadata["title"] = Path(source.source_ref).name
    document_type = source.document_type or config.default_document_type
    return ParsedDocument(
        document_id=stable_document_id(source),
        document_hash=stable_document_hash(content),
        content=content,
        document_type=document_type,
        metadata=metadata,
    )

