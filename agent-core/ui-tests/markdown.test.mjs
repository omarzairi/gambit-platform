import assert from "node:assert/strict";
import test from "node:test";
import { parse, parseInline } from "../api/static/js/markdown.js";

test("splits blocks", () => {
  const types = parse("# Title\nIntro\nmore\n\n- a\n- b\n1. x\n\n```\n# not a heading\n```\n| A | B |\n|---|---|\n| 1 | 2 |");
  assert.deepEqual(types, [
    { type: "heading", text: "Title" },
    { type: "paragraph", text: "Intro\nmore" },
    { type: "list", ordered: false, items: ["a", "b"] },
    { type: "list", ordered: true, items: ["x"] },
    { type: "pre", text: "# not a heading" },
    { type: "table", head: ["A", "B"], rows: [["1", "2"]] },
  ]);
});

test("only http links become links", () => {
  assert.equal(parseInline("[run](https://github.com/x)")[0].type, "link");
  assert.deepEqual(parseInline("[x](javascript:alert(1))"), [{ type: "text", text: "[x](javascript:alert(1))" }]);
});

test("HTML stays text", () => {
  assert.deepEqual(parseInline("<img onerror=x>"), [{ type: "text", text: "<img onerror=x>" }]);
});

test("unclosed fences and stray markers terminate", () => {
  assert.deepEqual(parse("```\nopen"), [{ type: "pre", text: "open" }]);
  assert.equal(parse("** `` | -")[0].type, "paragraph");
});
