"""Input preprocessor for standardizing raw user messages."""

import re
import string

_PUNCTUATION_TABLE = str.maketrans("", "", string.punctuation)
_WHITESPACE_RE = re.compile(r"\s+")


def preprocess(user_input: str) -> str:
    """Clean and normalize raw user input before rule matching.

    Steps:
    1. Convert to lowercase
    2. Strip leading/trailing whitespace
    3. Remove punctuation
    4. Collapse repeated internal whitespace into single spaces
    """
    if not user_input:
        return ""

    cleaned = user_input.lower().strip()
    cleaned = cleaned.translate(_PUNCTUATION_TABLE)
    cleaned = _WHITESPACE_RE.sub(" ", cleaned).strip()
    return cleaned
