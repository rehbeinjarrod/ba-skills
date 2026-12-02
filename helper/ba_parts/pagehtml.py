"""Page HTML: a brief written as an HTML body, and a page read back compared with the brief (ADR 0067).

Owns the HTML the helper writes for a page (the blocks of its own markdown copy, each picture's figure above its
diagram's label, each approver's comment kept round the words it was on), the reading of a page or item read back, or
of the helper's own HTML, into the same items, and the differences between two lists of items. It compares content:
block kinds, their text, links and pictures, in order. It judges no wording. Standard library only.
Must not know: records, briefs, templates, notes or tools.
"""

USES = ()

import difflib
import html
import re
from html.parser import HTMLParser

_FENCE = re.compile(r"^```")
_ROW = re.compile(r"^\|.*\|\s*$")
_RULE = re.compile(r"^\|?\s*:?-{3,}")
_ITEM = re.compile(r"^(?:[-*]|\d+\.)\s+(.*)$")
_IMAGE = re.compile(r"^!\[([^\]]*)\]\(([^)\s]+)\)\s*$")
_LINK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
_ENTITY = re.compile(r"&(?:[a-zA-Z]+|#\d+|#x[0-9a-fA-F]+);")


def _cells(line):
    """The cells of a table row, split on each `|` the helper did not escape."""
    inner = line.strip()[1:-1] if line.strip().endswith("|") else line.strip()[1:]
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", inner)]


def md_blocks(lines):
    """[(kind, value)] of the helper's markdown: h1 to h6, p, row (the row's cells), li, code, hr, img (alt, address),
    each with the index of its first line."""
    out, i = [], 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
        elif _FENCE.match(line):
            end = next((j for j in range(i + 1, len(lines)) if _FENCE.match(lines[j])), len(lines))
            out.append(("code", "\n".join(lines[i + 1:end]), i))
            i = end + 1
        elif re.match(r"^#{1,6} ", line):
            level = len(line) - len(line.lstrip("#"))
            out.append(("h%d" % level, line[level:].strip(), i))
            i += 1
        elif line.strip() in ("---", "***"):
            out.append(("hr", "", i))
            i += 1
        elif _ROW.match(line):
            while i < len(lines) and _ROW.match(lines[i]):
                if not _RULE.match(lines[i].strip()[1:].strip()):
                    out.append(("row", tuple(_cells(lines[i])), i))
                i += 1
        elif _ITEM.match(line):
            out.append(("li", _ITEM.match(line).group(1), i))
            i += 1
        elif _IMAGE.match(line):
            m = _IMAGE.match(line)
            out.append(("img", (m.group(1), m.group(2)), i))
            i += 1
        else:
            start, text = i, []
            while i < len(lines) and lines[i].strip() and not (
                    _FENCE.match(lines[i]) or re.match(r"^#{1,6} ", lines[i]) or _ROW.match(lines[i]) or _ITEM.match(lines[i])
                    or lines[i].strip() in ("---", "***")):
                text.append(lines[i][2:] if lines[i].startswith("> ") else lines[i])
                i += 1
            out.append(("p", " ".join(t.strip() for t in text), start))
    return out


def _plain(text):
    """The text a reader sees of the helper's inline markdown: bold marks gone, a link as `text <address>`, the helper's
    escapes undone, entities read, spaces run together."""
    text = _LINK.sub(lambda m: "%s <%s>" % (m.group(1), m.group(2)), text)
    text = text.replace("**", "").replace("\\|", "|")
    text = text[1:] if text.startswith("\\#") else text
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def without_images(text):
    """The copy as a page read as markdown gives it back: a line that is only a picture by its address (a house's logo) is not
    there at all, nor the blank line that parted it from the next (the run of 2 December). Every other line is kept."""
    lines, out = text.split("\n"), []
    i = 0
    while i < len(lines):
        if _IMAGE.match(lines[i]):
            i += 2 if i + 1 < len(lines) and not lines[i + 1].strip() else 1
            if i >= len(lines) and out and not out[-1].strip():
                out.pop()
            continue
        out.append(lines[i])
        i += 1
    return "\n".join(out)


def copy_items(lines, pictures=None):
    """The items a page should hold for the copy: `pictures` is {index of the label's line: picture name}, each picture
    coming just before the block that starts on that line."""
    pictures, out = pictures or {}, []
    for kind, value, at in md_blocks(lines):
        if at in pictures:
            out.append(("picture", pictures[at]))
        if kind == "row":
            out.append(("row", tuple(_plain(c) for c in value)))
        elif kind == "code":
            out.append(("code", value.rstrip("\n")))
        elif kind == "img":
            out.append(("img", value[1]))
        else:
            out.append((kind, _plain(value) if kind != "hr" else ""))
    return out


# ---------------------------------------------------------------------------
# Writing
# ---------------------------------------------------------------------------

def _keep_entities(text, escape):
    out, last = [], 0
    for m in _ENTITY.finditer(text):
        out.append(escape(text[last:m.start()]))
        out.append(m.group(0))
        last = m.end()
    out.append(escape(text[last:]))
    return "".join(out)


def _text(text):
    """Text for HTML with as few entities as it allows: only `<`, and an `&` that does not start an entity, are escaped; the
    helper's own `&lt;` and `&gt;` stay as they are. The smallest model, typing a body out, undid the entities it was given."""
    return _keep_entities(text, lambda t: t.replace("&", "&amp;").replace("<", "&lt;"))


def _attr(text):
    """An attribute value in double quotes: `&` and the quote are all it needs escaped."""
    return _keep_entities(text, lambda t: t.replace("&", "&amp;").replace('"', "&quot;"))


def _inline(text):
    text = text.replace("\\|", "|")
    text = text[1:] if text.startswith("\\#") else text
    parts, last = [], 0
    for m in _LINK.finditer(text):
        parts.append(_bold(_text(text[last:m.start()])))
        parts.append('<a href="%s">%s</a>' % (_attr(m.group(2)), _bold(_text(m.group(1)))))
        last = m.end()
    parts.append(_bold(_text(text[last:])))
    return "".join(parts)


def _bold(text):
    return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)


def figure(name, file_id, page):
    """A placed picture as the real site took it (ADR 0067): its file name as its alternative text."""
    return ('<figure data-type="media-single" data-layout="center" data-width="80" data-width-type="percentage">'
            '<div data-type="media" data-media-type="file" data-id="%s" data-collection="contentId-%s" data-alt="%s"></div>'
            '</figure>' % (_attr(file_id), _attr(page), _attr(name)))


def write_html(lines, pictures, page):
    """The copy as an HTML body. `pictures` is {index of a diagram's label line: (picture name, its file ID)}; each
    figure goes just before that line's block. A table's first row is its head, every cell's text in a paragraph,
    as the page gives a table back."""
    out, rows = [], []

    def flush():
        if rows:
            head = "".join("<th><p>%s</p></th>" % _inline(c) for c in rows[0])
            body = "".join("<tr>%s</tr>" % "".join("<td><p>%s</p></td>" % _inline(c) for c in r) for r in rows[1:])
            out.append("<table><thead><tr>%s</tr></thead>%s</table>" % (head, "<tbody>%s</tbody>" % body if body else ""))
            del rows[:]
    items = md_blocks(lines)
    for n, (kind, value, at) in enumerate(items):
        if kind != "row" or (n and items[n - 1][0] != "row") or (n and not all(l.strip() for l in lines[items[n - 1][2] + 1:at])):
            flush()  # a blank line between two rows ends one table and starts the next
        if at in pictures:
            out.append(figure(pictures[at][0], pictures[at][1], page))
        if kind == "row":
            rows.append(value)
        elif kind == "code":
            out.append('<pre><code class="language-mermaid">%s\n</code></pre>' % value.replace("&", "&amp;").replace("<", "&lt;"))
        elif kind == "hr":
            out.append("<hr>")
        elif kind == "img":
            out.append('<p><img src="%s" alt="%s"></p>' % (_attr(value[1]), _attr(value[0])))
        elif kind == "li":
            ordered = bool(re.match(r"^\d+\.", lines[at]))
            tag = "ol" if ordered else "ul"
            if not (n and items[n - 1][0] == "li" and bool(re.match(r"^\d+\.", lines[items[n - 1][2]])) == ordered):
                out.append("<%s>" % tag)
            out.append("<li><p>%s</p></li>" % _inline(value))
            if not (n + 1 < len(items) and items[n + 1][0] == "li" and bool(re.match(r"^\d+\.", lines[items[n + 1][2]])) == ordered):
                out.append("</%s>" % tag)
        else:
            out.append("<%s>%s</%s>" % (kind, _inline(value), kind))
    flush()
    return "".join(out) + "\n"


def _pieces(body):
    """(the body split at its tags, the indexes of the pieces of text outside the diagram source)."""
    parts, code, text = re.split(r"(<[^>]*>)", body), 0, []
    for i, part in enumerate(parts):
        if part.startswith("<"):
            code += 1 if part.startswith("<pre") else -1 if part.startswith("</pre") else 0
        elif not code:
            text.append(i)
    return parts, text


def keep_comments(body, comments):
    """(the body with each inline comment's span put back round its words, [(the words of each comment not put back, why)]).
    `comments` is [(the span's data-annotation-id, the words inside it)], as a read of the page as HTML shows them. A whole
    body that keeps the span, same id round the words, keeps the comment on them; one without it leaves the comment listed
    and open with no place on the page (ADR 0067). The span goes back only where the words stand exactly once in the brief,
    within one piece of text. Why one is not: "repeated" (they stand in more than one place), "crosses" (they run across
    bold text or a link), or "gone" (they stand nowhere in the brief's text)."""
    missed = []
    for marker, words in comments:
        want = _text(html.unescape(words).strip())
        parts, text = _pieces(body)
        whole = re.sub(r"\s+", " ", "".join(parts[i] for i in text))
        within = [(i, n) for i in text for n in [parts[i].count(want)] if want and n]
        if not want or not within and re.sub(r"\s+", " ", want) not in whole:
            missed.append((words, "gone"))
        elif not within:
            missed.append((words, "crosses"))
        elif len(within) > 1 or within[0][1] > 1 or whole.count(re.sub(r"\s+", " ", want)) > 1:
            missed.append((words, "repeated"))
        else:
            i = within[0][0]
            at = parts[i].index(want)
            parts[i] = '%s<span class="annotation" data-annotation-id="%s" data-annotation-type="inlineComment">%s</span>%s' % (
                parts[i][:at], _attr(marker), want, parts[i][at + len(want):])
            body = "".join(parts)
    return body, missed


# ---------------------------------------------------------------------------
# Reading
# ---------------------------------------------------------------------------

_OURS = {"p", "h1", "h2", "h3", "h4", "h5", "h6", "strong", "a", "table", "thead", "tbody", "tr", "th", "td", "ul", "ol", "li",
         "pre", "code", "hr", "br", "img", "colgroup", "col", "blockquote"}


class _Reader(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.items = []
        self.text, self.cells, self.depth, self.href = None, None, [], []
        self.in_figure = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "figure" and a.get("data-type") == "media-single":
            self.in_figure += 1
            self.depth.append(tag)
            return
        if tag == "div" and self.in_figure and a.get("data-type") == "media":
            self.items.append(("picture", a.get("data-alt") or ""))
            self.depth.append(tag)
            return
        if tag not in _OURS:  # a span round a comment's words, and the like: its text is read, the tag is not
            self.depth.append(tag)
            return
        if tag in ("void",):
            return
        self.depth.append(tag)
        if tag == "tr":
            self.cells = []
        elif tag in ("th", "td"):
            self.text = []
        elif tag == "hr":
            self.items.append(("hr", ""))
            self.depth.pop()
        elif tag == "br":
            self.depth.pop()
            if self.text is not None:
                self.text.append(" ")
        elif tag == "img":
            self.items.append(("img", a.get("src") or ""))
            self.depth.pop()
        elif tag == "col":
            self.depth.pop()
        elif tag == "a":
            self.href.append(a.get("href") or "")
        elif tag in ("p", "li", "pre") or re.match(r"^h[1-6]$", tag):
            if self.text is None or tag in ("li", "pre") or re.match(r"^h[1-6]$", tag):
                if not (tag == "p" and "li" in self.depth[:-1]):
                    self.text = []
                    self.block = tag

    def handle_endtag(self, tag):
        if tag not in self.depth:
            return
        while self.depth and self.depth[-1] != tag:
            self.depth.pop()
        self.depth.pop()
        if tag == "figure":
            self.in_figure -= 1
        elif tag == "a" and self.href:
            href = self.href.pop()
            if self.text is not None:
                self.text.append(" <%s>" % href)
        elif tag in ("th", "td") and self.cells is not None and self.text is not None:
            self.cells.append(re.sub(r"\s+", " ", "".join(self.text)).strip())
            self.text = None
        elif tag == "tr" and self.cells is not None:
            self.items.append(("row", tuple(self.cells)))
            self.cells = None
        elif self.text is not None and self.cells is None and tag == getattr(self, "block", None):
            raw = "".join(self.text)
            if tag == "pre":
                self.items.append(("code", raw.rstrip("\n")))
            elif raw.strip():  # an empty paragraph, such as the one round a picture by its address, shows nothing
                self.items.append(("p" if tag == "p" else tag, re.sub(r"\s+", " ", raw).strip()))
            self.text = None

    def handle_data(self, data):
        if self.text is not None:
            self.text.append(data)


def read_page(text):
    """{items} of a page or item read back, or of the helper's own HTML body: as HTML when it starts with a tag, else as
    markdown. A picture is an item by its alternative text, which the helper makes its file name."""
    if not text.lstrip().startswith("<"):
        return {"items": copy_items(text.replace("\r\n", "\n").split("\n"))}
    r = _Reader()
    r.feed(text)
    r.close()
    return {"items": r.items}


def _show(item):
    kind, value = item
    if kind == "picture":
        return "the picture %s" % value
    if kind == "row":
        return 'the row "%s"' % " | ".join(value)
    if kind == "code":
        return "the diagram source"
    if kind == "hr":
        return "the rule"
    if kind == "img":
        return "the picture at %s" % value
    what = {"p": "the paragraph", "li": "the list item"}.get(kind, "the heading")
    return '%s "%s"' % (what, value if len(value) <= 70 else value[:67] + "...")


def differences(want, found):
    """Each difference between the items a page should hold and those it holds, in order, saying under which heading."""
    out = []
    heading = lambda items, at: next((v for k, v in reversed(items[:at]) if re.match(r"^h[1-6]$", k)), "")
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, want, found, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        where = heading(want, i1)
        at = 'under "%s": ' % where if where else "at the top: "
        if op == "delete":
            out += [at + "%s is missing" % _show(w) for w in want[i1:i2]]
        elif op == "insert":
            out += [at + "%s is there and the brief does not hold it" % _show(f) for f in found[j1:j2]]
        else:
            for k in range(max(i2 - i1, j2 - j1)):
                w = want[i1 + k] if i1 + k < i2 else None
                f = found[j1 + k] if j1 + k < j2 else None
                out.append(at + ("%s is missing" % _show(w) if f is None else "%s is there and the brief does not hold it" % _show(f)
                                 if w is None else "expected %s, found %s" % (_show(w), _show(f))))
    return out
