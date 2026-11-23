"""Database connection management and a backend-agnostic repository.

The primary backend is MongoDB (PyMongo). When no MongoDB server is configured
or reachable, the same repository interface is backed by ``mongomock`` with a
JSON snapshot on disk. Application code never needs to know which one is active.
"""
from __future__ import annotations

import json
import logging
import threading
from datetime import datetime, timezone
from typing import Any, Iterable

import mongomock
from pymongo import ASCENDING, DESCENDING, MongoClient

from app.config import settings

logger = logging.getLogger(__name__)

COLLECTIONS = (
    "users",
    "battery_units",
    "sensor_readings",
    "predictions",
    "fault_logs",
    "maintenance_records",
    "alerts",
    "edge_device_logs",
)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def serialize(value: Any) -> Any:
    """Convert database values into JSON-safe Python values."""
    if isinstance(value, list):
        return [serialize(item) for item in value]
    if isinstance(value, dict):
        return {str(key): serialize(item) for key, item in value.items() if key != "_id"}
    if isinstance(value, datetime):
        return value.isoformat()
    return value


class DatabaseRepository:
    """Thread-safe document repository with MongoDB and local backends."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self.backend = "local"
        self.connection_info = "mongomock in-process store"
        self._client: Any = None
        self._database: Any = None
        self._connect()

    def _connect(self) -> None:
        if not settings.force_local_db and settings.mongodb_uri:
            try:
                client = MongoClient(
                    settings.mongodb_uri,
                    serverSelectionTimeoutMS=settings.mongodb_timeout_ms,
                    connectTimeoutMS=settings.mongodb_timeout_ms,
                    retryWrites=True,
                )
                client.admin.command("ping")
                self._client = client
                self._database = client[settings.mongodb_db]
                self.backend = "mongodb"
                self.connection_info = f"MongoDB ({settings.mongodb_db})"
                logger.info("Connected to MongoDB: %s", settings.mongodb_db)
            except Exception as exc:  # pragma: no cover - depends on environment
                logger.warning("MongoDB unavailable (%s); using local persistent store", type(exc).__name__)

        if self._database is None:
            self._client = mongomock.MongoClient()
            self._database = self._client[settings.mongodb_db]
            self.backend = "local"
            self._load_snapshot()
            self.connection_info = (
                "mongomock in-process store with JSON snapshot "
                "(set MONGODB_URI for MongoDB/Atlas)"
            )
            logger.info("Using local persistent database backend")

        self._create_indexes()

    def _create_indexes(self) -> None:
        index_specs: dict[str, list[tuple[str, int]]] = {
            "battery_units": [("battery_id", ASCENDING)],
            "sensor_readings": [("battery_id", ASCENDING), ("timestamp", DESCENDING)],
            "predictions": [("battery_id", ASCENDING), ("timestamp", DESCENDING)],
            "fault_logs": [("battery_id", ASCENDING), ("detected_at", DESCENDING)],
            "maintenance_records": [("battery_id", ASCENDING), ("created_at", DESCENDING)],
            "alerts": [("created_at", DESCENDING), ("resolved", ASCENDING)],
            "edge_device_logs": [("timestamp", DESCENDING)],
            "users": [("username", ASCENDING)],
        }
        for collection, indexes in index_specs.items():
            try:
                for field, direction in indexes:
                    self._database[collection].create_index([(field, direction)])
            except Exception as exc:  # pragma: no cover - backend specific
                logger.debug("Index creation skipped for %s: %s", collection, exc)

    def _collection(self, name: str) -> Any:
        if name not in COLLECTIONS:
            raise ValueError(f"Unknown collection: {name}")
        return self._database[name]

    # ------------------------------------------------------------------
    # CRUD primitives
    # ------------------------------------------------------------------
    def insert_one(self, collection: str, document: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            result = self._collection(collection).insert_one(dict(document))
            stored = dict(document)
            stored["_id"] = result.inserted_id
            return serialize(stored)

    def insert_many(self, collection: str, documents: list[dict[str, Any]]) -> int:
        if not documents:
            return 0
        with self._lock:
            result = self._collection(collection).insert_many([dict(doc) for doc in documents])
            return len(result.inserted_ids)

    def find_one(
        self,
        collection: str,
        query: dict[str, Any] | None = None,
        projection: dict[str, Any] | None = None,
        sort: dict[str, int] | None = None,
    ) -> dict[str, Any] | None:
        with self._lock:
            if sort:
                cursor = self._collection(collection).find(query or {}, projection).sort(list(sort.items())).limit(1)
                doc = next(cursor, None)
            else:
                doc = self._collection(collection).find_one(query or {}, projection)
            return serialize(doc) if doc else None

    def find(
        self,
        collection: str,
        query: dict[str, Any] | None = None,
        sort: dict[str, int] | None = None,
        limit: int | None = None,
        projection: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        with self._lock:
            cursor = self._collection(collection).find(query or {}, projection)
            if sort:
                cursor = cursor.sort(list(sort.items()))
            if limit:
                cursor = cursor.limit(limit)
            return [serialize(doc) for doc in cursor]

    def count_documents(self, collection: str, query: dict[str, Any] | None = None) -> int:
        with self._lock:
            return int(self._collection(collection).count_documents(query or {}))

    def update_one(
        self,
        collection: str,
        query: dict[str, Any],
        update: dict[str, Any],
        upsert: bool = False,
    ) -> int:
        with self._lock:
            result = self._collection(collection).update_one(query, update, upsert=upsert)
            return int(result.modified_count or (1 if result.upserted_id else 0))

    def delete_many(self, collection: str, query: dict[str, Any]) -> int:
        with self._lock:
            return int(self._collection(collection).delete_many(query).deleted_count)

    def distinct(self, collection: str, field: str) -> list[Any]:
        with self._lock:
            return list(self._collection(collection).distinct(field))

    # ------------------------------------------------------------------
    # Local snapshot persistence
    # ------------------------------------------------------------------
    def flush(self) -> None:
        """Persist the local backend to disk (no-op for MongoDB)."""
        if self.backend != "local":
            return
        path = settings.local_db_path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self._lock:
            payload = {
                name: [serialize(doc) for doc in self._collection(name).find({})]
                for name in COLLECTIONS
            }
            temp = path.with_suffix(".tmp")
            temp.write_text(json.dumps(payload, default=str), encoding="utf-8")
            temp.replace(path)

    def _load_snapshot(self) -> None:
        path = settings.local_db_path
        if not path.exists():
            return
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            for name, documents in payload.items():
                if name in COLLECTIONS and isinstance(documents, list):
                    if documents:
                        self._collection(name).insert_many(documents)
            logger.info("Restored local database snapshot from %s", path.name)
        except Exception as exc:  # pragma: no cover - corrupt snapshot guard
            logger.warning("Could not restore local snapshot: %s", exc)

    def stats(self) -> dict[str, Any]:
        return {
            "backend": self.backend,
            "connection": self.connection_info,
            "collections": {
                name: self.count_documents(name) for name in COLLECTIONS
            },
        }


repository = DatabaseRepository()
