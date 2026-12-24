"""Pipeline : brut -> nettoyage -> doublons -> intégration -> classification
-> enrichissement -> stockage."""
import argparse
import json
import tempfile
from collections import Counter, defaultdict, deque
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

from dotenv import load_dotenv

from src.common.models import RawIngestionItem, Source
from src.processing.classifier import classify_record
from src.processing.cleaner import clean_text, find_keywords
from src.processing.competitors import detect_competitors
from src.processing.deduplicator import Deduplicator, compute_content_hash
from src.processing.enricher import enrich_and_bundle
from src.processing.integrator import integrate_item
from src.storage.database import Storage

load_dotenv()

ROOT = Path(__file__).resolve().parent.parent


def load_raw_items(json_path: Path) -> list[RawIngestionItem]:
    if not json_path.exists():
        raise FileNotFoundError(f"Fichier introuvable : {json_path}")
    raw_list = json.loads(json_path.read_text(encoding="utf-8"))
    if not isinstance(raw_list, list):
        raise ValueError("Le fichier JSON d'entrée doit contenir une liste d'objets.")
    return [RawIngestionItem.model_validate(entry) for entry in raw_list]


def run_pipeline(input_path: Path, dry_run: bool = False,
                 competitors: list[str] | None = None) -> list[dict]:
    items = load_raw_items(input_path)
    deduplicator = Deduplicator()
    storage = Storage(dry_run=dry_run)
    bundles: list[dict] = []
    duplicates = 0

    try:
        for idx, item in enumerate(items, start=1):
            # 1. stockage brut (avec relecture depuis le data lake si disponible)
            if hasattr(storage, "reload_raw"):
                item = storage.reload_raw(item)
            else:
                storage.save_raw(item)

            # 2. nettoyage et doublons
            title = clean_text(item.raw_payload.title)
            body = clean_text(item.raw_payload.body)
            content_hash = compute_content_hash(title, body)
            if deduplicator.is_duplicate(content_hash=content_hash, url=item.source.url):
                duplicates += 1
                print(f"[SKIPPED DUPLICATE] {item.source.url}")
                continue

            # 3. intégration, classification, enrichissement
            record = integrate_item(item=item, content_hash=content_hash, sequence_index=idx)
            if not record.competitor and competitors:
                record.competitors = detect_competitors(record.title, record.body, competitors)
                record.competitor = next(iter(record.competitors), None)
            classification = classify_record(
                full_text=record.full_text, topics=record.topics, keywords=record.keywords)
            bundle = enrich_and_bundle(record=record, classification=classification)

            # 4. stockage traité
            storage.save_bundle(bundle)
            bundles.append(bundle.model_dump(mode="json"))
            print(f"[PROCESSED] {bundle.record_id} | topic={bundle.primary_topic} "
                  f"| competitor={bundle.competitor} | price={bundle.price}")
    finally:
        storage.close()

    if dry_run:
        out_file = ROOT / "output" / "dry_run_bundles.json"
        out_file.parent.mkdir(parents=True, exist_ok=True)
        out_file.write_text(json.dumps(bundles, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"\n[DRY-RUN] Résultats enregistrés dans : {out_file}")

    print(f"Résumé -> Traités : {len(bundles)} | Doublons ignorés : {duplicates}")
    return bundles


# En dessous, la réponse de GDELT est trop pauvre pour une analyse : on ajoute Google News.
GDELT_MIN_ARTICLES = 20


def _parse_date(text: str) -> str | None:
    """Date RSS (RFC 822) ou ISO -> ISO avec fuseau ; None si absente ou illisible."""
    for parse in (parsedate_to_datetime, datetime.fromisoformat):
        try:
            date = parse(text)
        except (TypeError, ValueError):
            continue
        return (date if date.tzinfo else date.replace(tzinfo=timezone.utc)).isoformat()
    return None


def run(keywords: list[str], sources: list[Source] | None = None,
        competitors: list[str] | None = None, watch_id: str = "web_ui", country: str = "MA") -> list[dict]:
    """Utilisé par la page web : collecte puis même pipeline que le terminal.

    sources : sources à interroger (par défaut, celles de sources.json).
    competitors : noms à repérer dans les textes.
    country : édition de Google News pour la recherche de secours.
    watch_id : projet auquel rattacher les documents.
    Les flux de médias parlent de tout et GDELT cherche dans le texte entier : on n'en
    garde que les articles dont le titre ou le texte reçu cite un mot-clé ou un concurrent.
    Si GDELT ne répond pas ou renvoie trop peu d'articles, Google News prend le relais.
    Les recherches par domaine utilisent déjà Google News : pas de recherche de secours dans ce cas.
    Renvoie, pour chaque source, la recherche faite, le nombre de documents lus, gardés, puis enregistrés
    (sans les doublons), et leurs identifiants.
    """
    from src.acquisition.collector import collect, service_of
    from src.acquisition.gdelt import SourceUnavailable
    from src.sources.registry import load_sources
    from src.sources.selection import news_sources

    items, summary = [], []
    queue = deque(load_sources() if sources is None else sources)
    needs_fallback = not any(getattr(s, "domain", "") for s in queue)
    down, gdelt_kept = {}, 0  # service en panne -> raison : inutile de l'attendre à chaque recherche
    refused = defaultdict(int)  # refus de suite : Google News refuse parfois une recherche isolée
    titles_by_row = []
    domains_by_title = defaultdict(list)  # un même article sort souvent dans plusieurs domaines
    while queue:
        source = queue.popleft()
        docs, error = [], ""
        try:
            if service_of(source) in down:
                raise SourceUnavailable(down[service_of(source)])
            docs = collect(source)
        except SourceUnavailable as exc:
            error = str(exc)
            refused[service_of(source)] += 1
            if source.type == "gdelt" or refused[service_of(source)] >= 2:
                down[service_of(source)] = error
        else:
            refused[service_of(source)] = 0
        read = len(docs)
        if source.type in ("media", "gdelt"):
            terms = keywords + (competitors or [])
            docs = [d for d in docs if find_keywords(clean_text(f"{d.title} {d.content}"), terms)]
        domain, language = getattr(source, "domain", ""), getattr(source, "language", "")
        if domain:
            for doc in docs:
                if domain not in domains_by_title[doc.title]:
                    domains_by_title[doc.title].append(domain)
        titles_by_row.append({clean_text(d.title) for d in docs})
        summary.append({"name": source.name, "type": source.type, "url": source.url,
                        "domain": domain, "language": language, "query": getattr(source, "query", ""),
                        "read": read, "documents": len(docs), "error": error})
        if source.type == "gdelt":
            gdelt_kept += len(docs)
            if needs_fallback and not any(s.type == "gdelt" for s in queue) and ("gdelt" in down or gdelt_kept < GDELT_MIN_ARTICLES):
                queue.extendleft(reversed(news_sources(keywords, competitors or [], country)))
        items += [
            {"watch_id": watch_id, "keywords": keywords,
             "source": {"name": doc.source, "type": source.type, "url": doc.url,
                        "collected_at": datetime.now(timezone.utc).isoformat()},
             "raw_payload": {"title": doc.title, "body": doc.content,
                             "published_at": _parse_date(doc.published),
                             "extra": {"language": language}}}
            for doc in docs
        ]
    for item in items:
        item["raw_payload"]["extra"]["domains"] = domains_by_title.get(item["raw_payload"]["title"], [])
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "items.json"
        path.write_text(json.dumps(items), encoding="utf-8")
        bundles = run_pipeline(path, competitors=competitors)
    saved = Counter(b["source_name"] for b in bundles)
    # Un article compte pour toutes les recherches qui l'ont trouvé, même s'il n'est enregistré qu'une fois.
    return [{**row, "saved": saved[row["name"]],
             "record_ids": [b["record_id"] for b in bundles if b["document_record"]["title"] in titles]}
            for row, titles in zip(summary, titles_by_row)]


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=ROOT / "data" / "samples" / "sample_raw.json")
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    run_pipeline(input_path=args.input, dry_run=args.dry_run)