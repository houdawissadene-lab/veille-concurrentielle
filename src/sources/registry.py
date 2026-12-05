"""Couche 1 - External Data Sources : liste des sources à surveiller."""
import json
from pathlib import Path

from src.common.models import Source

DEFAULT_FILE = Path("data/samples/sources.json")


def load_sources(path: Path = DEFAULT_FILE) -> list[Source]:
    return [Source(**item) for item in json.loads(Path(path).read_text(encoding="utf-8"))]
