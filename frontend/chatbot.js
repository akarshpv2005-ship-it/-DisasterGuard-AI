(() => {
  const suggestions = [
    "Cyclone Safety",
    "Earthquake Safety",
    "Flood Safety",
    "Wildfire Safety",
    "Landslide Safety",
    "Tsunami Safety",
    "Emergency Kit Checklist",
    "What to do during a disaster?",
  ];

  const root = document.createElement("div");
  root.className = "dg-chatbot";
  root.innerHTML = `
    <button class="dg-chat-toggle" type="button" aria-label="Open DisasterGuard Safety Assistant"
      aria-controls="dg-chat-panel" aria-expanded="false" title="DisasterGuard Safety Assistant">
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M20 11.5a7.5 7.5 0 0 1-7.5 7.5 8 8 0 0 1-3.1-.63L4 20l1.5-4.1A7.4 7.4 0 0 1 4 11.5 7.5 7.5 0 0 1 11.5 4h1A7.5 7.5 0 0 1 20 11.5Z"/>
        <path d="M8 11h.01M12 11h.01M16 11h.01"/>
      </svg>
    </button>
    <section class="dg-chat-panel" id="dg-chat-panel" role="dialog" aria-modal="false"
      aria-labelledby="dg-chat-title" hidden>
      <header class="dg-chat-header">
        <span class="dg-chat-brand" aria-hidden="true">DG</span>
        <div class="dg-chat-heading">
          <h2 id="dg-chat-title">DisasterGuard Safety Assistant</h2>
          <p>Your AI-powered disaster safety companion</p>
        </div>
        <button class="dg-chat-action dg-chat-clear" type="button" aria-label="Clear chat" title="Clear chat">
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="M4 7h16M10 11v6M14 11v6M6 7l1 14h10l1-14M9 7V4h6v3"/>
          </svg>
        </button>
        <button class="dg-chat-action dg-chat-close" type="button" aria-label="Close chat" title="Close">
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="m6 6 12 12M18 6 6 18"/>
          </svg>
        </button>
      </header>
      <div class="dg-chat-log" role="log" aria-live="polite" aria-relevant="additions text"></div>
      <form class="dg-chat-compose">
        <textarea class="dg-chat-input" rows="1" maxlength="2000"
          aria-label="Ask a disaster safety question" placeholder="Ask about disaster safety..."></textarea>
        <button class="dg-chat-send" type="submit" aria-label="Send message" title="Send">
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="m22 2-7 20-4-9-9-4Z"/>
            <path d="M22 2 11 13"/>
          </svg>
        </button>
      </form>
      <p class="dg-chat-footnote">General safety guidance only — follow official local instructions. Not an emergency service.</p>
    </section>
  `;
  document.body.append(root);

  const toggle = root.querySelector(".dg-chat-toggle");
  const panel = root.querySelector(".dg-chat-panel");
  const closeButton = root.querySelector(".dg-chat-close");
  const clearButton = root.querySelector(".dg-chat-clear");
  const log = root.querySelector(".dg-chat-log");
  const form = root.querySelector(".dg-chat-compose");
  const input = root.querySelector(".dg-chat-input");
  const sendButton = root.querySelector(".dg-chat-send");
  let latestMonitor;
  let latestIncident;
  document.addEventListener("dg-monitor-updated", ({ detail }) => { latestMonitor = detail; });
  document.addEventListener("dg-incident-summary", ({ detail }) => { latestIncident = detail; });
  const tools = document.createElement("div");
  tools.className = "dg-chat-suggestions";
  form.before(tools);
  function tool(label, handler) {
    const button = document.createElement("button");
    button.className = "dg-chat-suggestion";
    button.type = "button";
    button.textContent = label;
    button.onclick = handler;
    tools.append(button);
  }
  tool("Explain selected incident", () => {
    appendMessage("assistant", latestIncident
      ? [latestIncident.summary, ...latestIncident.precautions].join("\n")
      : "Select an event on the map to load its source-backed summary.");
  });
  tool("Explain local screening", () => {
    const place = latestMonitor?.location;
    appendMessage("assistant", place
      ? [`Dashboard screening at ${place.latitude}, ${place.longitude}, updated ${new Date(latestMonitor.generated_at).toLocaleString()}.`,
        ...latestMonitor.hazards.map((hazard) => `${hazard.type}: ${hazard.summary} Source: ${hazard.source}.`),
        latestMonitor.notice].join("\n")
      : "The dashboard has no current screening data.");
  });
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (SpeechRecognition) {
    tool("Dictate question", () => {
      const recognition = new SpeechRecognition();
      recognition.lang = "en-IN";
      recognition.onresult = (event) => { input.value = event.results[0][0].transcript; };
      recognition.onerror = () => appendMessage("assistant", "Voice input is unavailable. You can type your question.");
      recognition.start();
    });
  }
  if ("speechSynthesis" in window && "SpeechSynthesisUtterance" in window) {
    tool("Read latest reply", () => {
      const replies = log.querySelectorAll(".dg-chat-message-assistant .dg-chat-bubble");
      const reply = replies[replies.length - 1];
      if (reply) {
        speechSynthesis.cancel();
        const utterance = new SpeechSynthesisUtterance(reply.textContent);
        utterance.lang = "en-IN";
        speechSynthesis.speak(utterance);
      }
    });
  }

  function scrollToLatest() {
    log.scrollTop = log.scrollHeight;
  }

  function appendMessage(role, text, extraClass = "") {
    const message = document.createElement("div");
    message.className = `dg-chat-message dg-chat-message-${role}${extraClass ? ` ${extraClass}` : ""}`;
    const avatar = document.createElement("span");
    avatar.className = "dg-chat-avatar";
    avatar.textContent = role === "user" ? "YOU" : "DG";
    avatar.setAttribute("aria-hidden", "true");
    const bubble = document.createElement("div");
    bubble.className = "dg-chat-bubble";
    bubble.textContent = text;
    message.append(avatar, bubble);
    log.append(message);
    scrollToLatest();
    return { message, bubble };
  }

  function showWelcome() {
    const message = document.createElement("div");
    message.className = "dg-chat-message dg-chat-welcome";
    const avatar = document.createElement("span");
    avatar.className = "dg-chat-avatar";
    avatar.textContent = "DG";
    avatar.setAttribute("aria-hidden", "true");
    const bubble = document.createElement("div");
    bubble.className = "dg-chat-bubble";
    const greeting = document.createElement("div");
    greeting.textContent = "Hello. I can share practical safety guidance for six hazards and general emergency preparedness. What would you like help with?";
    const promptList = document.createElement("div");
    promptList.className = "dg-chat-suggestions";
    suggestions.forEach((suggestion) => {
      const button = document.createElement("button");
      button.className = "dg-chat-suggestion";
      button.type = "button";
      button.textContent = suggestion;
      button.addEventListener("click", () => submitMessage(suggestion));
      promptList.append(button);
    });
    bubble.append(greeting, promptList);
    message.append(avatar, bubble);
    log.append(message);
    scrollToLatest();
  }

  function setOpen(open) {
    panel.hidden = !open;
    toggle.setAttribute("aria-expanded", String(open));
    toggle.setAttribute(
      "aria-label",
      open ? "Close DisasterGuard Safety Assistant" : "Open DisasterGuard Safety Assistant",
    );
    if (open) {
      input.focus();
      scrollToLatest();
    } else {
      toggle.focus();
    }
  }

  async function submitMessage(rawMessage) {
    const message = rawMessage.trim();
    if (!message || sendButton.disabled) return;

    log.querySelector(".dg-chat-suggestions")?.remove();
    appendMessage("user", message);
    input.value = "";
    input.style.height = "";
    sendButton.disabled = true;

    const typing = appendMessage("assistant", "");
    typing.bubble.setAttribute("aria-label", "Assistant is typing");
    typing.bubble.innerHTML = '<span class="dg-chat-typing" aria-hidden="true"><span></span><span></span><span></span></span>';

    try {
      const response = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message }),
      });
      const payload = await response.json();
      if (!response.ok) {
        throw new Error(payload.detail || "The assistant request failed.");
      }
      if (typeof payload.reply !== "string") {
        throw new Error("The assistant returned an invalid response.");
      }
      typing.bubble.textContent = payload.reply;
      typing.bubble.removeAttribute("aria-label");
    } catch (error) {
      typing.bubble.textContent = error instanceof Error
        ? `${error.message} If anyone is in immediate danger, move to safety and contact local emergency services.`
        : "The assistant is unavailable. If anyone is in immediate danger, move to safety and contact local emergency services.";
      typing.bubble.removeAttribute("aria-label");
    } finally {
      sendButton.disabled = false;
      input.focus();
      scrollToLatest();
    }
  }

  toggle.addEventListener("click", () => setOpen(panel.hidden));
  closeButton.addEventListener("click", () => setOpen(false));
  clearButton.addEventListener("click", () => {
    log.replaceChildren();
    showWelcome();
    input.focus();
  });
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    submitMessage(input.value);
  });
  input.addEventListener("input", () => {
    input.style.height = "auto";
    input.style.height = `${Math.min(input.scrollHeight, 100)}px`;
  });
  input.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      form.requestSubmit();
    }
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !panel.hidden) setOpen(false);
  });

  showWelcome();
})();
