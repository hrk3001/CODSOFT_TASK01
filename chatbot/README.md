# Rule-Based Chatbot

A lightweight rule-based chatbot implementing a linear message-processing pipeline:

```text
User Input -> Preprocessor -> Rule Engine -> Response Selector -> Bot Reply
                                  │
                                  └─(no match)─> Fallback Handler
```

## Project Structure

```text
chatbot/
├── main.py               # Terminal chat loop & pipeline
├── web_app.py            # Local HTTP server for the visual chatbox UI
├── static/
│   ├── index.html        # Visual chatbox markup
│   ├── styles.css        # Chatbox layout & styling
│   └── app.js            # Frontend AJAX chat logic
├── preprocessor.py       # Cleans and normalizes user input
├── rule_engine.py        # Matches regex patterns in priority order
├── responses.py          # Stores intent rules, replies, and response selector
├── test_chatbot.py       # Unit tests for the pipeline
└── README.md
```

## Components

- **User interface (`main.py`)**: Collects user input in the terminal, runs `RuleBasedChatbot.reply()`, tracks conversation memory and consecutive fallbacks, and displays responses.
- **Preprocessor (`preprocessor.py`)**: Lowercases, trims whitespace, strips punctuation, and collapses extra spaces (e.g., `" Hello!! "` -> `"hello"`).
- **Rule engine (`rule_engine.py`)**: Evaluates `IntentRule` regex patterns in priority order and returns the first match or `"fallback"`.
- **Intent store & response selector (`responses.py`)**: Holds independent `IntentRule` definitions (`goodbye`, `set_name`, `get_name`, `help`, `opening_hours`, `greeting`), fallback replies, and repeated-failure escalation.

## Running the Chatbot

From the `chatbot/` directory:

Terminal chat:

```bash
python main.py
```

Visual web chatbox (opens on `http://127.0.0.1:8000`):

```bash
python web_app.py
```

## Running Tests

```bash
python -m unittest test_chatbot.py
```

## Adding a New Rule

### Option 1: From the Visual Chatbox UI
Click **Add Q&A** in the web chatbox (`http://127.0.0.1:8000`), enter one or more comma-separated phrases and the bot reply, and save. Custom Q&As are stored in `custom_rules.json` and take effect immediately without restarting the server.

### Option 2: In `responses.py`
Add an `IntentRule` entry to `INTENT_RULES` in `responses.py` in the desired priority position:

```python
IntentRule(
    intent="location",
    patterns=(r"\b(address|location|where are you)\b",),
    responses=("We are located at 123 Main Street.",),
),
```
