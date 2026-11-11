// The approval card shown when the agent wants to change infrastructure.
import { el, icon, logo } from "./dom.js";
import { lineKind, planBody, planCounts } from "./plan.js";

const VERBS = { terraform_apply: "Apply changes", terraform_destroy: "Destroy everything" };

function describe(actions) {
  const action = actions[0] ?? { name: "", args: {} };
  const verb = Object.entries(VERBS).find(([name]) => action.name.endsWith(name))?.[1] ?? "Run a protected action";
  const title = `${verb} in ${action.args?.environment ?? "this environment"}?`;
  return actions.length > 1 ? `${title.slice(0, -1)}, and ${actions.length - 1} more?` : title;
}

function counts(plan) {
  const found = planCounts(plan);
  if (!found) return undefined;
  return el("dl", { class: "counts" }, ...Object.entries(found).map(([kind, value]) =>
    el("div", {}, el("dt", {}, `to ${kind}`), el("dd", { class: value ? kind : "zero" }, String(value)))));
}

function planDetails(plan) {
  const pre = el("pre", { class: "plan", tabindex: 0, "aria-label": "Terraform plan" },
    ...planBody(plan).split("\n").map((line) => el("span", { class: lineKind(line) }, `${line}\n`)));
  return el("details", { open: true }, el("summary", {}, "Full plan", icon("caret")), pre);
}

/** onDecide(approved) resolves to true when the server accepted the decision. */
export function gateCard(request, onDecide) {
  const actions = request.actions ?? [];
  const approve = el("button", { class: "approve", type: "button" }, icon("check"), "Approve and run");
  const deny = el("button", { type: "button" }, icon("x"), "Deny");
  const choices = el("div", { class: "choices" }, approve, deny);
  const body = el("div", { class: "gate-body" },
    el("header", {}, el("span", { class: "tile" }, logo("terraform")),
      el("div", {}, el("h2", {}, describe(actions)), el("p", {}, "Nothing runs until you decide."))),
    request.plan ? counts(request.plan) : undefined,
    request.plan ? planDetails(request.plan) : el("p", { class: "warn" }, "No plan has run in this chat, so there is nothing to review. Deny this and ask for a plan first."),
    choices);
  const card = el("section", { class: "gate charged", "aria-label": "Approval needed" }, body);

  const decide = async (approved) => {
    approve.disabled = deny.disabled = true;
    card.classList.remove("charged");
    const accepted = await onDecide(approved);
    const [kind, symbol, text] = !accepted
      ? ["failed", "warning", "Your decision was sent, but the request failed. Check the state before trying again."]
      : approved ? ["approved", "check", "Approved"] : ["denied", "x", "Denied. Nothing was run."];
    choices.replaceWith(el("p", { class: `verdict ${kind}` }, icon(symbol), text));
  };
  approve.addEventListener("click", () => decide(true));
  deny.addEventListener("click", () => decide(false));
  return card;
}
