"""Data storage: ONE class used by both the pipeline and the web app.

raw data        -> data lake (SeaweedFS, S3 API)
processed data  -> MongoDB (documents) and PostgreSQL (records, history)
A local JSON file is used when a service is not available.
"""
import hashlib
import json
import os
from dataclasses import asdict, is_dataclass
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

from src.common.models import CleanDocument, RawDocument

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

SCHEMA = """
CREATE TABLE IF NOT EXISTS structured_records (
    record_id TEXT PRIMARY KEY, watch_id TEXT NOT NULL, content_hash TEXT NOT NULL,
    source_name TEXT NOT NULL, source_type TEXT NOT NULL, source_url TEXT,
    competitor TEXT, primary_topic TEXT NOT NULL,
    topics JSONB NOT NULL DEFAULT '[]'::jsonb, price DOUBLE PRECISION, currency TEXT,
    published_at TIMESTAMPTZ, recorded_at TIMESTAMPTZ NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL);
CREATE TABLE IF NOT EXISTS historical_snapshots (
    snapshot_id SERIAL PRIMARY KEY, record_id TEXT NOT NULL, watch_id TEXT NOT NULL,
    content_hash TEXT NOT NULL, primary_topic TEXT NOT NULL,
    price DOUBLE PRECISION, currency TEXT, snapshot_at TIMESTAMPTZ NOT NULL);
"""

RECORD_FIELDS = ("record_id", "watch_id", "content_hash", "source_name", "source_type",
                 "source_url", "competitor", "primary_topic", "topics", "price", "currency",
                 "published_at", "recorded_at", "processed_at")
SNAPSHOT_FIELDS = ("record_id", "watch_id", "content_hash", "primary_topic",
                   "price", "currency", "snapshot_at")


def short_hash(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def insert_sql(table, fields):
    values = ", ".join(f"%({f})s" for f in fields)
    return f"INSERT INTO {table} ({', '.join(fields)}) VALUES ({values})"


class Storage:
    def __init__(self, path=None, dry_run=False):
        self.path = Path(path or ROOT / "data" / "local" / "veille.json")
        self.mongo = self.db = self.pg = self.s3 = None
        self._local = None  # local file content, written back by close()
        self._local_changed = False
        if path is None and not dry_run:
            self._connect()

    # =============== connections ===============

    def _connect(self):
        try:
            if os.getenv("MONGO_URI"):
                from pymongo import MongoClient

                self.mongo = MongoClient(os.getenv("MONGO_URI"), serverSelectionTimeoutMS=2000)
                self.mongo.admin.command("ping")
                self.db = self.mongo[os.getenv("MONGO_DB", "veille_ci")]
        except Exception as exc:
            self.db = None
            print(f"[STORAGE WARNING] MongoDB unavailable ({exc})")
        try:
            if os.getenv("POSTGRES_DSN"):
                import psycopg

                self.pg = psycopg.connect(os.getenv("POSTGRES_DSN"), connect_timeout=2)
                self.pg.execute(SCHEMA)
                self.pg.commit()
        except Exception as exc:
            self.pg = None
            print(f"[STORAGE WARNING] PostgreSQL unavailable ({exc})")
        if os.getenv("MONGO_URI"):
            try:
                self.s3 = self._connect_data_lake()
            except Exception as exc:
                print(f"[STORAGE WARNING] Data lake unavailable ({exc})")

    def _connect_data_lake(self):
        import boto3
        from botocore.config import Config

        s3 = boto3.client(
            "s3", endpoint_url=os.getenv("S3_URL", "http://localhost:8333"),
            region_name="us-east-1",
            aws_access_key_id=os.getenv("S3_KEY", "local"),
            aws_secret_access_key=os.getenv("S3_SECRET", "local"),
            config=Config(connect_timeout=2, retries={"max_attempts": 1}))
        if "raw" not in [b["Name"] for b in s3.list_buckets().get("Buckets", [])]:
            s3.create_bucket(Bucket="raw")
        return s3

    # =============== local file ===============

    def _read(self):
        if self._local is None:
            self._local = {"raw": {}, "documents": {}, "records": {}, "history": []}
            if self.path.exists():
                self._local.update(json.loads(self.path.read_text(encoding="utf-8")))
        return self._local

    def _write(self, data):
        """Kept in memory: rewriting the whole file for each document is too slow."""
        self._local, self._local_changed = data, True

    # =============== raw data ===============

    def save_raw(self, data):
        """Accepts one item (pipeline) or a list of documents."""
        for item in data if isinstance(data, list) else [data]:
            if is_dataclass(item):
                record = asdict(item)
                key = f"web/{short_hash(item.url)}.json"
            else:
                record = item.model_dump(mode="json")
                content = f"{item.source.url}|{item.raw_payload.title}|{item.raw_payload.body}"
                day = f"{item.source.collected_at:%Y-%m-%d}"
                key = f"{item.watch_id}/{item.source.type}/{day}/{short_hash(content)}.json"
                self.last_key = key
            if self.s3 is None:
                local = self._read()
                local["raw"][key] = record
                self._write(local)
            else:
                body = json.dumps(record, ensure_ascii=False).encode("utf-8")
                self.s3.put_object(Bucket="raw", Key=key, Body=body)

    def reload_raw(self, item):
        """Save the raw item in the data lake, then read it back."""
        self.save_raw(item)
        if self.s3 is None:
            record = self._read()["raw"][self.last_key]
        else:
            obj = self.s3.get_object(Bucket="raw", Key=self.last_key)
            record = json.loads(obj["Body"].read())
        return type(item).model_validate(record)

    def load_raw(self) -> list[RawDocument]:
        if self.s3 is None:
            records = list(self._read()["raw"].values())
        else:
            records = []
            for page in self.s3.get_paginator("list_objects_v2").paginate(Bucket="raw"):
                for obj in page.get("Contents", []):
                    body = self.s3.get_object(Bucket="raw", Key=obj["Key"])["Body"].read()
                    records.append(json.loads(body))
        docs = []
        for r in records:
            if "raw_payload" in r:
                payload, source = r["raw_payload"], r["source"]
                r = {"source": source["name"], "url": source["url"] or "",
                     "title": payload["title"], "content": payload["body"],
                     "published": payload["published_at"] or ""}
            docs.append(RawDocument(**r))
        return docs

    # =============== processed data ===============

    def save_bundle(self, bundle):
        row = bundle.model_dump(mode="json")
        row["snapshot_at"] = datetime.now(timezone.utc).isoformat()
        document = {"_id": bundle.record_id, **bundle.document_record,
                    "content_hash": bundle.content_hash}
        record = {f: row[f] for f in RECORD_FIELDS}
        snapshot = {f: row[f] for f in SNAPSHOT_FIELDS}

        if self.db is None or self.pg is None:
            local = self._read()
            local["documents"][bundle.record_id] = document
            local["records"][bundle.record_id] = record
            local["history"].append(snapshot)
            self._write(local)
            return

        self.db["documents"].replace_one({"_id": document["_id"]}, document, upsert=True)
        record["topics"] = json.dumps(record["topics"], ensure_ascii=False)
        updates = ", ".join(f"{f} = EXCLUDED.{f}" for f in RECORD_FIELDS[1:])
        with self.pg.cursor() as cur:
            cur.execute(insert_sql("structured_records", RECORD_FIELDS)
                        + f" ON CONFLICT (record_id) DO UPDATE SET {updates}", record)
            cur.execute(insert_sql("historical_snapshots", SNAPSHOT_FIELDS), snapshot)
        self.pg.commit()

    def _latest_documents(self) -> list[dict]:
        """Latest version of each document collected from the web app."""
        if self.db is None:
            rows = [d for d in self._read()["documents"].values() if d["watch_id"] == "web_ui"]
        else:
            rows = list(self.db["documents"].find({"watch_id": "web_ui"}))
        latest = {}
        for d in sorted(rows, key=lambda r: r["processed_at"]):
            latest[d["source_url"] or d["_id"]] = d
        return list(latest.values())

    def load_clean(self) -> list[CleanDocument]:
        """Documents shown by the web app."""
        return [CleanDocument(d["source_name"], d["source_url"] or "", d["title"], d["clean_text"],
                              d["published_at"] or "", d["keywords_found"])
                for d in self._latest_documents()]

    def load_bundles(self) -> list[dict]:
        """Same documents, in the format read by the Intelligence layer (with competitor and price)."""
        fields = ("record_id", "source_name", "source_url", "published_at",
                  "competitor", "topics", "price", "currency")
        return [{**{f: d.get(f) for f in fields}, "document_record": d}
                for d in self._latest_documents()]

    def close(self):
        if self._local_changed:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self._local, ensure_ascii=False), encoding="utf-8")
            self._local_changed = False
        if self.mongo is not None:
            self.mongo.close()
        if self.pg is not None:
            self.pg.close()