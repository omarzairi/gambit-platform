// Everything the page shows apart from the approval card.
import { HAND, SERVERS, TOOLS } from "./catalog.js";
import { el, icon, logo } from "./dom.js";
import { render } from "./markdown.js";

export function handCards(onPlay) {
  return HAND.map(({ server, art, prompt }, i) =>
    el("button", { class: "play", type: "button", style: `--i:${i}`, onclick: () => onPlay(prompt) },
      el("span", { class: "art", style: `background-image:url(/static/cards/${art}.webp)` }),
      el("span", { class: "corner" }, logo(SERVERS[server].logo), icon(SERVERS[server].suit)),
      el("span", { class: "label" }, prompt)));
}

/** `status` maps server ids to booleans; an empty object means not known yet. */
export function serverRows(status) {
  return Object.entries(SERVERS).map(([id, { name, logo: mark }]) => {
    const state = id in status ? (status[id] ? "online" : "offline") : "unknown";
    const text = { online: "Online", offline: "Not reachable", unknown: "Checking" }[state];
    return el("li", { class: state, title: `${name}: ${text}` },
      el("span", { class: "tile" }, logo(mark)), el("strong", {}, name), el("span", {}, text));
  });
}

const STEP_ICON = { done: "check", declined: "x", error: "warning" };

export function stepList(steps = []) {
  if (!steps.length) return undefined;
  return el("ul", { class: "steps", "aria-label": "Tools used" }, ...steps.map(({ tool, status }) => {
    const known = TOOLS[tool];
    const label = status === "declined" ? `Did not run ${tool}` : status === "error" ? `Failed: ${tool}` : known?.label ?? tool;
    return el("li", { class: status, title: tool }, known && logo(SERVERS[known.server].logo), label, icon(STEP_ICON[status] ?? "check"));
  }));
}

export const userMessage = (text) => el("p", { class: "turn you" }, text);
export const reply = (text) => el("div", { class: "reply" }, ...render(text || "Done. The agent returned no text."));
export const waiting = (text) => el("p", { class: "turn waiting", role: "status" }, el("span", { class: "shuffle" }, el("i"), el("i")), text);
export const failure = (message) => el("div", { class: "turn failure", role: "alert" }, icon("warning"), el("strong", {}, "That didn't go through"), el("p", {}, message));
