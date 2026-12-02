"""Check: the findings worked out from the records, and the `check` verb that reports them (ADR 0019).

Owns _findings (the one place a new kind of finding joins) and the report. Whether a requirement is in a Feature is
counted by `status` and is never a finding (ADR 0044). Findings on
briefs come from facecheck and are added here. Exit code 0 whatever is found.
"""

USES = ("adopt", "baseline", "facecheck", "findings", "fix", "forecast", "housefiles", "recordstore", "shapes", "status", "validate", "workspace")

import os
import re
import sys

from . import adopt, baseline, facecheck, findings, fix, forecast, housefiles, recordstore, shapes, status, validate, workspace

def _findings(store, freezing=None):
    """Every problem to show, in file and line order. The place for new kinds of finding to join. `freezing` is the name of
    the baseline `ba baseline` is about to make: an approval written ahead of it names a baseline that will exist (ADR 0038)."""
    work = next((r for r in store["records"] if r["kind"] == "work"), None)
    if recordstore.later_format(work):  # nothing else can be read as that release wrote it (ADR 0064)
        return _format_line(work)
    found = list(store["problems"])
    skip = _ambiguous_ids(store)
    settled = [r for r in store["records"] if not recordstore._ASSIGNED.match(r["id"]) and id(r) not in skip and (
        recordstore.value(r, "answer") if r["kind"] == "question" else recordstore.status_of(r) == "confirmed")]
    if settled:
        found.append(findings._problem("no-id", {"file": settled[0]["file"]}, settled[0]["line"], count=len(settled),
                              first=settled[0]["line"]))
    found += _empty_features(store)
    found += _some_without_priority(store)
    found += _earlier_reckoning(store)
    work = next((r for r in store["records"] if r["kind"] == "work"), None)
    if work and store["folder"] and recordstore.value(work, "house"):
        house, problems, _ = housefiles._house(store["folder"], work, None)
        found += problems
        # What the house holds that no brief reads is said on the Work's House line, with the name to give it (ADR 0048).
        found += [findings._problem("not-read", work, work["fields"]["house"]["line"], what="In the house, " + p["message"], how=p["fix"])
                  for p in adopt._unread(house)]
    if work:
        found += _format_line(work)
        found += _destination_findings(work)
        found += _unknown_baselines(store, work, freezing)
        found += _earlier_approvals(store, work)
        found += _forecast_findings(store, work)
    order = {file: i for i, file in enumerate(store["files"])}
    found.sort(key=lambda p: (order.get(p["file"], 0), p["line"], p["level"] != "finding"))
    return found


def _feature_shown(f, live=()):
    """A feature as a fix message names it: by name, or by ID when the name could not be read back as this
    feature: it holds a comma, or another of the `live` features has the same name."""
    same = [x for x in live if x is not f and x["name"].strip().lower() == f["name"].strip().lower()]
    return f["name"] if "," not in f["name"] and not same else f["id"] or f["name"]


def _loose(store):
    """The requirements to deliver that are not yet in a Feature: a count for `status`, never a finding (ADR 0044)."""
    return [r for r in recordstore.to_deliver(store) if recordstore.grouping_of(store, r) == "not yet"]


def _format_line(work):
    """A Work with no `Format` line is one made before the line was (ADR 0064): read as it is, with one line of information
    that names the exact line to add. Nothing is written, and the line is left out of the records version, so adding it
    unsettles no approval. A Work in a later format gets a finding that says to update the plugin."""
    later = recordstore.later_format(work)
    if later:
        return [findings._problem("bad-value", work, work["fields"]["format"]["line"], key="Format", value=later, allowed=[],
                                  why="%s, which reads format 1." % recordstore.LATER_FORMAT,
                                  says="%s Leave the Format line as it is. Nothing was changed." % recordstore.UPDATE_FIRST)]
    if "format" in work["fields"] or "format" in work["empty"]:
        return []
    return [findings._problem("missing", work, work["line"], level="info", what="'Format' line on the Work. Without it this workspace is read "
                     "as one made before the line existed; the records and every approval stand as they are", key="Format",
                     at="after line %d" % validate._last_line(work), add=recordstore.FORMAT_LINE)]


def _earlier_reckoning(store):
    """One line of information, said once, when a brief, an approval or a sending cites the records version as releases
    up to 0.3.0 reckoned it and that differs from today's (ADR 0049): work.md is not in the order of its IDs, and the
    version no longer depends on order. No record changed, and what cites the earlier figure is read as citing these
    records. Nothing is said when nothing cites it."""
    old = baseline.earlier_version(store)
    if not old or not store["folder"]:
        return []
    work = next((r for r in store["records"] if r["kind"] == "work"), None)
    cites = ["the approval of " + a["name"] for a in (work["approvals"] if work else []) if a["version"] == old]
    cites += ["the sending of " + i["face"] for i in (work["published"] if work else []) if i["from"].split()[-1].lower() == old]
    faces = os.path.join(store["folder"], "faces")
    briefs = []
    for name in sorted(os.listdir(faces)) if os.path.isdir(faces) else []:
        how, m = status._stamp_of(store, "faces/" + name)
        if how == "stamped" and not m.group("b") and m.group("v") == old:
            briefs.append("faces/" + name)
    if not cites and not briefs:
        return []
    first = next(iter(store["files"]))
    return [findings._problem(
        "stale", {"file": first}, 1, old=old, new=baseline.version_of(store),
        what="The records version of this Work is now reckoned without regard to the order records are written in, and no record changed",
        how="Nothing to do for %s: %s cited %s, and is read as citing these records.%s" % (
            "them" if len(cites + briefs) > 1 else "it", ", ".join(cites + briefs), old,
            " A brief among them was made by an earlier release: when you next need it, make it again with %s bundle <its name>%s and "
            "it carries your passages." % (findings.BA, findings.FOLDER) if briefs else ""))]


def _some_without_priority(store):
    """One line of information when some requirements carry a priority and others, not withdrawn, carry none: it names
    those with none and the line to add (ADR 0047). With no priority anywhere nothing is said: a small job needs none."""
    reqs = [r for r in store["records"] if r["kind"] == "requirement" and recordstore.status_of(r) != "withdrawn"]
    bare = [r for r in reqs if not recordstore.value(r, "priority")]
    if not bare or len(bare) == len(reqs):
        return []
    shown = ", ".join(r["name"] for r in bare[:10]) + (", and %d more" % (len(bare) - 10) if len(bare) > 10 else "")
    return [findings._problem(
        "not-given", bare[0], bare[0]["line"], key="Priority", after=validate._last_line(bare[0]), add="- Priority: <must | should | could | wont>",
        says="%d of %d requirements carry no priority: %s. If the material or the person gave one, add to each, among its own "
             "lines: - Priority: <must | should | could | wont>   One that was asked for and will not be delivered is wont. If none "
             "was given, leave the line out." % (len(bare), len(reqs), shown))]


def _empty_features(store):
    """One note for each Feature that is not withdrawn and has no requirement naming it. Information only: a
    Feature may be written before the requirements that belong in it."""
    live = recordstore.live_features(store)
    loose = _loose(store)
    out = []
    for f in live:
        if status._feature_reqs(store, f):
            continue
        name = _feature_shown(f, live)
        if loose:
            r = loose[0]
            file = r["file"]
            after = max([x["line"] for x in r["fields"].values()] + list(r["empty"].values()) + [r["line"]])
            which = "a requirement that belongs in it (one in no feature: '%s')" % r["name"]
            add = "- Feature: " + name
        else:
            file, after = f["file"], f["end"]
            which = "a requirement that belongs in it"
            add = "a Requirement record with the line '- Feature: %s' (see the shape: %s --shape requirement)" % (name, findings.CHECK)
        out.append(findings._problem("not-given", f, f["line"], key="Requirement in this feature", unknown=which,
                            fixfile=file, after=after, add=add))
    return out


def _destination_findings(work):
    """The Work's `### Destinations` that cannot be used (ADR 0038): a Parent page ID without its Space ID or the reverse (`missing`,
    with the line to add), and a `Landed` or `Page` item that cannot be read (`bad-value`, with the line in its form)."""
    keys, _, bad = housefiles.work_destinations(work)
    if not work["destinations"]:
        return []
    out, last = [], max(x["line"] for x in work["destinations"])
    for key, (val, line) in keys.items():  # the arrangement of a brief is the house's, read from its destinations.md alone
        if key.endswith(" under"):
            out.append(findings._problem("not-read", work, line, what="'%s: %s' is on the Work, where ba does not read it" % (key.capitalize(), val),
                                how="Take line %d off the Work and put it in the house's destinations.md under '## Sign-off brief'." % line))
    for have, need, shown, form in (("parent page id", "space id", "Space ID", "- Space ID: <the number Confluence gives the space>"),
                                    ("space id", "parent page id", "Parent page ID", "- Parent page ID: <the number Confluence gives the page>")):
        if housefiles.given(keys.get(have, ("",))[0]) and not housefiles.given(keys.get(need, ("",))[0]):
            out.append(findings._problem("missing", work, work["destinations span"][0], what="'%s' line under '### Destinations'" % shown,
                                key=shown, at="after line %d" % last, add=form))
    for key, shown, what in (("parent page id", "Parent page ID", "page"), ("space id", "Space ID", "space")):
        val, line = keys.get(key, ("", 0))
        if housefiles.given(val) and not val.isdigit():  # as `check --adopt` says of a house's
            out.append(findings._problem("bad-value", work, line, key=shown, value=val, allowed=[],
                                why="It is the number Confluence gives the %s." % what, write="- %s: <the number>" % shown))
    landed = keys.get("landed")
    if landed and housefiles.given(landed[0]) and not re.search(r"\b(parent \d+|[A-Z][A-Z0-9]*, [^,]+, test item)", landed[0]):
        out.append(findings._problem("bad-value", work, landed[1], key="Landed", value=landed[0], allowed=[],
                            why="It says what a test landing proved, in the form the adopt-house skill's note gives.",
                            write="- Landed: <date>, parent <page ID>, test page <page ID>, <link>"))
    for line in bad:
        text = next(x["text"] for x in work["destinations"] if x["line"] == line)
        out.append(findings._problem("bad-value", work, line, key="Page", value=text.partition(":")[2].strip(), allowed=[],
                            why="A page is written with its path, its ID and the ID of the page it is under.",
                            write="- Page: <title> / <title>, page <page ID>, parent <page ID>"))
    return out


def _unknown_baselines(store, work, freezing=None):
    """An approval that names a baseline that is not in baselines/ is `bad-value`, with the names there are (ADR 0034),
    unless it names the one being frozen now."""
    if not store["folder"]:
        return []
    have = [b["name"] for b in baseline._baselines(store["folder"])]
    out = []
    for a in work["approvals"]:
        if a["baseline"] and a["baseline"] != freezing and baseline._manifest(store["folder"], a["baseline"]) is None:
            fix = ("change line %d to end: baseline <one of: %s> (or records version <8 characters> from the brief's last line)"
                   % (a["line"], ", ".join(have)) if have else
                   "change line %d to end: records version <8 characters> from the brief's last line, or freeze the "
                   "records first with %s" % (a["line"], baseline._baseline_cmd(baseline._next_name(store["folder"], "v1"))))
            out.append(findings._problem("bad-value", work, a["line"], key="baseline", value=a["baseline"], allowed=have,
                                why="There is no baseline of that name.", says="In %s, %s." % (work["file"], fix)))
    return out


def _earlier_approvals(store, work):
    """One note for each approver whose last answer was to records that have changed since."""
    version, last = baseline.version_of(store), {}
    for a in work["approvals"]:
        last[a["name"].lower()] = a
    out = []
    for a in sorted(last.values(), key=lambda a: a["line"]):
        if a["baseline"] and store["folder"] and baseline._manifest(store["folder"], a["baseline"]) is None:
            continue  # `bad-value` says so
        if not baseline.approval_stands(store, a):
            said = "approved" if a["decision"] == "approved" else "asked for changes to"
            then = {"versions": " (baseline %s then, records version %s now)" % (a["baseline"], version)} if a["baseline"] else {}
            out.append(findings._problem(
                "stale", work, a["line"], old=a["version"], new=version, **then,
                what="%s %s an earlier version of the records" % (a["name"], said),
                how="That answer holds for the records as they were. Whether the changes go back to %s is your call; status "
                    "says what has changed. If they approve these records, add after line %d: - %s: <approved or changes "
                    "asked>, <date>, records version %s, \"<their words>\"" % (a["name"], a["line"], a["name"], version)))
    return out


def _forecast_findings(store, work):
    """The lines of `### Delivery` and `### Actuals` that cannot be read, each with the line in its form, and the lines
    those sections lack (ADR 0031). A Work with neither section is not asked about a forecast."""
    if not (work["delivery span"] or work["actuals span"]):
        return []
    fc, out = forecast.forecast_for(store), []
    for i in fc["issues"]:
        out.append(findings._problem("bad-value", work, i["line"], key=i["key"], value=i["value"], allowed=[], why=i["why"], write=i["write"]))
    for section, keys in (("delivery", (("start", "Start", "the start date", forecast.START_FORM), ("velocity", "Velocity", "the velocity", forecast.VELOCITY_FORM))),
                          ("actuals", (("read", "Read", "the day the actuals were read", forecast.READ_FORM),))):
        if not work[section + " span"]:
            continue
        after = max([x["line"] for x in work[section]] + [work[section + " span"][0]])
        out += [findings._problem("not-given", work, after, key=label_, after=after, unknown=unknown, add=form)
                for key, label_, unknown, form in keys if key in fc["missing"]]
    return out


def _ambiguous_ids(store):
    """Records whose ID cannot be trusted: used twice, or the wrong letter, or not an ID at all."""
    counts = {}
    for r in store["records"]:
        if r["id"]:
            counts[r["id"]] = counts.get(r["id"], 0) + 1
    bad = set()
    for r in store["records"]:
        m = recordstore._ASSIGNED.match(r["id"])
        if r["id"] and (counts[r["id"]] > 1 or (m and m.group(1) != recordstore.ID_LETTER[r["kind"]])
                        or not (m or recordstore._HANDLE.match(r["id"]))):
            bad.add(id(r))
    return bad


def _listing(store):
    """One line a record, in reading order: kind, ID or handle, where it stands, name. What the workspace
    holds, so a reader of check need not open the files to learn it."""
    first = next(iter(store["files"]), "work.md")
    out = []
    prioritised = any(r["kind"] == "requirement" and recordstore.value(r, "priority") for r in store["records"])
    for r in store["records"]:
        if r["kind"] == "question":
            stands = "answered" if recordstore.value(r, "answer") else "assumed" if recordstore.value(r, "working answer") else "open"
        elif r["kind"] == "observed":
            stands = recordstore.standing_of(r)
        else:
            stands = recordstore.status_of(r)
        if r["kind"] == "requirement" and prioritised:  # shown once any requirement has one, so one that lacks it is seen
            stands += ", " + (recordstore.value(r, "priority") or "no priority")
        out.append("  %s%s (%s): %s%s" % (recordstore.label(r["kind"]), " " + r["id"] if r["id"] else ", no ID", stands, r["name"],
                                          "" if r["file"] == first else " [%s]" % r["file"]))
    return out


def _report(store, faces=()):
    """The plain-text report: grouped by file, every finding ending with its fix, a summary last.
    `faces` are the findings on the files in faces/, listed after the records' files."""
    shown = [k for k in recordstore.KINDS if k not in ("feature", "observed") or any(r["kind"] == k for r in store["records"])]
    out = ["Records: " + ", ".join("%s %d" % (recordstore.label(k), len([r for r in store["records"] if r["kind"] == k]))
                                   for k in shown)]
    out += _listing(store)
    found = _findings(store) + sorted(faces, key=lambda p: (p["file"], p["line"]))
    for file in list(store["files"]) + sorted({p["file"] for p in faces}):
        mine = [p for p in found if p["file"] == file]
        if mine:
            out += ["", file]
        for p in mine:
            here = "line %d" % p["line"] + (", %s '%s'" % (recordstore.label(p["kind"]), p["name"]) if p["kind"] else "")
            out += ["  %s: %s: %s" % (here, p["level"], p["message"]), "    Fix: " + p["fix"]]
    nf = len([p for p in found if p["level"] == "finding"])
    ni = len(found) - nf
    if nf > 1:
        out += ["", "Line numbers are as the files are now. After a fix that adds or deletes a line, run check "
                "again before the next fix."]
    out += ["", "Summary: %d finding%s, %d information." % (nf, "" if nf == 1 else "s", ni)]
    return out


def check(args):
    kinds = ", ".join(recordstore.KINDS)
    if args.adopt:
        return adopt.adopt(args.adopt)
    if args.shape is not None:
        if not args.shape:
            print("A filled-in record of each kind. Copy its shape.")
            for kind in recordstore.KINDS:
                print("  %s --shape %s" % (findings.CHECK, kind))
            print("  %s --shape all    (all five, in one call)" % findings.CHECK)
            return 0
        kind = args.shape.lower()
        if kind == "all":
            sys.stdout.write(shapes.SHAPE_NOTE + "\n".join(shapes.shape_text(k) for k in recordstore.FIRST_FIVE))
            return 0
        if kind not in shapes.SHAPES:
            print("There is no '%s' record. The kinds are: %s, or all. Try: %s --shape all"
                  % (args.shape, kinds, findings.CHECK), file=sys.stderr)
            return 2
        sys.stdout.write(shapes.SHAPE_NOTE + shapes.shape_text(kind))
        return 0
    folder = workspace.find_workspace(args.folder)
    if folder is None:
        where = workspace._no_workspace(args.folder)
        print("No work.md %s, so there is nothing to check yet. A workspace is a folder holding "
              "work.md. To start one, create work.md with a Work record: "
              "%s --shape work" % (where, findings.CHECK))
        return 0
    store = workspace.read_workspace(folder)
    print("Workspace: " + folder)
    if args.split:
        return _split(store, folder, args)
    if args.fix:
        replace, insert, notes = fix._plan_ids(store)
        filed = os.path.isdir(os.path.join(folder, "records")) and fix._plan_filing(store)
        if not notes and not filed:
            print("Nothing to fix: every record that can have an ID has one.")
        elif not notes:
            said, store = fix._file_by_feature(store, folder)
            print("Filed by feature, as this workspace keeps its records:\n" + "\n".join(said) + "\nNothing else was changed. Checking again:")
        else:
            changed = fix._apply(store, replace, insert)
            where = fix._backup_and_write(folder, changed)
            print("Backup of %s written to %s/" % (", ".join(sorted(changed)), where))
            print("Changed (line numbers are as they were before the change):")
            for note in notes:
                print("  " + note)
            store = workspace.read_workspace(folder)
            if os.path.isdir(os.path.join(folder, "records")):  # a workspace that files by feature keeps doing so (ADR 0049)
                said, store = fix._file_by_feature(store, folder)
                if said:
                    print("Filed by feature, as this workspace keeps its records:\n" + "\n".join(said))
            print("Nothing else was changed. Checking again:")
    later = recordstore.later_format(next((r for r in store["records"] if r["kind"] == "work"), None))
    print("\n".join(_report(store, () if later else facecheck._face_findings(store, args.house))))
    return 0


def _split(store, folder, args):
    """`check --split`: give IDs first (a file is named by its Feature's ID), then file each Feature's records, and say
    what moved and whether the records version did (ADR 0049)."""
    work = next((r for r in store["records"] if r["kind"] == "work"), None)
    if work and recordstore.value(work, "home"):
        print("Not split: this Work's home is a page (%s), and a page carries one file, so its records stay in work.md. To "
              "file records by feature, keep the Work in a folder: take the 'Home' line off the Work, then run this again."
              % recordstore.value(work, "home"))
        return 0
    replace, insert, notes = fix._plan_ids(store)
    if notes:
        where = fix._backup_and_write(folder, fix._apply(store, replace, insert))
        print("Gave IDs first, so each file can be named by its Feature. A backup of the files is in %s/." % where)
        print("\n".join("  " + n for n in notes))
        store = workspace.read_workspace(folder)
    before = baseline.version_of(store)
    said, after = fix._file_by_feature(store, folder)
    if not said:
        print("Nothing to file: %s" % ("every record that belongs to one Feature is already in that Feature's file."
                                      if recordstore.live_features(store) else "there is no Feature yet, and records are filed by Feature."))
        return 0
    print("\n".join(said))
    now = baseline.version_of(after)
    print("Records version: %s, as it was: no record changed, and every brief and approval stands." % now if now == before else
          "Records version: %s (it was %s). No record changed. A brief made before this says it is older than the records: make it "
          "again, and it reads the same." % (now, before))
    print("New records go in work.md as before; %s --fix%s files them." % (findings.CHECK, findings.FOLDER))
    return 0
