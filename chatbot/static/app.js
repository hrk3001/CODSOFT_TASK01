const form = document.getElementById("chat-form");
const input = document.getElementById("chat-input");
const sendBtn = document.getElementById("send-btn");
const resetBtn = document.getElementById("reset-btn");
const themeToggleBtn = document.getElementById("theme-toggle-btn");
const bentoGridEl = document.getElementById("bento-grid");
const messagesEl = document.getElementById("messages");
const liveStatusEl = document.getElementById("live-status");
const traceCleanedEl = document.getElementById("trace-cleaned");
const traceIntentEl = document.getElementById("trace-intent");
const traceMemoryEl = document.getElementById("trace-memory");
const quickPromptsEl = document.getElementById("quick-prompts");

const openQaBtn = document.getElementById("open-qa-btn");
const qaDialog = document.getElementById("qa-dialog");
const closeQaBtn = document.getElementById("close-qa-btn");
const qaCancelBtn = document.getElementById("qa-cancel-btn");
const qaForm = document.getElementById("qa-form");
const qaPhrasesInput = document.getElementById("qa-phrases");
const qaResponseInput = document.getElementById("qa-response");
const qaIntentInput = document.getElementById("qa-intent");
const qaErrorEl = document.getElementById("qa-error");
const qaSaveBtn = document.getElementById("qa-save-btn");
const savedRulesListEl = document.getElementById("saved-rules-list");

let sessionId = crypto.randomUUID ? crypto.randomUUID() : String(Date.now());
let isSubmitting = false;

const THEME_STORAGE_KEY = "chatbot-theme-v2";

function getEffectiveTheme() {
  const stored = localStorage.getItem(THEME_STORAGE_KEY);
  if (stored === "light" || stored === "dark") {
    return stored;
  }
  return "dark";
}

function applyTheme(theme, persist = false) {
  document.documentElement.setAttribute("data-theme", theme);
  const isDark = theme === "dark";
  themeToggleBtn.setAttribute("aria-pressed", String(isDark));
  themeToggleBtn.setAttribute(
    "aria-label",
    isDark ? "Switch to light theme" : "Switch to dark theme"
  );
  if (persist) {
    localStorage.setItem(THEME_STORAGE_KEY, theme);
  }
}

applyTheme(getEffectiveTheme());

themeToggleBtn.addEventListener("click", () => {
  const next = getEffectiveTheme() === "dark" ? "light" : "dark";
  applyTheme(next, true);
});

function formatTimestamp() {
  return new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

function appendMessage(role, text, metaText = "", isFallback = false) {
  const article = document.createElement("article");
  article.className = `msg msg-${role}${isFallback ? " is-fallback" : ""}`;

  const row = document.createElement("div");
  row.className = "msg-row";

  if (role === "bot") {
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "0 0 64 64");
    svg.setAttribute("width", "24");
    svg.setAttribute("height", "24");
    svg.setAttribute("aria-hidden", "true");
    svg.classList.add("msg-avatar-img");
    const use = document.createElementNS("http://www.w3.org/2000/svg", "use");
    use.setAttribute("href", "#bot-head-icon");
    svg.appendChild(use);
    row.appendChild(svg);
  }

  const bubble = document.createElement("div");
  bubble.className = "msg-bubble";
  bubble.textContent = isFallback ? `Note: ${text}` : text;
  row.appendChild(bubble);
  article.appendChild(row);

  const metaParts = [];
  if (metaText) {
    metaParts.push(metaText);
  }
  metaParts.push(formatTimestamp());

  const meta = document.createElement("div");
  meta.className = "msg-meta";
  meta.textContent = metaParts.join(" · ");
  article.appendChild(meta);

  messagesEl.appendChild(article);
  messagesEl.scrollTop = messagesEl.scrollHeight;
}

function updatePipelineTrace(data) {
  traceCleanedEl.textContent = data.preprocessed || '""';
  traceIntentEl.textContent = data.intent || "fallback";
  traceMemoryEl.textContent = JSON.stringify(data.memory || {});
}

async function sendMessage(rawText) {
  const message = rawText.trim();
  if (!message || isSubmitting) {
    return;
  }

  isSubmitting = true;
  sendBtn.disabled = true;
  if (bentoGridEl) {
    bentoGridEl.hidden = true;
  }
  appendMessage("user", message);
  input.value = "";

  try {
    const response = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message, session_id: sessionId }),
    });

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }

    const data = await response.json();
    sessionId = data.session_id || sessionId;
    updatePipelineTrace(data);

    const isFallback = data.intent === "fallback";
    const meta = isFallback
      ? `intent: fallback (count: ${data.fallback_count})`
      : `intent: ${data.intent}`;
    appendMessage("bot", data.reply, meta, isFallback);
    liveStatusEl.textContent = `Bot replied: ${data.reply}`;
  } catch {
    appendMessage("bot", "Unable to reach the chatbot server.", "error", true);
    liveStatusEl.textContent = "Error sending message.";
  } finally {
    isSubmitting = false;
    sendBtn.disabled = false;
    input.focus();
  }
}

function renderCustomChips(customRules) {
  quickPromptsEl.querySelectorAll(".chip-custom").forEach((el) => el.remove());

  for (const rule of customRules) {
    const firstPhrase = rule.phrases && rule.phrases[0];
    if (!firstPhrase) {
      continue;
    }
    const chip = document.createElement("button");
    chip.type = "button";
    chip.className = "chip chip-custom";
    chip.setAttribute("data-prompt", firstPhrase);
    chip.textContent = firstPhrase;
    quickPromptsEl.appendChild(chip);
  }
}

function renderSavedRules(customRules) {
  savedRulesListEl.replaceChildren();

  if (!customRules.length) {
    const empty = document.createElement("p");
    empty.className = "empty-rules-note";
    empty.textContent = "No custom Q&As added yet.";
    savedRulesListEl.appendChild(empty);
    return;
  }

  for (const rule of customRules) {
    const item = document.createElement("div");
    item.className = "saved-rule-item";

    const info = document.createElement("div");
    info.className = "saved-rule-info";

    const phrasesEl = document.createElement("div");
    phrasesEl.className = "saved-rule-phrases";
    phrasesEl.textContent = `${rule.phrases.join(", ")} (${rule.intent})`;

    const replyEl = document.createElement("div");
    replyEl.className = "saved-rule-reply";
    replyEl.textContent = rule.response;

    info.appendChild(phrasesEl);
    info.appendChild(replyEl);

    const actions = document.createElement("div");
    actions.className = "saved-rule-actions";

    const tryBtn = document.createElement("button");
    tryBtn.type = "button";
    tryBtn.className = "mini-btn";
    tryBtn.textContent = "Try";
    tryBtn.addEventListener("click", () => {
      qaDialog.close();
      sendMessage(rule.phrases[0]);
    });

    const deleteBtn = document.createElement("button");
    deleteBtn.type = "button";
    deleteBtn.className = "mini-btn mini-btn-danger";
    deleteBtn.textContent = "Delete";
    deleteBtn.addEventListener("click", async () => {
      await deleteCustomRule(rule.intent);
    });

    actions.appendChild(tryBtn);
    actions.appendChild(deleteBtn);

    item.appendChild(info);
    item.appendChild(actions);
    savedRulesListEl.appendChild(item);
  }
}

async function fetchRules() {
  try {
    const response = await fetch("/api/rules");
    if (!response.ok) {
      return;
    }
    const data = await response.json();
    const customRules = data.custom_rules || [];
    renderCustomChips(customRules);
    renderSavedRules(customRules);
  } catch {
    // Ignore background fetch error on startup.
  }
}

async function deleteCustomRule(intent) {
  try {
    const response = await fetch("/api/rules/delete", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ intent }),
    });
    if (!response.ok) {
      return;
    }
    const data = await response.json();
    const customRules = data.custom_rules || [];
    renderCustomChips(customRules);
    renderSavedRules(customRules);
    liveStatusEl.textContent = `Deleted custom rule ${intent}.`;
  } catch {
    // Ignore transient failure.
  }
}

function showQaError(message) {
  if (!message) {
    qaErrorEl.hidden = true;
    qaErrorEl.textContent = "";
    return;
  }
  qaErrorEl.hidden = false;
  qaErrorEl.textContent = message;
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  sendMessage(input.value);
});

input.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && (event.isComposing || event.keyCode === 229)) {
    event.preventDefault();
  }
});

if (bentoGridEl) {
  bentoGridEl.addEventListener("click", (event) => {
    const card = event.target.closest(".bento-card[data-prompt]");
    if (!card) {
      return;
    }
    const prompt = card.getAttribute("data-prompt") || "";
    sendMessage(prompt);
  });
}

quickPromptsEl.addEventListener("click", (event) => {
  const button = event.target.closest(".chip[data-prompt]");
  if (!button) {
    return;
  }
  const prompt = button.getAttribute("data-prompt") || "";
  sendMessage(prompt);
});

resetBtn.addEventListener("click", async () => {
  try {
    await fetch("/api/reset", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session_id: sessionId }),
    });
  } catch {
    // Ignore network error on reset; clear UI state locally.
  }

  messagesEl.replaceChildren();
  if (bentoGridEl) {
    bentoGridEl.hidden = false;
  }
  appendMessage(
    "bot",
    "Session reset. Pick a card above, ask a question, or tap Add Q&A.",
    "intent: greeting"
  );
  updatePipelineTrace({ preprocessed: "—", intent: "—", memory: {} });
  liveStatusEl.textContent = "Conversation reset.";
  input.focus();
});

openQaBtn.addEventListener("click", async () => {
  showQaError("");
  await fetchRules();
  qaDialog.showModal();
});

closeQaBtn.addEventListener("click", () => {
  qaDialog.close();
});

qaCancelBtn.addEventListener("click", () => {
  qaDialog.close();
});

qaDialog.addEventListener("close", () => {
  qaDialog.returnValue = "";
});

qaForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  showQaError("");
  qaSaveBtn.disabled = true;

  try {
    const response = await fetch("/api/rules", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        phrases: qaPhrasesInput.value,
        response: qaResponseInput.value,
        intent: qaIntentInput.value,
      }),
    });
    const data = await response.json();

    if (!response.ok) {
      showQaError(data.error || "Could not save Q&A.");
      return;
    }

    const customRules = data.custom_rules || [];
    renderCustomChips(customRules);
    renderSavedRules(customRules);
    qaForm.reset();
    qaDialog.close();
    appendMessage(
      "bot",
      `Added Q&A "${data.rule.phrases[0]}" (intent: ${data.rule.intent}). You can ask it right now!`,
      "system: rule added"
    );
    liveStatusEl.textContent = `Saved new Q&A for ${data.rule.intent}.`;
    input.focus();
  } catch {
    showQaError("Failed to save custom Q&A.");
  } finally {
    qaSaveBtn.disabled = false;
  }
});

fetchRules();
