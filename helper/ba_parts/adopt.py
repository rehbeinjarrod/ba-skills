"""Adopt: `ba check --adopt <house>`, the checks made once when a house is adopted (ADR 0025).

Owns the report of a house (what it holds, what each template covers, where its briefs go) and every finding
about it, in the catalogue's kinds. It needs no workspace and writes nothing. Must not know: how a brief is
checked against records (facecheck), or how destinations are landed (the adopt-house skill).
"""

USES = ("facetable", "findings", "housefiles", "outbox", "shapes", "status")

import os
import re
import sys

from . import facetable, findings, housefiles, outbox, shapes, status

_LEVEL_NAMES = ("Work", "Feature", "Requirement")
_APPROVALS = ("reply", "page comment")
_GOES = (("sign-off brief", "Sign-off brief"), ("business board", "Business board"), ("delivery board", "Delivery board"))


def _lost_what_a_job_carries(face, cov, store, feature, words, here):
    """A job whose section carries a block or a slot in a shipped template of this face and carries neither here is
    `missing`, naming the job and what it lost. Structural: block kinds and the number of slots, never wording, so a
    house may reword every heading and every slot instruction (ADR 0025)."""
    kept, lost = cov["carries"], {}
    for name in housefiles.House().templates(face):
        shipped = housefiles.House().text("templates/" + name).replace("\r\n", "\n")
        theirs = facetable.build_face(store, shipped, name, words, feature=feature if face["for"] else None, face=face)["coverage"]["carries"]
        for job, c in theirs.items():
            if c["kinds"] or c["slots"]:  # the first shipped form that carries something: two forms' blocks are either-or
                lost.setdefault(job, {"kinds": list(c["kinds"]), "slots": c["slots"], "name": name})
    out = []
    for job in face["jobs"]:
        have, was = kept.get(job, {"kinds": [], "slots": 0, "line": 1}), lost.get(job)
        if job in cov["done"] and was and (was["kinds"] or was["slots"]) and not (have["kinds"] or have["slots"]):
            what = ["{block: %s}" % k for k in was["kinds"]] + (["a slot (> {slot: up to <number> words, from <what it draws on>})"] if was["slots"] else [])
            out.append(findings._problem(
                "missing", here, have.get("line", cov["first"]), what="block or slot under the job '%s' in this template. The shipped template %s has %s there"
                % (job, was["name"], " and ".join(what)), key="job", at="under the heading of the job '%s'" % job, add=" and ".join(what)))
    return out


def _template_checks(house, name, store, feature, words):
    """(the line that says what the template covers, its findings) for one template of the house."""
    face = next(f for f in facetable.FACES.values() if f["templates"].match(name))
    where = house.where("templates/" + name)
    sk = facetable.build_face(store, house.text("templates/" + name).replace("\r\n", "\n"), name, words, where=where,
                    feature=feature if face["for"] else None, face=face)
    cov, here = sk["coverage"], {"file": where}
    found = list(sk["problems"])
    left = {j: v for j, v in cov["omitted"].items() if j in face["jobs"]}
    for job in face["jobs"]:
        if job not in cov["done"] and job not in left and job not in face.get("optional", ()):
            found.append(findings._problem(
                "missing", here, cov["first"], what="section for the job '%s' in this template" % job, key="job",
                at="under a section of this template", add="{job: %s}   To leave the job out instead, add before the first "
                "'## ' heading: {omit: %s, because <reason>}" % (job, job)))
    for job, (reason, line, text) in sorted(left.items(), key=lambda x: x[1][1]):
        if not reason:
            found.append(findings._problem("bad-value", here, line, key="omit", value="{%s: %s}" % ("omit", text), allowed=[],
                                  why="A job left out says why.", write="{omit: %s, because <reason>}" % job))
    found += _lost_what_a_job_carries(face, cov, store, feature, words, here)
    asked = [j for j in face["jobs"] if j not in face.get("optional", ()) or j in cov["done"]]
    stands = "%d of %d jobs done" % (len(cov["done"]), len(asked))
    if left:
        stands += ". Left out: " + ", ".join("%s (%s)" % (j, v[0] or "no reason given") for j, v in left.items())
    undone = [j for j in asked if j not in cov["done"] and j not in left]
    if undone:
        stands += ". Not covered: " + ", ".join(undone)
    return "  templates/%s, %s: %s" % (name, face["title"], stands), found


def _hierarchy_checks(house):
    """(the Hierarchy lines, the findings) for hierarchy.md and the sections of destinations.md it must agree with."""
    text = house.text("hierarchy.md") or ""
    hier, here, found, lines = housefiles.read_hierarchy(text), {"file": house.where("hierarchy.md")}, [], []
    dest = housefiles.read_destinations(house.text("destinations.md") or "")
    seen = {}
    for row in hier["rows"]:
        level = row["level"].lower()
        if level not in housefiles.LEVELS:
            found.append(findings._problem("bad-value", here, row["line"], key="Level", value=row["level"], allowed=list(_LEVEL_NAMES),
                                  why="A level is Work, Feature or Requirement.",
                                  write="one of %s in the first cell" % ", ".join(_LEVEL_NAMES)))
        elif level in seen:
            a, b = seen[level], row["line"]
            found.append(findings._problem(
                "ambiguous", here, b, what="Two rows of this table are for the level '%s' (lines %d and %d)." % (row["level"], a, b),
                one="keep line %d and delete line %d." % (a, b), two="keep line %d and delete line %d." % (b, a),
                check="%s --adopt <this house>" % findings.CHECK))
        else:
            seen[level] = row["line"]
    feature = next((r for r in hier["rows"] if r["level"].lower() == "feature"), None)
    if feature and not feature["delivery"] and (housefiles.section_is_set(dest, "delivery board") or feature["business"]):
        found.append(findings._problem("missing", here, feature["line"], what="item type for a Feature on the delivery board", key="cell",
                              at="in the Delivery board cell of line %d" % feature["line"],
                              add="the item type as the tracker names it. A house with one board uses the Delivery board column"))
    if feature and feature["business"] and feature["delivery"] and not hier["link"]:
        found.append(findings._problem("missing", here, feature["line"], what="'Link' line in this file, and a Feature is on two boards",
                              key="Link", at="after line %d" % (feature["line"] + 1), add="- Link: <the link type's name in the tracker>"))
    if "hierarchy.md" in house.own_files():  # a level with an item type goes nowhere until its board has a project (ADR 0038)
        for row in hier["rows"]:
            for board, cell in (("business", row["business"]), ("delivery", row["delivery"])):
                if cell and row["level"].lower() in housefiles.LEVELS and not housefiles.section_is_set(dest, board + " board"):
                    found.append(findings._problem(
                        "not-given", here, row["line"], key="Project key of the %s board, where %s is %s" % (
                            board, row["level"], _article(cell)),
                        after=row["line"], unknown="the project", add="- Project key: <the key>",
                        says="Items of this level go nowhere until the board has a project: add '- Project key: <the key>' under "
                             "'## %s board' in destinations.md." % board.title()))
    for row in hier["rows"]:
        if row["level"].lower() in housefiles.LEVELS:
            on = ["%s on the %s board" % (t, b) for t, b in ((row["business"], "business"), (row["delivery"], "delivery")) if t]
            if on:
                link = ", linked as '%s'" % hier["link"][0] if hier["link"] and len(on) == 2 and row["level"].lower() == "feature" else ""
                lines.append("  %s: %s%s" % (row["level"].title(), ", ".join(on), link))
    return lines or ["  no item type is set"], found


def _not_set(name, shown):
    """A line of Goes to for a place the house does not set. A sign-off brief may still go to a page its Work names, which
    `status` shows; this report reads the house alone and says so."""
    if name != "sign-off brief":
        return "  %s: not set" % shown
    return "  %s: not set in the house. A Work may name its own parent page, seen with: %s status" % (shown, findings.BA)


def _article(word):
    return ("an " if word[:1].lower() in "aeiou" else "a ") + word


def _destination_checks(house):
    """(the Goes to lines, the findings) for destinations.md."""
    dest, here = housefiles.read_destinations(house.text("destinations.md") or ""), {"file": house.where("destinations.md")}
    business, delivery = housefiles.feature_types(house)
    types = {"business board": business, "delivery board": delivery}
    found, lines = [], []
    if "destinations.md" not in house.own_files():
        # The shipped file stands in, and it is not the person's to edit: one line about this house, not one a key.
        found.append(findings._problem("not-given", {"file": house.own.path if house.own.form == "a pack" else os.path.join(house.own.path, "destinations.md")}, 1, key="destinations.md",
                              says="Briefs go to outbox/ until this house has one. To set where they go, run the adopt-house skill."))
        return [_not_set(name, shown) for name, shown in _GOES], found
    heading = {name: n for n, name in dest["headings"]}
    for line, key, val, where in housefiles.misplaced_arrangements(dest):
        found.append(findings._problem("not-read", here, line, what="'%s: %s' stands %s, where ba does not read it" % (
            key.capitalize(), val, "above the first section" if not where else "under '## %s'" % where.capitalize()),
            how="In destinations.md, move line %d under '## Sign-off brief'%s." % (
                line, "" if "sign-off brief" in dest["sections"] else " (add that heading first)")))
    for name, shown in _GOES:
        sec = dest["sections"].get(name, {})
        get = lambda key: (sec.get(key, ("", 0))[0] if housefiles.given(sec.get(key, ("",))[0]) else "")
        at = lambda key: sec[key][1] if key in sec else heading.get(name, 1)
        keys = ("Space ID", "Parent page ID") if name == "sign-off brief" else ("Project key",)
        for key in keys:
            if not get(key.lower()):
                found.append(findings._problem("not-given", here, at(key.lower()), key=key,
                                      says="Briefs go to outbox/ until it is. To set it, run the adopt-house skill."))
            elif name == "sign-off brief" and not get(key.lower()).isdigit():
                found.append(findings._problem("bad-value", here, at(key.lower()), key=key, value=get(key.lower()), allowed=[],
                                      why="It is the number Confluence gives the %s." % ("space" if key == "Space ID" else "page"),
                                      write="- %s: <the number>" % key))
        approval = get("approval")
        if name == "sign-off brief" and approval and approval not in _APPROVALS:
            found.append(findings._problem("bad-value", here, at("approval"), key="Approval", value=approval, allowed=list(_APPROVALS),
                                  why="It takes one of: %s." % ", ".join(_APPROVALS), write="- Approval: reply"))
        if not housefiles.section_is_set(dest, name):
            lines.append(_not_set(name, shown))
            continue
        state, landed, got, now = housefiles.landing_state(dest, name, types.get(name))
        if name == "sign-off brief":
            where = "under page %s in space %s" % (get("parent page id"), get("space key") or get("space id"))
            tail = ". Approval: " + (approval or "reply")  # said after the proof
        else:
            where, tail = "project " + get("project key"), ""
        if state == "none":
            proof = "Not proved by a test landing"
            found.append(findings._problem("stale", here, heading.get(name, 1), what="The %s section is set and no test landing is recorded" % shown,
                                  how="Not proved by a test landing. Run the adopt-house skill to land again."))
        elif state == "stale":
            found.append(findings._problem(
                "stale", here, at("landed"), what="The Landed line of the %s section names %s, and the house now names %s" % (
                    shown, got or "nothing it can read", now),
                how="Not proved by a test landing. Run the adopt-house skill to land again."))
            proof = "Not proved by a test landing"
        else:
            proof = "Proved by a test landing, %s" % landed[0] if name == "sign-off brief" else \
                "Proved %s with %s" % (landed[0], _article(landed[2]) if len(landed) > 2 else "a test item")
        lines.append("  %s: %s. %s%s" % (shown, where, proof, tail))
    return lines, found


def _brand_line(house):
    top = housefiles.read_destinations(house.text("brand.md") or "")["top"]
    got = lambda key: top.get(key, ("",))[0] if housefiles.given(top.get(key, ("",))[0]) else ""
    parts = [w for w, k in (("logo", "logo"), ("header", "header"), ("footer", "footer")) if got(k)]
    styles = len(outbox._diagram_styles(house, "Process map style") + outbox._diagram_styles(house, "Timeline style"))
    more = "; %s" % status._plural(styles, "diagram style line") if styles else ""  # counted, never checked
    if not parts and not got("organisation"):
        return "Brand: nothing set" + more
    shown = parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1] if parts else "nothing else"
    return "Brand: %s; %s set%s" % (got("organisation") or "no organisation named", shown, more)


def _old_diagram_style(house):
    """A `Diagram style` line in brand.md does nothing since ADR 0041: one `bad-value` each, with the fix. A brief ignores it."""
    found, text = [], housefiles._blank_comments(house.text("brand.md") or "").replace("\r\n", "\n")
    for n, l in enumerate(text.split("\n"), 1):
        m = re.match(r"^-\s*Diagram style\s*:\s*(.*?)\s*$", l.strip(), re.I)
        if m:
            found.append(findings._problem("bad-value", {"file": house.where("brand.md")}, n, key="Diagram style", value=m.group(1),
                                  why="It no longer does anything.", where="line %d" % n,
                                  write="- Process map style: %s (if it was meant for the flow diagram) or - Timeline style: %s "
                                        "(if it was meant for the Gantt chart), or delete the line" % (m.group(1), m.group(1))))
    return found


def _unread(house):
    """Findings for what the house holds that ba never reads: a template named for none of the forms; in a pack,
    any section that is not a house file."""
    names = [f["gloss"] or f["template"] for f in facetable.faces_in_order()]
    found, forms = [], "%s and %s" % (", ".join(names[:-1]), names[-1])
    if not house.own:
        return []
    here = {"file": house.own.path}
    for name in house.own.names():
        if name in housefiles.HOUSE_FILES:
            continue
        inside = name.startswith("templates/") and "/" not in name[10:]
        if inside and any(f["templates"].match(name[10:]) for f in facetable.FACES.values()):
            continue
        if inside or house.own.form == "a pack":
            line = house.own.starts.get(name, 1) if house.own.form == "a pack" else 1
            found.append(findings._problem(
                "not-read", {"file": house.own.where(name) if inside and house.own.form != "a pack" else house.own.path}, line,
                what="%s is not read by ba." % name,
                how=("The templates ba reads are named %s. Rename it, or delete it." % forms) if inside else
                    "The files ba reads are words.md, hierarchy.md, destinations.md, brand.md and templates/%s. "
                    "Rename the section, or delete it." % forms.replace(" and ", " or ")))
    return found


def _words_line(house):
    text = house.own.text("words.md") if house.own else None
    return "words.md (%d rows)" % len(housefiles.Words([("", text)]).rows) if text is not None else None


def adopt(path):
    """`ba check --adopt <house>`: print what the house holds and what is wrong with it. Exit 0 whatever is found, 2
    when the path is neither a folder nor a file."""
    own = housefiles._open(os.path.abspath(path))
    if own is None:
        print("ba check: --adopt names '%s', and there is no such folder or file. Give the house: a folder that holds "
              "words.md and templates/, or a file that holds them as a pack." % path, file=sys.stderr)
        return 2
    house = housefiles.House(os.path.abspath(path), own)
    store, feature = shapes._sample()
    words = house.words()
    mine = house.own_files()
    lacking = [n for n in housefiles.HOUSE_FILES if n not in mine] + [
        "templates/" + n for f in facetable.FACES.values() if not house.templates(f, own_only=True) for n in housefiles.House().templates(f)]
    shown = [(_words_line(house) if n == "words.md" else n) for n in mine]
    out = ["House: %s (%s)" % (path, own.form), "Its own: " + (", ".join(shown) or "nothing"),
           "From the shipped house: " + (", ".join(lacking) or "nothing"), "Templates:"]
    found = []
    for n in mine:
        if n.startswith("templates/"):
            line, more = _template_checks(house, n[10:], store, feature, words)
            out.append(line)
            found += more
    if not any(n.startswith("templates/") for n in mine):
        out.append("  none of its own: the shipped templates are used")
    lines, more = _hierarchy_checks(house)
    out += ["Hierarchy:"] + lines
    found += more
    lines, more = _destination_checks(house)
    out += ["Goes to:"] + lines + [_brand_line(house)]
    found += more + _unread(house) + _old_diagram_style(house)
    for w in words.missing:
        found.append(findings._problem("missing", {"file": words.file or house.where("words.md")}, words.last_line,
                              what="row for the word '%s' in the word list. The brief shows the word as written" % w, key=w,
                              at="after line %d" % words.last_line, add="| %s | <what readers should see> |  |" % w))
    seen = []
    for p in found:
        if p["file"] not in seen:
            seen.append(p["file"])
    for file in seen:
        out += ["", file]
        for p in (x for x in found if x["file"] == file):
            out += ["  line %d: %s: %s" % (p["line"], p["level"], p["message"]), "    Fix: " + p["fix"]]
    nf = len([p for p in found if p["level"] == "finding"])
    out += ["", "Summary: %d finding%s, %d information." % (nf, "" if nf == 1 else "s", len(found) - nf)]
    print("\n".join(out))
    return 0
