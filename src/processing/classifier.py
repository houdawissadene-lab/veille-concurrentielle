from dataclasses import dataclass
import re


@dataclass
class ClassificationResult:
    matched_topics: list[str]
    primary_topic: str
    topic_scores: dict[str, int]


def _tokenize(text: str) -> set[str]:
    return {tok.lower() for tok in re.findall(r"\b\w{2,}\b", text)}


def classify_record(
    full_text: str,
    topics: list[str],
    keywords: list[str],
) -> ClassificationResult:
    lower_text = full_text.lower()
    text_tokens = _tokenize(full_text)
    keyword_set = {kw.strip().lower() for kw in keywords if kw and kw.strip()}
    present_keywords = {kw for kw in keyword_set
                        if re.search(rf"(?<!\w){re.escape(kw)}(?!\w)", lower_text)}

    scores: dict[str, int] = {}

    for topic in topics:
        if not topic or not topic.strip():
            continue
        topic_clean = topic.strip()
        topic_lower = topic_clean.lower()
        topic_tokens = _tokenize(topic_clean)

        score = 0

        # Correspondance exacte de l'intitulé du topic
        if topic_lower in lower_text:
            score += 4

        # Correspondance des mots significatifs du topic
        common_tokens = text_tokens & topic_tokens
        score += len(common_tokens) * 2

        # Bonus si des mots-clés présents dans le texte apparaissent aussi dans l'intitulé du topic
        for kw in present_keywords:
            if kw in topic_lower:
                score += 2

        if score > 0:
            scores[topic_clean] = score

    matched = sorted(scores.keys(), key=lambda t: scores[t], reverse=True)

    if matched:
        primary = matched[0]
    elif present_keywords:
        matched = ["Matched Keywords"]
        primary = "Matched Keywords"
        scores["Matched Keywords"] = len(present_keywords)
    else:
        matched = ["Uncategorized"]
        primary = "Uncategorized"
        scores["Uncategorized"] = 0

    return ClassificationResult(
        matched_topics=matched,
        primary_topic=primary,
        topic_scores=scores,
    )