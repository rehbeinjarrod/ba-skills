"""Picture: each diagram of a brief drawn as an SVG file, so a page shows it as a picture (ADR 0067).

Owns the drawing of a flow (a spine of steps top to bottom, every other way out routed down a lane on the right) and of
a timeline (one bar a Feature against the dates), and the file name a picture is sent under. Plain code, standard
library only: no install, no network, no outside program. The same records give the same bytes, so the release built
twice is identical. Colours are not the house's: black lines on white. Must not know: briefs, templates, notes or tools.
"""

USES = ("recordstore",)

import datetime
import hashlib
import math
import re

from . import recordstore

PREFIX = "ba-picture-"  # every picture the helper draws is sent under a name that begins so, and nothing else is

FONT, LINE, CHAR = 13, 16, 7            # text in a box: size, line height, the width a letter is reckoned at
SMALL, SMALL_LINE, SMALL_CHAR = 11, 13, 6
BOX_CHARS, LABEL_CHARS = 30, 22
W = BOX_CHARS * CHAR + 24               # the width of every box
M = 20                                  # the margin round the picture
GAP = 30                                # between one box and the next, with no condition on the arrow
LANE_GAP = 16
TIP = 14                                # how far a decision's ends point out


def _esc(text):
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def _wrap(text, width):
    """Lines of at most `width` letters, broken between words; a word longer than that stands on its own line."""
    lines, now = [], ""
    for word in text.split():
        if now and len(now) + 1 + len(word) > width:
            lines.append(now)
            now = word
        else:
            now = (now + " " + word) if now else word
    return lines + [now] if now else lines or [""]


def file_name(what, data):
    """`ba-picture-<what>-<8 hex>.svg`: ours by its start, which diagram by `what`, and which drawing by its bytes, so a
    changed picture is a new file and the old one on a page can be told from it."""
    slug = re.sub(r"[^a-z0-9]+", "-", what.lower()).strip("-") or "diagram"
    return "%s%s-%s.svg" % (PREFIX, slug, hashlib.sha256(data).hexdigest()[:8])


def _svg(width, height, title, body):
    head = ['<?xml version="1.0" encoding="UTF-8"?>',
            '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" font-family="sans-serif" '
            'font-size="%d">' % (width, height, width, height, FONT),
            "<title>%s</title>" % _esc(title),
            '<defs><marker id="arrow" viewBox="0 0 10 10" refX="10" refY="5" markerWidth="8" markerHeight="8" '
            'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="#000000"/></marker></defs>',
            '<rect x="0" y="0" width="%d" height="%d" fill="#ffffff"/>' % (width, height)]
    return ("\n".join(head + body + ["</svg>"]) + "\n").encode("utf-8")


def _text(x, y, lines, size=FONT, step=LINE, anchor="middle", halo=False):
    """Lines of text, the first baseline at y."""
    more = ' stroke="#ffffff" stroke-width="3" paint-order="stroke"' if halo else ""
    return ['<text x="%d" y="%d" font-size="%d" text-anchor="%s"%s>%s</text>' % (x, y + i * step, size, anchor, more, _esc(t))
            for i, t in enumerate(lines)]


# ---------------------------------------------------------------------------
# A flow
# ---------------------------------------------------------------------------

class _Node:
    def __init__(self, name, shape):
        self.lines, self.shape = _wrap(name, BOX_CHARS), shape
        self.out, self.into = [], []  # the side edges that leave from or arrive at this box
        self.top = self.h = self.cy = 0

    def right(self, y):
        """Where the right edge of the box is at height y."""
        x1, half = M + W, self.h / 2.0
        dy = min(abs(y - self.cy), half)
        if self.shape == "decision":
            return int(round(x1 - TIP * dy / half)) if half else x1
        if self.shape == "end":
            r = half
            return int(round(x1 - (r - math.sqrt(max(r * r - dy * dy, 0)))))
        return x1


def flow_svg(flow):
    """The SVG of a Flow record: its trigger, every step once, and an arrow for every Go to, with its condition."""
    steps, trigger = flow["steps"], recordstore.value(flow, "trigger").strip()
    nodes = ([_Node(trigger, "end")] if trigger else []) + [
        _Node(s["name"], "decision" if len(s["go to"]) > 1 else "box" if s["go to"] else "end") for s in steps]
    first = 1 if trigger else 0
    at = {}
    for i, s in enumerate(steps):
        at.setdefault(s["name"].strip().lower(), first + i)
    spine, side = {}, []  # spine: {from: label} for the arrow straight down to the next box; side: [(from, to, label)]
    if trigger and steps:
        spine[0] = ""
    for i, s in enumerate(steps):
        k = first + i
        for g in s["go to"]:
            t = at.get(g["to"].strip().lower())
            if t is None:
                continue
            if t == k + 1 and k not in spine:
                spine[k] = g["when"]
            else:
                side.append((k, t, g["when"]))
    for n, (a, b, when) in enumerate(side):
        nodes[a].out.append(n)
        nodes[b].into.append(n)
    # Heights: the text, or the ports the side edges need on the right, whichever is more. Down a box's right side the
    # ports are in an order that keeps lines from crossing: those whose other end is above, nearest first; an edge back
    # to the box itself; those whose other end is below, farthest first. The outer lanes then meet in the middle.
    ports = {}
    y = M
    for k, node in enumerate(nodes):
        def order(port):
            way, n = port
            other = side[n][1] if way == "out" else side[n][0]
            return (0, -other) if other < k else (1, n, way != "out") if other == k else (2, -other)
        here = sorted([("out", n) for n in node.out] + [("in", n) for n in node.into], key=order)
        need = [len(_wrap(side[n][2], LABEL_CHARS)) * SMALL_LINE + 8 if way == "out" and side[n][2] else 14 for way, n in here]
        node.h = max(len(node.lines) * LINE + 16, sum(need) + 12)
        node.top, node.cy = y, y + node.h // 2
        cursor = y + 6 + (node.h - 12 - sum(need)) // 2
        for (way, n), h in zip(here, need):
            ports[(way, n)] = cursor + h - 4 if way == "out" else cursor + 7
            cursor += h
        label = spine.get(k, "")
        y += node.h + GAP + (len(_wrap(label, LABEL_CHARS)) * SMALL_LINE if label else 0)
    height = y - GAP + M
    # Lanes: the shortest edges nearest the boxes, each in the first lane free over its height.
    lanes, used = {}, []
    for n in sorted(range(len(side)), key=lambda n: (abs(ports[("in", n)] - ports[("out", n)]), n)):
        lo, hi = sorted((ports[("out", n)], ports[("in", n)]))
        lane = 0
        while any(l == lane and not (hi + 6 < a or lo - 6 > b) for l, a, b in used):
            lane += 1
        used.append((lane, lo, hi))
        lanes[n] = lane
    base = M + W + LABEL_CHARS * SMALL_CHAR + 24
    width = base + (max(lanes.values()) * LANE_GAP if lanes else 0) + M if side else M + W + LABEL_CHARS * SMALL_CHAR + M
    cx = M + W // 2
    body = []
    for node in nodes:
        x0, x1, top, bottom = M, M + W, node.top, node.top + node.h
        if node.shape == "decision":
            body.append('<polygon points="%d,%d %d,%d %d,%d %d,%d %d,%d %d,%d" fill="#ffffff" stroke="#000000"/>' % (
                x0, node.cy, x0 + TIP, top, x1 - TIP, top, x1, node.cy, x1 - TIP, bottom, x0 + TIP, bottom))
        else:
            r = node.h // 2 if node.shape == "end" else 4
            body.append('<rect x="%d" y="%d" width="%d" height="%d" rx="%d" fill="#ffffff" stroke="#000000"/>' % (x0, top, W, node.h, r))
        first_line = node.cy - (len(node.lines) * LINE) // 2 + LINE - 4
        body += _text(cx, first_line, node.lines)
    for k, label in sorted(spine.items()):
        y0, y1 = nodes[k].top + nodes[k].h, nodes[k + 1].top
        body.append('<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="#000000" marker-end="url(#arrow)"/>' % (cx, y0, cx, y1))
        if label:
            body += _text(cx + 8, y0 + 4 + SMALL_LINE, _wrap(label, LABEL_CHARS), SMALL, SMALL_LINE, "start", halo=True)
    for n, (a, b, when) in enumerate(side):
        ya, yb, lx = ports[("out", n)], ports[("in", n)], base + lanes[n] * LANE_GAP
        xa, xb = nodes[a].right(ya), nodes[b].right(yb)
        body.append('<polyline points="%d,%d %d,%d %d,%d %d,%d" fill="none" stroke="#000000" marker-end="url(#arrow)"/>' % (
            xa, ya, lx, ya, lx, yb, xb, yb))
        if when:
            lines = _wrap(when, LABEL_CHARS)
            first = ya - 4 - (len(lines) - 1) * SMALL_LINE
            clear = max(nodes[a].right(y) for y in (first - SMALL, ya))  # a decision's side slants: clear it at the top line too
            body += _text(clear + 6, first, lines, SMALL, SMALL_LINE, "start", halo=True)
    return _svg(width, height, flow["name"], body)


# ---------------------------------------------------------------------------
# A timeline
# ---------------------------------------------------------------------------

NAME_CHARS = 24
ROW = 34


def _ticks(first, last):
    """The dates marked on the axis: the first of each month, or each Monday when the span is under seven weeks."""
    out = []
    if (last - first).days < 49:
        d = first + datetime.timedelta(days=(7 - first.weekday()) % 7)
        while d <= last:
            out.append((d, "%d %s" % (d.day, d.strftime("%b"))))
            d += datetime.timedelta(days=7)
        return out
    d = datetime.date(first.year, first.month, 1)
    while d <= last:
        if d >= first:
            out.append((d, "%s %d" % (d.strftime("%b"), d.year)))
        d = datetime.date(d.year + (d.month == 12), d.month % 12 + 1, 1)
    return out


def timeline_svg(fc, label):
    """The SVG of a forecast (forecast_for): for each Feature a bar from when it can start to the late end of its range,
    solid to the early end and pale over the range; under it, when a Feature was started and finished, a thin dark bar.
    `label` gives the house's word for Forecast and Delivered."""
    rows, start = fc["rows"], fc["start"]
    dates = [start] + [d for r in rows for d in (r["early"], r["late"], r["started"], r["finished"]) if d] + ([fc["read"]] if fc["read"] else [])
    first, last = min(dates), max(dates)
    span = max((last - first).days + 1, 1)
    per = max(2, min(12, 640 // span))
    left = M + NAME_CHARS * CHAR + 12
    x = lambda d: left + (d - first).days * per
    names = [_wrap(r["feature"]["name"], NAME_CHARS) for r in rows]
    heights = [max(ROW, len(n) * LINE + 10) for n in names]
    top = M + 24
    width = left + span * per + M
    height = top + sum(heights) + 40
    body = ['<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="#000000"/>' % (left, top - 6, left + span * per, top - 6)]
    for d, text in _ticks(first, last):
        body.append('<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="#bbbbbb"/>' % (x(d), top - 10, x(d), height - 40))
        body += _text(x(d), top - 14, [text], SMALL, SMALL_LINE)
    y, before = top, start
    for r, name, h in zip(rows, names, heights):
        body += _text(M, y + h // 2 - (len(name) * LINE) // 2 + LINE - 4, name, anchor="start")
        bar = y + 6
        body.append('<rect x="%d" y="%d" width="%d" height="14" fill="#555555"/>' % (x(before), bar, max(x(r["early"]) - x(before) + per, 2)))
        if r["late"] > r["early"]:
            body.append('<rect x="%d" y="%d" width="%d" height="14" fill="#dddddd" stroke="#555555"/>' % (
                x(r["early"]) + per, bar, x(r["late"]) - x(r["early"])))
        done_to = r["finished"] or (fc["read"] if r["started"] and fc["read"] else None)
        if r["started"] and done_to:
            body.append('<rect x="%d" y="%d" width="%d" height="5" fill="#000000"/>' % (x(r["started"]), bar + 18, max(x(done_to) - x(r["started"]) + per, 2)))
        elif r["finished"]:
            body.append('<rect x="%d" y="%d" width="5" height="5" fill="#000000"/>' % (x(r["finished"]), bar + 18))
        before = r["early"]
        y += h
    legend = height - 22
    body.append('<rect x="%d" y="%d" width="14" height="10" fill="#555555"/>' % (left, legend))
    body.append('<rect x="%d" y="%d" width="14" height="10" fill="#dddddd" stroke="#555555"/>' % (left + 14, legend))
    body += _text(left + 34, legend + 9, [label("Forecast")], SMALL, SMALL_LINE, "start")
    if any(r["started"] or r["finished"] for r in rows):
        body.append('<rect x="%d" y="%d" width="14" height="5" fill="#000000"/>' % (left + 134, legend + 3))
        body += _text(left + 154, legend + 9, [label("Delivered")], SMALL, SMALL_LINE, "start")
    return _svg(width, height, label("Forecast"), body)
