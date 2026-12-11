from dataclasses import dataclass


@dataclass
class ClassificationResult:
    matched_topics: list[str]
    primary_topic: str
    topic_scores: dict[str, int]


def classify_record(
    full_text: str,
    topics: list[str],
    keywords: list[str],
) -> ClassificationResult:
    lower_text = full_text.lower()
    scores: dict[str, int] = {}

    for topic in topics:
        score = 0
        for word in [w.lower() for w in topic.split() if len(w) > 2]:
            if word in lower_text:
                score += 2
        for kw in keywords:
            kw_lower = kw.lower()
            if kw_lower in lower_text and kw_lower in topic.lower():
                score += 2
        if score > 0:
            scores[topic] = score

    matched = sorted(scores.keys(), key=lambda t: scores[t], reverse=True)

    if matched:
        primary = matched[0]
    elif any(kw.lower() in lower_text for kw in keywords):
        matched = ["General Signal"]
        primary = "General Signal"
        scores["General Signal"] = 1
    else:
        matched = ["Uncategorized"]
        primary = "Uncategorized"
        scores["Uncategorized"] = 0

    return ClassificationResult(
        matched_topics=matched,
        primary_topic=primary,
        topic_scores=scores,
    )