// Reads Terraform plan output for the approval card.

/** Counts from "Plan: 2 to add, 0 to change, 1 to destroy.", or null. */
export function planCounts(plan) {
  if (/No changes\./.test(plan)) return { add: 0, change: 0, destroy: 0 };
  const match = plan.match(/Plan:.*?(\d+) to add, (\d+) to change, (\d+) to destroy/);
  return match && { add: Number(match[1]), change: Number(match[2]), destroy: Number(match[3]) };
}

/** Drops the server's status header and Terraform's closing note. */
export function planBody(plan) {
  return plan
    .replace(/^\[terraform_plan\].*\n--- stdout ---\n/, "")
    .replace(/\n--- stderr ---\s*$/, "")
    .replace(/\n─{10,}[\s\S]*?Note: You didn't use the -out option[\s\S]*?"terraform apply" now\.\s*/, "\n")
    .trim();
}

export function lineKind(line) {
  const text = line.trimStart();
  if (/^(-\/\+|\+\/-|~)/.test(text)) return "change";
  if (text.startsWith("+")) return "add";
  if (text.startsWith("- ")) return "destroy";
  return "";
}
