"""Charge des données d'entrée de n'importe quelle origine.

Une origine peut être :
  - un fichier ou un dossier (texte, CSV, Excel, PDF, Word, image, JSON, HTML)
  - une adresse web : page (http), flux RSS ou API JSON
  - une base : postgresql://...?table=nom   ou   mongodb://.../base?collection=nom
Une origine illisible est ignorée avec un message, les autres continuent.
"""
import json
import mimetypes
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from src.common.models import RawIngestionItem, RawPayload, SourceInfo
from src.processing.extractors import MAX_LINES, UnsupportedFormat, extract_text, flatten

TITLE_KEYS = ("title", "name", "headline", "subject")
LIST_KEYS = ("items", "results", "data", "articles", "entries", "records")
TIMEOUT = 15


def _item(watch_id, keywords, name, kind, url, title, body, published=None, extra=None):
    return RawIngestionItem(
        watch_id=watch_id,
        keywords=keywords,
        source=SourceInfo(name=name, type=kind, url=url, collected_at=datetime.now(timezone.utc)),
        raw_payload=RawPayload(title=title, body=body, published_at=published,
                               extra=extra or {}))


def _record_item(record, index, name, kind, url, watch_id, keywords):
    """Une ligne de base ou un objet d'API devient un élément du pipeline."""
    record = dict(record)
    title = next((str(record[k]) for k in TITLE_KEYS if record.get(k)), f"{name} #{index}")
    url = f"{url}{'&' if '?' in url else '?'}record={index}"
    return _item(watch_id, keywords, name, kind, url, title, flatten(record))


# ---------------------------------------------------------------- fichiers

def _is_item_list(content) -> bool:
    return (isinstance(content, list) and bool(content)
            and all(isinstance(e, dict) and "raw_payload" in e and "source" in e
                    for e in content))


def _from_file(path: Path, watch_id, keywords):
    files = sorted(p for p in path.rglob("*") if p.is_file()) if path.is_dir() else [path]
    items = []
    for file in files:
        try:
            data = file.read_bytes()
            if file.suffix.lower() == ".json":
                try:
                    content = json.loads(data.decode("utf-8-sig"))
                except ValueError:
                    content = None
                if _is_item_list(content):
                    items.extend(RawIngestionItem.model_validate(e) for e in content)
                    continue
            title, body = extract_text(file.name, data)
            kind = file.suffix.lstrip(".").lower() or "file"
            items.append(_item(watch_id, keywords, file.name, kind, file.resolve().as_uri(),
                               title, body, extra={"file": file.name}))
        except UnsupportedFormat as exc:
            print(f"[SKIPPED FILE] {file.name} : {exc}")
    return items


# ---------------------------------------------------------------- web

def _from_feed(content, url, watch_id, keywords):
    import feedparser

    feed = feedparser.parse(content)
    name = feed.feed.get("title") or urlparse(url).netloc
    items = []
    for entry in feed.entries:
        body = entry.get("summary", "")
        if entry.get("content"):
            body = entry["content"][0].get("value", body)
        published = None
        if entry.get("published_parsed"):
            published = datetime(*entry.published_parsed[:6], tzinfo=timezone.utc)
        items.append(_item(watch_id, keywords, name, "rss", entry.get("link") or url,
                           entry.get("title", ""), body, published))
    return items


def _from_api(payload, url, watch_id, keywords):
    name = urlparse(url).netloc
    records = payload
    if isinstance(payload, dict):
        records = next((payload[k] for k in LIST_KEYS
                        if isinstance(payload.get(k), list)), [payload])
    if not isinstance(records, list):
        records = [records]
    return [_record_item(r if isinstance(r, dict) else {"value": r}, i, name, "api", url,
                         watch_id, keywords)
            for i, r in enumerate(records[:MAX_LINES], start=1)]


def _from_url(url, watch_id, keywords):
    import requests

    response = requests.get(url, timeout=TIMEOUT, headers={"User-Agent": "veille-ci/1.0"})
    response.raise_for_status()
    ctype = response.headers.get("content-type", "").split(";")[0].strip().lower()
    if "rss" in ctype or "atom" in ctype or ctype.endswith("/xml") or ctype.endswith("+xml"):
        return _from_feed(response.content, url, watch_id, keywords)
    if "json" in ctype:
        return _from_api(response.json(), url, watch_id, keywords)

    host = urlparse(url).netloc
    leaf = Path(urlparse(url).path).name or host
    suffix = Path(leaf).suffix.lower()
    if not suffix:
        suffix = ".html" if "html" in ctype or not ctype else (mimetypes.guess_extension(ctype) or "")
        leaf += suffix
    try:
        title, body = extract_text(leaf, response.content)
    except UnsupportedFormat as exc:
        print(f"[SKIPPED URL] {url} : {exc}")
        return []
    kind = "http" if suffix in (".html", ".htm") else suffix.lstrip(".")
    return [_item(watch_id, keywords, host, kind, url, title, body)]


# ---------------------------------------------------------------- bases

def _split_param(uri, param):
    parsed = urlparse(uri)
    query = parse_qsl(parsed.query)
    value = next((v for k, v in query if k == param), None)
    if not value:
        raise ValueError(f"paramètre ?{param}=nom manquant dans l'adresse de la base")
    rest = urlencode([(k, v) for k, v in query if k != param])
    return urlunparse(parsed._replace(query=rest)), value


def _from_postgres(uri, watch_id, keywords):
    import psycopg
    from psycopg import sql

    dsn, table = _split_param(uri, "table")
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)?", table):
        raise ValueError(f"nom de table invalide : {table}")
    query = sql.SQL("SELECT * FROM {} LIMIT {}").format(
        sql.Identifier(*table.split(".")), sql.Literal(MAX_LINES))
    with psycopg.connect(dsn, connect_timeout=5) as conn, conn.cursor() as cur:
        cur.execute(query)
        columns = [c.name for c in cur.description]
        rows = [dict(zip(columns, row)) for row in cur.fetchall()]
    host = urlparse(uri).hostname or "postgres"
    return [_record_item(r, i, table, "postgresql", f"postgresql://{host}/{table}",
                         watch_id, keywords) for i, r in enumerate(rows, start=1)]


def _from_mongo(uri, watch_id, keywords):
    from pymongo import MongoClient

    clean, collection = _split_param(uri, "collection")
    database = urlparse(clean).path.lstrip("/")
    if not database:
        raise ValueError("nom de base manquant : mongodb://hote/base?collection=nom")
    client = MongoClient(clean, serverSelectionTimeoutMS=3000)
    try:
        rows = list(client[database][collection].find().limit(MAX_LINES))
    finally:
        client.close()
    for row in rows:
        row.pop("_id", None)
    return [_record_item(r, i, collection, "mongodb", f"mongodb://{database}/{collection}",
                         watch_id, keywords) for i, r in enumerate(rows, start=1)]


# ---------------------------------------------------------------- entrée

def load_items(source, watch_id: str = "files",
               keywords: list[str] | None = None) -> list[RawIngestionItem]:
    """Une origine (ou une liste d'origines) -> éléments prêts pour le pipeline."""
    if isinstance(source, (list, tuple)):
        return [i for s in source for i in load_items(s, watch_id, keywords)]
    keywords = keywords or []
    text = str(source)
    scheme = text.split("://", 1)[0].lower() if "://" in text else ""
    try:
        if scheme in ("http", "https"):
            return _from_url(text, watch_id, keywords)
        if scheme in ("postgresql", "postgres"):
            return _from_postgres(text, watch_id, keywords)
        if scheme in ("mongodb", "mongodb+srv"):
            return _from_mongo(text, watch_id, keywords)
    except Exception as exc:
        shown = text.split("@")[-1]
        print(f"[SKIPPED SOURCE] {shown} : {exc}")
        return []
    path = Path(text)
    if not path.exists():
        raise FileNotFoundError(f"Introuvable : {path}")
    return _from_file(path, watch_id, keywords)