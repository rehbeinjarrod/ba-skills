"""Validate: the checks made when records are read, and read_store, the one way to get a store from text.

  read_store([(file name, text), ...])  a store read from text already in hand

Owns what must hold across a record or across records: required lines, fixed values, IDs, steps, About and
Feature references, one Work. Must not know: briefs, baselines, the house, or anything about files on disk.
"""

USES = ("findings", "recordstore")

import re

from . import findings, recordstore

def _missing(problems, rec, what, key, after, add, line=None):
    problems.append(findings._problem("missing", rec, rec["line"] if line is None else line, what=what, key=key,
                             at="after line %d" % after, add=add))


def _check_fields(rec, problems):
    """Required lines are there, and fixed values are among the allowed ones."""
    kind = rec["kind"]
    if not rec["name"]:
        problems.append(findings._problem("bad-value", rec, rec["line"], key="Name", value="",
                                 why="This %s heading has no name after the colon." % kind,
                                 write="## %s: <a short name>" % recordstore.label(kind)))
    for key in recordstore.REQUIRED[kind]:
        if key not in rec["fields"] and key in rec["empty"]:
            problems.append(findings._problem(
                "bad-value", rec, rec["empty"][key], key=recordstore.label(key), value="",
                why="The line is there with nothing after the colon.",
                write="- %s: %s" % (recordstore.label(key), recordstore.PLACEHOLDER[key])))
        elif key not in rec["fields"]:
            _missing(problems, rec, "'%s' line" % recordstore.label(key), recordstore.label(key), rec["line"],
                     "- %s: %s" % (recordstore.label(key), recordstore.PLACEHOLDER[key]))
    assumed = kind == "question" and "working answer" in rec["fields"] and "answer" not in rec["fields"]
    for key in recordstore.ASKED.get(kind, ()) + (("owner",) if assumed else ()):
        if key not in rec["fields"]:
            problems.append(findings._problem("not-given", rec, rec["empty"].get(key, rec["line"]), key=recordstore.label(key),
                                     after=rec["line"], add="- %s: %s" % (recordstore.label(key), recordstore.PLACEHOLDER[key]),
                                     unknown="the intent" if key == "intent" else "the name"))
    if kind == "requirement" and "held back because" in rec["fields"] and "held back by" not in rec["fields"]:
        problems.append(findings._problem("not-given", rec, rec["fields"]["held back because"]["line"], key="Held back by",
                                 after=rec["fields"]["held back because"]["line"], add="- Held back by: <their name, and the date>",
                                 unknown="who said it is held back"))
    if kind == "requirement" and "held back by" in rec["fields"] and "held back because" not in rec["fields"]:
        line = rec["fields"]["held back by"]["line"]
        problems.append(findings._problem(
            "bad-value", rec, line, key="Held back by", value=rec["fields"]["held back by"]["value"], allowed=[],
            why="It says who held this requirement back, and no line says why.",
            says="In %s, add before line %d: - Held back because: <the person's own sentence, copied as they said it>   If it is not "
                 "held back, delete line %d." % (rec["file"], line, line)))
    for key, field in sorted(rec["fields"].items(), key=lambda kv: kv[1]["line"]):
        if key in recordstore.FIXED and field["value"] not in recordstore.FIXED[key]:
            allowed = recordstore._names(recordstore.FIXED[key])
            problems.append(findings._problem(
                "bad-value", rec, field["line"], key=recordstore.label(key), value=field["value"], allowed=list(recordstore.FIXED[key]),
                why="It takes one of: %s." % allowed, write="- %s: <one of %s>" % (recordstore.label(key), allowed)))


def _last_line(rec):
    """The last line of a record's own fields, where a missing line is written after."""
    return max([f["line"] for f in rec["fields"].values()] + list(rec["empty"].values()) + [rec["line"]])


def _not_given(problems, rec, key, who, placeholder):
    problems.append(findings._problem("not-given", rec, rec["line"], key=recordstore.label(key), after=_last_line(rec), unknown=who,
                             add="- %s: %s" % (recordstore.label(key), placeholder)))


def _check_observed(rec, problems):
    """What an Observed record must hold (ADR 0035): its status is only `withdrawn`; a `Requirement` goes beside a verdict
    of intended or defect; a missing owner, verdict-giver or requirement is information, never a finding."""
    status, verdict = rec["fields"].get("status"), recordstore.value(rec, "verdict")
    if status and status["value"] != "withdrawn":
        problems.append(findings._problem(
            "bad-value", rec, status["line"], key="Status", value=status["value"], allowed=["withdrawn"],
            why="An Observed record takes only 'withdrawn' here: it is unconfirmed until it has a 'Verdict' line.",
            says="In %s, delete line %d, or change it to: - Status: withdrawn" % (rec["file"], status["line"])))
    req = rec["fields"].get("requirement")
    if req and verdict not in ("intended", "defect"):
        problems.append(findings._problem(
            "bad-value", rec, req["line"], key="Requirement", value=req["value"], allowed=[],
            why="A requirement is named here only beside a verdict of intended or defect, and this record has neither.",
            says="If a person has called it intended, or a defect, add after line %d: - Verdict: <intended or defect>   "
                 "Otherwise delete line %d." % (req["line"], req["line"])))
    if not verdict and "owner" not in rec["fields"]:
        _not_given(problems, rec, "owner", "who can say whether this is meant to happen", "<who can say>")
    if verdict == "intended" and "requirement" not in rec["fields"]:
        problems.append(findings._problem(
            "not-given", rec, rec["line"], key="Requirement", after=_last_line(rec), unknown="the requirement",
            add="- Requirement: <its ID or handle>",
            says="A person called this intended, so it becomes a requirement. Write the Requirement in the business's own "
                 "words (see the shape: %s --shape requirement), then in %s add after line %d: - Requirement: <its ID or "
                 "handle>   If a requirement already says it, name that one." % (findings.CHECK + findings.FOLDER, rec["file"], _last_line(rec))))
    if verdict == "defect" and "requirement" not in rec["fields"]:
        problems.append(findings._problem(
            "not-given", rec, rec["line"], key="Requirement", after=_last_line(rec), unknown="the requirement",
            add="- Requirement: <its ID or handle>",
            says="A defect departs from a required behaviour. In %s add after line %d: - Requirement: <the ID or handle of the "
                 "requirement this departs from>   If no required behaviour has been stated yet, raise it as a Question "
                 "(see the shape: %s --shape question) and take the Verdict line off this record."
                 % (rec["file"], _last_line(rec), findings.CHECK + findings.FOLDER)))

    if verdict in recordstore.VERDICTS and "verdict by" not in rec["fields"]:
        _not_given(problems, rec, "verdict by", "who gave the verdict", "<name>")

def _check_requirement_lines(records, problems):
    """An Observed record's `Requirement` line names a Requirement that exists, by ID, handle or name (ADR 0035)."""
    reqs = [r for r in records if r["kind"] == "requirement"]
    for rec in records:
        field = rec["fields"].get("requirement") if rec["kind"] == "observed" else None
        if not field or recordstore.value(rec, "verdict") not in ("intended", "defect"):
            continue
        part = field["value"].strip().lower()
        named = next((r for r in reqs if part in ((r["id"] or "").lower(), r["name"].strip().lower())), None)
        if named is not None and recordstore.value(rec, "verdict") == "defect" and recordstore.status_of(named) == "draft":
            _defect_against_a_draft(problems, rec, named)
        if named is None:
            known = [r["id"] or r["name"] for r in reqs]
            shown = recordstore._names(known[:12]) + (", ..." if len(known) > 12 else "") if known else "none yet"
            problems.append(findings._problem(
                "bad-value", rec, field["line"], key="Requirement", value=field["value"], allowed=known,
                why="No Requirement has that ID, handle or name.",
                write="- Requirement: <the ID, handle or name of a Requirement that exists: %s>" % shown))


def _defect_against_a_draft(problems, rec, req):
    """A defect passes the test of observed behaviour and required behaviour (ADR 0035). A draft
    requirement is not yet a required behaviour, so the verdict rests on nothing agreed: information, with both ways out."""
    status = req["fields"].get("status")
    confirm = ("change line %d to: - Status: confirmed" % status["line"] if status else
               "add after line %d: - Status: confirmed" % req["fields"]["id"]["line"] if "id" in req["fields"] else
               "add under line %d: - Status: confirmed" % req["line"])
    own = sorted(rec["fields"][k]["line"] for k in ("verdict", "verdict by", "requirement") if k in rec["fields"])
    who = recordstore.value(rec, "verdict by") or recordstore.value(rec, "owner") or "the person who called it a defect"
    problems.append(findings._problem(
        "stale", rec, rec["fields"]["requirement"]["line"], key="Requirement", value=rec["fields"]["requirement"]["value"],
        what="This is called a defect against %s, which is still a draft, so the required behaviour is not yet agreed"
             % " ".join(x for x in (req["id"], "'%s'" % req["name"]) if x),
        how="Ask %s whether that requirement says what must happen. If yes: in %s, %s   If not, or nobody has said: in %s, "
            "delete %s %s (this record's verdict and requirement lines) and raise a Question asking what should happen "
            "(see the shape: %s --shape question)."
            % (who, req["file"], confirm, rec["file"], "lines" if len(own) > 1 else "line", recordstore._names(str(n) for n in own), findings.CHECK + findings.FOLDER)))


def _check_id(rec, problems, ids):
    """The ID line is well formed and carries the letter of its record's kind."""
    kind = rec["kind"]
    rid = rec["id"] = recordstore.value(rec, "id")
    if not rid:
        return
    line = rec["fields"]["id"]["line"]
    m = recordstore._ASSIGNED.match(rid)
    if m and m.group(1) != recordstore.ID_LETTER[kind]:
        problems.append(findings._problem(
            "ambiguous", rec, line, key="ID", value=rid,
            what="ID '%s' starts with the letter of a different kind of record, but this is a %s (letter %s)."
                 % (rid, kind, recordstore.ID_LETTER[kind]),
            one="the record is right: change line %d to '- ID: <a handle, for example %s>' and run %s so it gets "
                "the next %s- number." % (line, re.sub(r"[^a-z0-9]+", "-", rec["name"].lower()).strip("-") or kind,
                                    findings._fixcmd(), recordstore.ID_LETTER[kind]),
            two="the ID is right and the kind is wrong: change line %d to '## %s: %s'."
                % (rec["line"], recordstore.label({v: k for k, v in recordstore.ID_LETTER.items()}[m.group(1)]), rec["name"])))
    elif not m and not recordstore._HANDLE.match(rid):
        problems.append(findings._problem(
            "bad-value", rec, line, key="ID", value=rid, why="An ID is one or two capital letters, a hyphen and a number, or a handle.",
            write="- ID: <a handle: lower-case words joined by hyphens, for example parking-permit>"))
    ids.append(rec)


def _check_steps(rec, problems):
    """A flow has a step, step names are unique, each step has a Description, each Go to names a step."""
    if not rec["steps"]:
        _missing(problems, rec, "'### Step:' heading", "Step", rec["end"],
                 "### Step: <name>, then under it: - Description: %s" % recordstore.PLACEHOLDER["description"],
                 line=rec["line"])
    names = {}
    for s in rec["steps"]:
        if not s["name"]:
            problems.append(findings._problem("bad-value", rec, s["line"], key="Name", value="",
                                     why="This step heading has no name after the colon.",
                                     write="### Step: <a short name>"))
        elif s["name"].lower() in names:
            first = names[s["name"].lower()]
            problems.append(findings._problem(
                "ambiguous", rec, s["line"], key="Step", value=s["name"], lines=[first["line"], s["line"]],
                what="Two steps of this flow are named '%s' (lines %d and %d), so a Go to cannot say which."
                     % (s["name"], first["line"], s["line"]),
                one="they are different steps: rename line %d, for example '### Step: %s again', and point any "
                    "Go to that meant it at the new name." % (s["line"], s["name"]),
                two="they are one step: move what is under line %d up under line %d and delete line %d."
                    % (s["line"], first["line"], s["line"])))
        else:
            names[s["name"].lower()] = s
    for s in rec["steps"]:
        if "description" not in s["fields"] and "description" in s["empty"]:
            problems.append(findings._problem(
                "bad-value", rec, s["empty"]["description"], key="Description", value="",
                why="The line is there with nothing after the colon.",
                write="- Description: %s" % recordstore.PLACEHOLDER["description"]))
        elif "description" not in s["fields"]:
            _missing(problems, rec, "'Description' line", "Description", s["line"],
                     "- Description: %s" % recordstore.PLACEHOLDER["description"], line=s["line"])
        for g in s["go to"]:
            # A step's own name may hold "(when ...)": take the longest reading that names a step.
            last = re.match(r"(?i)^(.*\S)\s*\((?:when\s+)?(.*)\)$", g["text"])
            for to, when in [(g["text"], "")] + ([(last.group(1), last.group(2).strip())] if last else []):
                if to.lower() in names:
                    g["to"], g["when"] = to, when
                    break
            if g["to"].lower() not in names:
                steps = list(dict.fromkeys(x["name"] for x in rec["steps"] if x["name"]))
                problems.append(findings._problem(
                    "bad-value", rec, g["line"], key="Go to", value=g["to"], allowed=steps,
                    why="Step '%s' must go to a step of this flow." % s["name"],
                    write="- Go to: <one of %s> (keep any '(when ...)' ending)" % recordstore._names(steps)))


def _check_record(rec, problems, ids):
    _check_fields(rec, problems)
    if rec["kind"] == "observed":
        _check_observed(rec, problems)
    _check_id(rec, problems, ids)
    rec["about"] = recordstore._parts(recordstore.value(rec, "about"))
    rec["flows"] = recordstore._parts(recordstore.value(rec, "flow")) if rec["kind"] == "feature" else []
    if rec["kind"] == "flow":
        _check_steps(rec, problems)


def _check_store(records, problems, first_file):
    seen = {}
    for rec in records:
        if not rec["id"] or "id" not in rec["fields"]:
            continue
        line = rec["fields"]["id"]["line"]
        if rec["id"] in seen:
            first = seen[rec["id"]]
            where = "%s on line %d" % (first["file"], first["line"])
            problems.append(findings._problem(
                "ambiguous", rec, line, key="ID", value=rec["id"], first=first,
                what="ID '%s' is also used in %s." % (rec["id"], where),
                one="these are two records: change line %d to '- ID: <a new handle>' and run %s so it gets a "
                    "number." % (line, findings._fixcmd()),
                two="these are one record: delete this block (lines %d to %d) and keep the one in %s."
                    % (rec["line"], rec["end"], where)))
        else:
            seen[rec["id"]] = {"file": rec["file"], "line": line}
    for rec in records:
        for ref in rec["about"]:
            if ref not in seen:
                known = sorted(i for i in seen if recordstore._ASSIGNED.match(i) or recordstore._HANDLE.match(i))
                shown = recordstore._names(known[:12]) + (", ..." if len(known) > 12 else "") if known else "none yet"
                problems.append(findings._problem(
                    "bad-value", rec, rec["fields"]["about"]["line"], key="About", value=ref, allowed=known,
                    why="No record has that ID or handle.",
                    write="- About: <IDs or handles of records that exist: %s> (or add a record with '- ID: %s')"
                          % (shown, ref)))
    _check_features(records, problems)
    _check_requirement_lines(records, problems)
    works = [r for r in records if r["kind"] == "work"]
    if not works:
        problems.append(findings._problem("missing", {"file": first_file}, 1, what="Work record", key="Work", at="at the top",
                                 add="## Work: <the name of this piece of work>"))
    main = [w for w in works if w["file"] == first_file]
    for w in works:
        if w["file"] != first_file:
            problems.append(findings._problem(
                "ambiguous", w, w["line"], key="Work", value=w["name"],
                what="The Work record is in %s, and it belongs in %s." % (w["file"], first_file),
                one="move it: cut lines %d to %d from %s and paste them into %s (if %s already has a Work, "
                    "this is a second one: see that finding)." % (w["line"], w["end"], w["file"], first_file, first_file),
                two="it repeats the Work in %s: delete lines %d to %d from %s." % (first_file, w["line"], w["end"], w["file"])))
    for w in main[1:]:
        problems.append(findings._problem(
            "ambiguous", w, w["line"], key="Work", value=w["name"],
            what="A workspace has one Work record, and '%s' is another (the first is on line %d)." % (w["name"], main[0]["line"]),
            one="it is a different piece of work: it belongs in its own folder with its own work.md; cut lines %d to %d "
                "from %s." % (w["line"], w["end"], w["file"]),
            two="it is the same piece of work: copy anything you need from lines %d to %d into the first Work, then "
                "delete them." % (w["line"], w["end"])))


def _check_features(records, problems):
    """A Feature's Flow, Flow steps and Sliced from name what exists; two live Features do not share a name."""
    first = {}
    for r in records:
        if r["id"]:
            first.setdefault(r["id"].lower(), r)
    features = [r for r in records if r["kind"] == "feature"]
    live = {}
    for f in features:
        key = f["name"].strip().lower()
        if recordstore.status_of(f) == "withdrawn" or not key:
            continue
        if key in live:
            one = live[key]
            problems.append(findings._problem(
                "ambiguous", f, f["line"], key="Name", value=f["name"], lines=[one["line"], f["line"]],
                what="Two Feature records that are not withdrawn are named '%s' (lines %d and %d), so a Feature line "
                     "cannot say which." % (f["name"], one["line"], f["line"]),
                one="they are two features: rename line %d, for example '## Feature: %s, part 2', and point any "
                    "Feature line that meant it at the new name or at its ID." % (f["line"], f["name"]),
                two="they are one feature: delete the second block (lines %d to %d) and keep the first."
                    % (f["line"], f["end"])))
        else:
            live[key] = f
    for f in features:
        if recordstore.ALL in (f["name"].strip().lower(), (f["id"] or "").lower()):  # `all` on a Feature line means the whole work (ADR 0044)
            line = f["fields"]["id"]["line"] if (f["id"] or "").lower() == recordstore.ALL else f["line"]
            problems.append(findings._problem(
                "ambiguous", f, line, key="Name", value=recordstore.ALL,
                what="This Feature is called 'all', and '- Feature: all' on a requirement says it holds for the whole work, "
                     "so a Feature line cannot name this Feature.",
                one="rename the Feature: change line %d so it is not 'all'." % line,
                two="name it by its ID: write '- Feature: <this Feature's ID>' on each requirement that belongs to it%s."
                    % ("" if recordstore._ASSIGNED.match(f["id"] or "") else " (run %s first so it has one)" % findings._fixcmd())))
    for f in features:
        flows = []
        known = sorted(r["id"] for r in records if r["kind"] == "flow" and r["id"])
        for ref in f["flows"]:
            there = first.get(ref.lower())
            if there is not None and there["kind"] == "flow":
                flows.append(there)
                continue
            shown = recordstore._names(known[:12]) + (", ..." if len(known) > 12 else "") if known else "none yet"
            why = ("No record has that ID or handle." if there is None else
                   "That is a %s, and this line names flows." % there["kind"])
            problems.append(findings._problem(
                "bad-value", f, f["fields"]["flow"]["line"], key="Flow", value=ref, allowed=known, why=why,
                write="- Flow: <IDs or handles of flows that exist: %s>" % shown))
        steps = list(dict.fromkeys(s["name"] for fl in flows for s in fl["steps"] if s["name"]))
        for item in f["flow steps"]:
            if item["text"].lower() not in [x.lower() for x in steps]:
                problems.append(findings._problem(
                    "bad-value", f, item["line"], key="Flow steps", value=item["text"], allowed=steps,
                    why="It is not the name of a step in the feature's Flow." if steps else
                        "The feature has no Flow line that names a flow, so there are no steps to choose from.",
                    write="- <one of: %s>" % recordstore._names(steps) if steps else
                          "- <a step name>, after adding a '- Flow: <ID or handle of a flow>' line"))
        if "sliced from" in f["fields"]:
            value_, line = recordstore.value(f, "sliced from"), f["fields"]["sliced from"]["line"]
            parts = recordstore._parts(value_)
            offers = recordstore._names("'%s'" % (x["name"] if "," not in x["name"] else x["id"] or x["name"])
                            for x in features if x is not f)
            if len(parts) != 1 or recordstore.feature_named(records, parts[0]) is None:
                other = first.get(parts[0].lower()) if len(parts) == 1 else None
                why = ("It names one Feature, and this names %d." % len(parts) if len(parts) > 1 else
                       "That is a %s, and this line names a Feature." % other["kind"] if other else
                       "No Feature record has that ID, handle or name.")
                problems.append(findings._problem(
                    "bad-value", f, line, key="Sliced from", value=value_, allowed=[], why=why,
                    write="- Sliced from: <the ID or name of the one Feature this was cut from%s>"
                          % (": " + offers if offers else "")))


def _hand_edits(records, problems):
    for rec in records:
        lines = [o["line"] for o in rec["other"] if not o["reported"]]
        if lines:
            keys = list(recordstore.FIELDS[rec["kind"]]) + (list(recordstore.STEP_FIELDS) if rec["kind"] == "flow" else [])
            renamed = ""
            for o in rec["other"]:
                k = recordstore._KEY.match(o["text"].strip()) if not o["reported"] else None
                new = recordstore.RENAMED.get((rec["kind"], " ".join(k.group(1).lower().split()))) if k else None
                if new:
                    renamed += "Line %d: '%s' is now called '%s'; change it to '- %s: <the same text>'. " % (
                        o["line"], k.group(1).strip(), recordstore.label(new), recordstore.label(new))
            problems.append(findings._problem("hand-edit", rec, lines[0], count=len(lines), lines=lines,
                                     keys=recordstore._names(recordstore.label(k) for k in keys), renamed=renamed,
                                     nothing="Nothing else to do." if renamed else "Nothing to do."))


def read_store(sources, folder=None):
    """Read records from [(file name, text), ...], in that order. See the module docstring."""
    files, records, problems, ids = {}, [], [], []
    for file, text in sources:
        files[file] = recordstore._LINE.findall(text)
        recordstore._parse_file(file, files[file], records, problems)
    for rec in records:
        _check_record(rec, problems, ids)
    first_file = "work.md" if "work.md" in files or not files else next(iter(files))
    _check_store(records, problems, first_file)
    _hand_edits(records, problems)
    order = {file: i for i, file in enumerate(files)}
    problems.sort(key=lambda p: (order.get(p["file"], 0), p["line"]))
    return {"folder": folder, "files": files, "records": records, "problems": problems}
