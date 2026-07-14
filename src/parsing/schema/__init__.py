from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ParsingConfig:
    encoding: str = "utf-8"
    default_document_type: str = "text"


@dataclass(frozen=True)
class DocumentSource:
    source_ref: str
    content: str | None = None
    document_id: str | None = None
    document_type: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    encoding: str | None = None

    def read_text(self, config: ParsingConfig) -> str:
        if self.content is not None:
            return self.content
        encoding = self.encoding or config.encoding
        return Path(self.source_ref).read_text(encoding=encoding)


@dataclass(frozen=True)
class ParsedDocument:
    document_id: str
    document_hash: str
    content: str
    document_type: str
    metadata: dict[str, Any] = field(default_factory=dict)

