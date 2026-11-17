"""Drawing kit for the README diagrams: zones, cards, pills and connectors.

Each diagram is an SVG string. render.py wraps it in a page with the project's
fonts and takes a 2x screenshot, because GitHub does not load fonts in SVGs.
"""
from __future__ import annotations

import re
from html import escape
from pathlib import Path

STATIC = Path(__file__).resolve().parents[2] / "agent-core" / "api" / "static"
INK, MUTED = "#26111f", "#705d6c"
BURGUNDY, VIOLET, CHARGE, PLUM = "#7a1538", "#5b2a86", "#d81b7f", "#2b1026"
TEAL, AMBER, GREEN, BLUE = "#0f766e", "#a15c00", "#1f7a52", "#2459b8"


def text(x, y, value, size=15, color=INK, weight=400, anchor="middle", font="Hanken Grotesk"):
    return (f'<text x="{x}" y="{y}" font-family="{font}" font-size="{size}" font-weight="{weight}" '
            f'fill="{color}" text-anchor="{anchor}">{escape(value)}</text>')


def title(value, subtitle):
    return (text(40, 62, value, 40, weight=750, anchor="start", font="Bricolage Grotesque")
            + text(40, 96, subtitle, 18.5, MUTED, anchor="start"))


def icon(name, x, y, size, color=INK):
    """A tool logo from the UI, or `ui:name` for an interface icon in `color`."""
    if name.startswith("ui:"):
        sprite = (STATIC / "icons.svg").read_text(encoding="utf-8")
        body = re.search(rf'<symbol id="{name[3:]}"[^>]*>(.*?)</symbol>', sprite, re.S).group(1)
        return f'<svg x="{x}" y="{y}" width="{size}" height="{size}" viewBox="0 0 256 256" fill="{color}">{body}</svg>'
    source = STATIC / ("logo.svg" if name == "gambit" else f"brand/{name}.svg")
    uri = source.as_uri()
    return f'<image x="{x}" y="{y}" width="{size}" height="{size}" href="{uri}"/>'


def zone(x, y, w, h, label, color, dashed=False):
    dash = f' stroke="{color}" stroke-opacity=".55" stroke-width="1.5" stroke-dasharray="7 5"' if dashed else ""
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="20" fill="{color}" fill-opacity=".09"{dash}/>'
            + text(x + 18, y + 27, label, 15, color, 700, "start"))


def pill(cx, y, label, color):
    w = len(label) * 7.3 + 22
    return (f'<rect x="{cx - w / 2}" y="{y}" width="{w}" height="24" rx="12" fill="{color}" fill-opacity=".13"/>'
            + text(cx, y + 17, label, 13.5, color, 700))


def card(x, y, w, h, mark, name, lines=(), tag=None, color=VIOLET, mark_color=None):
    """A white card: icon, name, optional pill, then small lines."""
    cx = x + w / 2
    out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="16" fill="#fff" stroke="#ddd1e0" filter="url(#lift)"/>',
           f'<rect x="{cx - 21}" y="{y + 15}" width="42" height="42" rx="11" fill="{color}" fill-opacity=".1"/>',
           icon(mark, cx - 13, y + 23, 26, mark_color or color), text(cx, y + 80, name, 16.5, weight=700)]
    top = y + 92
    if tag:
        out.append(pill(cx, top, tag, color))
        top += 30
    out += [text(cx, top + 16 + i * 19, line, 13.5, MUTED) for i, line in enumerate(lines)]
    return "".join(out)


def bar(x, y, w, h, mark, name, detail, color):
    """A wide card with the icon on the left."""
    mid = y + h / 2
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="16" fill="#fff" stroke="#ddd1e0" filter="url(#lift)"/>'
            f'<rect x="{x + 14}" y="{mid - 22}" width="44" height="44" rx="11" fill="{color}" fill-opacity=".1"/>'
            + icon(mark, x + 23, mid - 13, 26, color) + text(x + 72, mid - 3, name, 17, weight=700, anchor="start")
            + text(x + 72, mid + 18, detail, 14, MUTED, anchor="start"))


def link(points, color, label=None, at=None, dashed=False, anchor="start"):
    """A connector with a dot at its start and an arrow at its end."""
    path = "M" + " L".join(f"{x} {y}" for x, y in points)
    x0, y0 = points[0]
    dash = ' stroke-dasharray="6 5"' if dashed else ""
    out = (f'<path d="{path}" fill="none" stroke="{color}" stroke-width="2.4" stroke-linejoin="round"{dash} '
           f'marker-end="url(#a{color[1:]})"/><circle cx="{x0}" cy="{y0}" r="8" fill="{color}" fill-opacity=".2"/>'
           f'<circle cx="{x0}" cy="{y0}" r="4.5" fill="{color}"/>')
    if label:
        lx, ly = at or (x0 + 12, (y0 + points[-1][1]) / 2 + 5)
        out += text(lx, ly, label, 13.5, color, 700, anchor)
    return out


def canvas(w, h, *parts):
    colors = (BURGUNDY, VIOLET, CHARGE, PLUM, TEAL, AMBER, GREEN, BLUE)
    markers = "".join(f'<marker id="a{c[1:]}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" '
                      f'orient="auto"><path d="M0 0 10 5 0 10z" fill="{c}"/></marker>' for c in colors)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}"><defs>{markers}'
            '<filter id="lift" x="-10%" y="-10%" width="120%" height="130%"><feDropShadow dx="0" dy="2" stdDeviation="3" '
            'flood-color="#4a1a40" flood-opacity=".1"/></filter><pattern id="dots" width="20" height="20" '
            'patternUnits="userSpaceOnUse"><circle cx="1.5" cy="1.5" r="1.1" fill="#e3d8e7"/></pattern></defs>'
            f'<rect width="{w}" height="{h}" fill="#fdfbfe"/><rect width="{w}" height="{h}" fill="url(#dots)"/>'
            + "".join(parts) + "</svg>")
