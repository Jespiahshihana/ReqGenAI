import json
from llm.client import ask_llm

PROMPT = """You are a software requirements quality expert (ISO/IEC/IEEE 29148).
Analyze each requirement below. Return ONLY a JSON array, one object per requirement, in the same order.

Each object must have exactly these keys:
- "req_id": the id given
- "type": "functional" or "non-functional"
- "scores": {{"clarity": 1-5, "completeness": 1-5, "unambiguity": 1-5, "testability": 1-5}}
- "issues": a list of {{"kind": "ambiguity", "severity": "low|medium|high", "span": "the problem phrase", "explanation": "why it is a problem"}}. Use an empty list if there are none.
- "improved": a rewritten version that is specific, measurable, testable and uses "shall". If the requirement is already good, repeat it unchanged.

Scoring: 5 = excellent, 1 = very poor. Be strict about vague words that have no measurable value.

Requirements:
{items}
"""


def analyze_batch(reqs: list[dict]) -> list[dict]:
    """reqs = [{"req_id": "REQ-001", "text": "..."}, ...]"""
    items = "\n".join(f'{r["req_id"]}: {r["text"]}' for r in reqs)
    reply = ask_llm(PROMPT.format(items=items), as_json=True)
    cleaned = reply.strip().removeprefix("```json").removesuffix("```").strip()
    return json.loads(cleaned)