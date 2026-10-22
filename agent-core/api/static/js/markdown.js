// A small Markdown subset for agent replies. parse() returns plain data and
// render() turns it into DOM nodes, so untrusted text never becomes HTML.
import { el } from "./dom.js";

const INLINE = /(`[^`]+`|\*\*[^*]+\*\*|\[[^\]]+\]\(https?:\/\/[^\s)]+\))/;

export function parseInline(text) {
  return text.split(INLINE).filter(Boolean).map((part) => {
    if (part.length > 2 && part.startsWith("`") && part.endsWith("`")) return { type: "code", text: part.slice(1, -1) };
    if (part.length > 4 && part.startsWith("**") && part.endsWith("**")) return { type: "strong", text: part.slice(2, -2) };
    const link = part.match(/^\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)$/);
    if (link) return { type: "link", text: link[1], href: link[2] };
    return { type: "text", text: part };
  });
}

const cells = (line) => line.trim().replace(/^\||\|$/g, "").split("|").map((cell) => cell.trim());
const isDivider = (line = "") => /^\s*\|?[\s:-]*-[\s:|-]*$/.test(line) && line.includes("|");

export function parse(source) {
  const lines = source.replace(/\r\n/g, "\n").split("\n");
  const blocks = [];
  let i = 0;
  while (i < lines.length) {
    const line = lines[i];
    const heading = line.match(/^(#{1,6})\s+(.*)/);
    const item = line.match(/^\s*([-*]|\d+\.)\s+(.*)/);
    if (!line.trim()) {
      i += 1;
    } else if (line.startsWith("```")) {
      const body = [];
      for (i += 1; i < lines.length && !lines[i].startsWith("```"); i += 1) body.push(lines[i]);
      i += 1;
      blocks.push({ type: "pre", text: body.join("\n") });
    } else if (heading) {
      blocks.push({ type: "heading", text: heading[2] });
      i += 1;
    } else if (item) {
      const ordered = /\d/.test(item[1]);
      const items = [];
      for (let next = item; next; next = (lines[i] ?? "").match(/^\s*([-*]|\d+\.)\s+(.*)/)) {
        if (/\d/.test(next[1]) !== ordered) break;
        items.push(next[2]);
        i += 1;
      }
      blocks.push({ type: "list", ordered, items });
    } else if (line.includes("|") && isDivider(lines[i + 1])) {
      const head = cells(line);
      const rows = [];
      for (i += 2; i < lines.length && lines[i].includes("|"); i += 1) rows.push(cells(lines[i]));
      blocks.push({ type: "table", head, rows });
    } else {
      const body = [line];
      for (i += 1; i < lines.length && lines[i].trim() && !/^(#{1,6}\s|```|\s*([-*]|\d+\.)\s)/.test(lines[i]); i += 1) body.push(lines[i]);
      blocks.push({ type: "paragraph", text: body.join("\n") });
    }
  }
  return blocks;
}

const inline = (text) => parseInline(text).map((part) => {
  if (part.type === "code" || part.type === "strong") return el(part.type, {}, part.text);
  if (part.type === "link") return el("a", { href: part.href, target: "_blank", rel: "noreferrer" }, part.text);
  return part.text;
});

export function render(source) {
  return parse(source).map((block) => {
    if (block.type === "pre") return el("pre", { tabindex: 0 }, block.text);
    if (block.type === "heading") return el("h3", {}, ...inline(block.text));
    if (block.type === "list") return el(block.ordered ? "ol" : "ul", {}, ...block.items.map((text) => el("li", {}, ...inline(text))));
    if (block.type === "table") {
      const row = (tag, values) => el("tr", {}, ...values.map((value) => el(tag, {}, ...inline(value))));
      return el("div", { class: "table" }, el("table", {},
        el("thead", {}, row("th", block.head)),
        el("tbody", {}, ...block.rows.map((values) => row("td", values)))));
    }
    return el("p", {}, ...inline(block.text));
  });
}
