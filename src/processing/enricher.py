import re
from datetime import datetime, timezone

from src.common.models import ProcessedBundle
from src.processing.classifier import ClassificationResult
from src.processing.integrator import IntegratedRecord
from src.processing.nlp import extract_entities

# \u20ac = symbole euro
PRICE_PATTERN = re.compile(
    r"(?:[$\u20ac]\s?\d+(?:[ .,]\d{3})*(?:[.,]\d{1,2})?"
    r"|\d+(?:[ .,]\d{3})*(?:[.,]\d{1,2})?\s?(?:\u20ac|\$|(?:USD|EUR|MAD|DH)\b))",
    re.IGNORECASE,
)


def _build_summary(text: str, max_length: int = 180) -> str:
    if len(text) <= max_length:
        return text
    truncated = text[:max_length].rsplit(" ", 1)[0]
    return f"{truncated}..."


def enrich_and_bundle(
    record: IntegratedRecord,
    classification: ClassificationResult,
) -> ProcessedBundle:
    lower_text = record.full_text.lower()
    keywords_found = [
        kw for kw in record.keywords
        if re.search(rf"(?<!\w){re.escape(kw.lower())}(?!\w)", lower_text)
    ]
    extracted_prices = PRICE_PATTERN.findall(record.full_text)
    summary = _build_summary(record.full_text)

    now_utc = datetime.now(timezone.utc)
    effective_time = record.published_at or record.collected_at or now_utc

    document_record = {
        "record_id": record.record_id,
        "watch_id": record.watch_id,
        "goal": record.goal,
        "source_name": record.source_name,
        "source_type": record.source_type,
        "source_url": record.source_url,
        "title": record.title,
        "clean_text": record.full_text,
        "summary": summary,
        "competitor": record.competitor,
        "competitors": record.competitors,
        "topics": classification.matched_topics,
        "primary_topic": classification.primary_topic,
        "topic_scores": classification.topic_scores,
        "keywords_found": keywords_found,
        "domains": record.extra.get("domains", []),
        "language": record.extra.get("language", ""),
        "extracted_prices": extracted_prices,
        "entities": extract_entities(record.full_text),
        "price": record.price,
        "currency": record.currency,
        "published_at": record.published_at.isoformat() if record.published_at else None,
        "collected_at": record.collected_at.isoformat(),
        "processed_at": now_utc.isoformat(),
    }

    return ProcessedBundle(
        record_id=record.record_id,
        watch_id=record.watch_id,
        content_hash=record.content_hash,
        processed_at=now_utc,
        document_record=document_record,
        source_name=record.source_name,
        source_type=record.source_type,
        source_url=record.source_url,
        competitor=record.competitor,
        primary_topic=classification.primary_topic,
        topics=classification.matched_topics,
        price=record.price,
        currency=record.currency,
        published_at=record.published_at,
        recorded_at=effective_time,
    )
