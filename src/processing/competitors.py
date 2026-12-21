"""Repère dans un texte les concurrents d'une liste fournie par l'utilisateur."""
import re


def detect_competitor(title: str, body: str, competitors: list[str]) -> str | None:
    """Concurrent principal du document : le plus cité, le titre comptant triple.

    Un document n'a qu'un seul concurrent dans le format commun. À égalité,
    l'ordre de la liste de l'utilisateur décide.
    """
    def score(name: str) -> int:
        pattern = re.compile(rf"(?<!\w){re.escape(name)}(?!\w)", re.IGNORECASE)
        return 3 * len(pattern.findall(title)) + len(pattern.findall(body))

    scores = {name: score(name) for name in competitors if name.strip()}
    best = max(scores, key=scores.get, default=None)
    return best if best and scores[best] else None
