import assert from "node:assert/strict";
import test from "node:test";
import { lineKind, planBody, planCounts } from "../api/static/js/plan.js";

test("counts changes, including imports, and handles missing summaries", () => {
  assert.deepEqual(planCounts("Plan: 2 to add, 0 to change, 1 to destroy."), { add: 2, change: 0, destroy: 1 });
  assert.deepEqual(planCounts("Plan: 1 to import, 3 to add, 4 to change, 5 to destroy."), { add: 3, change: 4, destroy: 5 });
  assert.deepEqual(planCounts("No changes. Your infrastructure matches."), { add: 0, change: 0, destroy: 0 });
  assert.equal(planCounts("Error: bad credentials"), null);
});

test("keeps errors reported on stderr", () => {
  const failed = "[terraform_plan] status=error returncode=1\n--- stdout ---\n\n--- stderr ---\nError: no credentials";
  assert.match(planBody(failed), /Error: no credentials/);
  assert.equal(planBody("[terraform_plan] status=ok returncode=0\n--- stdout ---\nPlan: x\n--- stderr ---\n"), "Plan: x");
});

test("a replacement is a change, not an addition", () => {
  assert.equal(lineKind("  -/+ resource"), "change");
  assert.equal(lineKind("  + id"), "add");
  assert.equal(lineKind("  - id"), "destroy");
  assert.equal(lineKind("--- stderr ---"), "");
});
