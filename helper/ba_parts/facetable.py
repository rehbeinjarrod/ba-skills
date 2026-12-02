"""Faces: what a brief is made of, and how a template and the records make its skeleton (ADR 0018, 0022).

Owns the face descriptors (FACES), the template reader (_expand) and build_face. A face is data: its name, template,
output file, the record it is built for, its lints and the jobs, blocks and values its template may use. A new
face is a new descriptor. Must not know: where a brief is written, how it is checked, or which command makes it.
"""

USES = ("baseline", "blocks", "check", "findings", "forecast", "outbox", "recordstore")

import re

from . import baseline, blocks, check, findings, forecast, outbox, recordstore

JOBS = ("ask", "change", "scope", "rules", "flow", "open", "wait", "approve", "trace")
BLOCKS = ("people", "assumptions", "out of scope", "requirements", "requirement cards", "flow",
          "flow with steps", "questions", "counts", "approval", "changes", "trace")
# The handover brief (ADR 0022, 0035): twelve jobs, fourteen block kinds of its own beside `people` and `out of scope`.
HANDOVER_JOBS = ("version", "intent", "words", "actors", "rules", "examples", "flow", "scope", "open", "yours", "ask", "trace")
HANDOVER_BLOCKS = ("version", "glossary", "actors", "feature requirements", "measures", "examples", "feature flow",
                   "decisions", "other features", "plain assumptions", "whole work", "held back", "feature questions", "left to engineering",
                   "feature trace", "observed", "people", "out of scope", "still open")
# A job a template may do and need not (ADR 0062, 0068): the shipped handover brief no longer does `actors` or `ask`, and a
# house's own template that still does is read as before. Adoption asks for every other job.
HANDOVER_OPTIONAL = ("actors", "ask")
# The blocks that slicing a Feature could make smaller: its own requirements, measures, examples, flow and what was left
# to the engineers. The size finding counts these and nothing else (ADR 0045).
HANDOVER_OWN = ("feature requirements", "measures", "examples", "feature flow", "left to engineering")
# The feature summary (ADR 0048): a house's own thin document for the business going into build. Four jobs, and the
# handover brief's blocks. No template for it is shipped: a house that has none has no such document.
SUMMARY_JOBS = ("summary", "rules", "scope", "open")
# The Scope brief (ADR 0029): nine jobs, five block kinds of its own beside six the sign-off brief has.
SCOPE_JOBS = ("goal", "needs", "features", "scope", "people", "limits", "open", "agree", "trace")
SCOPE_NEW = ("top requirements", "features", "feature map", "stakeholders", "tolerances")
SCOPE_BLOCKS = ("people", "assumptions", "out of scope", "questions", "counts", "trace") + SCOPE_NEW
# The Delivery plan (ADR 0031): six jobs, five block kinds of its own beside `questions` and `assumptions`.
DELIVERY_JOBS = ("answer", "features", "timeline", "basis", "risk", "trace")
DELIVERY_NEW = ("forecast summary", "forecast", "timeline", "delivery basis", "feature items")
DELIVERY_BLOCKS = ("questions", "assumptions") + DELIVERY_NEW
WORK_VALUES = ("name", "goal", "tracker")
FEATURE_VALUES = ("name", "intent", "tracker")
# A brief that is more than a quarter over its aim of 3,000 tokens (four characters to a token) is too large to hand over.
HANDOVER_MAX_CHARS = 15000

def _delivery_needs(store):
    """None when the Delivery plan can be made, else the sentence that says why not and which line to add (ADR 0031)."""
    fc = forecast.forecast_for(store)
    if fc["ok"]:
        return None
    if not any(r["kind"] == "feature" and recordstore.status_of(r) != "withdrawn" for r in store["records"]):
        return ("a forecast counts Features, and there is no Feature record that is not withdrawn, so nothing was written. "
                "Fix: write one (see the shape: %s --shape feature), or slice the requirements, then run: %s bundle delivery%s"
                % (findings.CHECK, findings.BA, findings.FOLDER))
    said = {i["key"]: i for i in fc["issues"] if i["section"] == "delivery"}
    why = []
    for key, form in (("Start", forecast.START_FORM), ("Velocity", forecast.VELOCITY_FORM)):
        if form not in fc["needs"]:
            continue
        why.append("Line %d says '%s', which it cannot read. Change it to: %s" % (said[key]["line"], said[key]["value"], form)
                   if key in said else "There is no '%s' line under '### Delivery' on the Work. Add under it: %s" % (key, form))
    return "the forecast cannot be worked out, so nothing was written. %s Then run: %s bundle delivery%s" % (" ".join(why), findings.BA, findings.FOLDER)


# The faces ba makes (ADR 0027, 0063). A face is data, and one entry here is the whole of a new brief: bundle, check,
# status, the list of operations, the page for people, the note that sends it and the lines that read a sending back
# all go through it and never ask which face it is. A face that needs blocks of its own has a class of them in
# blocks.py; that is the only other place a brief is written down, apart from its template.
#
# _face(name, title, word, sentence, who, brief, jobs, blocks, each, ...) gives each of these, and what a key left out
# is given is in _FACE_DEFAULTS:
#
#   name           what `ba bundle <name>` is given; title, what a person calls it; word, the row of the word list that
#                  names it (the title of the page it is sent as)
#   sentence       what the row of OPERATIONS for it says; who, whom it is for ("for the approvers"), as the lists of
#                  briefs say it
#   brief          the class in blocks.py that builds its blocks
#   each           (the key `for`) the kind of record it is made for ("feature"), or None when it is made for the whole work; a brief made
#                  for the whole work is sent as a page and one made for a Feature as an item
#   usage          the command as a person types it, after `python3 ba.py`, and target, what follows it to name the
#                  record it is made for (a folder may follow that)
#   file           where it is written in the workspace; {id} is the ID of the record it is made for
#   on_disk        matches the file names in faces/ that are this face; group 1 is the ID when it is made for a record
#   template       the template's file name; with `forms`, a named form is signoff-<form>.md and this is the default
#   templates      matches the file names of its templates in templates/; gloss, what adoption says beside the name
#                  when it lists the templates ba reads (the name itself when it says nothing)
#   forms          True when a template may be chosen by form (--form, the Work's Sign-off form line)
#   jobs, blocks   the {job: ...} and {block: ...} words its template may use
#   values         what a template may carry: {"work": names, "feature": names} for {work: ...} and {feature: ...}
#   lints          names of the extra checks `check` makes on it, from LINTS in facecheck.py
#   needs          a function from a store to None, or the sentence that says why the face cannot be made (it is then not
#                  written and bundle exits 2); with `baselines` False, it is made from the working records only
#   apart          the block kinds built from a section the records version leaves out, so a change there does not change
#                  the version: a brief that differs only inside them is behind, and `check` says to make it again, in the
#                  words of `behind`: (what is behind, what to do, with %s for the command); `older_than`, how status
#                  names what such a brief is behind
#   max_chars      the size past which it is too large to hand over, or None
#   ids_why        what check says when a passage names a record by its ID
#   form_hint      what check adds when the brief has no stamp; no_template, no_template_fix and
#                  missing_template_fix word the findings about a template that is not there
#   listed         False when the lists of briefs a person is told of leave it out (a house's own second document)
#   labelled       True when the note that sends it gives the release as a label (ADR 0052)
_TRACE_IDS = "Record IDs belong in the trace table at the end and nowhere else."
_TABLE_IDS = "Record IDs belong in the tables ba makes from the records. A passage names a record by its name."
_FACE_DEFAULTS = {
    "apart": (), "needs": None, "baselines": True, "for": None, "forms": False, "lints": (), "max_chars": None,
    "form_hint": "", "listed": True, "labelled": True, "gloss": "", "older_than": "the records",
    "no_template": "there is no template '{name}' in the house or the shipped house.",
    "no_template_fix": "add it to the house's templates/ folder.",
    "missing_template_fix": "Add a template with that name to the house's templates/ folder, or make the brief "
                            "again with the shipped house: {again}",
}


def _face(name, title, word, sentence, who, brief, jobs, blocks, each=None, **more):
    """A face: what is given, over what a face is given when it says nothing (_FACE_DEFAULTS)."""
    face = dict(_FACE_DEFAULTS, name=name, title=title, word=word, sentence=sentence, who=who, brief=brief, jobs=jobs,
                blocks=blocks, **more)
    face["for"] = each
    face.setdefault("usage", "bundle " + name)
    face.setdefault("target", " <%s>" % each if each else "")
    face.setdefault("file", "faces/%s%s.md" % (name, "-{id}" if each else ""))
    face.setdefault("on_disk", re.compile(r"^%s%s\.md$" % (re.escape(name), "-(.+)" if each else "")))
    face.setdefault("template", name + ".md")
    face.setdefault("templates", re.compile(r"^%s\.md$" % re.escape(name)))
    face.setdefault("values", {"work": WORK_VALUES, "feature": FEATURE_VALUES} if each else {"work": WORK_VALUES})
    face.setdefault("ids_why", _TABLE_IDS if each else _TRACE_IDS)
    return face


FACES = {f["name"]: f for f in (
    _face("signoff", "sign-off brief", "Sign-off brief", "Make the sign-off brief, for the approvers, from the records.",
          "for the approvers", blocks._Brief, JOBS, BLOCKS, template="signoff-moscow.md", templates=re.compile(r"^signoff(-.+)?\.md$"),
          forms=True, gloss="signoff.md, signoff-<form>.md",
          form_hint=" The form is the Work's 'Sign-off form' line, else moscow; add --form <name> for another.",
          no_template="There is no template '{name}' in the house or the shipped templates. The forms there are: {forms}.",
          no_template_fix="run it with --form <one of those>{line}",
          missing_template_fix="Run: {bundle} --form <one of: {forms}>   It makes the brief again, carries the passages "
                               "you wrote into it, and keeps a copy of this one in backup/."),
    _face("handover", "handover brief", "Handover brief", "Make the handover brief for one feature, for the engineers.",
          "for the engineers", blocks._HandoverBrief, HANDOVER_JOBS, HANDOVER_BLOCKS, each="feature",
          gloss="handover.md (the engineers' brief for a feature)", apart=("whole work",), lints=("size",),
          max_chars=HANDOVER_MAX_CHARS, own=HANDOVER_OWN, optional=HANDOVER_OPTIONAL,
          behind=("Where this brief says the whole work's requirements can be read is behind the Work's '### Published', or was changed by hand",
                  "That line is ba's to write, from what was last sent; do not edit it in the brief. Run: %s   It writes the line "
                  "again and carries the passages you wrote into it.")),
    _face("summary", "feature summary", "Feature summary",
          "Make the feature summary for one feature, from the house's own template for it.",
          "for the business", blocks._HandoverBrief, SUMMARY_JOBS, HANDOVER_BLOCKS, each="feature",
          gloss="summary.md (the feature summary for the business)", apart=("whole work",), listed=False, labelled=False,
          # A section of a house's thin document with nothing to show keeps its heading and says so (ADR 0048): the house's
          # headings are always the same. Take this line out and an empty section is left out, as in every other face.
          keep_empty=True,
          behind=("Where this summary says the whole work's requirements can be read is behind the Work's '### Published', or was changed by hand",
                  "That line is ba's to write, from what was last sent; do not edit it in the summary. Run: %s   It writes the line "
                  "again and carries the passages you wrote into it."),
          no_template="there is no template '{name}' in the house, and none is shipped: the feature summary is a house's own "
                      "document, for the business going into build.",
          no_template_fix="run the adopt-house skill with the document your organisation uses for it, which adds templates/summary.md "
                          "to the house. The engineers' brief needs none: {ba} bundle handover <feature>",
          missing_template_fix="Add a template with that name to the house's templates/ folder: the adopt-house skill drafts one "
                               "from the document your organisation uses."),
    _face("scope", "scope brief", "Scope brief", "Make the Scope brief, for the business owner, from the records.",
          "for the business owner", blocks._ScopeBrief, SCOPE_JOBS, SCOPE_BLOCKS),
    _face("delivery", "delivery plan", "Delivery plan", "Make the Delivery plan, the forecast as dates for each feature.",
          "for the forecast", blocks._DeliveryBrief, DELIVERY_JOBS, DELIVERY_BLOCKS, needs=_delivery_needs, baselines=False,
          apart=("forecast summary", "forecast", "timeline", "delivery basis", "feature items"), lints=("dates",),
          older_than="the Delivery and Actuals sections",
          behind=("The forecast in this delivery plan is behind the Work's '### Delivery' and '### Actuals', or was changed by hand",
                  "The forecast is ba's to write, from those two sections; do not edit it in the brief. Run: %s   It writes the "
                  "forecast again and carries the passage you wrote into it. Read the passage again against the new dates.")),
)}


def faces_in_order():
    """Every face as a person is told of them: the briefs of the whole work first, then those made for a Feature, each
    in the order of FACES. (The order of FACES is the order `check` and adoption go through them, and is not changed.)"""
    return sorted(FACES.values(), key=lambda f: f["for"] is not None)


def listed_faces():
    """The faces a person is told of when the briefs are listed: those that are `listed`, in the order faces_in_order gives."""
    return [f for f in faces_in_order() if f["listed"]]


def face_file(face, record=None):
    """Where a face is written in the workspace, relative to it."""
    return face["file"].format(id=record["id"] if record is not None else "")


def shown_values(record, names):
    """The values a template may carry from a record, made safe to put in a brief."""
    return {k: blocks._esc(record["name"] if k == "name" else recordstore.value(record, k)) for k in names}


_DIRECTIVE = re.compile(r"^\{(job|omit|block):\s*(.*?)\s*\}$")
_SLOT = re.compile(r"^>\s*\{slot:\s*up to (\d+) words,\s*from (.+?)\s*\}$")
_WORK_REF = re.compile(r"\{work:\s*(\w+)\s*\}")
_LABEL_REF = re.compile(r"\{([^{}:]+)\}")
# How far over a slot's stated figure a passage may run before check says so (ADR 0018): a quarter.
# The writer is a language model, which cannot count words exactly; the figure in the slot is its target.
SLOT_OVER = (5, 4)
# Both at once, so a brace inside a value carried from the Work is never read as a label.
_FEATURE_REF = re.compile(r"\{feature:\s*(\w+)\s*\}")
_REF = re.compile(_WORK_REF.pattern + "|" + _FEATURE_REF.pattern + "|" + _LABEL_REF.pattern)
# A brief names what it was made from: the working records' version, or a baseline and the version it froze.
_STAMP = re.compile(r"^Made from (?:records version (?P<v>[0-9a-f]{8})|baseline (?P<b>\S+) \(records version (?P<bv>[0-9a-f]{8})\)), "
                    r"template (?P<t>.+?), (?P<n>\d+) findings?\.(?: Waived at freezing: (?P<w>.*))?$")
_ID_IN_TEXT = re.compile(r"\b(?:W|R|Q|F|FE|OB)-\d+\b")


def _expand(brief, face, record, words, template, here):
    """Read the template line by line. Returns (items, slots, sections, problems, omitted).

    items     [(text, where it came from)]: the face before it is tidied. Where from is a slot number,
              or "fixed" (the template's own text), "work" (a line with a value from the Work), "block" or
              "approval" (the approval block, which changes when an approval is recorded)
    slots     [{section, cap, header}]
    sections  [{line, heading, job}]: the '## ' sections, in order
    omitted   {job: (the reason, '' when none is given; its line; the text of the directive)}: the jobs left out

    A section with a block and nothing to show in any of them, and no slot, is left out, heading included
    (ADR 0018). Trace and approval are never empty.
    """
    problems, items, slots, sections, depth, i, omitted = [], [], [], [], 1, 0, {}
    brief.sizes = {}  # {block kind: the characters it put into the face}, for the size lint (ADR 0045)
    work = shown_values(brief.work, face["values"]["work"])
    feature = shown_values(record, face["values"][face["for"]]) if record is not None else None
    feature_names = face["values"].get("feature")
    tpl = re.sub(r"<!--.*?-->", lambda m: "\n" * m.group(0).count("\n"), template, flags=re.S).split("\n")

    def bad(n, key, val, allowed, write, why=None):
        problems.append(findings._problem("bad-value", here, n, key=key, value=val, allowed=list(allowed),
                                 why=why or "It takes one of: %s." % ", ".join(allowed), write=write))

    while i < len(tpl):
        n, raw = i + 1, tpl[i].rstrip()
        line = raw.strip()
        i += 1
        d = _DIRECTIVE.match(line)
        if d:
            kind, arg = d.group(1), d.group(2)
            if kind == "job":
                if arg not in face["jobs"]:
                    bad(n, "job", arg, face["jobs"], "{job: <one of %s>}" % ", ".join(face["jobs"]))
                if sections:
                    sections[-1]["job"] = arg
            elif kind == "omit":
                tag, _, rest = arg.partition(",")
                tag, because = tag.strip(), re.match(r"^because\s+(\S.*)$", rest.strip())
                omitted.setdefault(tag, (because.group(1) if because else "", n, arg))
                if tag not in face["jobs"]:
                    bad(n, "job", tag, face["jobs"], "{omit: <one of %s>, because <reason>}" % ", ".join(face["jobs"]))
            elif arg.lower() not in face["blocks"]:
                bad(n, "block", arg, face["blocks"], "{block: <one of %s>}" % ", ".join(face["blocks"]))
            else:
                shown = brief.block(arg.lower(), depth)
                brief.sizes[arg.lower()] = brief.sizes.get(arg.lower(), 0) + sum(len(t) + 1 for t in shown)
                if sections:
                    sections[-1]["kinds"].append(arg.lower())
                tag = "approval" if arg.lower() == "approval" else "apart" if arg.lower() in face["apart"] else "block"
                items += [("", "block")] + [(t, tag) for t in shown] + [("", "block")]
                if sections:
                    sections[-1]["blocks"] += 1
                    sections[-1]["shown"] += 1 if shown else 0
            continue
        if line.startswith("> {slot:"):
            slots.append({"section": sections[-1] if sections else {"job": None, "heading": ""}, "cap": None,
                          "header": line, "line": n})
            m = _SLOT.match(line)
            if m:
                slots[-1]["cap"] = int(m.group(1))
            else:
                problems.append(findings._problem(
                    "bad-value", here, n, key="Slot", value=line, allowed=[],
                    why="A slot says how many words it takes and what it draws on.",
                    write="> {slot: up to <number> words, from <the records it draws on>}"))
            items.append((raw, len(slots) - 1))
            if sections:
                sections[-1]["slots"] += 1
            while i < len(tpl) and tpl[i].lstrip().startswith(">"):
                items.append((tpl[i].rstrip(), len(slots) - 1))
                i += 1
            slots[-1]["last"] = i
            continue
        if not raw.startswith("> "):
            keys = [k.lower() for k in _WORK_REF.findall(raw)]
            fkeys = [k.lower() for k in _FEATURE_REF.findall(raw)]
            for key in keys:
                if key not in face["values"]["work"]:
                    bad(n, "work", key, face["values"]["work"], "{work: <one of %s>}" % ", ".join(face["values"]["work"]))
            for key in fkeys:
                if feature_names is None:
                    bad(n, "feature", key, (), "the line without {feature: %s}" % key,
                        why="A {feature: ...} value belongs to the handover brief, which is made for one Feature.")
                elif key not in feature_names:
                    bad(n, "feature", key, feature_names, "{feature: <one of %s>}" % ", ".join(feature_names))
            if any(key in work and not work[key] for key in keys) or \
                    any(feature and key in feature and not feature[key] for key in fkeys):
                continue  # a line about a value the Work or the Feature does not have is left out
            origin = "work" if keys or fkeys else "fixed"
            raw = _REF.sub(lambda m: work.get(m.group(1).lower(), "") if m.group(1)
                           else (feature or {}).get(m.group(2).lower(), "") if m.group(2) else words.get(m.group(3)), raw)
            h = re.match(r"^(#+) ", raw)
            if h:
                depth = len(h.group(1))
                if depth == 2:
                    sections.append({"line": n, "heading": raw.strip(), "job": None, "start": len(items),
                                     "blocks": 0, "shown": 0, "slots": 0, "kinds": []})
        else:
            origin = "fixed"
        items.append((raw.rstrip(), origin))
    for k in range(len(sections) - 1, -1, -1):  # from the back, so the positions of the others hold
        sec = sections[k]
        if sec["blocks"] and not sec["shown"] and not sec["slots"]:
            end = sections[k + 1]["start"] if k + 1 < len(sections) else len(items)
            if face.get("keep_empty"):
                items[end:end] = [("", "block"), (words.get("None recorded") + ".", "block"), ("", "block")]
            else:
                del items[sec["start"]:end]
    _slot_neighbours(items, slots, here, problems)
    return items, slots, sections, problems, omitted


def _slot_neighbours(items, slots, here, problems):
    """A filled passage is found again between the fixed lines either side of its slot (ADR 0018). So straight
    before a slot is a line of fixed text (a line holding a value from the Work or the Feature may sit between),
    and straight after it is a line of fixed text; never a block or another slot (ADR 0022)."""
    for idx, slot in enumerate(slots):
        at = [k for k, (_, tag) in enumerate(items) if tag == idx]
        if not at:
            continue
        before = next(((x, tag) for x, tag in reversed(items[:at[0]]) if x.strip() and tag != "work"), None)
        after = next(((x, tag) for x, tag in items[at[-1] + 1:] if x.strip()), None)
        for where, found, line in (("before", before, slot["line"]), ("after", after, slot.get("last", slot["line"]))):
            if found is not None and found[1] != "fixed":
                problems.append(findings._problem(
                    "missing", here, line, what="line of fixed text straight %s the slot under '%s', so a passage written "
                    "there cannot be found again when the brief is made again" % (where, slot["section"]["heading"] or "the top"),
                    key="line", at="%s line %d" % ("after" if where == "after" else "before", line),
                    add="a line of plain text that holds no value and no block, for example 'As the business recorded it:'"))


def _tidy(items, stamp):
    """The items and the stamp as lines: trailing spaces gone, blank runs squeezed, no blank at either end.
    Returns [(text, where it came from)]."""
    out = []
    for text, tag in items + [("", "fixed"), ("---", "fixed"), ("", "fixed"), (stamp, "stamp")]:
        text = text.rstrip()
        if text == "" and (not out or out[-1][0] == ""):
            continue
        out.append((text, tag))
    while out and out[-1][0] == "":
        out.pop()
    return out


def _place_slots(out, slots):
    """Fill in where each slot is in the tidied lines, and cut the fixed pieces between them.
    Returns (lines, pieces, where each line came from)."""
    lines = [t for t, _ in out]
    pieces, pos = [], 0
    for idx, slot in enumerate(slots):
        at = [k for k, (_, tag) in enumerate(out) if tag == idx]
        slot["start"], slot["end"], slot["job"], slot["heading"] = at[0], at[-1] + 1, slot["section"]["job"], \
            slot["section"]["heading"]
        del slot["section"]
        pieces.append(lines[pos:slot["start"]])
        pos = slot["end"]
    pieces.append(lines[pos:])
    return lines, pieces, [tag for _, tag in out]


def build_face(store, template, template_file, words, where=None, feature=None, face="signoff", house=None):
    """The skeleton of a face. Returns a dict:

    text      the face, ready to write
    lines     the same, without line endings
    slots     [{job, heading, cap, header, start, end}]: where each slot is in `lines` (0-based, end exclusive)
    pieces    the fixed text between the slots, one list of lines each (blank lines included)
    kinds     where each line of `lines` came from: a slot number, "fixed", "work", "block", "approval", "apart" or "stamp"
    trace     the heading line of the section whose job is trace, or ''
    problems  findings about the template or the word list, each stating its fix
    pictures  {a diagram's source lines: (what it is of, its SVG)}, for each diagram drawn while building (ADR 0067)
    coverage  {done: the jobs some section does, omitted: {job: (reason, line, text)}, first: the line of the first
              section, carries: {job: {kinds: its block kinds, slots: how many slots}}}; `check --adopt` judges it, a
              face never does (ADR 0018)
    `template_file` is the template's name as the stamp gives it; `where` is the path shown in findings.
    `feature` is the record the face is made for, if any; `face` its descriptor, or its name (a face is found by
    its name: ADR 0029).
    The face is always the form that is sent (ADR 0026, one text): the diagram label, the steps in words, " / "
    between the values in a cell. With a `house`: its brand lines (logo or name and header first, footer above the
    rule and stamp so the stamp stays last) and its `Process map style` and `Timeline style` lines in that diagram's source.
    """
    where = where or template_file
    here = {"file": where}
    face = FACES[face] if isinstance(face, str) else face
    brief = face["brief"](store, words, feature)
    top, foot = [], []
    if house is not None:
        brief.flow_styles, brief.time_styles = (tuple(outbox._diagram_styles(house, n)) for n in ("Process map style", "Timeline style"))
        top, foot = outbox._brand_lines(house)
    items, slots, sections, problems, omitted = _expand(brief, face, feature, words, template, here)
    for s in sections:
        if s["job"] is None:
            problems.append(findings._problem(
                "missing", here, s["line"], what="job line under the heading '%s'" % s["heading"], key="job",
                at="after line %d" % s["line"], add="{job: <one of %s>}" % ", ".join(face["jobs"])))
    for w in words.missing:
        problems.append(findings._problem(
            "missing", {"file": words.file or "words.md"}, words.last_line, what="row for the word '%s' in the word list. "
            "The brief shows the word as written" % w, key=w,
            at="after line %d" % words.last_line, add="| %s | <what readers should see> |  |" % w))
    base = store.get("baseline")
    count = base["findings"] if base else len([p for p in check._findings(store) if p["level"] == "finding"])
    stamp = ("Made from baseline %s (records version %s), template %s, %d findings.%s" % (
        base["name"], base["version"], template_file, count, " Waived at freezing: " + base["waiver"] if base["waiver"] else "")
        if base else "Made from records version %s, template %s, %d findings." % (baseline.version_of(store), template_file, count))
    items = [(t, "fixed") for t in top] + items + [(t, "fixed") for t in foot]
    lines, pieces, kinds = _place_slots(_tidy(items, stamp), slots)
    trace = next((s["heading"] for s in sections if s["job"] == "trace"), "")
    at = next((k for k, tag in enumerate(kinds) if tag in ("approval", "apart")), 0)
    heading = next((t for t in reversed(lines[:at]) if t.startswith("#")), "")
    return {"text": "\n".join(lines) + "\n", "lines": lines, "slots": slots, "pieces": pieces, "kinds": kinds, "trace": trace,
            "approval heading": heading,
            "coverage": {"done": [j for j in face["jobs"] if any(x["job"] == j for x in sections)], "omitted": omitted,
                         "carries": {j: {"kinds": [k for x in sections if x["job"] == j for k in x["kinds"]],
                                         "slots": sum(x["slots"] for x in sections if x["job"] == j),
                                         "line": next((x["line"] for x in sections if x["job"] == j), 1)} for j in face["jobs"]},
                         "first": sections[0]["line"] if sections else 1},
            "problems": problems, "version": baseline.version_of(store), "count": count, "stamp": stamp, "sizes": dict(brief.sizes),
            "pictures": dict(brief.pictures)}


def _texts(lines):
    """[(line number, text)] for the lines that are not blank, trailing spaces gone."""
    return [(n, t.rstrip()) for n, t in enumerate(lines, 1) if t.strip()]
