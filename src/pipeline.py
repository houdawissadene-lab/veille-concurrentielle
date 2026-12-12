import argparse
import json
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from common.models import RawIngestionItem
from processing.cleaner import clean_text
from processing.classifier import classify_record
from processing.deduplicator import Deduplicator, compute_content_hash
from processing.enricher import enrich_and_bundle
from processing.integrator import integrate_item
from storage.storage_manager import StorageManager


def load_raw_items(json_path: Path) -> list[RawIngestionItem]:
    if not json_path.exists():
        raise FileNotFoundError(
            f"Fichier introuvable : {json_path}. Créez-le avec vos données de test au format JSON."
        )
    raw_list = json.loads(json_path.read_text(encoding="utf-8"))
    if not isinstance(raw_list, list):
        raise ValueError("Le fichier JSON d'entrée doit contenir une liste d'objets.")
    return [RawIngestionItem.model_validate(entry) for entry in raw_list]


def run_pipeline(input_path: Path, dry_run: bool = True) -> list[dict]:
    items = load_raw_items(input_path)
    deduplicator = Deduplicator()
    storage = StorageManager(dry_run=dry_run)

    processed_count = 0
    skipped_duplicates = 0
    bundles_output: list[dict] = []

    try:
        for idx, item in enumerate(items, start=1):
            clean_title = clean_text(item.raw_payload.title)
            clean_body = clean_text(item.raw_payload.body)
            content_hash = compute_content_hash(clean_title, clean_body)

            if deduplicator.is_duplicate(content_hash=content_hash, url=item.source.url):
                skipped_duplicates += 1
                print(f"[SKIPPED DUPLICATE] {item.source.url}")
                continue

            integrated = integrate_item(
                item=item,
                content_hash=content_hash,
                sequence_index=idx,
            )
            classification = classify_record(
                full_text=integrated.full_text,
                topics=integrated.topics,
                keywords=integrated.keywords,
            )
            bundle = enrich_and_bundle(
                record=integrated,
                classification=classification,
            )

            storage.save_bundle(bundle)

            bundle_dict = bundle.model_dump(mode="json")
            bundles_output.append(bundle_dict)
            processed_count += 1

            print(
                f"[PROCESSED] {bundle.record_id} | topic={bundle.primary_topic} "
                f"| competitor={bundle.competitor} | price={bundle.price}"
            )
    finally:
        storage.close()

    if dry_run:
        out_file = Path(__file__).resolve().parent.parent / "output" / "dry_run_bundles.json"
        out_file.parent.mkdir(parents=True, exist_ok=True)
        out_file.write_text(
            json.dumps(bundles_output, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        print(f"\n[DRY-RUN] Résultats enregistrés dans : {out_file}")

    print(f"Résumé -> Traités : {processed_count} | Doublons ignorés : {skipped_duplicates}")
    return bundles_output


def parse_args() -> argparse.Namespace:
    default_input = (
        Path(__file__).resolve().parent.parent / "data" / "samples" / "sample_raw.json"
    )
    parser = argparse.ArgumentParser(
        description="Pipeline de traitement (Cleaning, Deduplication, Integration, Classification, Enrichment, Storage)"
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=default_input,
        help="Chemin vers le fichier JSON brut d'entrée",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Exécute le traitement sans écrire en base et exporte un JSON local",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    effective_dry_run = True if not args.dry_run else args.dry_run
    run_pipeline(input_path=args.input, dry_run=effective_dry_run)
