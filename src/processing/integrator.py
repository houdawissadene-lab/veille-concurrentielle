from dataclasses import dataclass, field
import hashlib
from datetime import datetime
from typing import Any
from src.common.models  import RawIngestionItem
from src.processing.cleaner import clean_text
from src.processing.deduplicator import canonicalize_url


@dataclass
class IntegratedRecord:
    record_id: str
    watch_id: str
    goal: str
    topics: list[str]
    keywords: list[str]
    content_hash: str
    source_name: str
    source_type: str
    source_url: str | None
    collected_at: datetime
    title: str
    body: str
    full_text: str
    published_at: datetime | None
    competitor: str | None
    price: float | None
    currency: str | None
    extra: dict[str, Any] = field(default_factory=dict)
    competitors: list[str] = field(default_factory=list)  # tous les concurrents cités


def integrate_item(
    item: RawIngestionItem,
    content_hash: str,
    sequence_index: int,
) -> IntegratedRecord:
    clean_title = clean_text(item.raw_payload.title)
    clean_body = clean_text(item.raw_payload.body)
    full_text = f"{clean_title}. {clean_body}".strip(". ")

    competitor = item.raw_payload.competitor
    if not competitor and "competitor" in item.raw_payload.extra:
        competitor = str(item.raw_payload.extra["competitor"])


    # Identifiant stable : rejouer le même contenu pour le même projet ne crée
    # pas un nouvel enregistrement simplement parce que son ordre a changé.
    identity = f"{item.watch_id}|{content_hash}"
    stable_suffix = hashlib.sha256(identity.encode("utf-8")).hexdigest()[:24]
    record_id = f"{item.watch_id}_{stable_suffix}"

    # identifiant stable : il dépend du contenu, pas de la position dans le fichier
    record_id = f"{item.watch_id}_{content_hash[:16]}"

    return IntegratedRecord(
        record_id=record_id,
        watch_id=item.watch_id,
        goal=item.goal,
        topics=item.topics,
        keywords=item.keywords,
        content_hash=content_hash,
        source_name=item.source.name,
        source_type=item.source.type,
        source_url=canonicalize_url(item.source.url),
        collected_at=item.source.collected_at,
        title=clean_title,
        body=clean_body,
        full_text=full_text,
        published_at=item.raw_payload.published_at,
        competitor=competitor,
        price=item.raw_payload.price,
        currency=item.raw_payload.currency,
        extra=item.raw_payload.extra,
        competitors=[competitor] if competitor else [],
    )