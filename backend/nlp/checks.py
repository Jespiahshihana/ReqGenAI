import re

VAGUE_WORDS = [
    "fast", "quickly", "quick", "slow", "easy", "easily", "user-friendly",
    "simple", "secure", "efficient", "efficiently", "flexible", "robust",
    "reliable", "scalable", "adequate", "appropriate", "as needed",
    "as appropriate", "etc", "and so on", "minimal", "maximum", "good",
    "better", "best", "high", "low", "large", "small", "many", "some",
    "several", "fast response", "real-time", "modern", "intuitive",
]

WEAK_VERBS = ["should", "may", "can", "might", "could", "will"]

# crude passive voice pattern: "be/is/are/been + past participle"
PASSIVE = re.compile(r"\b(is|are|be|been|being|was|were)\s+\w+(ed|en)\b", re.IGNORECASE)


def run_rule_checks(text: str) -> list[dict]:
    issues = []
    lower = text.lower()

    # 1. vague words
    for word in VAGUE_WORDS:
        if re.search(rf"\b{re.escape(word)}\b", lower):
            issues.append({
                "kind": "vague_word",
                "severity": "medium",
                "span": word,
                "explanation": f'"{word}" is vague and cannot be measured or tested. '
                               f"Replace it with a specific, measurable value.",
            })

    # 2. missing "shall"
    if not re.search(r"\bshall\b", lower):
        weak = [w for w in WEAK_VERBS if re.search(rf"\b{w}\b", lower)]
        if weak:
            issues.append({
                "kind": "weak_modal",
                "severity": "low",
                "span": weak[0],
                "explanation": f'Uses "{weak[0]}" instead of "shall". '
                               f'Mandatory requirements should use "shall".',
            })
        else:
            issues.append({
                "kind": "missing_shall",
                "severity": "medium",
                "span": None,
                "explanation": 'No "shall" found, so it is unclear whether this is mandatory.',
            })

    # 3. passive voice
    match = PASSIVE.search(text)
    if match:
        issues.append({
            "kind": "passive_voice",
            "severity": "low",
            "span": match.group(0),
            "explanation": "Passive voice hides who or what performs the action. "
                           "State the actor, for example 'The system shall generate...'.",
        })

    return issues