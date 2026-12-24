"""Repère dans un texte les concurrents d'une liste fournie par l'utilisateur."""
import re


def detect_competitors(title: str, body: str, competitors: list[str]) -> list[str]:
    """Tous les concurrents cités, du plus cité au moins cité (le titre compte triple).

    À égalité, l'ordre de la liste de l'utilisateur est gardé. Le premier est le
    concurrent principal du document.
    """
    def score(name: str) -> int:
        pattern = re.compile(rf"(?<!\w){re.escape(name)}(?!\w)", re.IGNORECASE)
        return 3 * len(pattern.findall(title)) + len(pattern.findall(body))

    names = {name.casefold(): name for name in reversed(competitors) if name.strip()}
    scores = {name: score(name) for name in reversed(names.values())}
    return sorted((n for n in scores if scores[n]), key=scores.get, reverse=True)
