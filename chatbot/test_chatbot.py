"""Unit tests for the rule-based chatbot pipeline and custom Q&A storage."""

import os
from pathlib import Path
import random
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(__file__))

from main import RuleBasedChatbot
from preprocessor import preprocess
from responses import (
    ESCALATION_RESPONSE,
    ResponseSelector,
    delete_custom_rule,
    get_all_rules,
    load_custom_rules,
    save_custom_rule,
)
from rule_engine import RuleEngine
from web_app import get_or_create_bot


class PreprocessorTests(unittest.TestCase):
    def test_standardizes_case_whitespace_and_punctuation(self) -> None:
        self.assertEqual(preprocess(" Hello!! "), "hello")
        self.assertEqual(
            preprocess("What are your opening hours?"),
            "what are your opening hours",
        )
        self.assertEqual(preprocess("   "), "")


class RuleEngineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = RuleEngine()

    def test_matches_greeting(self) -> None:
        self.assertEqual(self.engine.match("hello").intent, "greeting")

    def test_matches_opening_hours(self) -> None:
        self.assertEqual(
            self.engine.match("what are your opening hours").intent,
            "opening_hours",
        )

    def test_falls_back_when_unmatched(self) -> None:
        self.assertEqual(
            self.engine.match("can you recommend a good movie").intent,
            "fallback",
        )


class ChatbotPipelineTests(unittest.TestCase):
    def setUp(self) -> None:
        selector = ResponseSelector(rng=random.Random(0))
        self.bot = RuleBasedChatbot(response_selector=selector)

    def test_opening_hours_workflow(self) -> None:
        reply = self.bot.reply("What are your opening hours?")
        self.assertEqual(reply, "We are open from 11 AM to 10 PM.")

    def test_conversation_memory_for_name(self) -> None:
        self.assertIn("don't know your name", self.bot.reply("What is my name?"))
        self.assertEqual(
            self.bot.reply("My name is Alice!"),
            "Nice to meet you, Alice! How can I help you today?",
        )
        self.assertEqual(self.bot.reply("Who am I?"), "Your name is Alice.")

    def test_fallback_escalation_after_repeated_failures(self) -> None:
        self.bot.reply("Can you recommend a good movie?")
        self.bot.reply("Tell me a quantum physics joke")
        third_reply = self.bot.reply("asdfghjkl")
        self.assertEqual(third_reply, ESCALATION_RESPONSE)

    def test_fallback_counter_resets_after_valid_match(self) -> None:
        self.bot.reply("unknown input 1")
        self.bot.reply("unknown input 2")
        self.bot.reply("hello")
        self.assertEqual(self.bot.fallback_count, 0)

    def test_web_session_isolation(self) -> None:
        bot_a = get_or_create_bot("session-a")
        bot_b = get_or_create_bot("session-b")
        bot_a.reply("My name is Alice")
        self.assertEqual(bot_a.memory.get("name"), "Alice")
        self.assertNotIn("name", bot_b.memory)


class CustomRulesTests(unittest.TestCase):
    def test_save_reload_and_delete_custom_rule(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            rules_path = Path(tmpdir) / "custom_rules.json"
            saved = save_custom_rule(
                phrases=["Where are you?", "address"],
                response="We are at 123 Main St. {safe braces}",
                intent="location",
                path=rules_path,
            )
            self.assertEqual(saved["intent"], "location")
            self.assertEqual(len(load_custom_rules(rules_path)), 1)

            bot = RuleBasedChatbot()
            bot.reply("My name is Priya")
            bot.reload_rules(get_all_rules(rules_path))

            reply = bot.reply("Where are you located?")
            self.assertEqual(reply, "We are at 123 Main St. {safe braces}")
            self.assertEqual(bot.last_intent, "location")

            self.assertTrue(delete_custom_rule("location", path=rules_path))
            self.assertEqual(load_custom_rules(rules_path), [])


if __name__ == "__main__":
    unittest.main()
