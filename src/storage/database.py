"""Data storage: ONE class used by both the pipeline and the web app.

raw data        -> data lake (SeaweedFS, S3 API)
processed data  -> MongoDB only: collections documents, records and history
A local JSON file is used when a service is not available.
"""
import hashlib
import json
import os
import threading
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
CREATE INDEX IF NOT EXISTS idx_snapshots_record ON historical_snapshots (record_id);
-- An early trial version had this index, which refuses a new price for the same text.
DROP INDEX IF EXISTS uq_snapshot_watch_record_hash;
"""


RECORD_FIELDS = ("record_id", "watch_id", "content_hash", "source_name", "source_type",
                 "source_url", "competitor", "primary_topic", "topics", "price", "currency",
                 "published_at", "recorded_at", "processed_at")
SNAPSHOT_FIELDS = ("record_id", "watch_id", "content_hash", "primary_topic",
                   "price", "currency", "snapshot_at")
# A new history line is written only when one of these has changed.
HISTORY_VALUES = ("primary_topic", "price", "currency")


# Several API requests may update the local project file at the same time.
_projects_lock = threading.Lock()
# Windows refuses to replace a file that another request is reading.
_file_lock = threading.Lock()


def short_hash(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


class Storage:
    def __init__(self, path=None, dry_run=False):
        self.path = Path(path or ROOT / "data" / "local" / "veille.json")
        self.mongo = self.db = self.pg = self.s3 = None
        self._local = None  # local file content, written back by close()
        self._local_changed = False
        self.mongo = self.db = self.s3 = None
        if path is None and not dry_run:
            self._connect()

    # =============== connections ===============

    def _connect(self):

        """MongoDB and PostgreSQL work together: if one is missing, everything stays local."""
        mongo_uri, postgres_dsn = os.getenv("MONGO_URI"), os.getenv("POSTGRES_DSN")
        if mongo_uri or postgres_dsn:
            if not (mongo_uri and postgres_dsn):
                print("[STORAGE WARNING] Set both MONGO_URI and POSTGRES_DSN; using the local file")
                return
            try:
                self._connect_databases(mongo_uri, postgres_dsn)
            except Exception as exc:
                self._close_databases()
                print(f"[STORAGE WARNING] MongoDB or PostgreSQL unavailable; using the local file ({exc})")
                return
        if mongo_uri or os.getenv("S3_URL"):

        try:
            if os.getenv("MONGO_URI"):
                from pymongo import MongoClient

                self.mongo = MongoClient(os.getenv("MONGO_URI"), serverSelectionTimeoutMS=2000)
                self.mongo.admin.command("ping")
                self.db = self.mongo[os.getenv("MONGO_DB", "veille_ci")]
                self.db["documents"].create_index("watch_id")
                self.db["records"].create_index("watch_id")
                self.db["history"].create_index("record_id")
        except Exception as exc:
            self.db = None
            print(f"[STORAGE WARNING] MongoDB unavailable ({exc})")
        if os.getenv("MONGO_URI"):

            try:
                self.s3 = self._connect_data_lake()
            except Exception as exc:
                print(f"[STORAGE WARNING] Data lake unavailable ({exc})")

    def _connect_databases(self, mongo_uri, postgres_dsn):
        import psycopg
        from pymongo import MongoClient

        self.mongo = MongoClient(mongo_uri, serverSelectionTimeoutMS=2000)
        self.mongo.admin.command("ping")
        self.pg = psycopg.connect(postgres_dsn, connect_timeout=2)
        self.pg.execute(SCHEMA)
        self.pg.commit()
        self.db = self.mongo[os.getenv("MONGO_DB", "veille_ci")]

    def _close_databases(self):
        for connection in (self.mongo, self.pg):
            if connection is not None:
                connection.close()
        self.mongo = self.db = self.pg = None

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
                with _file_lock:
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

    def load_raw(self, watch_id=None) -> list[RawDocument]:
        """All raw documents, or only those of one project."""
        if self.s3 is None:
            records = [r for r in self._read()["raw"].values()
                       if watch_id is None or r.get("watch_id") == watch_id]
        else:
            records = []
            for key in self._raw_keys(watch_id):
                body = self.s3.get_object(Bucket="raw", Key=key)["Body"].read()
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

    def _raw_keys(self, watch_id=None) -> list[str]:
        prefix = f"{watch_id}/" if watch_id else ""
        pages = self.s3.get_paginator("list_objects_v2").paginate(Bucket="raw", Prefix=prefix)
        return [obj["Key"] for page in pages for obj in page.get("Contents", [])]

    # =============== processed data ===============

    def save_bundle(self, bundle):
        row = bundle.model_dump(mode="json")
        row["snapshot_at"] = datetime.now(timezone.utc).isoformat()
        document = {"_id": bundle.record_id, **bundle.document_record,
                    "content_hash": bundle.content_hash}
        record = {f: row[f] for f in RECORD_FIELDS}
        snapshot = {f: row[f] for f in SNAPSHOT_FIELDS}
        values = tuple(snapshot[f] for f in HISTORY_VALUES)

        if self.db is None:
            local = self._read()
            local["documents"][bundle.record_id] = document
            local["records"][bundle.record_id] = record
            last = next((h for h in reversed(local["history"]) if h["record_id"] == bundle.record_id), None)
            if last is None or tuple(last[f] for f in HISTORY_VALUES) != values:
                local["history"].append(snapshot)
            self._write(local)
            return

        self.db["documents"].replace_one({"_id": document["_id"]}, document, upsert=True)

        record["topics"] = json.dumps(record["topics"], ensure_ascii=False)
        updates = ", ".join(f"{f} = EXCLUDED.{f}" for f in RECORD_FIELDS[1:])
        with self.pg.cursor() as cur:
            cur.execute(insert_sql("structured_records", RECORD_FIELDS)
                        + f" ON CONFLICT (record_id) DO UPDATE SET {updates}", record)
            last = cur.execute(f"SELECT {', '.join(HISTORY_VALUES)} FROM historical_snapshots"
                               " WHERE record_id = %s ORDER BY snapshot_id DESC LIMIT 1",
                               (bundle.record_id,)).fetchone()
            if last != values:
                cur.execute(insert_sql("historical_snapshots", SNAPSHOT_FIELDS), snapshot)
        self.pg.commit()

        self.db["records"].replace_one(
            {"_id": bundle.record_id}, {"_id": bundle.record_id, **record}, upsert=True)
        self.db["history"].insert_one(snapshot)


    def _latest_documents(self, watch_id) -> list[dict]:
        """Latest version of each document collected for one project."""
        if self.db is None:
            rows = [d for d in self._read()["documents"].values() if d["watch_id"] == watch_id]
        else:
            rows = list(self.db["documents"].find({"watch_id": watch_id}))
        latest = {}
        for d in sorted(rows, key=lambda r: r["processed_at"]):
            latest[d["source_url"] or d["_id"]] = d
        return list(latest.values())


    def load_clean(self, watch_id="web_ui") -> list[CleanDocument]:
        """Documents shown by the web app."""
        return [CleanDocument(d["source_name"], d["source_url"] or "", d["title"], d["clean_text"],
                              d["published_at"] or "", d["keywords_found"])
                for d in self._latest_documents(watch_id)]

    def load_bundles(self, watch_id="web_ui") -> list[dict]:
        """Same documents, in the format read by the Intelligence layer (with competitor and price)."""
        fields = ("record_id", "source_name", "source_url", "published_at",
                  "competitor", "topics", "price", "currency")
        return [{**{f: d.get(f) for f in fields}, "document_record": d}
                for d in self._latest_documents(watch_id)]

    # =============== projects ===============

    @property
    def _projects_path(self):
        """Separate file: a running collection rewrites the main one when it ends."""
        return self.path.with_name("projects.json")

    def _read_projects(self) -> dict:
        if not self._projects_path.exists():
            return {}
        return json.loads(self._projects_path.read_text(encoding="utf-8"))

    def _write_projects(self, projects):
        self._projects_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self._projects_path.with_suffix(".tmp")
        temporary.write_text(json.dumps(projects, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(self._projects_path)

    def load_projects(self) -> list[dict]:
        if self.db is None:
            with _projects_lock:
                projects = list(self._read_projects().values())
        else:
            projects = list(self.db["projects"].find({}, {"_id": 0}))
        return sorted(projects, key=lambda p: p["created_at"])

    def save_project(self, project: dict):
        if self.db is None:
            with _projects_lock:
                self._write_projects({**self._read_projects(), project["id"]: project})
        else:
            self.db["projects"].replace_one({"_id": project["id"]}, {"_id": project["id"], **project},
                                            upsert=True)

    def delete_project(self, watch_id: str):
        """Delete a project and everything collected for it."""
        if self.s3 is not None:
            for key in self._raw_keys(watch_id):
                self.s3.delete_object(Bucket="raw", Key=key)
        if self.pg is not None:
            for table in ("structured_records", "historical_snapshots"):
                self.pg.execute(f"DELETE FROM {table} WHERE watch_id = %s", (watch_id,))
            self.pg.commit()
        local = self._read()
        for table in ("raw", "documents", "records"):
            local[table] = {k: v for k, v in local[table].items() if v.get("watch_id") != watch_id}
        local["history"] = [h for h in local["history"] if h["watch_id"] != watch_id]
        self._write(local)
        if self.db is not None:
            self.db["documents"].delete_many({"watch_id": watch_id})
            self.db["projects"].delete_one({"_id": watch_id})
        else:
            with _projects_lock:
                projects = self._read_projects()
                projects.pop(watch_id, None)
                self._write_projects(projects)

    def close(self):
        if self._local_changed:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            # Written next to the file, then swapped: an interruption cannot leave half a file.
            temporary = self.path.with_name(self.path.name + ".tmp")
            with _file_lock:
                temporary.write_text(json.dumps(self._local, ensure_ascii=False), encoding="utf-8")
                temporary.replace(self.path)
            self._local_changed = False
        self._close_databases()

    def close(self):
        if self.mongo is not None:
            self.mongo.close()

