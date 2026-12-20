"""Pipeline : brut -> nettoyage -> doublons -> intégration -> classification
-> enrichissement -> stockage."""
import argparse
import json
import tempfile
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

from dotenv import load_dotenv

from src.processing.classifier import classify_record
from src.processing.cleaner import clean_text
from src.processing.deduplicator import Deduplicator, compute_content_hash
from src.processing.enricher import enrich_and_bundle
from src.processing.integrator import integrate_item
from src.processing.loader import load_items
from src.storage.database import Storage

load_dotenv()

ROOT = Path(__file__).resolve().parent.parent


def run_pipeline(input_path, dry_run: bool = False, keywords: list[str] | None = None) -> list[dict]:
    """input_path : fichier, dossier, adresse web ou base (ou une liste de ces origines)."""
    items = load_items(input_path, keywords=keywords)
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


def run(keywords: list[str]) -> None:
    """Utilisé par la page web : collecte puis même pipeline que le terminal."""
    from src.acquisition.collector import collect
    from src.sources.registry import load_sources

    def parse_date(text):
        try:
            return parsedate_to_datetime(text).isoformat()
        except (TypeError, ValueError):
            return None

    items = [
        {"watch_id": "web_ui", "keywords": keywords,
         "source": {"name": doc.source, "type": source.type, "url": doc.url,
                    "collected_at": datetime.now(timezone.utc).isoformat()},
         "raw_payload": {"title": doc.title, "body": doc.content,
                         "published_at": parse_date(doc.published)}}
        for source in load_sources()
        for doc in collect(source)
    ]
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "items.json"
        path.write_text(json.dumps(items), encoding="utf-8")
        run_pipeline(path)


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", nargs="+",
                        default=[str(ROOT / "data" / "samples" / "sample_raw.json")],
                        help="fichiers, dossiers, adresses web ou bases")
    parser.add_argument("--keywords", nargs="*", default=[], help="mots-clés à surveiller")
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    run_pipeline(input_path=args.input, dry_run=args.dry_run, keywords=args.keywords)