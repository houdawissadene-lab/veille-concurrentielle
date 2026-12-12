import json
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from common.models import ProcessedBundle

try:
    from pymongo import MongoClient
except ImportError:  # pragma: no cover
    MongoClient = None  # type: ignore[assignment]

try:
    import psycopg2
except ImportError:  # pragma: no cover
    psycopg2 = None  # type: ignore[assignment]


@dataclass
class StorageConfig:
    mongo_uri: str | None = os.getenv("MONGO_URI")
    mongo_db: str = os.getenv("MONGO_DB", "veille_ci")
    postgres_dsn: str | None = os.getenv("POSTGRES_DSN")
    fallback_dir: Path = Path(__file__).resolve().parent.parent.parent / "output" / "storage_fallback"


class StorageManager:
    """
    Gère l'écriture générique vers :
    - documents (MongoDB collection `documents`)
    - structured_records (PostgreSQL table `structured_records`)
    - historical_snapshots (PostgreSQL table `historical_snapshots`)

    En mode `dry_run=True` ou si les bases ne sont pas joignables, écrit des fichiers JSON
    propres (`documents.json`, `structured_records.json`, `historical_snapshots.json`)
    dans `fallback_dir`.
    """

    def __init__(self, config: StorageConfig | None = None, dry_run: bool = True) -> None:
        self.config = config or StorageConfig()
        self.dry_run = dry_run
        self._mongo_client = None
        self._pg_conn = None
        self._db_ready = False

        if not self.dry_run:
            self._init_connections()

    def _init_connections(self) -> None:
        mongo_ok = False
        pg_ok = False

        if self.config.mongo_uri and MongoClient is not None:
            try:
                client = MongoClient(self.config.mongo_uri, serverSelectionTimeoutMS=2000)
                client.admin.command("ping")
                self._mongo_client = client
                mongo_ok = True
            except Exception as exc:
                print(f"[STORAGE WARNING] MongoDB indisponible ({exc}) -> repli JSON activé.")

        if self.config.postgres_dsn and psycopg2 is not None:
            try:
                conn = psycopg2.connect(self.config.postgres_dsn, connect_timeout=2)
                self._ensure_postgres_schema(conn)
                self._pg_conn = conn
                pg_ok = True
            except Exception as exc:
                print(f"[STORAGE WARNING] PostgreSQL indisponible ({exc}) -> repli JSON activé.")

        self._db_ready = mongo_ok and pg_ok

    def _ensure_postgres_schema(self, conn: Any) -> None:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS structured_records (
                    record_id TEXT PRIMARY KEY,
                    watch_id TEXT NOT NULL,
                    content_hash TEXT NOT NULL,
                    source_name TEXT NOT NULL,
                    source_type TEXT NOT NULL,
                    source_url TEXT,
                    competitor TEXT,
                    primary_topic TEXT NOT NULL,
                    topics JSONB NOT NULL DEFAULT '[]'::jsonb,
                    price DOUBLE PRECISION,
                    currency TEXT,
                    published_at TIMESTAMPTZ,
                    recorded_at TIMESTAMPTZ NOT NULL,
                    processed_at TIMESTAMPTZ NOT NULL
                );
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS historical_snapshots (
                    snapshot_id SERIAL PRIMARY KEY,
                    record_id TEXT NOT NULL,
                    watch_id TEXT NOT NULL,
                    content_hash TEXT NOT NULL,
                    primary_topic TEXT NOT NULL,
                    price DOUBLE PRECISION,
                    currency TEXT,
                    snapshot_at TIMESTAMPTZ NOT NULL
                );
                """
            )
        conn.commit()

    def build_targets(self, bundle: ProcessedBundle) -> dict[str, dict[str, Any]]:
        now_iso = datetime.now(timezone.utc).isoformat()

        document_doc = {
            "_id": bundle.record_id,
            **bundle.document_record,
            "content_hash": bundle.content_hash,
            "recorded_at": bundle.recorded_at.isoformat(),
        }

        structured_row = {
            "record_id": bundle.record_id,
            "watch_id": bundle.watch_id,
            "content_hash": bundle.content_hash,
            "source_name": bundle.source_name,
            "source_type": bundle.source_type,
            "source_url": bundle.source_url,
            "competitor": bundle.competitor,
            "primary_topic": bundle.primary_topic,
            "topics": bundle.topics,
            "price": bundle.price,
            "currency": bundle.currency,
            "published_at": bundle.published_at.isoformat() if bundle.published_at else None,
            "recorded_at": bundle.recorded_at.isoformat(),
            "processed_at": bundle.processed_at.isoformat(),
        }

        snapshot_row = {
            "record_id": bundle.record_id,
            "watch_id": bundle.watch_id,
            "content_hash": bundle.content_hash,
            "primary_topic": bundle.primary_topic,
            "price": bundle.price,
            "currency": bundle.currency,
            "snapshot_at": now_iso,
        }

        return {
            "documents": document_doc,
            "structured_records": structured_row,
            "historical_snapshots": snapshot_row,
        }

    def save_bundle(self, bundle: ProcessedBundle) -> dict[str, Any]:
        targets = self.build_targets(bundle)

        if self.dry_run or not self._db_ready:
            self._write_local_fallback(targets)
            return targets

        if self._mongo_client is not None:
            col = self._mongo_client[self.config.mongo_db]["documents"]
            col.replace_one({"_id": targets["documents"]["_id"]}, targets["documents"], upsert=True)

        if self._pg_conn is not None:
            row = targets["structured_records"]
            snap = targets["historical_snapshots"]
            with self._pg_conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO structured_records (
                        record_id, watch_id, content_hash, source_name, source_type,
                        source_url, competitor, primary_topic, topics, price, currency,
                        published_at, recorded_at, processed_at
                    ) VALUES (
                        %(record_id)s, %(watch_id)s, %(content_hash)s, %(source_name)s, %(source_type)s,
                        %(source_url)s, %(competitor)s, %(primary_topic)s, %(topics)s::jsonb, %(price)s, %(currency)s,
                        %(published_at)s, %(recorded_at)s, %(processed_at)s
                    )
                    ON CONFLICT (record_id) DO UPDATE SET
                        content_hash = EXCLUDED.content_hash,
                        primary_topic = EXCLUDED.primary_topic,
                        topics = EXCLUDED.topics,
                        price = EXCLUDED.price,
                        currency = EXCLUDED.currency,
                        recorded_at = EXCLUDED.recorded_at,
                        processed_at = EXCLUDED.processed_at;
                    """,
                    {**row, "topics": json.dumps(row["topics"], ensure_ascii=False)},
                )
                cur.execute(
                    """
                    INSERT INTO historical_snapshots (
                        record_id, watch_id, content_hash, primary_topic, price, currency, snapshot_at
                    ) VALUES (
                        %(record_id)s, %(watch_id)s, %(content_hash)s, %(primary_topic)s, %(price)s, %(currency)s, %(snapshot_at)s
                    );
                    """,
                    snap,
                )
            self._pg_conn.commit()

        return targets

    def _write_local_fallback(self, targets: dict[str, dict[str, Any]]) -> None:
        base_dir = self.config.fallback_dir
        base_dir.mkdir(parents=True, exist_ok=True)
        for name, payload in targets.items():
            file_path = base_dir / f"{name}.json"
            existing: list[Any] = []
            if file_path.exists():
                try:
                    loaded = json.loads(file_path.read_text(encoding="utf-8"))
                    if isinstance(loaded, list):
                        existing = loaded
                except json.JSONDecodeError:
                    existing = []
            existing.append(payload)
            file_path.write_text(
                json.dumps(existing, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )

    def close(self) -> None:
        if self._mongo_client is not None:
            self._mongo_client.close()
        if self._pg_conn is not None:
            self._pg_conn.close()