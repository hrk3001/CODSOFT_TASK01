"""Console chat interface and linear message-processing pipeline."""

from typing import Dict, Optional

try:
    from .preprocessor import preprocess
    from .responses import IntentRule, ResponseSelector, get_all_rules
    from .rule_engine import RuleEngine
except ImportError:
    from preprocessor import preprocess
    from responses import IntentRule, ResponseSelector, get_all_rules
    from rule_engine import RuleEngine


class RuleBasedChatbot:
    """Linear chatbot pipeline: preprocess -> match rules -> select response."""

    def __init__(
        self,
        rule_engine: Optional[RuleEngine] = None,
        response_selector: Optional[ResponseSelector] = None,
    ) -> None:
        self.rule_engine = rule_engine or RuleEngine()
        self.response_selector = response_selector or ResponseSelector()
        self.memory: Dict[str, str] = {}
        self.fallback_count: int = 0
        self.last_intent: Optional[str] = None

    def reload_rules(self, rules: Optional[list[IntentRule]] = None) -> None:
        """Reload matching rules and responses without resetting session memory."""
        active_rules = rules if rules is not None else get_all_rules()
        self.rule_engine.reload(active_rules)
        self.response_selector.reload(active_rules)

    def reply(self, user_input: str) -> str:
        """Process a raw user message and return the bot response."""
        # 1. Preprocess input
        cleaned_text = preprocess(user_input)

        # 2. Match rules to detect intent
        match = self.rule_engine.match(cleaned_text)
        self.last_intent = match.intent

        # 3. Update optional conversation memory & fallback counter
        if match.entities:
            self.memory.update(match.entities)

        if match.intent == "fallback":
            self.fallback_count += 1
        else:
            self.fallback_count = 0

        # 4. Select and return response
        return self.response_selector.select(
            intent=match.intent,
            memory=self.memory,
            fallback_count=self.fallback_count,
        )


def run_chat_loop() -> None:
    """Run an interactive terminal chat session."""
    bot = RuleBasedChatbot()
    print("Chatbot ready! Type 'help' for options or 'bye' to exit.")

    while True:
        try:
            user_input = input("You: ")
        except (EOFError, KeyboardInterrupt):
            print("\nBot: Goodbye! Have a great day!")
            break

        response = bot.reply(user_input)
        print(f"Bot: {response}")

        if bot.last_intent == "goodbye":
            break


if __name__ == "__main__":
    run_chat_loop()
