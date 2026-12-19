"""Démonstration de la couche Intelligence, sans services externes.

python -m src.intelligence.demo
python -m src.intelligence.demo --llm   # Ollama local (optionnel)
"""
import argparse
import json

from src.intelligence.competitors import llm_swot_from_bundles
from src.intelligence.report import analyze_processed_bundles
from src.pipeline import ROOT, run_pipeline


def demo(*, use_llm: bool = False) -> dict:
    """Génère des données traitées et les analyse, sans modifier les couches communes."""
    sample = ROOT / "data" / "samples" / "sample_raw.json"
    bundles = run_pipeline(sample, dry_run=True)
    result = analyze_processed_bundles(bundles)
    if use_llm:
        result["llm_swot_by_competitor"] = {}
        for profile in result["competitors"]["competitors"]:
            competitor = profile["competitor"]
            try:
                result["llm_swot_by_competitor"][competitor] = llm_swot_from_bundles(
                    competitor, bundles
                )
            except (ValueError, OSError) as exc:
                result["llm_swot_by_competitor"][competitor] = {"error": str(exc)}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Démonstration Intelligence, membre 4")
    parser.add_argument("--llm", action="store_true", help="Active Ollama local")
    demo(use_llm=parser.parse_args().llm)
