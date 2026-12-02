"""Records: the grammar of work.md and the parser that reads it (ADR 0011, 0017).

A store is a dict:

  folder    the workspace folder, or None
  files     {file name: [line, ...]}. Lines keep their endings, so "".join(lines)
            is the file byte for byte. Every "line" number is 1-based into this
            list; a writer changes lines[n - 1] and nothing else moves.
  records   one dict per record, in reading order (see _new_record)
  problems  one dict per problem, in reading order (see _problem)

The parser never drops a line. A line it does not understand stays in `files`
and is listed in its record's "other".

Owns the tables of kinds and fields, _parse_file, and the small readers of a record (value, status_of,
feature_named, to_deliver, belongs_to: what belongs to a Feature, grouping_of: where a requirement stands). Must not know: folders on disk (workspace), cross-record checks (validate),
or anything about briefs and baselines.
"""

USES = ("facetable", "findings")

import re

from . import facetable, findings

# ---------------------------------------------------------------------------
# The record grammar (ADR 0011). Keys are held lower-case.
# ---------------------------------------------------------------------------

# The sixth kind, Observed (ADR 0035), is written only when material says what something does today: `check --shape all`
# and the first capture's examples stay the first five.
KINDS = ("work", "requirement", "question", "flow", "feature", "observed")
FIRST_FIVE = KINDS[:5]
ID_LETTER = {"work": "W", "requirement": "R", "question": "Q", "flow": "F", "feature": "FE", "observed": "OB"}
VERDICTS = ("intended", "accidental", "defect")
SIGNALS = ("more than one approver", "more than one team", "regulation or contract",
           "data from an old system")
# The fifth yes or no line of the Work (ADR 0032): the goal needs several features, scoped and forecast together.
# It is not one of SIGNALS: it makes a Work Large, and the four make it Medium.
SEVERAL = "several features"
# The line a Work carries to say which format its records are written in (ADR 0064). Left out of the records version.
FORMAT_LINE = "- Format: 1"
# What a Work whose Format line holds any other value is told (ADR 0064): a later release made it, and this copy cannot know
# how that release reckons the records, so it changes nothing and makes no brief from it.
LATER_FORMAT = "This work was made by a later release of the plugin than this copy"
UPDATE_FIRST = "Update the plugin to its latest release, then run the same command again."


def later_format(work):
    """The value of the Work's Format line when it is not this release's format, else ''. No line, or an empty one, is an
    older Work and is read as one (ADR 0064)."""
    got = value(work, "format").strip() if work else ""
    return got if got and got != FORMAT_LINE.rsplit(" ", 1)[1] else ""
FIELDS = {
    "work": ("id", "status", "format", "withdrawn because", "goal", "tracker", "house", "home", "sign-off form", "approvers") + SIGNALS + (SEVERAL,),
    "requirement": ("id", "category", "feature", "status", "withdrawn because", "priority", "priority notes", "statement", "source",
                    "why", "measure", "threshold", "held back because", "held back by"),
    "question": ("id", "raised by", "raised", "asked", "context", "about", "answer", "answered by", "working answer", "owner"),
    "flow": ("id", "status", "withdrawn because", "source", "overview", "trigger"),
    "feature": ("id", "status", "withdrawn because", "intent", "sliced from", "flow", "tracker", "business item"),
    "observed": ("id", "behaviour", "seen in", "raised by", "raised", "about", "owner", "verdict", "verdict by", "requirement",
                 "status", "withdrawn because"),
}
REQUIRED = {"work": (), "requirement": ("statement", "source"), "question": (), "flow": (), "feature": (),
            "observed": ("behaviour", "seen in")}
# Lines that are optional, and worth a note when they are missing (information, never a finding).
# A Question that has a working answer and no answer is an assumption, and its owner is worth asking for.
# A Question with no `Raised by` draws nothing: one a skill writes for itself has nobody who raised it.
ASKED = {"feature": ("intent",)}
# The two lines ADR 0021 renamed. Only the note about an unknown line reads this, to name the line to write.
RENAMED = {("work", "outcome"): "goal", ("requirement", "type"): "category"}
STEP_FIELDS = ("description", "inputs", "outputs", "stakeholders", "tools")
FIXED = {
    "status": ("draft", "confirmed", "withdrawn"),
    "priority": ("must", "should", "could", "wont"),
    "verdict": VERDICTS,
}
FIXED.update((signal, ("yes", "no")) for signal in SIGNALS + (SEVERAL,))
MARKS = ("said", "proposed")
# The Work's list sections that the records version leaves out (ADR 0011, 0031, 0038): what was agreed is not changed by them.
# Destinations say where the Work's pages go, and linked documents are another team's: neither says what was agreed.
LEFT_OUT = ("approvals", "published", "delivery", "actuals", "destinations", "linked documents")
# Which list sub-headings belong to which kind. "### Step: <name>" belongs to a flow.
LISTS = {"examples": "requirement", "people": "work", "assumptions": "work", "out of scope": "work",
         "approvals": "work", "published": "work", "glossary": "work", "stakeholders": "work", "tolerances": "work",
         "delivery": "work", "actuals": "work", "destinations": "work", "linked documents": "work",
         "left to engineering": "requirement", "flow steps": "feature"}

_RECORD = re.compile(r"^##\s+([A-Za-z]+)\s*:\s*(.*)$")
_SUB = re.compile(r"^###\s+(.*)$")
_STEP = re.compile(r"^step\s*:\s*(.*)$", re.I)
_BULLET = re.compile(r"^[-*+]\s+(.*)$")
_KEY = re.compile(r"^(?:[-*+]\s+)?(?:\*\*)?([A-Za-z][A-Za-z -]*?)(?:\*\*)?\s*:(?:\*\*)?\s*(.*)$")
# A Go to may end in a condition in brackets, with or without the word "when".
_WHEN = re.compile(r"^(.*?)\s*\((?:when\s+)?(.*)\)$", re.I)
_ASSIGNED = re.compile(r"^(W|R|Q|F|FE|OB)-\d+$")
_RULE = re.compile(r"^([-*_])(\s*\1){2,}$")  # a horizontal rule: ---, ***, ___, - - -
_APPROVAL = re.compile(r"^(?P<name>[^:]+?)\s*:\s*(?P<decision>approved|changes asked)\s*,\s*(?P<date>.+?)\s*,\s*"
                       r"(?:records version\s+(?P<version>[^,\s]+)(?:\s*,\s*baseline\s+(?P<its>[^,\s]+))?|"
                       r"baseline\s+(?P<baseline>[^,\s]+)(?:\s*,\s*records version\s+[^,\s]+)?)"  # both: the baseline is what was approved
                       r"\s*(?:,\s*[\"\u201c](?P<words>.*?)[\"\u201d])?\s*$", re.I)
# One sending, as the note gives it (ADR 0026): a brief of the whole work is a page, and what is sent for a Feature, a brief
# or the business's item, is an item. Which names are which is FACES (ADR 0063), asked in _is_a_sending.
_PUBLISHED = re.compile(
    r"^(?P<face>[a-z][a-z-]*(?:\s+\S+)?)\s*:\s*(?:page\s+(?P<page>\d+)\s*,\s*version\s+(?P<version>\d+)|"
    r"item\s+(?P<item>[A-Za-z][A-Za-z0-9]*-\d+))\s*,\s*(?P<date>[^,]+?)\s*,\s*"
    r"(?P<from>records version\s+[0-9a-f]{8}|baseline\s+[A-Za-z0-9][A-Za-z0-9._-]*)\s*,\s*(?P<link>https?://\S+)\s*$", re.I)

def published_form():
    """How a sending is written, in the words of the briefs there are (FACES)."""
    whole = [f["name"] for f in facetable.faces_in_order() if f["for"] is None]
    each = [f["name"] for f in facetable.faces_in_order() if f["for"]]
    return ("- %s: page <ID>, version <number>, <date>, records version <8 characters>, <link>   (%s are written the same way, "
            "with their own name in place of %s)   or   "
            "- %s <Feature ID>: item <key>, <date>, records version <8 characters> (or baseline <name>), <link>   (%s "
            "attached to that item is written the same way, with %s in place of %s)" % (
                whole[0], " and ".join([", ".join(whole[1:-1]), whole[-1]] if len(whole) > 2 else whole[1:]), whole[0], each[0],
                "a " + facetable.FACES[each[-1]]["title"], each[-1], each[0]))


def _is_a_sending(face, page):
    """True when `face`, as a sending's line names it, is a brief of the whole work sent as a page, or a name and a
    Feature sent as an item: a brief made for a Feature, or the business's own item."""
    word, _, feature = face.partition(" ")
    if word in facetable.FACES and facetable.FACES[word]["for"] is None:
        return bool(page) and not feature
    return bool(feature) and not page and (word == "business" or bool(facetable.FACES.get(word, {}).get("for")))


_NO_FEATURE = re.compile(r"^none\s*(?:\((.*)\))?$", re.I)
# The reserved word of a `Feature` line that says a requirement holds for the whole work (ADR 0044), as `none` says it is in no feature.
ALL = "all"
# A handle: lower-case words joined by hyphens, or an ID's letters and a hyphen before words that are not a number
# (`Q-goal`): the person meant an ID and the number was never given.
_HANDLE = re.compile(r"^(?:(?:W|R|Q|F|FE|OB)-(?!\d+$)[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*|[a-z][a-z0-9]*(?:-[a-z0-9]+)*)$")
# A line ends at LF, CRLF or CR only, as an editor counts them. str.splitlines also
# breaks at form feeds and U+2028, which arrive in pasted text and would shift every number.
_LINE = re.compile(r"[^\r\n]*(?:\r\n|\r|\n)|[^\r\n]+")




def label(key):
    """A key as the shipped examples write it: 'raised by' -> 'Raised by'."""
    return "ID" if key == "id" else key[:1].upper() + key[1:]


def value(record, key):
    """The value of a field of a record or step, or '' when it is absent."""
    field = record["fields"].get(key)
    return field["value"] if field else ""


def status_of(record):
    """A record's status. One with no Status line is a draft (blueprint section 4, ADR 0011)."""
    return value(record, "status") or "draft"


def standing_of(record):
    """An Observed record's standing (ADR 0035): withdrawn; else its verdict; else unconfirmed. It is never a draft and
    never confirmed: those are the analyst agreeing a record says the right thing, which is not a verdict."""
    if value(record, "status") == "withdrawn":
        return "withdrawn"
    return value(record, "verdict") if value(record, "verdict") in VERDICTS else "unconfirmed"


def _new_record(kind, name, file, line):
    return {
        "kind": kind,          # one of KINDS
        "name": name,
        "id": "",              # the ID line's value: an assigned ID, a handle, or ''
        "file": file,
        "line": line,          # the "## Kind: name" line
        "end": line,           # the last line of the block
        "fields": {},          # {key: {"key": as written, "value": str, "line": n}}
        "empty": {},           # {key: line} for known keys written with no value
        "about": [],           # Question: the IDs and handles on its About line
        "examples": [],        # Requirement: [{"mark", "text", "line"}]
        "people": [],          # Work: [{"role", "name", "line"}]
        "approvals": [],       # Work: [{"name", "decision", "date", "version", "baseline", "words", "line"}]
        "approvals span": None,  # Work: (first, last) line of the ### Approvals section, which the version leaves out
        "published": [],       # Work: [{"face", "page", "version", "item", "date", "from", "link", "line"}]
        "published span": None,  # Work: (first, last) line of the ### Published section, which the version leaves out
        "stakeholders": [],    # Work: [{"text", "line"}]: `<name>: <their say>, <what they need>`
        "tolerances": [],      # Work: [{"text", "line"}]
        "delivery": [],        # Work: [{"text", "line"}]: the forecast's inputs (ADR 0031)
        "delivery span": None,  # Work: (first, last) line of the ### Delivery section, which the version leaves out
        "actuals": [],         # Work: [{"text", "line"}]: what has finished and started
        "actuals span": None,  # Work: (first, last) line of the ### Actuals section, which the version leaves out
        "destinations": [],    # Work: [{"text", "line"}]: where its pages go (ADR 0038)
        "destinations span": None,  # Work: (first, last) line of the ### Destinations section, which the version leaves out
        "linked documents": [],  # Work: [{"text", "line"}]: documents another team keeps
        "linked documents span": None,  # Work: (first, last) line of the ### Linked documents section, which the version leaves out
        "assumptions": [],     # Work: [{"text", "line"}]
        "out of scope": [],    # Work: [{"text", "line"}]
        "glossary": [],        # Work: [{"word", "meaning", "line"}]
        "left to engineering": [],  # Requirement: [{"text", "line"}]
        "flow steps": [],      # Feature: [{"text", "line"}]: names of steps in the feature's flows
        "flows": [],           # Feature: the IDs and handles on its Flow line
        "steps": [],           # Flow: [{"name", "line", "fields", "empty", "go to"}]
        "other": [],           # [{"line", "text"}]: lines kept but not understood
    }



_FENCE = re.compile(r"^(```|~~~)")
PLACEHOLDER = {
    "statement": "As a <who> I want <what> so that <why>",
    "source": "<who said it, and when>",
    "raised by": "<name>",
    "owner": "<name>",
    "behaviour": "<what happens, and to whom, in the business's own words>",
    "seen in": "<where it was seen: the document and page, or the file and lines>",
    "description": "<what happens in this step>",
    "intent": "<what a named person can do or see once this is built>",
}
HEADINGS = ("'## Work: <name>', '## Requirement: <name>', '## Question: <name>', '## Flow: <name>', "
            "'## Feature: <name>' or '## Observed: <name>'")


def _keep(rec, n, raw, reported=False):
    """Keep a line the parser does not use. `reported` means a finding already names it."""
    rec["other"].append({"line": n, "text": raw.rstrip("\r\n"), "reported": reported})


def _record_heading(line, file, n, records, problems):
    """A '## ' line: starts a record (returned), or is a finding and returns None."""
    m = _RECORD.match(line)
    if m and m.group(1).lower() in KINDS:
        rec = _new_record(m.group(1).lower(), m.group(2).strip(), file, n)
        records.append(rec)
        return rec
    problems.append(findings._problem(
        "not-read", {"file": file}, n, value=line,
        what="'%s' does not start a record, so it and the lines under it are not read." % line,
        how="If it is a record, change line %d to one of %s. If it is a note, delete the line or "
            "write it inside <!-- and -->." % (n, HEADINGS)))
    return None


def _sub_heading(rec, line, raw, n, problems):
    """A '### ' line inside a record. Returns (step or None, the section that now applies)."""
    m = _SUB.match(line)
    title = m.group(1).strip()
    sm = _STEP.match(title)
    if sm and rec["kind"] == "flow":
        step = {"name": sm.group(1).strip(), "line": n, "fields": {}, "empty": {}, "go to": []}
        rec["steps"].append(step)
        return step, "step"
    if LISTS.get(title.lower()) == rec["kind"]:
        if title.lower() in LEFT_OUT:
            rec[title.lower() + " span"] = [n, n]
        return None, title.lower()
    if _RECORD.match("## " + title) and title.split(":")[0].strip().lower() in KINDS:
        _keep(rec, n, raw, reported=True)
        problems.append(findings._problem(
            "not-read", rec, n, value=line,
            what="'%s' has three hashes, so it and the lines under it are read as part of this %s."
                 % (line, rec["kind"]),
            how="To start a record, change line %d to '## %s'." % (n, title)))
        return None, "hidden"
    _keep(rec, n, raw)
    return None, "unknown"


def _list_line(rec, section, line, n, raw, problems):
    """A line under '### Examples', '### People', '### Assumptions' or '### Out of scope'."""
    b = _BULLET.match(line)
    if not b and section == "actuals":  # a line that is not read must never be shown as a feature that has not started
        _keep(rec, n, raw, reported=True)
        problems.append(findings._problem("bad-value", rec, n, key="Actuals", value=line, allowed=[],
                                 why="A line of this list starts with '- ', so this one is not read.", write="- " + line))
        return
    if not b:
        _keep(rec, n, raw)
        return
    item = b.group(1).strip()
    if section == "glossary":
        word, colon, meaning = item.partition(":")
        if colon and word.strip() and meaning.strip():
            rec["glossary"].append({"word": word.strip(), "meaning": meaning.strip(), "line": n})
        else:
            _keep(rec, n, raw)
    elif section == "examples":
        k = _KEY.match(line)
        if k and k.group(1).lower() in MARKS and k.group(2).strip():
            rec["examples"].append({"mark": k.group(1).lower(), "text": k.group(2).strip(), "line": n})
        else:
            _keep(rec, n, raw, reported=True)
            problems.append(findings._problem(
                "bad-value", rec, n, key="Example", value=item, allowed=list(MARKS),
                why="An example says who gave it.",
                write="- said: <what the person gave> (or '- proposed: <text>' if you suggested it)"))
    elif section == "approvals":
        m = _APPROVAL.match(item)
        if m:
            rec["approvals"].append({"name": m.group("name").strip(), "decision": m.group("decision").lower(),
                                     "date": m.group("date"),
                                     "version": "" if m.group("its") else (m.group("version") or "").lower(),
                                     "baseline": m.group("baseline") or m.group("its") or "", "words": m.group("words") or "", "line": n})
        else:
            _keep(rec, n, raw)
    elif section == "published":
        m = _PUBLISHED.match(item)
        face = m.group("face").lower() if m else ""
        if m and _is_a_sending(" ".join(face.split()), m.group("page")):
            rec["published"].append({"face": " ".join(m.group("face").split()), "page": m.group("page") or "",
                                     "version": m.group("version") or "", "item": m.group("item") or "",
                                     "date": m.group("date"), "from": " ".join(m.group("from").split()), "link": m.group("link"),
                                     "line": n})
        else:
            _keep(rec, n, raw, reported=True)
            problems.append(findings._problem(
                "bad-value", rec, n, key="Published", value=item, allowed=[],
                why="A sending is written as the note gave it, with each value filled in from the tool's reply.",
                write=published_form()))
    elif section == "people":
        role, colon, who = item.partition(":")
        role, who = role.strip().strip("*").strip(), who.strip().strip("*").strip()
        if colon and role and who:
            rec["people"].append({"role": role, "name": who, "line": n})
        else:
            _keep(rec, n, raw)
    else:
        rec[section].append({"text": item, "line": n})


def _field_line(rec, step, section, line, n, raw, problems):
    """A '- Key: value' line of a record or of its current step."""
    k = _KEY.match(line)
    if not k:
        _keep(rec, n, raw)
        return
    key, val = " ".join(k.group(1).lower().split()), k.group(2).strip()
    target = step if section == "step" else rec
    if section == "step" and key == "go to":
        if val:
            w = _WHEN.match(val)
            step["go to"].append({"to": w.group(1) if w else val, "when": w.group(2).strip() if w else "",
                                  "text": val, "line": n})
        else:
            step["empty"]["go to"] = n
        return
    if key not in (STEP_FIELDS if section == "step" else FIELDS[rec["kind"]]):
        _keep(rec, n, raw)
        return
    if not val:
        target["empty"][key] = n
        return
    if key in target["fields"]:
        first = target["fields"][key]["line"]
        problems.append(findings._problem(
            "ambiguous", rec, n, key=label(key), lines=[first, n],
            what="'%s' is written twice, on lines %d and %d." % (label(key), first, n),
            one="keep line %d and delete line %d." % (first, n),
            two="keep line %d and delete line %d." % (n, first)))
        return
    target["fields"][key] = {"key": k.group(1), "value": val.lower() if key in FIXED else val, "line": n}


def _parse_file(file, lines, records, problems):
    rec = step = None
    section = None  # None: the record's own fields. Else a LISTS key, "step", "unknown" or "hidden".
    in_comment, comment_line = False, 0
    fence, fence_line = "", 0
    span = None  # the open ### Approvals section: the Work's list [first, last]

    for n, raw in enumerate(lines, 1):
        line = raw.strip().lstrip("\ufeff")
        if rec:
            rec["end"] = n
        if in_comment or (not fence and line.startswith("<!--")):
            if not in_comment:
                comment_line = n
            in_comment = "-->" not in line
            continue
        if fence or _FENCE.match(line):
            # Inside a code fence nothing starts a record. The lines are kept with their record.
            if not fence:
                fence, fence_line = line[:3], n
            elif line.startswith(fence):
                fence = ""
            if rec:
                _keep(rec, n, raw)
            continue
        if not line or _RULE.match(line):
            continue
        if span and (line.startswith("##") and not line.startswith("####")):
            span[1], span = n - 1, None
        if line == "##" or line.startswith("## "):
            if rec:
                rec["end"] = n - 1
            step, section = None, None
            rec = _record_heading(line, file, n, records, problems)
        elif rec is None:
            continue  # before the first record, or under a heading that is not a record
        elif _SUB.match(line):
            step, section = _sub_heading(rec, line, raw, n, problems)
            if section in LEFT_OUT:
                span = rec[section + " span"]
        elif section in ("unknown", "hidden"):
            _keep(rec, n, raw, reported=section == "hidden")
        elif section in LISTS:
            _list_line(rec, section, line, n, raw, problems)
        else:
            _field_line(rec, step, section, line, n, raw, problems)

    if span:
        span[1] = len(lines)
    if in_comment:
        problems.append(findings._problem(
            "not-read", rec or {"file": file}, comment_line,
            what="The comment that opens on line %d never closes, so nothing after it is read." % comment_line,
            how="Close it: add --> at the end of the line where the comment should stop."))
    if fence:
        problems.append(findings._problem(
            "not-read", rec or {"file": file}, fence_line,
            what="The code fence that opens on line %d never closes, so no record after it is read." % fence_line,
            how="Close it: add a line holding only %s where the fence should stop." % fence))


def _names(items):
    return ", ".join(items)


def _parts(text):
    """A value that lists names: split at commas, each part trimmed, empty parts dropped."""
    return [x.strip() for x in text.split(",") if x.strip()]


def feature_named(records, part):
    """The Feature record a part of a `Feature` line, a `Sliced from` line or a command names, or None (ADR 0024).
    By ID or handle, ignoring case; else by name, ignoring case and outer spaces, the one that is not
    withdrawn if there is one, else the withdrawn one. The one rule for naming a feature."""
    part = part.strip().lower()
    features = [r for r in records if r["kind"] == "feature"]
    for r in features:
        if r["id"] and r["id"].lower() == part:
            return r
    same = [r for r in features if r["name"].strip().lower() == part]
    return next((r for r in same if status_of(r) != "withdrawn"), same[0] if same else None)


def _parts_of(store, feature):
    """The Features sliced from this one: those whose `Sliced from` line names it."""
    return [x for x in store["records"] if x["kind"] == "feature" and x is not feature and _parts(value(x, "sliced from"))
            and feature_named(store["records"], _parts(value(x, "sliced from"))[0]) is feature]


def kept_original(store, feature):
    """True for a Feature that is not withdrawn and that another Feature, not withdrawn, names on `Sliced from` (ADR 0038): a
    sliced Feature left standing because work is logged against its tracker item. It is not counted as a Feature, has no
    brief, and its parts carry the requirements. The one definition."""
    return status_of(feature) != "withdrawn" and any(status_of(p) != "withdrawn" for p in _parts_of(store, feature))


def live_features(store):
    """The Features that are not withdrawn and not a kept original, in store order: what counts as a Feature."""
    return [r for r in store["records"] if r["kind"] == "feature" and status_of(r) != "withdrawn" and not kept_original(store, r)]


def left_out_of_features(req):
    """None, or the reason ('' when none is given) when the requirement's `Feature` line says it is deliberately in no
    feature: `- Feature: none`, or `- Feature: none (handled by the office by hand)` (ADR 0024)."""
    m = _NO_FEATURE.match(value(req, "feature").strip())
    return None if not m else (m.group(1) or "").strip()


def feature_parts(req):
    """The parts of a requirement's `Feature` line that each name a Feature: none when the line says `none`, and never
    the reserved word `all` (ADR 0044)."""
    return [] if left_out_of_features(req) is not None else [p for p in _parts(value(req, "feature")) if p.lower() != ALL]


def holds_for_all(req):
    """True when the requirement's `Feature` line says `all`: it holds for the whole work (ADR 0044). `all` may stand
    beside feature names; beside `none` it is not read."""
    return left_out_of_features(req) is None and any(p.lower() == ALL for p in _parts(value(req, "feature")))


def held_back(req):
    """True for a requirement held back from its feature (ADR 0046): it has a `Held back because` line. It keeps its
    `Feature` line and is still to deliver; no code reads the reason."""
    return bool(value(req, "held back because"))


def features_of(store, req):
    """The Features that count (not withdrawn, not a kept original) named on the requirement's `Feature` line, in the
    order written."""
    out = []
    for part in feature_parts(req):
        f = feature_named(store["records"], part)
        if f is not None and status_of(f) != "withdrawn" and not kept_original(store, f) and not any(f is x for x in out):
            out.append(f)
    return out


def grouping_of(store, req):
    """Where a requirement stands in the grouping into features (ADR 0044), the one definition `status` counts by:
    'feature' when its `Feature` line names a Feature that counts, or 'held' when it does and the requirement is held
    back from it (ADR 0046); else 'all' when the line says it holds for the whole
    work; else 'none' when the line says it is deliberately in no feature; else 'not yet'."""
    if features_of(store, req):
        return "held" if held_back(req) else "feature"
    if holds_for_all(req):
        return "all"
    return "none" if left_out_of_features(req) is not None else "not yet"


def to_deliver(store):
    """The requirements the work must deliver: confirmed, and not 'wont' (ADR 0024). The one definition;
    check, status and the ADRs use it. A baseline's 'in scope' is a different thing."""
    return [r for r in store["records"] if r["kind"] == "requirement" and status_of(r) == "confirmed"
            and value(r, "priority") != "wont"]


def belongs_to(store, feature):
    """What belongs to a Feature (ADR 0045), the one definition: the brief, its trace, `status` and the filing of
    records by feature all ask here. A dict of lists, each in store order:

      requirements  those whose `Feature` line names it, withdrawn ones too
      flows         those its `Flow` line names
      questions     those whose `About` names the Feature, one of those requirements that is not withdrawn, or one of
                    those flows
      observed      the Observed records whose `About` does the same

    A question about the Work, or about nothing, belongs to the whole work and to no Feature (whole_work_questions)."""
    recs = store["records"]
    reqs = [r for r in recs if r["kind"] == "requirement" and any(feature_named(recs, p) is feature for p in feature_parts(r))]
    by = {}
    for r in recs:
        if r["id"]:
            by.setdefault(r["id"].lower(), r)
    flows = [by[x.lower()] for x in feature["flows"] if x.lower() in by and by[x.lower()]["kind"] == "flow"]
    mine = {r["id"].lower() for r in [feature] + [r for r in reqs if status_of(r) != "withdrawn"] + flows if r["id"]}
    about = lambda kind: [r for r in recs if r["kind"] == kind and {a.lower() for a in r["about"]} & mine]
    return {"requirements": reqs, "flows": flows, "questions": about("question"), "observed": about("observed")}


def whole_work_questions(store):
    """The Questions that belong to the whole work (ADR 0045): about the Work alone, or about nothing."""
    work = {r["id"].lower() for r in store["records"] if r["kind"] == "work" and r["id"]}
    return [q for q in store["records"] if q["kind"] == "question" and {a.lower() for a in q["about"]} <= work]
