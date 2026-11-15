// Wires the page together: one chat thread, and one decision at a time.
import { sendDecision, sendMessage, serverStatus } from "./api.js";
import { el } from "./dom.js";
import { gateCard } from "./gate.js";
import { failure, handCards, reply, serverRows, stepList, userMessage, waiting } from "./views.js";

const $ = (id) => document.getElementById(id);
const [log, home, composer, input] = ["log", "home", "composer", "message"].map($);
const send = composer.querySelector("button");
const STATUS_INTERVAL = 30_000;

const newThread = () => crypto.randomUUID?.() ?? `${Date.now()}-${Math.random()}`;
let threadId = newThread();
let deciding = false;

function show(...nodes) {
  log.append(...nodes);
  nodes.at(-1)?.scrollIntoView({ block: "end" });
}

function lock(locked) {
  input.disabled = send.disabled = locked;
  if (!locked) input.focus({ preventScroll: true });
}

async function turn(request, pendingText) {
  const thread = threadId;
  const pending = waiting(pendingText);
  show(pending);
  lock(true);
  try {
    const data = await request;
    if (thread !== threadId) return true; // a new chat started meanwhile
    const parts = [stepList(data.steps)];
    if (data.status === "awaiting_confirmation") {
      deciding = true;
      parts.push(gateCard(data.interrupt, decide));
    } else {
      parts.push(reply(data.response));
    }
    pending.remove();
    show(el("article", { class: "turn" }, ...parts));
    return true;
  } catch (error) {
    if (thread === threadId) show(failure(error.message));
    return false;
  } finally {
    pending.remove();
    if (thread === threadId) lock(deciding);
  }
}

function decide(approved) {
  deciding = false;
  return turn(sendDecision(threadId, approved ? "yes" : "no"), approved ? "Running the change" : "Cancelling");
}

function ask(text) {
  if (send.disabled) return;
  home.hidden = true;
  show(userMessage(text));
  turn(sendMessage(threadId, text), "Working on it");
}

function reset() {
  threadId = newThread();
  deciding = false;
  log.replaceChildren(home);
  home.hidden = false;
  lock(false);
}

async function refreshServers() {
  const status = await serverStatus().catch(() => ({ infra: false, code_intel: false, cicd: false, observability: false }));
  $("servers").replaceChildren(...serverRows(status));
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
  input.style.height = `${input.scrollHeight}px`;
});
$("reset").addEventListener("click", reset);

$("hand").append(...handCards(ask));
$("servers").append(...serverRows({}));
refreshServers();
setInterval(refreshServers, STATUS_INTERVAL);
