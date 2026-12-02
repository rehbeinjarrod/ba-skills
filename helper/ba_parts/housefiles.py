"""House: the files a brief is made from, and the one place they are read (ADR 0018, 0025).

Owns the word list (Words, load_words), the house itself (House: one reader over a folder or a pack, with the
shipped house behind it), the three profile files (hierarchy, destinations, brand) as they are read, and finding a
template. Every caller asks a House for a file by name and never learns which form it came from. Must not know:
what any template says, or how a face is built from it.
"""

USES = ("adopt", "facetable", "findings", "head", "recordstore", "workspace")

import os
import re

from . import adopt, facetable, findings, head, recordstore, workspace

SHIPPED = os.path.join(head.HERE, "house")  # the default house, beside the helper wherever it is installed


HOUSE_FILES = ("words.md", "hierarchy.md", "destinations.md", "brand.md")
_PACK_MARK = re.compile(r"^=== (.+?) ===\s*$")
_LINK = re.compile(r"^https?://\S+$")
APPROVE = "how to approve"  # the label a template writes as {How to approve}; the row is "How to approve: <Approval>"


class Words:
    """The word list: the house's rows first, then the shipped ones. See ADR 0018, Word list."""

    def __init__(self, texts, approval="reply"):
        """`texts` is [(file shown in findings, its text or None)], most specific first."""
        self.rows, self.plurals, self.missing = {}, {}, []
        self.file, self.last_line, self.approval = None, 0, approval
        for n, (path, text) in enumerate(texts):
            if text is None:
                continue
            lines = recordstore._LINE.findall(text)
            if n == 0:
                self.file, self.last_line = path, len(lines)
            for raw in lines:
                cells = [c.strip() for c in raw.strip().strip("|").split("|")]
                # The header row is "Word | Shown as"; a row for the word "Word" is data.
                if not raw.strip().startswith("|") or len(cells) < 2 or set(cells[0]) <= set("-: ") \
                        or (cells[0].lower() == "word" and cells[1].lower() == "shown as"):
                    continue
                key = cells[0].lower()
                self.rows.setdefault(key, (cells[1], cells[2] if len(cells) > 2 else ""))
                if len(cells) > 2 and cells[2]:
                    self.plurals.setdefault(cells[2].lower(), key)

    def show(self, word):
        """The label for a word, or the word as written, with nothing noted: for a value a house may add to."""
        return self.rows.get(word.lower(), (word,))[0]

    def get(self, word):
        """The label for a word, or the word itself (noted as missing) when no list has it.
        {How to approve} is the row for the house's way of approving (ADR 0025)."""
        if word.lower() == APPROVE:
            word = "How to approve: " + self.approval
        key = word.lower()
        if key in self.rows:
            return self.rows[key][0]
        if key in self.plurals:
            shown, more = self.rows[self.plurals[key]]
            return more or shown
        if word not in self.missing:
            self.missing.append(word)
        return word


def load_words(dirs, approval="reply"):
    """Words from words.md in each folder, most specific first."""
    texts = []
    for d in dirs:
        path = os.path.join(d, "words.md")
        try:
            texts.append((path, workspace.read_text(path)))
        except (OSError, workspace.Unreadable):
            texts.append((path, None))
    return Words(texts, approval)


class _Folder:
    """A house held as files in a folder."""
    form = "a folder"

    def __init__(self, path):
        self.path = path

    def text(self, name):
        path = self.where(name)
        return workspace.read_text(path) if os.path.isfile(path) else None

    def where(self, name):
        return os.path.join(self.path, *name.split("/"))

    def names(self):
        """Every file the folder holds, as a pack would name it."""
        out = []
        for where, _, files in sorted(os.walk(self.path)):
            out += [os.path.relpath(os.path.join(where, f), self.path).replace(os.sep, "/") for f in sorted(files)]
        return out


class _Pack:
    """A house held in one file: each file under a line `=== <name> ===`. Lines before the first are ignored."""
    form = "a pack"

    def __init__(self, path):
        self.path, self.files, self.starts, name = path, {}, {}, None
        for n, raw in enumerate(recordstore._LINE.findall(workspace.read_text(path).replace("\r\n", "\n")), 1):
            m = _PACK_MARK.match(raw.rstrip("\n"))
            if m:
                name = m.group(1)
                self.files.setdefault(name, [])
                self.starts.setdefault(name, n)
            elif name is not None:
                self.files[name].append(raw)

    def text(self, name):
        if name not in self.files:
            return None
        lines = list(self.files[name])
        while lines and not lines[-1].strip():
            lines.pop()
        return "".join(lines) + "\n" if lines else ""

    def where(self, name):
        return "%s (%s)" % (self.path, name)

    def names(self):
        return list(self.files)


class House:
    """The files a brief is made from: the house's own layer, then the shipped house behind it.

    `ref` is the house as the Work or the option wrote it (None for the shipped house). `text(name)` is the first
    layer's file of that name, so a file the house lacks is the shipped one whole; the word list alone is read
    row by row, and templates are found file by file."""

    def __init__(self, ref=None, own=None, work=None):
        self.ref, self.own, self.work = ref, own, work  # `work`: the Work whose `### Destinations` lie over the house's (ADR 0038)
        self.layers = ([own] if own else []) + [_Folder(SHIPPED)]

    def places(self):
        """The destinations this Work sends to: the house's, with the Work's own parent page over its sign-off brief."""
        return places(self.work, self)

    def text(self, name):
        for layer in self.layers:
            got = layer.text(name)
            if got is not None:
                return got
        return None

    def where(self, name):
        return next((l.where(name) for l in self.layers if l.text(name) is not None), name)

    def words(self):
        return Words([(l.where("words.md"), l.text("words.md")) for l in self.layers], approval_of(self))

    def templates(self, face, own_only=False):
        """{file name: where it is shown} of every template of this face, the most specific layer winning."""
        found = {}
        layers = ([self.own] if self.own else []) if own_only else self.layers
        for layer in reversed(layers):
            for name in layer.names():
                if name.startswith("templates/") and "/" not in name[10:] and face["templates"].match(name[10:]):
                    found[name[10:]] = layer.where(name)
        return found

    def template(self, face, name):
        return self.text("templates/" + name)

    def own_files(self):
        """The files the house holds itself that ba reads, in the order a person would list them."""
        if not self.own:
            return []
        names = self.own.names()
        known = [n for n in HOUSE_FILES if n in names]
        faces = list(facetable.FACES.values())
        mine = [(i, n) for n in names if n.startswith("templates/") and "/" not in n[10:]
                for i, f in enumerate(faces) if f["templates"].match(n[10:])]
        return known + [n for _, n in sorted(mine)]

    def line(self):
        if not self.own:
            return "the shipped house"
        unread = [p["message"].split(" is not read")[0] for p in adopt._unread(self)]
        return "%s (its own: %s; the rest are the shipped house%s)" % (
            self.ref, ", ".join(self.own_files()) or "nothing", "; not read: %s, see check" % ", ".join(unread) if unread else "")


def _open(path):
    """The house at a path: a folder, a pack, or None when there is no such file or folder."""
    if os.path.isdir(path):
        return _Folder(path)
    return _Pack(path) if os.path.isfile(path) else None


def _house(folder, work, option):
    """The House a brief is made from. Returns (house, problems, error); `error` is a sentence when the --house
    option names nothing."""
    if option:
        own = _open(os.path.abspath(option))
        if own is None:
            return None, [], "--house names '%s', and there is no such folder. Give the folder that holds words.md " \
                             "and templates/, or the file that holds them as a pack." % option
        return House(os.path.abspath(option), own, work), [], None
    ref = recordstore.value(work, "house")
    if not ref:
        return House(work=work), [], None
    line = work["fields"]["house"]["line"]
    if _LINK.match(ref):
        path = os.path.join(folder, "house.md")
        if os.path.isfile(path):
            return House(ref, _Pack(path), work), [], None
        return House(work=work), [findings._problem(
            "bad-value", work, line, key="House", value=ref, allowed=[],
            why="This is a link to a page, and house.md, the page as fetched, is not beside work.md, so the shipped house "
                "is used.",
            says="Leave line %d as it is. Fetch that page and write its code block to house.md beside work.md, as "
                 "shared/HOME.md says (A house kept on a page)." % line)], None
    path = ref if os.path.isabs(ref) else os.path.join(folder, ref)
    own = _open(path)
    if own is not None:
        return House(ref, own, work), [], None
    return House(work=work), [findings._problem(
        "bad-value", work, line, key="House", value=ref, allowed=[],
        why="There is no folder or file of that name here, so the shipped house is used.",
        write="- House: <the house: a folder or a pack file, as a path from this folder, or the link of the page it is kept on>")], None


def _form_names(face, house, own):
    """The forms a face's templates come in, in the order of their file names; the house's own unnamed one is
    shown as `own`. None for a face that has no forms."""
    if not face["forms"]:
        return None
    return [re.sub(r"^signoff-?|\.md$", "", n) or own for n in sorted(house.templates(face))]


def _pick_template(face, house, form):
    """(file name, where it is) or (None, sentence). For a face with forms, a named form is signoff-<form>.md; with
    none named, the house's own signoff.md, else the shipped moscow form. Any other face has the one template."""
    found = house.templates(face)
    if not face["forms"]:
        name = face["template"]
    elif form:
        name = "signoff-%s.md" % re.sub(r"\s+", "-", form.strip().lower())
    else:
        name = "signoff.md" if "signoff.md" in house.templates(face, own_only=True) else face["template"]
    if name in found:
        return name, found[name]
    forms = _form_names(face, house, "(the house's own)")
    return None, face["no_template"].format(name=name, forms=", ".join(sorted(forms or ())))


# ---------------------------------------------------------------------------
# The profile files (ADR 0025): hierarchy.md and destinations.md, read from any House. Nothing is looked up and
# nothing is compared with a canonical word: a cell or a value says what it says.
# ---------------------------------------------------------------------------

LEVELS = ("work", "feature", "requirement")
SECTIONS = ("sign-off brief", "business board", "delivery board")
_KEYLINE = re.compile(r"^-\s*([^:]+?)\s*:\s*(.*?)\s*$")


def _blank_comments(text):
    return re.sub(r"<!--.*?-->", lambda m: "\n" * m.group(0).count("\n"), text, flags=re.S)


def given(v):
    """A value that is set: not empty and not `not set`."""
    return bool(v) and v.strip().lower() != "not set"


def read_destinations(text):
    """{"top": {key: (value, line)}, "sections": {name: {key: (value, line)}}, "headings": [(line, name)]}.
    Keys and section names are lower case; a line that is not `- Key: value` is not read."""
    out = {"top": {}, "sections": {}, "headings": []}
    here = out["top"]
    for n, raw in enumerate(_blank_comments(text).replace("\r\n", "\n").split("\n"), 1):
        line = raw.strip()
        if line.startswith("## "):
            name = line[3:].strip().lower()
            out["headings"].append((n, name))
            here = out["sections"].setdefault(name, {})
            continue
        m = _KEYLINE.match(line)
        if m:
            here.setdefault(m.group(1).lower(), (m.group(2), n))
    return out


_PAGE = re.compile(r"^(?P<path>.+?)\s*,\s*page\s+(?P<id>\d+)\s*,\s*parent\s+(?P<parent>\d+)\s*$", re.I)
_OWN = ("parent page", "parent page id", "space key", "space id", "landed")  # what a Work may say of its own page


def work_destinations(work):
    """({key: (value, line)}, [(path, page ID, parent ID, line)], [the lines of a `Page` item that is not read]) from the Work's
    `### Destinations`: its `- Key: value` items, and each `- Page: <title> / <title>, page <ID>, parent <ID>` (ADR 0038)."""
    keys, pages, bad = {}, [], []
    for item in work["destinations"] if work else []:
        m = _KEYLINE.match("- " + item["text"])
        if not m:
            continue
        key, val = m.group(1).lower(), m.group(2)
        page = _PAGE.match(val) if key == "page" else None
        if key == "page" and page:
            pages.append((page.group("path"), page.group("id"), page.group("parent"), item["line"]))
        elif key == "page":
            bad.append(item["line"])
        else:
            keys.setdefault(key, (val, item["line"]))
    return keys, pages, bad


def places(work, house):
    """read_destinations of the house, with the Work's own parent page over its `sign-off brief` section when the Work gives
    both a Parent page ID and a Space ID (ADR 0038). Approval, the arrangement lines (`<face> under`), the site and the
    boards are always the house's. `pages` are the pages recorded on the Work, and `own` says whose parent page it is."""
    dest = read_destinations(house.text("destinations.md") or "")
    keys, pages, _ = work_destinations(work)
    dest["pages"], dest["own"] = pages, False
    if given(keys.get("parent page id", ("",))[0]) and given(keys.get("space id", ("",))[0]):
        sec = dest["sections"].get("sign-off brief", {})
        kept = {k: v for k, v in sec.items() if k == "approval" or k.endswith(" under")}
        kept.update({k: v for k, v in keys.items() if k in _OWN})
        dest["sections"]["sign-off brief"], dest["own"] = kept, True
    return dest


def misplaced_arrangements(dest):
    """[(line, key, value, the section it stands in or '')] for each `<face title> under` line that stands where it is not read:
    the arrangement of a brief is read from `## Sign-off brief` alone, so one among the top lines, or under another
    section, does nothing."""
    out = []
    for where, keys in [("", dest["top"])] + [(name, sec) for name, sec in dest["sections"].items() if name != "sign-off brief"]:
        out += [(line, key, val, where) for key, (val, line) in keys.items() if key.endswith(" under")]
    return sorted(out)


def page_path(dest, face):
    """The titles of the pages this face sits under beneath the parent page, from the house's `<face title> under` line
    (`Requirements / Sign-off`); none when the house states no arrangement."""
    raw = dest["sections"].get("sign-off brief", {}).get(face["title"] + " under", ("",))[0]
    return [t.strip() for t in raw.split("/") if t.strip()] if given(raw) else []


def resolve_path(dest, titles):
    """[(title, path so far, page ID or '', the ID of its parent or '')] for each page of the path. A page is known when
    the Work records it, by that path, under that parent; once one is unknown, the ones below it are too (ADR 0038)."""
    parent = dest["sections"].get("sign-off brief", {}).get("parent page id", ("",))[0]
    out = []
    for i, title in enumerate(titles):
        path = " / ".join(titles[:i + 1])
        got = next((p for p in dest["pages"] if p[0].lower() == path.lower() and p[2] == parent), None) if parent else None
        out.append((title, path, got[1] if got else "", parent))
        parent = got[1] if got else ""
    return out


def section_is_set(dest, name):
    """A section is set when its Parent page ID and Space ID (the sign-off brief), or its Project key (a board), are."""
    sec = dest["sections"].get(name, {})
    need = ("parent page id", "space id") if name == "sign-off brief" else ("project key",)
    return all(given(sec.get(k, ("",))[0]) for k in need)


def landing_state(dest, name, kind):
    """(state, the Landed values, what it names, what the file now names) for one section of destinations.md. State is
    `none` with no Landed line, `proved` when the line names the parent (sign-off brief) or the project and item type
    (a board) that the files name now, else `stale` (ADR 0026). `kind` is the board's Feature item type."""
    sec = dest["sections"].get(name, {})
    get = lambda key: sec[key][0] if key in sec and given(sec[key][0]) else ""
    if not get("landed"):
        return "none", [], "", ""
    parts = [p.strip() for p in get("landed").split(",")]
    if name == "sign-off brief":
        got, now = next((p for p in parts if p.startswith("parent ")), ""), "parent " + get("parent page id")
    else:
        got, now = ", ".join(parts[1:3]), "%s, %s" % (get("project key"), kind)
    ok = got == now or (name != "sign-off brief" and not kind and parts[1:2] == [get("project key")])
    return ("proved" if ok else "stale"), parts, got, now


def read_hierarchy(text):
    """{"rows": [{"level", "business", "delivery", "line"}], "link": (type, line) or None}. The header row names
    the columns; a column that is absent is empty."""
    out, cols = {"rows": [], "link": None}, None
    for n, raw in enumerate(_blank_comments(text).replace("\r\n", "\n").split("\n"), 1):
        line = raw.strip()
        m = _KEYLINE.match(line)
        if m and m.group(1).lower() == "link":
            out["link"] = out["link"] or (m.group(2), n)
        elif line.startswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if cols is None:
                if cells and cells[0].lower() == "level":
                    cols = {c.lower(): i for i, c in enumerate(cells)}
            elif not set("".join(cells)) <= set("-: "):
                pick = lambda key: cells[cols[key]] if key in cols and cols[key] < len(cells) else ""
                out["rows"].append({"level": cells[0], "business": pick("business board"),
                                    "delivery": pick("delivery board"), "line": n})
    return out


def feature_types(house):
    """(item type on the business board, on the delivery board) for a Feature: the first Feature row, '' for none."""
    for row in read_hierarchy(house.text("hierarchy.md") or "")["rows"]:
        if row["level"].lower() == "feature":
            return row["business"], row["delivery"]
    return "", ""


def approval_of(house):
    """How a yes is given: `Approval` of a sign-off section that is set, else reply (there is then no page)."""
    dest = house.places()
    got = dest["sections"].get("sign-off brief", {}).get("approval", ("",))[0]
    return got if section_is_set(dest, "sign-off brief") and given(got) else "reply"


def goes_to(house):
    """Where the briefs go, as `status` says it."""
    dest = house.places()
    sec = dest["sections"].get
    parts, tracker = [], []
    if section_is_set(dest, "sign-off brief"):
        space = sec("sign-off brief", {}).get("space key", ("",))[0]
        parts.append("sign-off brief: page %s in %s%s" % (sec("sign-off brief")["parent page id"][0], space if given(space)
                     else "space " + sec("sign-off brief")["space id"][0], " (this Work's own)" if dest["own"] else ""))
    business, delivery = feature_types(house)
    for name, kind in (("business board", business), ("delivery board", delivery)):
        if section_is_set(dest, name):
            waits = name == "business board" and not (delivery and section_is_set(dest, "delivery board"))
            tracker.append("%s in %s%s" % (kind or "no item type", sec(name)["project key"][0],
                                           " (not used until the delivery board is set)" if waits else ""))
    if tracker:
        parts.append("tracker: " + ", ".join(tracker))
    return "; ".join(parts) or "outbox/ (no destination is set)"
