from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class SourceInfo(BaseModel):
    name: str
    type: str
    url: str | None = None
    collected_at: datetime


class RawPayload(BaseModel):
    title: str = ""
    body: str = ""
    published_at: datetime | None = None
    competitor: str | None = None
    price: float | None = None
    currency: str | None = None
    extra: dict[str, Any] = Field(default_factory=dict)


class RawIngestionItem(BaseModel):
    watch_id: str
    goal: str = ""
    topics: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    source: SourceInfo
    raw_payload: RawPayload


class ProcessedBundle(BaseModel):
    record_id: str
    watch_id: str
    content_hash: str
    processed_at: datetime
    document_record: dict[str, Any]
    source_name: str
    source_type: str
    source_url: str | None
    competitor: str | None
    primary_topic: str
    topics: list[str]
    price: float | None
    currency: str | None
    published_at: datetime | None
    recorded_at: datetime


@dataclass
class Source:
    name: str
    url: str
    type: str = "rss"


@dataclass
class RawDocument:
    source: str
    url: str
    title: str
    content: str
    published: str = ""


@dataclass
class CleanDocument:
    source: str
    url: str
    title: str
    content: str
    published: str = ""
    keywords: list = field(default_factory=list)
