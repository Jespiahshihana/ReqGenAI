PENALTY = {"high": 10, "medium": 5, "low": 2}
MAX_PENALTY = 30


def get_level(score: float) -> str:
    if score >= 80:
        return "Good"
    if score >= 50:
        return "Moderate"
    return "Poor"


def score_requirement(llm_scores: dict, issues: list) -> float:
    values = [v for v in (llm_scores or {}).values() if isinstance(v, (int, float))]
    base = (sum(values) / len(values)) / 5 * 100 if values else 50
    penalty = sum(PENALTY.get(i.severity, 5) for i in issues)
    score = base - min(penalty, MAX_PENALTY)
    return round(max(0, min(100, score)), 1)