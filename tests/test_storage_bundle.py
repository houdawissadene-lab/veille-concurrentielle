from src.common.models import RawIngestionItem
from src.processing.classifier import classify_record
from src.processing.deduplicator import compute_content_hash
from src.processing.enricher import enrich_and_bundle
from src.processing.integrator import integrate_item
from src.storage.database import Storage


def test_raw_then_processed(tmp_path):
    item = RawIngestionItem(
        watch_id="web_ui", keywords=["cloud"],
        source={"name": "s", "type": "rss", "url": "https://a.com",
                "collected_at": "2026-12-12T10:00:00Z"},
        raw_payload={"title": "Cloud", "body": "news"})
    storage = Storage(tmp_path / "t.json")

    storage.save_raw(item)
    assert storage.load_raw()[0].title == "Cloud"

    record = integrate_item(item=item, content_hash=compute_content_hash("Cloud", "news"),
                            sequence_index=1)
    classification = classify_record(record.full_text, [], ["cloud"])
    storage.save_bundle(enrich_and_bundle(record=record, classification=classification))

    docs = storage.load_clean()
    assert len(docs) == 1 and docs[0].keywords == ["cloud"]
    storage.close()
