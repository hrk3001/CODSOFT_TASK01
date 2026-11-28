"""Rule engine that matches preprocessed text against intent patterns."""

from dataclasses import dataclass, field
import re
from typing import Dict, List, Optional, Pattern, Tuple

try:
    from .responses import IntentRule, get_all_rules
except ImportError:
    from responses import IntentRule, get_all_rules


@dataclass(frozen=True)
class IntentMatch:
    """Result of matching cleaned input against the rule set."""

    intent: str
    entities: Dict[str, str] = field(default_factory=dict)


class RuleEngine:
    """Evaluates compiled regex rules in priority order."""

    def __init__(self, rules: Optional[List[IntentRule]] = None) -> None:
        self._rules: List[Tuple[str, Tuple[Pattern[str], ...]]] = []
        self.reload(rules if rules is not None else get_all_rules())

    def reload(self, rules: List[IntentRule]) -> None:
        """Recompile regex rules in priority order."""
        self._rules = [
            (
                rule.intent,
                tuple(re.compile(pattern) for pattern in rule.patterns),
            )
            for rule in rules
        ]

    def match(self, cleaned_text: str) -> IntentMatch:
        """Return the highest-priority matching intent, or 'fallback'."""
        if not cleaned_text:
            return IntentMatch(intent="fallback")

        for intent, compiled_patterns in self._rules:
            for pattern in compiled_patterns:
                found = pattern.search(cleaned_text)
                if found:
                    entities: Dict[str, str] = {}
                    if intent == "set_name" and found.lastindex:
                        entities["name"] = found.group(1).title()
                    return IntentMatch(intent=intent, entities=entities)

        return IntentMatch(intent="fallback")
