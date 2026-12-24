"""Named entity recognition with spaCy (returns [] if spaCy or the model is missing)."""
import os
from functools import lru_cache

LABELS = {"ORG", "PRODUCT", "MONEY", "GPE", "DATE"}
IGNORE = {"ai", "new ai", "eur", "usd", "mad"}  # frequent false positives
MAX_CHARS = 100_000  # spaCy refuse les textes trop longs (gros PDF, grandes tables)


@lru_cache(maxsize=1)
def _load_model():
    try:
        import spacy
        return spacy.load(os.getenv("SPACY_MODEL", "en_core_web_sm"))
    except (ImportError, OSError) as exc:
        print(f"[NLP WARNING] spaCy unavailable: {exc}")
        return None


def extract_entities(text: str) -> list[dict]:
    nlp = _load_model()
    if nlp is None or not text:
        return []
    found = dict.fromkeys(
        (ent.text, ent.label_) for ent in nlp(text[:MAX_CHARS]).ents
        if ent.label_ in LABELS and ent.text.lower() not in IGNORE)
    return [{"text": t, "label": label} for t, label in found]