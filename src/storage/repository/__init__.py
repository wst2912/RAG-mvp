from __future__ import annotations

from src.storage.backends.local_sqlite import LocalSQLiteRepository

StorageRepository = LocalSQLiteRepository

__all__ = ["StorageRepository", "LocalSQLiteRepository"]

