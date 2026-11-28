"""Intent store, custom Q&A persistence, and response selector."""

from dataclasses import dataclass
import json
from pathlib import Path
import random
import re
from typing import Any, Dict, Iterable, List, Optional

try:
    from .preprocessor import preprocess
except ImportError:
    from preprocessor import preprocess

CUSTOM_RULES_PATH = Path(__file__).resolve().parent / "custom_rules.json"


@dataclass(frozen=True)
class IntentRule:
    """Represents an independent intent rule with regex patterns and replies."""

    intent: str
    patterns: tuple[str, ...]
    responses: tuple[str, ...]


# Built-in rules evaluated in priority order from top to bottom.
INTENT_RULES: List[IntentRule] = [
    IntentRule(
        intent="goodbye",
        patterns=(
            r"\b(bye|goodbye|see you|farewell|exit|quit)\b",
        ),
        responses=(
            "Goodbye! Have a great day!",
            "See you later! Feel free to reach out anytime.",
        ),
    ),
    IntentRule(
        intent="set_name",
        patterns=(
            r"^(?:my name is|call me)\s+([a-z]+(?:\s+[a-z]+)*)$",
        ),
        responses=(
            "Nice to meet you, {name}! How can I help you today?",
        ),
    ),
    IntentRule(
        intent="get_name",
        patterns=(
            r"\b(?:what is my name|whats my name|who am i|do you remember my name)\b",
        ),
        responses=(
            "Your name is {name}.",
        ),
    ),
    IntentRule(
        intent="help",
        patterns=(
            r"\b(help|options|menu|support|commands)\b",
            r"\bwhat can you do\b",
        ),
        responses=(
            "I can help with greetings, opening hours, remembering your name, and any custom Q&As you add. "
            "Try asking 'What are your opening hours?' or type 'bye' to exit.",
        ),
    ),
    IntentRule(
        intent="opening_hours",
        patterns=(
            r"\b(opening hours|closing time|what time do you open)\b",
            r"\b(hours|open|close|opening|closing)\b",
        ),
        responses=(
            "We are open from 11 AM to 10 PM.",
        ),
    ),
    IntentRule(
        intent="greeting",
        patterns=(
            r"\b(hi|hello|hey|good morning|good afternoon|good evening)\b",
        ),
        responses=(
            "Hello! How can I help?",
            "Hi there!",
        ),
    ),
]

FALLBACK_RESPONSES: tuple[str, ...] = (
    "Sorry, I didn't understand. Type 'help' for options.",
    "Sorry, I don't have that information. Try 'help'.",
)

ESCALATION_RESPONSE: str = (
    "I'm still having trouble understanding. Type 'help' to see available topics, "
    "or ask to speak with a human agent."
)

ESCALATION_THRESHOLD: int = 3


def phrases_to_patterns(phrases: Iterable[str]) -> tuple[str, ...]:
    """Convert user-entered question/keyword phrases into safe regex patterns."""
    patterns: List[str] = []
    for raw_phrase in phrases:
        cleaned = preprocess(raw_phrase)
        if cleaned:
            patterns.append(rf"\b{re.escape(cleaned)}\b")
    return tuple(patterns)


def _slugify_intent(seed: str, existing: set[str]) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", preprocess(seed)).strip("_")
    base = slug[:32] or "custom_qa"
    candidate = base
    suffix = 2
    while candidate in existing:
        candidate = f"{base}_{suffix}"
        suffix += 1
    return candidate


def load_custom_rules_raw(path: Path = CUSTOM_RULES_PATH) -> List[Dict[str, Any]]:
    """Read raw custom Q&A entries from JSON storage."""
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not isinstance(data, list):
        return []
    return [entry for entry in data if isinstance(entry, dict)]


def load_custom_rules(path: Path = CUSTOM_RULES_PATH) -> List[IntentRule]:
    """Convert stored custom Q&A JSON entries into IntentRule objects."""
    rules: List[IntentRule] = []
    for entry in load_custom_rules_raw(path):
        intent = str(entry.get("intent", "")).strip()
        phrases = entry.get("phrases") or []
        response = str(entry.get("response", "")).strip()
        if not intent or not isinstance(phrases, list) or not response:
            continue
        patterns = phrases_to_patterns(str(p) for p in phrases)
        if patterns:
            rules.append(IntentRule(intent=intent, patterns=patterns, responses=(response,)))
    return rules


def save_custom_rule(
    phrases: List[str],
    response: str,
    intent: Optional[str] = None,
    path: Path = CUSTOM_RULES_PATH,
) -> Dict[str, Any]:
    """Validate and persist a custom Q&A entry to JSON storage."""
    cleaned_phrases = [p.strip() for p in phrases if preprocess(p)]
    cleaned_response = response.strip()

    if not cleaned_phrases:
        raise ValueError("Please provide at least one question or keyword phrase.")
    if not cleaned_response:
        raise ValueError("Please provide a bot reply.")

    entries = load_custom_rules_raw(path)
    builtin_intents = {rule.intent for rule in INTENT_RULES}

    if intent and intent.strip():
        resolved_intent = re.sub(r"[^a-z0-9_]+", "_", intent.strip().lower()).strip("_")
        if not resolved_intent or resolved_intent in builtin_intents:
            raise ValueError("Choose an intent name that does not conflict with built-in intents.")
    else:
        existing_intents = builtin_intents | {str(e.get("intent", "")) for e in entries}
        resolved_intent = _slugify_intent(cleaned_phrases[0], existing_intents)

    record = {
        "intent": resolved_intent,
        "phrases": cleaned_phrases,
        "response": cleaned_response,
    }

    updated = False
    for idx, entry in enumerate(entries):
        if entry.get("intent") == resolved_intent:
            entries[idx] = record
            updated = True
            break
    if not updated:
        entries.append(record)

    path.write_text(json.dumps(entries, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return record


def delete_custom_rule(intent: str, path: Path = CUSTOM_RULES_PATH) -> bool:
    """Remove a custom Q&A entry by intent name. Returns True if removed."""
    entries = load_custom_rules_raw(path)
    filtered = [entry for entry in entries if entry.get("intent") != intent]
    if len(filtered) == len(entries):
        return False
    path.write_text(json.dumps(filtered, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return True


def get_all_rules(custom_rules_path: Path = CUSTOM_RULES_PATH) -> List[IntentRule]:
    """Return custom rules (checked first) followed by built-in rules."""
    return load_custom_rules(custom_rules_path) + list(INTENT_RULES)


class ResponseSelector:
    """Selects a predefined response for a matched intent and optional memory."""

    def __init__(
        self,
        rules: Optional[List[IntentRule]] = None,
        rng: Optional[random.Random] = None,
    ) -> None:
        self._responses_by_intent: Dict[str, tuple[str, ...]] = {}
        self._rng = rng or random.Random()
        self.reload(rules if rules is not None else get_all_rules())

    def reload(self, rules: List[IntentRule]) -> None:
        """Replace the active intent-to-response mapping."""
        self._responses_by_intent = {rule.intent: rule.responses for rule in rules}

    def select(
        self,
        intent: str,
        memory: Optional[Dict[str, str]] = None,
        fallback_count: int = 0,
    ) -> str:
        """Return a formatted reply for the given intent."""
        memory = memory or {}

        if intent == "fallback":
            if fallback_count >= ESCALATION_THRESHOLD:
                return ESCALATION_RESPONSE
            return self._rng.choice(FALLBACK_RESPONSES)

        if intent == "get_name" and "name" not in memory:
            return "I don't know your name yet. Tell me by saying 'My name is ...'."

        candidates = self._responses_by_intent.get(intent)
        if not candidates:
            return self._rng.choice(FALLBACK_RESPONSES)

        template = self._rng.choice(candidates)
        if memory and "name" in memory and "{name}" in template:
            return template.replace("{name}", memory["name"])
        return template
