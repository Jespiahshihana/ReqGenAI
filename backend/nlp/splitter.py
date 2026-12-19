import re

# Matches numbering like "1.", "2)", "FR1", "REQ-001", "3.1.2", "NFR-4:"
NUMBER_PREFIX = re.compile(
    r"^\s*(?:(?:REQ|FR|NFR|SR|UR)[-_ ]?\d+[.:)\-]?|\d+(?:\.\d+)*[.):]?|[-*•])\s+",
    re.IGNORECASE,
)

# A line is treated as a requirement if it contains one of these words
REQUIREMENT_WORDS = re.compile(r"\b(shall|should|must|will|may|can)\b", re.IGNORECASE)


def clean_line(line: str) -> str:
    line = line.replace("\r", "").strip()
    line = NUMBER_PREFIX.sub("", line)
    return re.sub(r"\s+", " ", line).strip()


def split_requirements(text: str) -> list[str]:
    """Return a list of requirement sentences found in the text."""
    requirements = []

    for raw_line in text.split("\n"):
        line = clean_line(raw_line)
        if len(line) < 15:          # skip headings and page numbers
            continue
        if REQUIREMENT_WORDS.search(line):
            requirements.append(line)

    return requirements