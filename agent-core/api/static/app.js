// Chat client for the Agent Core. Model and tool output is untrusted, so it is
// only ever inserted as text (textContent), never as HTML.

const log = document.getElementById("log");
const intro = document.getElementById("intro");
const composer = document.getElementById("composer");
const input = document.getElementById("message");
const send = composer.querySelector("button");
const statusLine = document.getElementById("status");

let threadId = crypto.randomUUID ? crypto.randomUUID() : String(Date.now() + Math.random());
let awaitingDecision = false;

function add(tag, className, text, parent = log) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  parent.append(node);
  return node;
}

function reveal(node) {
  node.scrollIntoView({ block: "end" });
}

function setBusy(busy) {
  const locked = busy || awaitingDecision;
  input.disabled = locked;
  send.disabled = locked;
  if (!locked) input.focus();
}

async function post(path, body) {
  const response = await fetch(path, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ thread_id: threadId, ...body }),
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = typeof data.detail === "string" ? data.detail : `HTTP ${response.status}`;
    throw new Error(detail);
  }
  return data;
}

async function turn(path, body, pendingText) {
  const pending = add("p", "msg pending", pendingText);
  reveal(pending);
  setBusy(true);
  try {
    const data = await post(path, body);
    pending.remove();
    if (data.status === "awaiting_confirmation") {
      showGate(data.interrupt);
    } else {
      reveal(add("p", "msg", data.response || "Done. The agent returned no text."));
    }
    return true;
  } catch (error) {
    pending.remove();
    reveal(add("p", "msg error", `That request failed: ${error.message}`));
    return false;
  } finally {
    setBusy(false);
  }
}

function planLineClass(line) {
  const text = line.trimStart();
  if (text.startsWith("-/+") || text.startsWith("+/-") || text.startsWith("~")) return "change";
  if (text.startsWith("+")) return "add";
  if (text.startsWith("- ")) return "remove";
  return "";
}

function showGate(request) {
  awaitingDecision = true;
  const card = add("section", "gate");
  add("h2", "", "Approval needed", card);

  const actions = (request.actions || []).map(
    (a) => `${a.name}(${Object.entries(a.args || {}).map(([k, v]) => `${k}=${v}`).join(", ")})`
  );
  const summary = add("p", "", "Gambit wants to run ", card);
  add("code", "", actions.join(", "), summary);

  if (request.plan) {
    const plan = add("pre", "", undefined, card);
    plan.tabIndex = 0;
    plan.setAttribute("aria-label", "Terraform plan");
    for (const line of request.plan.split("\n")) add("span", planLineClass(line), line + "\n", plan);
  } else {
    add("p", "", "No plan has been run in this chat, so there is nothing to review yet.", card);
  }

  const row = add("div", "actions", undefined, card);
  const approve = add("button", "approve", "Approve and run", row);
  const deny = add("button", "", "Deny", row);
  approve.type = deny.type = "button";

  const decide = async (decision) => {
    approve.disabled = deny.disabled = true;
    awaitingDecision = false;
    const approved = decision === "yes";
    const ok = await turn("/confirm", { decision }, approved ? "Running…" : "Cancelling…");
    row.remove();
    const outcome = approved ? "Approved" : "Denied. Nothing was run.";
    add("p", "outcome", ok ? outcome : `${approved ? "Approval" : "Denial"} sent, but the request failed. Check the state before retrying.`, card);
  };
  approve.addEventListener("click", () => decide("yes"));
  deny.addEventListener("click", () => decide("no"));
  reveal(card);
}

function ask(text) {
  intro.hidden = true;
  add("p", "msg user", text);
  turn("/chat", { message: text }, "Working…");
}

composer.addEventListener("submit", (event) => {
  event.preventDefault();
  const text = input.value.trim();
  if (!text || send.disabled) return;
  input.value = "";
  input.style.height = "";
  ask(text);
});

input.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    composer.requestSubmit();
  }
});
input.addEventListener("input", () => {
  input.style.height = "auto";
  input.style.height = `${input.scrollHeight + 2}px`;
});

document.getElementById("starters").addEventListener("click", (event) => {
  if (event.target.matches("button") && !send.disabled) ask(event.target.textContent);
});
document.getElementById("reset").addEventListener("click", () => location.reload());

fetch("/health")
  .then((response) => {
    if (!response.ok) throw new Error();
    statusLine.textContent = "Agent online";
  })
  .catch(() => {
    statusLine.textContent = "Agent unreachable";
    statusLine.classList.add("down");
  });
