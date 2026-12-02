"""Baseline: the records version, fingerprints, and the `baseline` verb (ADR 0013).

Owns version_of, the canonical form of a record, baselines/ on disk, and what changed since one. Must not know:
how a brief is laid out. A brief asks this module for a baseline's store and version, nothing more.
"""

USES = ("check", "findings", "fix", "outbox", "recordstore", "status", "validate", "workspace")

import hashlib
import os
import re
import sys
import time

from . import check, findings, fix, outbox, recordstore, status, validate, workspace

# Lines that say where or when, not what is true: left out of the records version, of a baseline's copy
# and of its fingerprints (ADRs 0011, 0013, 0033, 0038). A brief made from a baseline shows them as they are now. Who owes an
# answer, when it was raised and when it was asked are not what was signed off.
# A requirement held back from its feature is grouping with a reason (ADR 0046): what was signed off is the deliverable.
LIVES_AT = {"work": ("tracker", "home"), "feature": ("tracker", "business item"), "question": ("raised", "asked", "owner"),
            "requirement": ("held back because", "held back by")}


def version_of(store, legacy=False):
    """The first 8 hex characters of the SHA-256 of the record files' bytes in store order, CRLF read as LF,
    leaving out what does not say what was agreed (ADR 0011, "What the records version leaves out", is the one list):
    the Work's sections in LEFT_OUT, so recording an approval or a sending, or reading actuals, does not make a brief
    stale; the lines that say where a thing lives or who owes what (LIVES_AT); the Work's lines about how its briefs
    look (PRESENTATION), so naming a form or a house after a yes does not unsettle it; and every Observed record: what
    the present system does is evidence, and no approver signs it off (ADR 0038).
    A store read from a baseline has the version the baseline froze, not a hash of its own copy."""
    if store.get("baseline"):
        return store["baseline"]["version"]
    skip = {}  # {file: {line numbers the version leaves out}}: the ### Approvals section and the LIVES_AT lines (ADR 0011)
    for r in store["records"]:
        if r["kind"] == "observed":
            gap = r["line"]  # the blank lines above it too, so a new Observed record adds nothing to the file's bytes
            while gap > 1 and not store["files"][r["file"]][gap - 2].strip():
                gap -= 1
            skip.setdefault(r["file"], set()).update(range(gap, r["end"] + 1))
        for span in (r[k + " span"] for k in recordstore.LEFT_OUT):
            if span:
                skip.setdefault(r["file"], set()).update(range(span[0], span[1] + 1))
        for key in LIVES_AT.get(r["kind"], ()) + (PRESENTATION if r["kind"] == "work" else ()):
            if key in r["fields"]:
                skip.setdefault(r["file"], set()).add(r["fields"][key]["line"])
    if legacy:  # as releases up to 0.3.0 took it: the bytes of the one file, in the order it is written
        data = "".join("".join(t for n, t in enumerate(lines, 1) if n not in skip.get(file, ()))
                       for file, lines in store["files"].items()).replace("\r\n", "\n")
    else:
        data = _records_text(store, skip)
    return hashlib.sha256(data.encode("utf-8")).hexdigest()[:8]


def _version_order(records):
    """The order the records version is taken in (ADR 0049): each kind in turn, each by the number of its ID, a record
    with no number after those in its reading order. It does not depend on which file a record is in or where."""
    def key(item):
        i, r = item
        m = recordstore._ASSIGNED.match(r["id"] or "")
        return (r["kind"] != "work", recordstore.KINDS.index(r["kind"]), 0 if m else 1, int(r["id"].split("-")[1]) if m else 0, i)
    return [r for _, r in sorted(enumerate(records), key=key)]


def _records_text(store, skip):
    """What the records version is taken of (ADR 0049): what comes before the first record of work.md, then each record's
    own lines in `_version_order`, one blank line between two records. So filing a record in another file, or moving it
    within one, leaves the version alone. For a work.md written in that order with one blank line between records it is
    the text of the file, so such a Work has the version earlier releases gave it."""
    first = next(iter(store["files"]), None)
    if first is None:
        return ""
    top = min([r["line"] for r in store["records"] if r["file"] == first] or [len(store["files"][first]) + 1])
    out = "".join(t for n, t in enumerate(store["files"][first][:top - 1], 1) if n not in skip.get(first, ()))
    blocks = []
    for r in _version_order(store["records"]):
        lines = [t for n, t in enumerate(store["files"][r["file"]][r["line"] - 1:r["end"]], r["line"]) if n not in skip.get(r["file"], ())]
        if "".join(lines).strip():
            blocks.append("".join(lines).replace("\r\n", "\n").rstrip("\n"))
    return out.replace("\r\n", "\n") + "\n\n".join(blocks) + "\n"


def earlier_version(store):
    """The records version as releases up to 0.3.0 reckoned it, when that differs from today's and can still be told: a
    Work in one file whose records are not in the order of their kinds and IDs. Else ''. A brief, an approval or a sending
    that cites it cites these records (`same_version`); nothing in them changed."""
    if store.get("baseline") or len(store["files"]) != 1:
        return ""
    old = version_of(store, legacy=True)
    return old if old != version_of(store) else ""


def same_version(store, cited):
    """True when a records version someone cited is the version of these records, by today's reckoning or the earlier one."""
    cited = (cited or "").lower()
    return bool(cited) and cited in (version_of(store), earlier_version(store))


# ---------------------------------------------------------------------------
# Baselines (ADR 0013): a frozen copy of the records as approved, and what a brief or an approval cites.
# ---------------------------------------------------------------------------

BASELINES = "baselines"
_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
# Lines on the Work about where it lives, how its briefs look and which format it is in (ADR 0064), not about what was agreed.
PRESENTATION = ("house", "home", "sign-off form", "format")


def _today():
    """The date as a baseline records it. SOURCE_DATE_EPOCH, when set, fixes it, so golden files hold still."""
    epoch = os.environ.get("SOURCE_DATE_EPOCH")
    return time.strftime("%Y-%m-%d", time.gmtime(int(epoch)) if epoch and epoch.isdigit() else time.localtime())


def _plain(text):
    return " ".join(text.split())


def _canonical(rec):
    """A record as a baseline keeps it: one fixed form whatever the line endings, blank lines, bullets, key case,
    field order or spacing it was typed with. Only what ba reads is kept; unread lines and the Work's
    approvals (which are answers to a baseline, not part of it) are left out."""
    out = ["## %s: %s" % (recordstore.label(rec["kind"]), _plain(rec["name"])), ""]
    for key in recordstore.FIELDS[rec["kind"]]:
        if key in rec["fields"] and not (rec["kind"] == "work" and key in PRESENTATION) \
                and key not in LIVES_AT.get(rec["kind"], ()):
            out.append("- %s: %s" % (recordstore.label(key), _plain(rec["fields"][key]["value"])))
    lists = (("Examples", ["- %s: %s" % (e["mark"], _plain(e["text"])) for e in rec["examples"]]),
             ("People", ["- %s: %s" % (_plain(x["role"]), _plain(x["name"])) for x in rec["people"]]),
             ("Assumptions", ["- " + _plain(x["text"]) for x in rec["assumptions"]]),
             ("Out of scope", ["- " + _plain(x["text"]) for x in rec["out of scope"]]),
             ("Stakeholders", ["- " + _plain(x["text"]) for x in rec["stakeholders"]]),
             ("Tolerances", ["- " + _plain(x["text"]) for x in rec["tolerances"]]),
             ("Glossary", ["- %s: %s" % (_plain(x["word"]), _plain(x["meaning"])) for x in rec["glossary"]]),
             ("Left to engineering", ["- " + _plain(x["text"]) for x in rec["left to engineering"]]),
             ("Flow steps", ["- " + _plain(x["text"]) for x in rec["flow steps"]]))
    for title, items in lists:
        if items:
            out += ["", "### " + title, ""] + items
    for step in rec["steps"]:
        out += ["", "### Step: " + _plain(step["name"]), ""]
        out += ["- %s: %s" % (recordstore.label(k), _plain(step["fields"][k]["value"])) for k in recordstore.STEP_FIELDS if k in step["fields"]]
        out += ["- Go to: " + _plain(g["text"]) for g in step["go to"]]
    return "\n".join(out) + "\n"


def _in_scope(rec):
    """A baseline is the records as approved: the Work and the questions (which have no status), and the
    requirements and flows the BA has confirmed. Drafts and withdrawn records are left out."""
    return rec["kind"] in ("work", "question") or (rec["kind"] != "observed" and recordstore.status_of(rec) == "confirmed")


def _key(rec):
    return rec["id"] or "%s:%s" % (rec["kind"], rec["name"])


def _fingerprints(store):
    """{ID: (fingerprint, record)} for the records a baseline would hold."""
    return {_key(r): (hashlib.sha256(_canonical(r).encode("utf-8")).hexdigest()[:12], r)
            for r in store["records"] if _in_scope(r)}


def _overall(fps):
    return hashlib.sha256("\n".join(sorted("%s %s" % (k, v[0]) for k, v in fps.items())).encode("utf-8")).hexdigest()[:12]


def _manifest(folder, name):
    """The manifest of baselines/<name>/ as a dict, or None when there is no such baseline."""
    if not folder or not _NAME.match(name):
        return None
    try:
        text = workspace.read_text(os.path.join(folder, BASELINES, name, "manifest.txt"))
    except (OSError, workspace.Unreadable):
        return None
    m = {"name": name, "records": {}, "left out": [], "waiver": "", "number": "0"}
    for line in text.splitlines():
        r = re.match(r"^- (\S+) ([0-9a-f]{12}) (\w+): (.*)$", line)
        if r:
            m["records"][r.group(1)] = (r.group(2), r.group(3), r.group(4))
        elif line.startswith("Left out: "):
            m["left out"].append(line[len("Left out: "):])
        elif ":" in line and not line.startswith("-"):
            k, _, v = line.partition(":")
            m[k.strip().lower()] = v.strip()
    m["findings"] = int((re.match(r"\d+", m.get("check at freezing", "")) or [0])[0]) if m.get("check at freezing") else 0
    return m if "records version" in m else None


def _baselines(folder):
    """The manifests in baselines/, oldest first."""
    base = os.path.join(folder, BASELINES)
    found = [_manifest(folder, n) for n in sorted(os.listdir(base))] if os.path.isdir(base) else []
    return sorted((m for m in found if m), key=lambda m: (int(m["number"]) if m["number"].isdigit() else 0, m["name"]))


def _baseline_cmd(name):
    return findings.BA + " baseline " + name + findings.FOLDER


def _read_baseline(live, name):
    """(a store read from baselines/<name>/, None), or (None, why not). The store carries "baseline": its name,
    date, records version, findings at freezing and waiver; the Work's approvals are the live Work's,
    because an approval is an answer to a baseline and is written after it."""
    folder = live["folder"]
    m = _manifest(folder, name)
    if m is None:
        have = [b["name"] for b in _baselines(folder)]
        return None, "There is no baseline '%s' in baselines/. %s" % (
            name, "The ones there are: %s." % ", ".join(have) if have else
            "None has been frozen yet. Freeze one with: " + _baseline_cmd(_next_name(folder, "v1")))
    store = validate.read_store([("work.md", workspace.read_text(os.path.join(folder, BASELINES, name, "records.md")))], folder)
    names = {k.lower(): (k, v[2]) for k, v in m["records"].items()}  # (ID, name) of each record, as frozen
    for held in m["left out"]:
        left = re.match(r"^(\S+) \w+ \w+: (.*)$", held)
        if left:
            names.setdefault(left.group(1).lower(), (left.group(1), left.group(2)))
    store["baseline"] = {"name": name, "date": m.get("date", ""), "version": m["records version"],
                         "findings": m["findings"], "waiver": m["waiver"], "names": names}
    work = next((r for r in store["records"] if r["kind"] == "work"), None)
    now = next((r for r in live["records"] if r["kind"] == "work"), None)
    if work and now:
        work["approvals"] = now["approvals"]
    # Where a record lives is read from the working records too: a tracker item is often known only after freezing.
    for rec in store["records"]:
        mine = next((r for r in live["records"] if r["kind"] == rec["kind"] and (r is now or (r["id"] and r["id"] == rec["id"]))), None)
        for key in LIVES_AT.get(rec["kind"], ()):
            rec["fields"].pop(key, None)
            if mine and key in mine["fields"]:
                rec["fields"][key] = dict(mine["fields"][key])
    return store, None


def _approved_version(store, a):
    """The records version an approval was given to: the one it names, or the one its baseline froze ('' if
    there is no such baseline)."""
    if not a["baseline"]:
        return a["version"]
    m = _manifest(store["folder"], a["baseline"])
    return m["records version"] if m else ""


def approved_baseline(store, a):
    """The baseline an approval was given to (ADR 0034): the one the item names (None when there is no such baseline),
    or else the latest baseline whose manifest holds the item's records version, or None. Everything that asks which
    baseline a person approved goes through here: `status`, the `changes` block, the chasers."""
    folder = store["folder"]
    if a["baseline"]:
        return _manifest(folder, a["baseline"])
    found = [m for m in _baselines(folder) if m["records version"].lower() == a["version"].lower()] if folder else []
    return found[-1] if found else None


def last_answers(work):
    """{name, lower-case: the last item of `### Approvals` that person wrote}: the last one is the one that counts."""
    out = {}
    for a in work["approvals"] if work else []:
        out[a["name"].lower()] = a
    return out


# ---------------------------------------------------------------------------
# What changed between two copies of the records (ADR 0034): the one definition, read by `ba baseline`, `status`
# and the `changes` block of the sign-off brief, so they cannot disagree.
# ---------------------------------------------------------------------------

_MAIN = {"requirement": "statement", "flow": "overview", "feature": "intent", "work": "goal"}
_PLAIN, _CONFIRM, _OPEN, _GONE = "", "confirm", "open", "withdrawn"  # how a cell of the table is to be dressed


def _main_cell(rec):
    """The sentence that says what a record is, for a row of an added or a withdrawn record: a requirement's statement, a
    flow's overview, a feature's intent; for a question its answer, else its working answer (to confirm), else open."""
    if rec["kind"] == "question":
        if recordstore.value(rec, "answer"):
            return (_PLAIN, _plain(recordstore.value(rec, "answer")))
        return (_CONFIRM, _plain(recordstore.value(rec, "working answer"))) if recordstore.value(rec, "working answer") else (_OPEN, "")
    return (_PLAIN, _plain(recordstore.value(rec, _MAIN[rec["kind"]]))) if rec["kind"] in _MAIN else (_PLAIN, "")


def _singles(rec):
    """[(what, key or None, text)] for each line of a record that says what is true."""
    skip = ("id",) + (PRESENTATION if rec["kind"] == "work" else ()) + LIVES_AT.get(rec["kind"], ())
    out = [("Name", None, _plain(rec["name"]))]
    out += [(recordstore.label(k), k, _plain(recordstore.value(rec, k))) for k in recordstore.FIELDS[rec["kind"]] if k not in skip and recordstore.value(rec, k)]
    for step in rec["steps"]:
        out += [("Step %s: %s" % (_plain(step["name"]), recordstore.label(k)), None, _plain(recordstore.value(step, k))) for k in recordstore.STEP_FIELDS if recordstore.value(step, k)]
    return out


def _lists(rec):
    """[(what, [(style, text)])] for each list of a record, in the order a baseline keeps them."""
    out = [("Example", [(_CONFIRM if e["mark"] == "proposed" else _PLAIN, _plain(e["text"])) for e in rec["examples"]])]
    for what, items in (("People", ["%s: %s" % (_plain(x["role"]), _plain(x["name"])) for x in rec["people"]]),
                        ("Assumptions", [_plain(x["text"]) for x in rec["assumptions"]]),
                        ("Out of scope", [_plain(x["text"]) for x in rec["out of scope"]]),
                        ("Stakeholders", [_plain(x["text"]) for x in rec["stakeholders"]]),
                        ("Tolerances", [_plain(x["text"]) for x in rec["tolerances"]]),
                        ("Glossary", ["%s: %s" % (_plain(x["word"]), _plain(x["meaning"])) for x in rec["glossary"]]),
                        ("Left to engineering", [_plain(x["text"]) for x in rec["left to engineering"]]),
                        ("Flow steps", [_plain(x["text"]) for x in rec["flow steps"]])):
        out.append((what, [(_PLAIN, t) for t in items]))
    out += [("Step %s: Go to" % _plain(s["name"]), [(_PLAIN, _plain(g["text"])) for g in s["go to"]]) for s in rec["steps"]]
    return out


def _differences(old, new):
    """[(what, key, was cell, now cell)] for one record held in both copies. A line that differs is one row; in a
    list the items only in the old and the items only in the new are paired in order, one row a pair."""
    rows, o, n = [], {w: (k, t) for w, k, t in _singles(old)}, {w: (k, t) for w, k, t in _singles(new)}
    for what in list(dict.fromkeys([w for w, _, _ in _singles(old)] + [w for w, _, _ in _singles(new)])):
        if o.get(what, (None, ""))[1] != n.get(what, (None, ""))[1]:
            rows.append((what, (n.get(what) or o.get(what))[0], (_PLAIN, o.get(what, (0, ""))[1]), (_PLAIN, n.get(what, (0, ""))[1])))
    lo, ln = dict(_lists(old)), dict(_lists(new))
    for what in list(dict.fromkeys([w for w, _ in _lists(old)] + [w for w, _ in _lists(new)])):
        gone = [x for x in lo.get(what, []) if x not in ln.get(what, [])]
        come = [x for x in ln.get(what, []) if x not in lo.get(what, [])]
        for i in range(max(len(gone), len(come))):
            rows.append((what, None, gone[i] if i < len(gone) else (_PLAIN, ""), come[i] if i < len(come) else (_PLAIN, "")))
    return rows


def _grouping(row):
    """A row is grouping (ADR 0038) when it is about a Feature record, or is the `Feature` line of a Requirement: how the
    deliverable is divided for handing over, which no approver signs off. So is an item of the Work's glossary (ADR 0066):
    only a handover brief shows it, never the sign-off brief, so no approver signed it off."""
    return row["rec"]["kind"] == "feature" or (row["rec"]["kind"] == "requirement" and row["key"] == "feature") \
        or (row["rec"]["kind"] == "work" and row["what"] == "Glossary")


def changes_between(old_store, new_store, live=None):
    """What differs between two copies of the records, as rows: [{"set": "changed", "added" or "withdrawn", "rec": the
    record the row is about, "what", "key", "was", "now", "grouping"}], changed first, then added, then withdrawn, each in store
    order. A cell is (how it is dressed, its text). `old_store` is a baseline's store; `new_store` the working records
    or a later baseline's; `live` the working records, where a withdrawn record's reason is read (the records
    themselves are not in a later baseline). The records compared are the ones a baseline holds, matched by ID; lines
    that say where or when, and the Work's house, home and form, are never compared (as in a fingerprint)."""
    live = live or new_store
    now, was = {_key(r): r for r in new_store["records"] if _in_scope(r)}, {_key(r): r for r in old_store["records"] if _in_scope(r)}
    held = {r["id"]: r for r in live["records"] if r["id"]}
    fp_new, fp_old = _fingerprints(new_store), _fingerprints(old_store)
    changed, added, withdrawn = [], [], []
    for key, rec in was.items():
        if key in now:
            if fp_new[key][0] != fp_old[key][0]:
                rows = _differences(rec, now[key]) or [("Record", None, (_PLAIN, ""), (_PLAIN, ""))]
                changed += [{"set": "changed", "rec": now[key], "what": w, "key": k, "was": a, "now": b} for w, k, a, b in rows]
        elif key in held and recordstore.status_of(held[key]) == "draft":  # not confirmed any more
            changed.append({"set": "changed", "rec": held[key], "what": "Status", "key": "status", "was": (_PLAIN, "confirmed"),
                            "now": (_PLAIN, "draft")})
        else:
            reason = recordstore.value(held[key], "withdrawn because") if key in held else ""
            withdrawn.append({"set": "withdrawn", "rec": rec, "what": "", "key": None, "was": _main_cell(rec),
                              "now": (_GONE, _plain(reason))})
    added = [{"set": "added", "rec": r, "what": "", "key": None, "was": (_PLAIN, ""), "now": _main_cell(r)}
             for k, r in now.items() if k not in was]
    rows = changed + added + withdrawn
    for row in rows:
        row["grouping"] = _grouping(row)
    return rows


def _number_of(m):
    return int(m["number"]) if m["number"].isdigit() else 0


def approval_base(store):
    """(the baseline a change is shown against, the approvals of it), or (None, []) (ADR 0034). The base is the latest
    baseline, frozen before what the brief is made from, that some approver's last answer approves. For a brief made
    from the working records every baseline is before; for one made from baseline v2, v2 itself is not."""
    work = next((r for r in store["records"] if r["kind"] == "work"), None)
    if not work or not store["folder"]:
        return None, []
    made = _manifest(store["folder"], store["baseline"]["name"]) if store.get("baseline") else None
    got = [(approved_baseline(store, a), a) for a in last_answers(work).values() if a["decision"] == "approved"]
    got = [(m, a) for m, a in got if m and (made is None or _number_of(m) < _number_of(made))]
    if not got:
        return None, []
    top = max((m for m, _ in got), key=_number_of)
    return top, [a for m, a in got if m["name"] == top["name"]]


def changes_for(store):
    """(the base, the approvals of it, the rows) for the sign-off brief made from this store, or (None, [], [])."""
    base, approvals = approval_base(store)
    old = _read_baseline(store, base["name"])[0] if base else None
    if old is None:
        return None, [], []
    live = workspace.read_workspace(store["folder"]) if store.get("baseline") else store
    return base, approvals, [r for r in changes_between(old, store, live) if not r["grouping"]]


def _since(store, m, grouping=True):
    """(changed, added, withdrawn): 'ID name' for each working record against a baseline. With `grouping` False the rows
    that only regroup (a Feature record, a requirement's `Feature` line) are not counted (ADR 0038)."""
    old, _ = _read_baseline(store, m["name"])
    if old is None:
        return [], [], []
    shown = lambda r: " ".join(x for x in (r["id"], r["name"]) if x)
    out = ([], [], [])
    for row in changes_between(old, store):
        if row["grouping"] and not grouping:
            continue
        mine = out[("changed", "added", "withdrawn").index(row["set"])]
        if shown(row["rec"]) not in mine:
            mine.append(shown(row["rec"]))
    return out


def regrouped_since(store, m):
    """True when features were regrouped since baseline `m`: some row that is grouping and not about the Work's glossary."""
    old, _ = _read_baseline(store, m["name"])
    return old is not None and any(row["grouping"] and row["rec"]["kind"] != "work" for row in changes_between(old, store))


def size_moved(store, m):
    """(the size then, the size now) when the Work's size differs from baseline `m`, else None: his own example of what
    materially changes the deliverable (ADR 0038). The baseline's Work keeps the size lines."""
    old, _ = _read_baseline(store, m["name"])
    then, now = (status.size_of(old)[0] if old else ""), status.size_of(store)[0]
    return (then, now) if old is not None and then != now else None


def approval_stands(store, a):
    """True when an approval still holds for the records (ADR 0038): it is of the records version they have, or it is
    read against a baseline and nothing but grouping differs from it. An approval of a records version that no baseline
    froze cannot be compared, and stands only for that version."""
    if same_version(store, _approved_version(store, a)):
        return True
    base = approved_baseline(store, a)
    return base is not None and not any(_since(store, base, grouping=False))


def _some(items, limit=4):
    return ", ".join(items[:limit]) + (", and %d more" % (len(items) - limit) if len(items) > limit else "")


def _since_lines(store, m, grouping=True):
    """The `Since <baseline>:` lines. With `grouping` False, regrouping is not counted and is said as a fact (ADR 0038)."""
    changed, added, withdrawn = _since(store, m, grouping)
    tail = ", features regrouped" if not grouping and regrouped_since(store, m) else ""
    if not (changed or added or withdrawn):
        return ["Since %s: nothing has changed%s." % (m["name"], tail)]
    out = ["Since %s: %d changed, %d added, %d withdrawn%s." % (m["name"], len(changed), len(added), len(withdrawn), tail)]
    for word, items in (("changed", changed), ("added", added), ("withdrawn", withdrawn)):
        if items:
            out.append("  %s: %s" % (word, _some(items)))
    return out


def _next_name(folder, name):
    while os.path.exists(os.path.join(folder, BASELINES, name)):
        m = re.match(r"^(.*?)(\d+)$", name)
        name = m.group(1) + str(int(m.group(2)) + 1) if m else name + "-2"
    return name


def work_sent(store):
    """Every item of the Work's `### Published`, in the order written."""
    work = next((r for r in store["records"] if r["kind"] == "work"), None)
    return work["published"] if work else []


def _list_baselines(folder):
    store = workspace.read_workspace(folder)
    found = _baselines(folder)
    print("Workspace: " + folder)
    if not found:
        print("No baselines yet. Freeze the records as they stand with: %s" % _baseline_cmd(_next_name(folder, "v1")))
        return 0
    print("Baselines in baselines/, the last frozen is the latest:")
    for m in found:
        print("  %s  %s  %d records, %d finding%s%s%s" % (
            m["name"], m.get("date", ""), len(m["records"]), m["findings"], "" if m["findings"] == 1 else "s",
            ", waived: " + m["waiver"] if m["waiver"] else "", "  (latest)" if m is found[-1] else ""))
        sent = [i for i in work_sent(store) if i["from"].lower() == "baseline " + m["name"].lower()]
        if sent:  # a sending ties the baseline to the page version people approved (ADR 0026)
            print("    Sent from %s: %s" % (m["name"], "; ".join("%s, %s (%s)" % (i["face"], outbox.sent_what(i), i["date"]) for i in sent)))
    print("\n".join(_since_lines(store, found[-1])))
    return 0


def baseline(args):
    folder = workspace.find_workspace(args.folder)
    if folder is None:
        where = workspace._no_workspace(args.folder)
        message = "No work.md %s, so there is nothing to freeze. Fix: create work.md with a Work " \
                               "record (%s --shape work), or give the folder: %s <name> <folder>" % (where, findings.CHECK, findings.BA + " baseline")
        print(message, file=sys.stderr if args.name else sys.stdout)
        return 2 if args.name else 0
    if not args.name:
        return _list_baselines(folder)
    name = args.name
    if not _NAME.match(name):
        print("ba baseline: '%s' is not a name a baseline can have. Use letters, digits, hyphens, dots or "
              "underscores, starting with a letter or digit, for example v1." % name, file=sys.stderr)
        return 2
    if os.path.exists(os.path.join(folder, BASELINES, name)):
        print("ba baseline: baselines/%s already exists, and a baseline is never overwritten. Nothing was changed. "
              "Fix: use the next name: %s" % (name, _baseline_cmd(_next_name(folder, name))), file=sys.stderr)
        return 2
    store = workspace.read_workspace(folder)
    found = [p for p in check._findings(store, freezing=name) if p["level"] == "finding"]
    waiver = _plain(args.waive) if args.waive is not None else None
    if found and not waiver:
        why = ("A waiver needs a reason, and '--waive' was given none." if waiver == "" else
               "A baseline is the one place ba holds work back: the records have %d finding(s)." % len(found))
        print("\n".join(["ba baseline: not frozen. " + why] + findings._show(found) + [
            "", "Two ways forward:",
            "  1. Fix the finding(s) above, then run: " + _baseline_cmd(name),
            "  2. Freeze anyway and record why: %s --waive \"<reason>\"" % _baseline_cmd(name)]), file=sys.stderr)
        return 2
    out = ["Workspace: " + folder]
    replace, insert, notes = fix._plan_ids(store)
    if notes:  # IDs are what an approval cites, and a baseline holds each record under its ID
        where = fix._backup_and_write(folder, fix._apply(store, replace, insert))
        out += ["Gave IDs first, so every record can be cited. A backup of the files is in %s/." % where] + [
            "  " + n for n in notes]
        store = workspace.read_workspace(folder)
    fps = _fingerprints(store)
    left = [r for r in store["records"] if not _in_scope(r) and r["kind"] != "observed"]  # evidence nobody approves (ADR 0035)
    problems = check._findings(store, freezing=name)
    nf = len([p for p in problems if p["level"] == "finding"])
    kept = [r for r in store["records"] if _in_scope(r)]
    number = max([int(m["number"]) for m in _baselines(folder) if m["number"].isdigit()] or [0]) + 1
    manifest = ["Baseline: " + name, "Number: %d" % number, "Date: " + _today(),
                "Records version: " + version_of(store), "Fingerprint: " + _overall(fps),
                "Check at freezing: %d finding%s, %d information" % (nf, "" if nf == 1 else "s", len(problems) - nf)]
    if nf and waiver:
        manifest.append("Waiver: " + waiver)
    manifest += ["", "Contents:"] + ["- %s %s %s: %s" % (_key(r), fps[_key(r)][0], r["kind"], _plain(r["name"]))
                                    for r in kept]
    manifest += ["Left out: %s %s %s: %s" % (r["id"] or "(no ID)", recordstore.status_of(r), r["kind"], _plain(r["name"])) for r in left]
    target = os.path.join(folder, BASELINES, name)
    os.makedirs(target)
    for file, lines in (("records.md", ["<!-- Frozen by ba baseline. Do not edit: a baseline is never changed. -->", ""] +
                         [_canonical(r) for r in kept]), ("manifest.txt", manifest)):
        with open(os.path.join(target, file), "w", encoding="utf-8", newline="") as f:
            f.write("\n".join(lines).rstrip("\n") + "\n")
    counts = ", ".join("%s %d" % (recordstore.label(k), len([r for r in kept if r["kind"] == k])) for k in recordstore.KINDS
                       if any(r["kind"] == k for r in kept))
    out.append("Froze baseline '%s': %d records (%s) in baselines/%s/." % (name, len(kept), counts, name))
    drafts = [r["name"] for r in left if recordstore.status_of(r) == "draft"]
    if drafts:
        out.append("Left out because they are drafts: %s. Confirm them and freeze again to include them." % _some(drafts))
    out.append("Check at freezing: %d finding%s, %d information." % (nf, "" if nf == 1 else "s", len(problems) - nf))
    if nf and waiver:
        out.append("Waiver recorded: %s. It shows in the manifest and on every brief made from this baseline." % waiver)
    elif waiver:
        out.append("There were no findings, so no waiver was recorded.")
    out.append("Cite it: %s --baseline %s. An approval says: baseline %s" % (findings.BUNDLE + findings.FOLDER, name, name))
    if any(r["kind"] == "feature" for r in kept):
        out.append("For a Feature's handover brief: %s bundle handover <feature>%s --baseline %s" % (findings.BA, findings.FOLDER, name))
    print("\n".join(out))
    return 0
