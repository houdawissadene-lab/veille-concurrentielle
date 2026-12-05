"""Enchaîne les couches. Lancement : python -m src.pipeline"""
from src.acquisition.collector import collect
from src.intelligence.analyzer import keyword_trends
from src.processing.cleaner import process
from src.sources.registry import load_sources
from src.storage.database import DB_PATH, Storage


def run(keywords: list[str], db_path=DB_PATH) -> dict[str, int]:
    storage = Storage(db_path)
    for source in load_sources():
        storage.save_raw(collect(source))
    storage.save_clean(process(storage.load_raw(), keywords))
    trends = keyword_trends(storage.load_clean())
    storage.close()
    return trends


if __name__ == "__main__":
    print(run(["AI", "cloud", "pricing", "features"]))
