"""Status: the `status` verb, and the size of the work (ADR 0023). Computed from the records and the files
beside them; it writes nothing.

Owns size_of and the lines of the report with the next steps. Must not know: how a brief is made, only whether
one exists and how old it is; or how a chaser is worded (chasers, which it calls for `--chasers`).
"""

USES = ("baseline", "chasers", "check", "facecheck", "facetable", "findings", "fix", "forecast", "housefiles", "outbox", "recordstore", "workspace")

import os

from . import baseline, chasers, check, facecheck, facetable, findings, fix, forecast, housefiles, outbox, recordstore, workspace

# ---------------------------------------------------------------------------
# Size, and status (blueprint section 7). Size is read from the Work's yes or no lines and nowhere else.
# Nothing in check or bundle reads it: the first capture is never held up by size.
# ---------------------------------------------------------------------------

def size_of(store):
    """('Small', 'Medium' or 'Large', the size lines that say yes). `Several features: yes` is Large and is named
    first; else any of the four signals at yes is Medium; else Small. An absent line is no (ADR 0032). This is the
    one place size is worked out."""
    work = next((r for r in store["records"] if r["kind"] == "work"), None)
    yes = [recordstore.label(s) for s in (recordstore.SEVERAL,) + recordstore.SIGNALS if work and recordstore.value(work, s) == "yes"]
    return ("Large" if work and recordstore.value(work, recordstore.SEVERAL) == "yes" else "Medium" if yes else "Small"), yes


def _plural(n, word, many=None):
    return "%d %s" % (n, word if n == 1 else many or word + "s")


def _counts_line(store, kind):
    recs = [r for r in store["records"] if r["kind"] == kind]
    if kind == "observed":
        words, order = [recordstore.standing_of(r) for r in recs], ("unconfirmed", "intended", "accidental", "defect", "withdrawn")
    elif kind == "question":
        words = ["open" if not recordstore.value(r, "answer") and not recordstore.value(r, "working answer") else
                 "answered" if recordstore.value(r, "answer") else "assumed" for r in recs]
        order = ("open", "assumed", "answered")
    else:
        words, order = [recordstore.status_of(r) for r in recs], ("confirmed", "draft", "withdrawn")
    kinds = sorted(set(words), key=lambda w: order.index(w) if w in order else len(order))
    return "  %s %d: %s" % (recordstore.label(kind), len(recs), ", ".join("%d %s" % (words.count(w), w) for w in kinds))


def _owes(q, assumed=False):
    """Who owes the answer to a question (ADR 0033): its `Owner`, and nobody else. The person who raised it is named
    for the analyst's sake, never as the one to ask."""
    if recordstore.value(q, "owner"):
        return "owner " + recordstore.value(q, "owner")
    return "no owner, raised by " + recordstore.value(q, "raised by") if recordstore.value(q, "raised by") and not assumed else "no owner"


# ---------------------------------------------------------------------------
# Dates and ages (ADR 0033). A date is worked with only when it is written YYYY-MM-DD and is not after today;
# anything else is kept and shown as written, with no age. A missing or odd date is never a finding.
# ---------------------------------------------------------------------------

def _age(text):
    """Whole days from a `YYYY-MM-DD` to today, or None for any other form or a date after today."""
    day, today = forecast._date(text), forecast._date(baseline._today())
    return (today - day).days if day and day <= today else None


def _days(n):
    return "today" if n == 0 else _plural(n, "day")


def _age_shown(text):
    """`21 days, since 2024-03-04` for status; `since 11 March` for a date it cannot age; '' for no date."""
    text, n = text.strip(), _age(text)
    return "" if not text else ("%s, since %s" % (_days(n), text) if n is not None else "since " + text)


def _when(text, verb):
    """A chaser's date: `Open since 4 March 2024 (21 days).`, or as written with no age, or '' for no date."""
    text, n = text.strip(), _age(text)
    if not text:
        return ""
    return "%s %s (%s)." % (verb, forecast.show_date(forecast._date(text)), _days(n)) if n is not None else "%s %s." % (verb, text)


def _ago(text):
    """`3 days ago` for a sending date it can age; '' when it cannot."""
    n = _age(text)
    return "" if n is None else "today" if n == 0 else "%s ago" % _days(n)


def _asked(q):
    """True for a Question the analyst has said they asked and that has no answer: it is waiting on a reply (ADR 0038)."""
    return q["kind"] == "question" and bool(recordstore.value(q, "asked")) and not recordstore.value(q, "answer")


def _open_questions(store):
    return [q for q in store["records"] if q["kind"] == "question" and not recordstore.value(q, "answer") and not recordstore.value(q, "working answer")
            and not _asked(q)]


def _waiting_on_reply(store):
    """The Questions asked and not yet answered, in store order."""
    return [q for q in store["records"] if _asked(q)]


def _awaiting_verdict(store):
    """The Observed records no person has given a verdict on, and that were not seen wrongly (ADR 0035)."""
    return [r for r in store["records"] if r["kind"] == "observed" and recordstore.standing_of(r) == "unconfirmed"]


def _assumptions(store):
    return [q for q in store["records"] if q["kind"] == "question" and recordstore.value(q, "working answer") and not recordstore.value(q, "answer")
            and not _asked(q)]


def _about_names(store, q):
    names = {r["id"]: r["name"] for r in store["records"] if r["id"]}
    return [names[x] for x in q["about"] if x in names]


def held_up(store, record):
    """The names of the Features, not withdrawn, that a record's `About` line names: the Feature itself, one of its
    requirements that is not withdrawn, or one of its Flows (ADR 0033). A record about the Work alone, or about
    nothing, holds nothing up by name. The one place this is worked out."""
    about = {x.lower() for x in record["about"]}
    out = []
    for f in store["records"]:
        if f["kind"] != "feature" or recordstore.status_of(f) == "withdrawn" or not about:
            continue
        mine = recordstore.belongs_to(store, f)
        if any(record is x for x in mine["questions"] + mine["observed"]):
            out.append(f["name"])
    return out


def _stamp_of(store, rel):
    """How the brief at `rel` in the workspace stands: ('none', None) when there is no file, ('unreadable', None)
    when it is not UTF-8, ('unstamped', None) when it ends with no stamp, else ('stamped', the stamp's match)."""
    path = os.path.join(store["folder"], *rel.split("/"))
    if not os.path.isfile(path):
        return "none", None
    try:
        lines = facetable._texts(recordstore._LINE.findall(workspace.read_text(path)))
    except workspace.Unreadable:
        return "unreadable", None
    m = facetable._STAMP.match(lines[-1][1]) if lines else None
    return ("stamped", m) if m else ("unstamped", None)


def _status_face(store, face, label):
    """How a brief of the whole Work stands, as a line, or None when there is no file (ADR 0029: the Scope brief
    and the Delivery plan are shown once they exist, as the sign-off brief is)."""
    rel = facetable.face_file(face)
    how, m = _stamp_of(store, rel)
    if how == "none":
        return None
    if how == "unreadable":
        return "%s: %s, could not be read as UTF-8 text" % (label, rel)
    if how == "unstamped":
        return "%s: %s, with no stamp, so its age is not known" % (label, rel)
    if m.group("b"):
        return "%s: %s, made from baseline %s%s" % (label, rel, m.group("b"),
                                                   ", frozen with a waiver: " + m.group("w") if m.group("w") else "")
    return "%s: %s, made from the working records, %s" % (
        label, rel, "up to date" if baseline.same_version(store, m.group("v")) else "older than the records")


def _status_whole_brief(store, face):
    """A brief of the whole Work, as a line once it exists. The records version leaves out a section such a brief may draw
    on (`apart`), so it can be behind that section with the version unchanged: check says so, and so does this line."""
    line = _status_face(store, face, face["word"])
    stale = face["apart"] and any(p["code"] == "stale" and p["file"] == facetable.face_file(face) for p in facecheck._face_findings(store))
    return line[:-len("up to date")] + "older than " + face["older_than"] if line and stale and line.endswith("up to date") else line


def _status_delivery(store):
    """The Delivery line, once the forecast can be worked out: where it ends, and how it stands against the actuals."""
    fc = forecast.forecast_for(store)
    if not fc["ok"]:
        return []
    last = fc["rows"][-1]
    out = ["forecast finish " + (forecast.show_date(last["early"]) if last["early"] == last["late"] else
                                 "%s to %s" % (forecast.show_date(last["early"]), forecast.show_date(last["late"])))]
    if fc["read"]:
        said = {"earlier": "earlier than the forecast", "within": "within the forecast", "later": "later than the forecast"}
        out += ["%d of %d features finished" % (fc["finished"], len(fc["rows"])),
                "at the pace so far %s (%s)" % (forecast.show_date(fc["last"][0]), said[fc["last"][1]]) if fc["last"] else "too early to say a pace",
                "actuals read " + forecast.show_date(fc["read"])]
    return ["Delivery: " + "; ".join(out)]


def _status_brief(store):
    return _status_face(store, facetable.FACES["signoff"], "Brief") or "Brief: none yet. Make one: " + findings.BUNDLE + findings.FOLDER


def _feature_reqs(store, feature):
    """The requirements that are not withdrawn and name this Feature on their `Feature` line."""
    return [r for r in recordstore.belongs_to(store, feature)["requirements"] if recordstore.status_of(r) != "withdrawn"]


def _status_landed(house):
    """The Landed line: for each section that is set, the date of the test landing that proved it, or that none has."""
    dest, (business, delivery) = house.places(), housefiles.feature_types(house)
    types, out = {"business board": business, "delivery board": delivery}, []
    for name in housefiles.SECTIONS:
        if housefiles.section_is_set(dest, name):
            state, parts, _, _ = housefiles.landing_state(dest, name, types.get(name))
            out.append("%s %s" % (name, parts[0] if state == "proved" else "not proved"))
    return ["Landed: " + "; ".join(out)] if out else []


def _status_house(store, work):
    """The House and Goes to lines (ADR 0025): which house the briefs are made from, and where they go."""
    house, problems, _ = housefiles._house(store["folder"], work or recordstore._new_record("work", "", "work.md", 1), None)
    ref = recordstore.value(work, "house") if work else ""
    shown = "%s (not read: see check; the shipped house is used)" % ref if problems else house.line()
    return ["House: " + shown, "Goes to: " + housefiles.goes_to(house)] + _status_landed(house)


def _status_published(store, work):
    """The Published lines: the last sending of each face, and whether it was made from the records as they are."""
    sent = outbox.last_sent(work)
    if not sent:
        return []
    return ["Published:"] + ["  %s: %s, sent %s, %s: %s. %s" % (
        face, outbox.sent_what(i), i["date"], i["from"], "current" if outbox.sent_is_current(store, i) else "made from earlier records",
        i["link"]) for face, i in sent.items()]


def _status_linked(work):
    """The Linked documents line: how many documents another team keeps are named on the Work, and what each is called."""
    docs = work["linked documents"] if work else []
    return ["Linked documents: %d (%s)" % (len(docs), ", ".join(d["text"].partition(":")[0].strip() for d in docs))] if docs else []


def _status_features(store):
    """The Features lines, once a Feature record exists (ADR 0024)."""
    recs = store["records"]
    if not any(r["kind"] == "feature" for r in recs):
        return []
    live = recordstore.live_features(store)
    out = ["Features: %d" % len(live)]
    held = lambda f: len([r for r in _feature_reqs(store, f) if recordstore.held_back(r)])
    out += ["  %s%s (%s): %s%s%s" % (r["id"] + " " if r["id"] else "", r["name"], recordstore.status_of(r),
                                      _plural(len(_feature_reqs(store, r)), "requirement"),
                                      ", %d held back" % held(r) if held(r) else "",
                                      "" if r["file"] == "work.md" else ", in " + r["file"]) for r in live]
    out += ["  %s%s (%s): kept, sliced into %s%s" % (
        r["id"] + " " if r["id"] else "", r["name"], recordstore.status_of(r), ", ".join(p["id"] or p["name"] for p in recordstore._parts_of(store, r)),
        "; tracker item " + recordstore.value(r, "tracker") if recordstore.value(r, "tracker") else "")
        for r in recs if r["kind"] == "feature" and recordstore.kept_original(store, r)]
    return out + _status_grouping(store)


NOT_YET_SHOWN = 10  # how many requirements not yet in a feature `status` names before it gives a count


SPLIT_PAST = 40  # records in work.md past which it is too long, and `status` offers to file them by feature (ADR 0011, 0049, 0066)


def _status_file(store, work):
    """One line for a Work whose home is a page, once work.md holds more than SPLIT_PAST records and a Feature that counts:
    a page carries one file, so they stay in one. Filing them by feature in a folder is offered as upkeep instead."""
    mine = [r for r in store["records"] if r["file"] == "work.md"]
    if len(mine) <= SPLIT_PAST or not recordstore.live_features(store) or not (work and recordstore.value(work, "home")):
        return []
    return ["Records file: work.md holds %d records in %d lines. Its home is a page, and a page carries one file, so they "
            "stay in one." % (len(mine), len(store["files"]["work.md"]))]


def _status_upkeep(store, work, size):
    """The one addition an older workspace is walked through next (ADR 0066), as one line for the reply, or nothing: the
    glossary first, then, once it is there, a long work.md filed by feature. Filing is offered only when it moves nothing
    a brief or an approval cites: no ID to give first, and no citation of the version as 0.3.0 reckoned it. Writes nothing."""
    if not work:
        return []
    if size != "Small" and not work["glossary"]:
        return ["Upkeep: This Work has no glossary of the business's words. One can be drafted from the records for you "
                "to correct."]
    mine = [r for r in store["records"] if r["file"] == "work.md"]
    if len(mine) <= SPLIT_PAST or recordstore.value(work, "home") or not fix._plan_filing(store) or fix._plan_ids(store)[2] \
            or check._earlier_reckoning(store):
        return []
    return ["Upkeep: work.md holds %d records in %d lines. Each feature's records can be filed in a file of their own; "
            "no record changes and every approval stands." % (len(mine), len(store["files"]["work.md"]))]


def _status_grouping(store):
    """How the requirements to deliver stand in the grouping into features: counts, never findings (ADR 0044). One line
    for those in a feature, then one each, only when it has something, for those that hold for the whole work, are
    deliberately in none, and are not yet in a feature; the last names at most NOT_YET_SHOWN and then gives a count."""
    deliver = recordstore.to_deliver(store)
    by = {k: [r for r in deliver if recordstore.grouping_of(store, r) == k] for k in ("feature", "held", "all", "none", "not yet")}
    out = ["In a feature: %d of %d requirements to deliver" % (len(by["feature"]), len(deliver))]
    if by["held"]:  # the reason and the name are shown as written; nothing reads them (ADR 0046)
        out.append("  Held back: %d" % len(by["held"]))
        out += ["    - %s (%s): %s%s" % (r["name"], ", ".join(f["name"] for f in recordstore.features_of(store, r)), recordstore.value(r, "held back because"),
                                        " Said by " + recordstore.value(r, "held back by") if recordstore.value(r, "held back by") else "") for r in by["held"]]
    if by["all"]:
        out.append("  Hold for the whole work: %d" % len(by["all"]))
    if by["none"]:
        out.append("  Deliberately in none: %d (%s)" % (len(by["none"]), "; ".join(
            r["name"] + (": " + recordstore.left_out_of_features(r) if recordstore.left_out_of_features(r) else "") for r in by["none"])))
    if by["not yet"]:
        shown = [r["name"] + _names_no_feature(store, r) for r in by["not yet"][:NOT_YET_SHOWN]]
        more = len(by["not yet"]) - len(shown)
        out.append("  Not yet in a feature: %d (%s%s)" % (len(by["not yet"]), ", ".join(shown), ", and %d more" % more if more else ""))
    return out


def _names_no_feature(store, req):
    """` (its Feature line names 'X', which is not a Feature record)` for a requirement not yet in a feature whose line
    names something, so a slip in a name is seen where the count is; '' with no line."""
    parts = recordstore.feature_parts(req)
    if not parts:
        return ""
    f = recordstore.feature_named(store["records"], parts[0])
    into = ", ".join(" ".join(x for x in (p["id"], "'%s'" % p["name"]) if x) for p in recordstore._parts_of(store, f)) if f is not None else ""
    why = ("is not a Feature record" if f is None else "was sliced into " + into if into else "is withdrawn")
    return " (its Feature line names '%s', which %s)" % (parts[0], why)


def _status_withdrawn(store):
    """The withdrawn records and why each went (ADR 0011): its `Withdrawn because` line, or for a Feature that was
    sliced, its parts. Nothing when no record is withdrawn."""
    gone = [r for r in store["records"] if r["kind"] != "question" and recordstore.status_of(r) == "withdrawn"]
    out = ["Withdrawn: %d" % len(gone)] if gone else []
    for r in gone:
        parts = recordstore._parts_of(store, r) if r["kind"] == "feature" else []
        why = recordstore.value(r, "withdrawn because") or (
            "sliced into " + "; ".join(" ".join(x for x in (p["id"], p["name"]) if x) for p in parts) if parts else
            "")
        out.append("  - %s%s" % (" ".join(x for x in (r["id"], r["name"]) if x), ": " + why if why else ""))
    return out


def _handover_state(store, feature):
    """('none' | 'older' | 'current' | 'unknown', the brief's path relative to the workspace) for a feature's handover brief."""
    rel = facetable.face_file(facetable.FACES["handover"], feature)
    if not feature["id"]:
        return "none", rel
    how, m = _stamp_of(store, rel)
    if how == "none":
        return "none", rel
    if how != "stamped":
        return "unknown", rel
    return ("current" if baseline.same_version(store, m.group("v") or m.group("bv")) or m.group("b") else "older"), rel


def _sign_offs(store, work, waiting):
    """[(approver, the sending or None, their last answer or None)]: who owes a yes to the sign-off brief as it was
    last sent (ADR 0033). It is owed when that sending was made from the records as they are and the approver's last
    answer is not an approval of them. With nothing under `### Published` (a brief handed over by hand) it is owed when
    faces/signoff.md is stamped and current; there is then no date and no link."""
    if not work or not waiting:
        return []
    item = outbox.last_sent(work).get("signoff")
    if item and not outbox.sent_is_current(store, item):
        return []
    if not item:
        how, m = _stamp_of(store, facetable.face_file(facetable.FACES["signoff"]))
        if how != "stamped" or not baseline.same_version(store, m.group("v") or m.group("bv")):
            return []
    last = {a["name"].lower(): a for a in work["approvals"]}
    return [(n, item, last.get(n.lower())) for n in waiting]


def _status_approvals(store, work, version):
    """(lines, names whose yes does not stand, the sign-offs owed, names to ask): one line per approver, and per anyone else
    who has answered. A yes stands when nothing but grouping differs from what it was given to (ADR 0038); a name is asked
    only when it has not answered with a yes, or its yes does not stand and a sign-off is owed."""
    last = {}
    for a in work["approvals"] if work else []:
        last[a["name"].lower()] = a
    names = [n.strip() for n in recordstore.value(work, "approvers").split(",") if n.strip()] if work else []
    names += [a["name"] for k, a in last.items() if k not in [n.lower() for n in names]]
    waiting = [n for n in names if not (last.get(n.lower()) and last[n.lower()]["decision"] == "approved"
                                        and baseline.approval_stands(store, last[n.lower()]))]
    owed = _sign_offs(store, work, waiting)
    sent = {n.lower(): item for n, item, _ in owed}
    ask = [n for n in waiting if n.lower() in sent or not (last.get(n.lower()) and last[n.lower()]["decision"] == "approved")]
    lines = []
    for n in names:
        a = last.get(n.lower())
        if not a:
            line = "  %s: no answer yet" % n
        else:
            base = baseline.approved_baseline(store, a)  # a records version that a baseline froze is that baseline (ADR 0034)
            line = "  %s: %s %s, %s, %s" % (
                n, a["decision"], a["date"], "baseline " + (base["name"] if base else a["baseline"]) if base or a["baseline"]
                else "records version " + a["version"], "to the records as they are" if baseline.same_version(store, baseline._approved_version(store, a))
                and n not in waiting else "to earlier records")
            since = baseline._since(store, base, grouping=False) if base else ([], [], [])
            if "to earlier records" in line:
                regrouped = base is not None and baseline.regrouped_since(store, base)
                if any(since):
                    line += "; %d changed, %d added, %d withdrawn since" % tuple(len(x) for x in since)
                elif n not in waiting:
                    line += "; nothing they approved has changed since"
                line += ", features regrouped" if regrouped and (any(since) or n not in waiting) else ""
                moved = baseline.size_moved(store, base) if base else None
                line += "; the size was %s and is now %s" % moved if moved else ""
        item = sent.get(n.lower())
        if item and _ago(item["date"]):
            line += "; the brief was sent %s, %s" % (item["date"], _ago(item["date"]))
        elif item:
            line += "; the brief was sent " + item["date"]
        lines.append(line)
    return lines or ["  no approvers named"], waiting, owed, ask


def _next(store, work, size, latest, since, waiting, version, house=None, nobody=(), owed=()):
    """What to do next, plainly from the size. Each line names the command or the edit."""
    live = [r for r in store["records"] if r["kind"] == "requirement" and recordstore.status_of(r) != "withdrawn"]
    names = lambda recs: ", ".join(r["name"] for r in recs)
    out = []
    bare = [r for r in live if not recordstore.value(r, "priority")]
    if bare:
        out.append("Priority: add '- Priority: must | should | could | wont' to: %s." % names(bare))
    bare = [r for r in live if not r["examples"] and recordstore.value(r, "category") != "non-functional"]
    if bare:
        out.append("Examples: add a '### Examples' section with '- said: <a case with a named person and numbers>' "
                   "to: %s." % names(bare))
    if nobody:
        names = "; ".join(q["name"] for q in nobody)
        out.append("Owner: nobody is named to answer: %s%s Add '- Owner: <who can answer>' to %s." % (
            names, "" if names[-1] in ".?!" else ".", "it" if len(nobody) == 1 else "each"))
    unwritten = [r for r in store["records"] if r["kind"] == "observed" and recordstore.standing_of(r) == "intended"
                 and not recordstore.value(r, "requirement")]
    if unwritten:
        out.append("Observed: %s called intended and no requirement says so. Write each as a Requirement in the business's "
                   "words, then add '- Requirement: <its ID>' to the Observed record." % "; ".join(r["name"] for r in unwritten))
    unstated = [r for r in store["records"] if r["kind"] == "observed" and recordstore.standing_of(r) == "defect"
                and not recordstore.value(r, "requirement")]
    if unstated:
        out.append("Observed: %s called a defect and name no requirement they depart from. Add '- Requirement: <its ID>', "
                   "or, if no required behaviour has been stated, raise a question and take the verdict off." %
                   "; ".join(r["name"] for r in unstated))
    cite = "baseline " + latest["name"] if latest and not any(since) else "records version " + version
    if not waiting and not (work and (recordstore.value(work, "approvers") or work["approvals"])):
        out.append("Approval: no approvers named. Add '- Approvers: <names>' to the Work.")
    elif waiting:
        # waited on only once there is a brief of these records to answer
        have = [n for n in waiting if n.lower() in [o.lower() for o in owed]]
        rest = [n for n in waiting if n not in have]
        out.append("Approval: %s. When one replies, add under '### Approvals' on the Work: "
                   "- <name>: approved, <date>, %s, \"<their words>\"" % ("; ".join(
                       x for x in ("waiting on " + ", ".join(have) if have else "", "not yet asked of " + ", ".join(rest) if rest else "") if x), cite))
        page = outbox.last_sent(work).get("signoff") if house and housefiles.approval_of(house) == "page comment" else None
        if page:  # the yes is given on the page (ADR 0026): the helper says so, because no skill step does
            out.append("A yes may be a comment on the page %s: read the comments there with your Confluence tools, and "
                       "take the approver's name, the date and their own words from them. A yes said in a session or forwarded by "
                       "email is recorded the same way." % page["link"])
    out += _next_to_send(store, work, house)
    if size == "Small":
        return out
    if not live:
        out.append("In scope: no requirements yet. See the shape: %s --shape requirement" % findings.CHECK)
    if not (work and work["out of scope"]):
        out.append("Out of scope: none listed. Add a '### Out of scope' section to the Work, one "
                   "'- <what is not included>' line each.")
    nfr = [r for r in live if recordstore.value(r, "category") == "non-functional"]
    thin = ["%s (%s)" % (r["name"], " and ".join(recordstore.label(k) for k in ("measure", "threshold") if not recordstore.value(r, k)))
            for r in nfr if not (recordstore.value(r, "measure") and recordstore.value(r, "threshold"))]
    if not nfr:
        out.append("Non-functional: none recorded. Ask about speed, volume, security and availability; add each as a "
                   "Requirement with '- Category: non-functional', '- Measure:' and '- Threshold:' lines.")
    elif thin:
        out.append("Non-functional: add '- Measure:' and '- Threshold:' lines to: %s." % ", ".join(thin))
    kept = [r for r in store["records"] if r["kind"] == "feature" and recordstore.kept_original(store, r) and not recordstore.value(r, "tracker")]
    out += ["Sliced: %s has parts and no tracker item. Set '- Status: withdrawn' on it; or, if work is already logged against its "
            "item, add '- Tracker: <the item>'." % " ".join(x for x in (f["id"], f["name"]) if x) for f in kept]
    current = recordstore.live_features(store)
    if not current:
        if live:
            out.append("Features: none yet. Slice the requirements into Feature records, one for each group handed over "
                       "together (see the shape: %s --shape feature). Each gets a handover brief for the engineers: "
                       "%s bundle handover <feature>%s" % (findings.CHECK, findings.BA, findings.FOLDER))
    else:
        for f in current:
            state, rel = _handover_state(store, f) if f["id"] and recordstore.status_of(f) == "confirmed" else ("skip", "")
            if state == "none":
                out.append("Handover brief: no brief yet for %s. Make it: %s bundle handover %s%s" % (f["id"], findings.BA, f["id"], findings.FOLDER))
            elif state == "older":
                out.append("Handover brief: %s is older than the records. Make it again: %s bundle handover %s%s" % (
                    rel, findings.BA, f["id"], findings.FOLDER))
    if not latest:
        out.append("Baseline: none. Freeze the records before asking for sign-off: %s" % baseline._baseline_cmd(baseline._next_name(store["folder"], "v1")))
    elif any(since):
        after = baseline._next_name(store["folder"], latest["name"])
        by = [a["name"] for a in baseline.last_answers(work).values() if a["decision"] == "approved"
              and (baseline.approved_baseline(store, a) or {}).get("name") == latest["name"]]
        n = sum(len(x) for x in since)
        count = _plural(n, "record")
        moved = baseline.size_moved(store, latest)
        if by:  # somebody said yes to the baseline that has changed since: a fact and a choice, never an instruction (ADR 0038)
            out.append("Changed since approval: %s from baseline %s, which %s approved%s. Whether this goes back for "
                       "sign-off is your call. If they have already agreed it, add under '### Approvals' on the Work: - <name>: "
                       "approved, <date>, records version %s, \"<their words>\"   To send it for sign-off, freeze: %s   Then "
                       "make the brief from it: %s --baseline %s   It lists what changed, the old wording beside the new." % (
                           count + (" differs" if n == 1 else " differ"), latest["name"], " and ".join([", ".join(by[:-1])] + by[-1:]) if len(by) > 1 else by[0],
                           "; the size was %s and is now %s" % moved if moved else "", version, baseline._baseline_cmd(after),
                           findings.BUNDLE + findings.FOLDER, after))
        else:
            out.append("Baseline: %s changed since %s. Freeze again: %s" % (count, latest["name"], baseline._baseline_cmd(after)))
    return out + (_next_large(store, work, current) if size == "Large" else [])


def _next_large(store, work, features):
    """What a large Work is asked for after what a medium one is (ADR 0032), each line only while it applies."""
    out = []
    if not (work and work["stakeholders"]):
        out.append("Stakeholders: none. Add a '### Stakeholders' section to the Work, one line each: - <name>: "
                   "<decides, consulted or told>, <what they need from this work>")
    if not (work and work["tolerances"]):
        out.append("Tolerances: none. Add a '### Tolerances' section to the Work, one line for each thing that may change "
                   "without going back to the approvers: - <what may move, and how far>")
    if not any(r["kind"] == "requirement" and recordstore.status_of(r) != "withdrawn" and recordstore.value(r, "category") == "transition"
               for r in store["records"]):
        out.append("Transition: no requirement says how the business gets from the old way to the new. Add one with "
                   "'- Category: transition'; if nothing is needed, write that as its statement with '- Priority: wont'.")
    out += ["Map: '%s' names no flow, so the scope brief cannot place it beside a step. Add '- Flow: <a flow>' to the "
            "Feature, and under '### Flow steps' the steps it delivers." % f["name"] for f in features if not f["flows"]]
    rel = facetable.face_file(facetable.FACES["scope"])
    how, m = _stamp_of(store, rel)
    if how == "none":
        out.append("Scope brief: none yet. Make one for the business owner to agree: %s bundle scope%s" % (findings.BA, findings.FOLDER))
    elif not (how == "stamped" and (m.group("b") or baseline.same_version(store, m.group("v")))):
        out.append("Scope brief: %s is older than the records. Make it again: %s bundle scope%s" % (rel, findings.BA, findings.FOLDER))
    if not (work and work["delivery"]):
        out.append("Forecast: none. Add a '### Delivery' section to the Work (see the shape: %s --shape work), then: "
                   "%s bundle delivery%s" % (findings.CHECK, findings.BA, findings.FOLDER))
    return out


def _next_to_send(store, work, house):
    """The Next lines that say a brief is ready to send: made from the records as they are, to a place the house
    stores, and not yet sent from these records (ADR 0025)."""
    if not house or not work:
        return []
    dest, sent, out = house.places(), outbox.last_sent(work), []
    ready = lambda rel: _stamp_of(store, rel)[1] is not None and (lambda m: not m.group("b") and baseline.same_version(store, m.group("v")))(
        _stamp_of(store, rel)[1])
    behind = lambda key: not (key in sent and outbox.sent_is_current(store, sent[key]))
    sign = facetable.face_file(facetable.FACES["signoff"])
    if ready(sign) and (housefiles.section_is_set(dest, "sign-off brief") or "signoff" in sent) and behind("signoff"):
        out.append("Send: the sign-off brief is ready to go to its place. Make the copy and the note: %s bundle signoff "
                   "--outbox%s" % (findings.BA, findings.FOLDER))
    for f in (r for r in recordstore.live_features(store) if recordstore.status_of(r) == "confirmed" and r["id"]):
        state, _ = _handover_state(store, f)
        if state == "current" and (outbox._boards(house) or recordstore.value(f, "tracker")) and behind(("handover " + f["id"]).lower()):
            out.append("Send: the handover brief of %s is ready to go to its place. Make the copy and the note: %s bundle "
                       "handover %s --outbox%s" % (f["id"], findings.BA, f["id"], findings.FOLDER))
    order = [i["face"].lower() for i in work["published"]]  # the order written is the order sent; no date is compared
    for f in (r for r in recordstore.live_features(store) if recordstore.status_of(r) == "confirmed" and r["id"]):
        business = ("business " + f["id"]).lower()
        if "signoff" in order and business in order and max(i for i, x in enumerate(order) if x == business) < order.index("signoff"):
            out.append("Send: the business item of %s does not link the sign-off page yet. %s bundle handover %s --outbox%s" % (
                f["id"], findings.BA, f["id"], findings.FOLDER))
    return out


def status_lines(store):
    """The status report as lines. Computed from the records and the files beside them; it writes nothing."""
    work = next((r for r in store["records"] if r["kind"] == "work"), None)
    recs, version = store["records"], baseline.version_of(store)
    size, yes = size_of(store)
    names = {r["id"]: r["name"] for r in recs if r["id"]}
    problems = check._findings(store)
    nf = len([p for p in problems if p["level"] == "finding"])
    out = ["Workspace: " + store["folder"], "Work: " + (work["name"] if work else "none yet"),
           "Goal: " + ((recordstore.value(work, "goal") if work else "") or "not given"),
           "Size: %s (%s)" % (size, "; ".join("%s: yes" % y for y in yes) if yes else "no size line says yes"),
           "Records:"] + [_counts_line(store, k) for k in recordstore.KINDS if any(r["kind"] == k for r in recs)]
    out.append("Check: %s, %d information. Run: %s" % (_plural(nf, "finding"), len(problems) - nf, findings.CHECK + findings.FOLDER))
    if recordstore.later_format(work):  # what stands, what is current and what is owed are a later release's to say (ADR 0064)
        return out + ["Approvals: not read. %s, which reads format 1." % recordstore.LATER_FORMAT, "Next:",
                      "  - " + recordstore.UPDATE_FIRST]
    out += _status_file(store, work) + _status_upkeep(store, work, size)
    out += _status_house(store, work)
    out += _status_published(store, work)
    out += _status_linked(work)
    out += _status_features(store)
    out += _status_delivery(store)
    out += _status_withdrawn(store)
    asks, assumed = _open_questions(store), _assumptions(store)

    def line(q, text, who, holds=False):
        about = _about_names(store, q)
        up = held_up(store, q) if holds else []
        extra = "; ".join(x for x in (who, _age_shown(recordstore.value(q, "raised")), "about " + ", ".join(about) if about else "",
                                      "holds up " + ", ".join(up) if up else "") if x)
        return "  - %s (%s)" % (text, extra)

    out.append("Open questions: %s" % (len(asks) or "none"))
    out += [line(q, q["name"], _owes(q), True) for q in asks]
    out.append("Assumptions awaiting their owner: %s" % (len(assumed) or "none"))
    out += [line(q, recordstore.value(q, "working answer"), _owes(q, True)) for q in assumed]
    waits = _waiting_on_reply(store)
    if waits:
        out.append("Asked, waiting on a reply: %d" % len(waits))
        for q in waits:
            when, _, rest = recordstore.value(q, "asked").partition(",")
            ago = _ago(when.strip())
            up = held_up(store, q)
            extra = "; ".join(x for x in (_owes(q, bool(recordstore.value(q, "working answer"))), ", ".join(
                x for x in ("asked " + when.strip(), ago, rest.strip()) if x), "holds up " + ", ".join(up) if up else "") if x)
            out.append("  - %s (%s)" % (q["name"], extra))
    if any(r["kind"] == "observed" for r in recs):
        waiting_verdict = _awaiting_verdict(store)
        out.append("Observed, awaiting a verdict: %s" % (len(waiting_verdict) or "none"))
        for r in waiting_verdict:
            bears = held_up(store, r)
            about = _about_names(store, r)
            extra = "; ".join(x for x in (_owes(r, True), _age_shown(recordstore.value(r, "raised")), "about " + ", ".join(about) if about else "",
                                          "bears on " + ", ".join(bears) if bears else "") if x)
            out.append("  - %s: %s (%s)" % (r["name"], recordstore.value(r, "behaviour"), extra))
    proposed = [(r["name"], sum(1 for e in r["examples"] if e["mark"] == "proposed")) for r in recs
                if r["kind"] == "requirement" and recordstore.status_of(r) != "withdrawn"]
    proposed = [(n, c) for n, c in proposed if c]
    out.append("Examples to confirm: " + ("%d (%s)" % (sum(c for _, c in proposed), ", ".join(
        n + (" x%d" % c if c > 1 else "") for n, c in proposed)) if proposed else "none"))
    out.append(_status_brief(store))
    out += [x for x in (_status_whole_brief(store, f) for f in facetable.FACES.values() if f["for"] is None and f["name"] != "signoff") if x]
    found = baseline._baselines(store["folder"])
    latest, since = (found[-1] if found else None), ([], [], [])
    if latest:
        since = baseline._since(store, latest, grouping=False)
        lines = baseline._since_lines(store, latest, grouping=False)
        waived = ", frozen with a waiver: " + latest["waiver"] if latest["waiver"] else ""
        out.append("Baselines: %s (latest%s). %s" % (", ".join(b["name"] for b in found), waived, lines[0]) if len(found) == 1 else
                   "Baselines: %s. %s" % (", ".join(b["name"] + (" (latest%s)" % waived if b is latest else "") for b in found), lines[0]))
        out += lines[1:]
    else:
        out.append("Baselines: none")
    shown, waiting, owed, ask = _status_approvals(store, work, version)
    out += ["Approvals:"] + shown
    people, nobody = chasers._who_owes(store, owed)
    out += chasers._waiting_on(store, people, nobody)
    todo = _next(store, work, size, latest, since, ask, version, housefiles._house(store["folder"], work, None)[0] if work else None,
                 [x for _, x in nobody if x["kind"] == "question"], [n for n, _, _ in owed])
    return out + ["Next:"] + (["  - " + t for t in todo] or ["  Nothing outstanding."])


def status(args):
    folder = workspace.find_workspace(args.folder)
    if folder is None:
        where = workspace._no_workspace(args.folder)
        print("No work.md %s, so there is no status yet. A workspace is a folder holding work.md. "
              "To start one, create work.md with a Work record: %s --shape work" % (where, findings.CHECK))
        return 0
    store = workspace.read_workspace(folder)
    if args.chasers:
        work = next((r for r in store["records"] if r["kind"] == "work"), None)
        print("\n".join(chasers._chasers(store, work, *chasers._who_owes(store, _status_approvals(store, work, baseline.version_of(store))[2]))))
    else:
        print("\n".join(status_lines(store)))
    return 0
