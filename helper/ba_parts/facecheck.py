"""Face check: how `check` reads a brief already written, against the records and its template (ADR 0018).

Owns the stamp comparison, fixed-text matching, slot checks and the lints a descriptor names. Advice only.
Must not know: how a brief is written to disk (bundle) or how a skeleton is built beyond calling build_face.
"""

USES = ("baseline", "facetable", "findings", "forecast", "housefiles", "recordstore", "workspace")

import datetime
import difflib
import os
import re
import shlex

from . import baseline, facetable, findings, forecast, housefiles, recordstore, workspace

def _first_difference(piece, region, floor, after_slot=False):
    """(line number, what is there, what to write) for where `region` departs from `piece`.

    `after_slot`: the region opens with the text of a filled slot, which is the writer's and is never
    the line to change."""
    ops = difflib.SequenceMatcher(None, piece, [t for _, t in region], autojunk=False).get_opcodes()
    add = "'%s' on a line of its own, then the line that is there now"
    for tag, i1, i2, j1, j2 in ops:
        if tag == "replace" and after_slot and j1 == 0:
            # The piece's first line was changed or deleted. If changed, it is the last of these lines,
            # recognisably the same line; anything else here is slot text, and the line goes in after it.
            n, there = region[max(j1, j2 - (i2 - i1))]
            same = difflib.SequenceMatcher(None, piece[i1], there).ratio() >= 0.5 or (
                piece[i1].startswith("#") and there.startswith("#"))
            if same:
                return n, there, piece[i1]
            if j2 < len(region):
                return region[j2][0], region[j2][1], add % piece[i1]
            return region[-1][0], region[-1][1], "the line that is there now, then '%s' on a line of its own" % piece[i1]
        if tag in ("replace", "delete"):
            n = region[j1][0] if j1 < len(region) else (region[-1][0] if region else floor)
            there = region[j1][1] if j1 < len(region) else ""
            if tag == "delete" or j1 >= len(region):
                return n, there, add % piece[i1] if there else piece[i1]
            return n, there, piece[i1]
    for tag, i1, i2, j1, j2 in ops:
        if tag == "insert" and 0 < i1 < len(piece):
            return region[j1][0], region[j1][1], "nothing: delete the line, it is not in the template"
    n = region[0][0] if region else floor
    return n, region[0][1] if region else "", piece[0]


def _match_pieces(pieces, face):
    """Find the fixed pieces in order. Returns (contents, failure): the text of each slot as
    [(line number, text)], or None and the (piece, region, whether a slot comes before it) that did not match."""
    P = [[t.rstrip() for t in p if t.strip()] for p in pieces]
    texts = [t for _, t in face]
    contents, pos = [], 0  # contents: [{"lines": [(n, text)], "after": last line of the piece before}]
    for k, piece in enumerate(P):
        last = k == len(P) - 1
        if k == 0:
            at = 0 if texts[:len(piece)] == piece else None
        elif last:
            at = len(texts) - len(piece) if len(texts) - len(piece) >= pos and texts[len(texts) - len(piece):] == piece else None
        else:
            at = next((x for x in range(pos, len(texts) - len(piece) + 1) if texts[x:x + len(piece)] == piece), None)
        if at is None:
            return None, (piece, face[pos:], k > 0)
        if k:
            contents.append({"lines": face[pos:at], "after": face[pos - 1][0] if pos else 0})
        pos = at + len(piece)
    return contents, None


def _only_apart_differs(skeleton, face):
    """True when the brief matches the skeleton everywhere but inside the blocks built from a section the records
    version leaves out (the approval block, the forecast's blocks): an approval was recorded, or actuals were read, (or
    the table edited) after the brief was made. Each block is cut out like a slot and the pieces either side of it
    are looked for in order."""
    pieces, cur, cut = [], [], False
    for text, kind in zip(skeleton["lines"], skeleton["kinds"]):
        hole = kind in ("approval", "apart") or isinstance(kind, int)
        if hole and not cut:
            pieces.append(cur)
            cur = []
        elif not hole:
            cur.append(text)
        cut = hole
    pieces.append(cur)
    if "approval" not in skeleton["kinds"] and "apart" not in skeleton["kinds"]:
        return False
    return _match_pieces(pieces, face)[0] is not None


def _made_before_where_it_lives(store, house, kind, name, record, face):
    """True when the brief matches what the records give with the lines that say where a record lives (LIVES_AT:
    a tracker item, a business item) left out: the item was recorded after the brief was made, and the brief shows
    it. Such a line leaves the records version alone (ADR 0011), so the stamp cannot say it; the fix is to make the
    brief again, never to edit its table by hand."""
    # The lines stay, so the records version and the stamp stay the same; their values are blank, so the brief shows none.
    leave = lambda r: dict(r, fields={k: dict(v, value="") if k in baseline.LIVES_AT.get(r["kind"], ()) else v for k, v in r["fields"].items()})
    work = next((r for r in store["records"] if r["kind"] == "work"), None)
    reqs = recordstore.belongs_to(store, record)["requirements"] if record is not None and record["kind"] == "feature" else []
    for who in ([record], [work], [record, work], reqs, reqs + [record, work]):  # the Feature's lines, the Work's, its requirements', or all
        who = [r for r in who if r is not None]
        plain = dict(store, records=[leave(r) if any(r is w for w in who) else r for r in store["records"]])
        mine = plain["records"][store["records"].index(record)] if record is not None else None
        skeleton = facetable.build_face(plain, house.template(kind, name).replace("\r\n", "\n"), name, house.words(), feature=mine, face=kind, house=house)
        if _match_pieces(skeleton["pieces"], face)[0] is not None:
            return True
    return False


def _made_before_an_approval(store, house, kind, name, record, face):
    """True when the brief matches what the records give with fewer of the Work's approvals recorded. The `changes`
    block depends on which baseline each approver approved, and an approval is outside the records version, so one
    recorded after the brief was made leaves the stamp alone and the block behind. Only a block that is as it was
    for an earlier set of approvals is behind; an edit is not."""
    work = next((r for r in store["records"] if r["kind"] == "work"), None)
    if "changes" not in kind["blocks"] or not work:
        return False
    for k in range(len(work["approvals"]) - 1, -1, -1):
        earlier = dict(work, approvals=work["approvals"][:k])
        plain = dict(store, records=[earlier if r is work else r for r in store["records"]])
        skeleton = facetable.build_face(plain, house.template(kind, name).replace("\r\n", "\n"), name, house.words(),
                              feature=record, face=kind, house=house)
        if _match_pieces(skeleton["pieces"], face)[0] is not None:
            return True
    return False


def _face_findings(store, option=None):
    # The briefs ba writes are the ones it checks: a file in faces/ that a descriptor in FACES names, and for a face
    # made for a record, whose record exists. Any other file in faces/ is the person's own.
    folder = store["folder"]
    if not folder:
        return []
    faces = os.path.join(folder, "faces")
    names = sorted(os.listdir(faces)) if os.path.isdir(faces) else []
    mine = []
    for kind in facetable.FACES.values():
        for name in names:
            m = kind["on_disk"].match(name)
            if not m or not os.path.isfile(os.path.join(faces, name)):
                continue
            record = next((r for r in store["records"] if r["kind"] == kind["for"] and r["id"]
                           and r["id"].lower() == m.group(1).lower()), None)
            if kind["for"] is None or record is not None:
                mine.append(("faces/" + name, kind, record))
    if not mine:
        return []
    work = next((r for r in store["records"] if r["kind"] == "work"), recordstore._new_record("work", "", "work.md", 1))
    house, _, _ = housefiles._house(folder, work, option)
    found = []
    for rel, kind, record in mine:
        found += _check_face(store, rel, workspace.read_text(os.path.join(folder, *rel.split("/"))), house or housefiles.House(), option,
                             kind, record)
    return found


def _check_face(store, rel, text, house, option, kind, record=None):
    """Check one brief against the records. `kind` is its descriptor in FACES; `record` the record it is made
    for, if it is made for one."""
    lines, here, found = recordstore._LINE.findall(text), {"file": rel}, []
    target = record["id"] if record is not None else None
    again = lambda name, bname="": _face_cmd(kind, target, option, bname, name)
    face = facetable._texts(lines)
    m = facetable._STAMP.match(face[-1][1]) if face else None
    for n, t in face:
        if t.startswith("> {slot:"):
            heading = next((h for hn, h in reversed([x for x in face if x[0] < n]) if h.startswith("## ")), "the top")
            end = n
            while end < len(lines) and lines[end].lstrip().startswith(">"):
                end += 1
            found.append(findings._problem(
                "missing", here, n, what="text for the slot under '%s'" % heading, key="slot", at="in place of lines %d to %d "
                "(the slot and the quoted lines under it)" % (n, end),
                add="the passage the quoted lines ask for, then run: %s%s" % (findings.CHECK, findings.FOLDER)))
    if not m:
        return found + [findings._problem(
            "not-read", here, len(lines) or 1,
            what="There is no stamp line ('Made from records version ...') at the end of this brief, so it cannot be "
                 "compared with the records.",
            how="Run: %s   It makes the brief again with its stamp, carries the passages you wrote into it, and keeps "
                "a copy of this one in backup/.%s" % (again(""), kind["form_hint"]))]
    version, name = m.group("v") or m.group("bv"), m.group("t")
    bname = m.group("b") or ""
    if bname:
        base, why = baseline._read_baseline(store, bname)
        if base is None:
            return found + [findings._problem(
                "not-read", here, face[-1][0],
                what="The stamp names baseline '%s', which is not in baselines/, so the brief cannot be compared with it." % bname,
                how="Make the brief from the working records instead: %s" % _face_cmd(kind, target, option, "", name))]
        store = base
        if record is not None:
            record = next((r for r in store["records"] if r["kind"] == record["kind"] and r["id"] == record["id"]), None)
            if record is None:
                return found + [findings._problem(
                    "not-read", here, face[-1][0],
                    what="Baseline '%s' does not hold this Feature, so the brief cannot be compared with it." % bname,
                    how="Make the brief from the working records instead, or from a baseline that holds it: %s"
                        % _face_cmd(kind, kind["on_disk"].match(os.path.basename(rel)).group(1), option))]
    if not bname and version != baseline.version_of(store) and version == baseline.earlier_version(store):
        return []  # made by an earlier release from these same records: `check` says so once, for all such briefs (ADR 0049)
    if version != baseline.version_of(store):
        return [findings._problem(
            "stale", here, face[-1][0], old=version, new=baseline.version_of(store),
            what="The records changed since this brief was made",
            how="Run: %s   It makes a fresh brief, carries the passages you wrote into it, and keeps a copy of "
                "this one in backup/. Read each passage again against the changed records." % again(name, bname))]
    path = house.templates(kind).get(name)
    if not path:
        forms = ", ".join(housefiles._form_names(kind, house, "own") or ())
        return found + [findings._problem(
            "not-read", here, face[-1][0],
            what="The stamp names the template '%s' and the house has no template with that name, so the fixed text "
                 "cannot be compared.%s" % (name, "" if option else " (If the brief was made with --house <folder>, "
                 "check it the same way: %s --house <folder>.)" % (findings.CHECK + findings.FOLDER)),
            how=kind["missing_template_fix"].format(bundle=_face_cmd(kind, target, option), forms=forms,
                                                    again=again(name)))]
    skeleton = facetable.build_face(store, house.template(kind, name).replace("\r\n", "\n"), name, house.words(), where=path, feature=record, face=kind, house=house)
    contents, failure = _match_pieces(skeleton["pieces"], face)
    if failure and "apart" in skeleton["kinds"] and _only_apart_differs(skeleton, face):
        at = next((n for n, t in face if t == skeleton["approval heading"]), face[-1][0])
        found.append(findings._problem("stale", here, at, what=kind["behind"][0], how=kind["behind"][1] % again(name, bname)))
    elif failure and _only_apart_differs(skeleton, face):
        at = next((n for n, t in face if t == skeleton["approval heading"]), face[-1][0])
        found.append(findings._problem(
            "stale", here, at,
            what="The approval table in this brief is behind the Work's '### Approvals', or was changed by hand",
            how="The table is ba's to write, from the items under '### Approvals' on the Work; do not edit it in the "
                "brief. Run: %s   It writes the table again and carries the passages you wrote into it. (An approver's "
                "answer is recorded on the Work: - <name>: approved, <date>, records version %s, \"<their words>\")"
                % (again(name, bname), version)))
    elif failure and _made_before_where_it_lives(store, house, kind, name, record, face):
        found.append(findings._problem(
            "stale", here, face[-1][0],
            what="A tracker item was recorded after this brief was made, or a requirement was held back, and the brief shows neither",
            how="Run: %s   It writes the brief again as the records now stand and carries the passages you wrote into it. Do not "
                "edit the tables by hand." % again(name, bname)))
    elif failure and _made_before_an_approval(store, house, kind, name, record, face):
        found.append(findings._problem(
            "stale", here, face[-1][0],
            what="An approval was recorded after this brief was made, so what it says changed since the approval is behind",
            how="Run: %s   It writes the brief again with the changes as they stand and carries the passages you wrote "
                "into it. Do not edit that table by hand." % again(name, bname)))
    elif failure:
        piece, region, after_slot = failure
        n, there, write = _first_difference(piece, region, face[0][0] if face else 1, after_slot)
        found.append(findings._problem(
            "bad-value", here, n, key="Fixed text", value=there[:60] + ("..." if len(there) > 60 else ""), allowed=[],
            why="This part comes from the records and the template and is not edited by hand. "
                "(To start again, run %s; the passages you wrote are carried over.)" % again(name, bname),
            write=write))
    else:
        for slot, got in zip(skeleton["slots"], contents):
            content = got["lines"]
            if any(t.startswith("> {slot:") for _, t in content):
                continue  # still empty: reported above
            if not content:
                found.append(findings._problem(
                    "missing", here, got["after"] + 1, what="text for the slot under '%s'" % slot["heading"], key="slot",
                    at="after line %d" % got["after"], add="up to %s words. Then run: %s%s" % (slot["cap"], findings.CHECK, findings.FOLDER)))
                continue
            words = len(" ".join(re.sub(r"^\s*>\s?", "", t) for _, t in content).split())
            if slot["cap"] and words * facetable.SLOT_OVER[1] > slot["cap"] * facetable.SLOT_OVER[0]:
                found.append(findings._problem(
                    "bad-value", here, content[0][0], key="Slot", value="%d words" % words, allowed=[],
                    why="The slot under '%s' aims for %d words, and this is more than a quarter over."
                        % (slot["heading"], slot["cap"]),
                    write="the same passage in about %d words" % slot["cap"],
                    where="line %d" % content[0][0] if content[-1][0] == content[0][0]
                    else "lines %d to %d" % (content[0][0], content[-1][0])))
    for lint in kind["lints"]:
        found += LINTS[lint](kind, record, text, here, skeleton, None if failure else contents)
    inside = set(skeleton["lines"])
    limit = next((k for k, t in enumerate(lines) if skeleton["trace"] and t.strip() == skeleton["trace"]), len(lines))
    for n, raw in enumerate(lines[:limit], 1):
        ids = facetable._ID_IN_TEXT.findall(raw)
        if ids and raw.rstrip() not in inside:
            found.append(findings._problem(
                "bad-value", here, n, key="ID", value=", ".join(ids), allowed=[],
                why=kind["ids_why"],
                write="the same sentence without %s (name the record by its name)" % ", ".join(ids)))
    return found


def _lint_size(kind, record, text, here, skeleton, *_):
    """A Feature too large to hand over as one piece (ADR 0045). What is counted is what slicing could make smaller: the
    characters of the blocks the descriptor calls the Feature's own. Past the face's size that is a finding whose fix is
    to slice. When only the whole brief is past it, slicing would not help: one line of information names both figures
    and the largest block that is not the Feature's own."""
    size, sizes = len(text.replace("\r\n", "\n")), skeleton.get("sizes", {})
    own = sum(n for k, n in sizes.items() if k in kind["own"])
    shown = "%d characters, about %d tokens, of which %d characters are this Feature's own requirements, measures, examples and flow" % (
        size, size // 4, own)
    if own > kind["max_chars"]:
        return [findings._problem(
            "bad-value", here, 1, key="Size", value=shown, allowed=[],
            why="A Feature's own part of a handover brief is kept under %d characters (about %d tokens), and this is over. It is too "
                "large for engineers to specify as one piece, and cutting text would cut what the business said."
                % (kind["max_chars"], kind["max_chars"] // 4), fixfile=record["file"], where="the Feature records and their requirements",
            write="%s '%s' replaced by its parts: write each part as a new Feature record with '- Sliced from: %s', "
                  "point each requirement's '- Feature:' line at the part it belongs to, set '- Status: withdrawn' on %s, "
                  "then make a brief for each part with: %s bundle handover <the part's ID>%s"
                  % (record["id"], record["name"], record["id"], record["id"], findings.BA, findings.FOLDER))]
    if size <= kind["max_chars"]:
        return []
    rest = sorted(((n, k) for k, n in sizes.items() if k not in kind["own"]), reverse=True)
    largest = " The largest block that is not the Feature's own is '%s', %d characters." % (rest[0][1], rest[0][0]) if rest else ""
    return [findings._problem(
        "bad-value", here, 1, level="info", key="Size", value=shown, allowed=[],
        why="The whole brief is over %d characters, and the Feature's own part is not." % kind["max_chars"],
        says="Nothing to do to the Feature: slicing it would not make this brief shorter.%s A house may leave a section out of "
             "its handover template, with a reason." % largest)]


_DATE_IN_TEXT = re.compile(r"\b(?:(\d{1,2}) (%s) (\d{4})|(\d{4})-(\d{2})-(\d{2}))\b" % "|".join(forecast.MONTHS))


def _dates_in(text):
    """[(the date as written, the date)] for each `<day> <month name> <year>` and `YYYY-MM-DD` in the text. A day that
    is not on the calendar is left out. It compares figures, as the ID lint does, and reads no wording."""
    out = []
    for m in _DATE_IN_TEXT.finditer(text):
        try:
            day = (datetime.date(int(m.group(3)), forecast.MONTHS.index(m.group(2)) + 1, int(m.group(1))) if m.group(1) else
                   datetime.date(int(m.group(4)), int(m.group(5)), int(m.group(6))))
        except ValueError:
            continue
        out.append((m.group(0), day))
    return out


def _lint_dates(kind, record, text, here, skeleton, contents):
    """A date in a passage that is in none of the helper's lines of the plan was worked out by the writer: the dates are
    the helper's (ADR 0031). Needs the passages found, so it says nothing when the fixed text did not match."""
    if contents is None:
        return []
    plan = {day for line, tag in zip(skeleton["lines"], skeleton["kinds"]) if not isinstance(tag, int) for _, day in _dates_in(line)}
    return [findings._problem(
        "bad-value", here, n, key="Date", value=shown, allowed=[],
        why="This date is in none of the tables of the plan. The dates are worked out by ba, and a passage copies one of them.",
        write="the same sentence with a date from the tables above, or without the date")
        for got in contents for n, t in got["lines"] if not t.startswith("> {slot:") for shown, day in _dates_in(t) if day not in plan]


# The checks a descriptor may name in its `lints`: each takes (descriptor, record, text, where, skeleton, the passages
# found or None) and returns findings.
LINTS = {"size": _lint_size, "dates": _lint_dates}


def _face_cmd(kind, target, option, baseline="", template_name=""):
    """The command that makes a brief again, as this run was started: `kind` is its descriptor, `target` the ID of
    the record it is made for, `template_name` the template it was made from (a form is read from it)."""
    form = re.match(r"^signoff-(.+)\.md$", template_name or "") if kind["forms"] else None
    return (findings.BA + " " + kind["usage"] + (" " + target if target else "") + findings.FOLDER + (" --form %s" % form.group(1) if form else "") +
            (" --house %s" % shlex.quote(option) if option else "") + (" --baseline %s" % baseline if baseline else ""))
