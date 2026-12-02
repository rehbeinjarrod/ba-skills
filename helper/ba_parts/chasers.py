"""Chasers: who owes what (ADR 0033) and the message to send each person, for `Waiting on:` and `status --chasers`.
Computed from the records; it writes nothing.

Owns the grouping of open items by person, the `Waiting on:` section and the chaser text. Must not know: where
things stand or what to do next (status), or how a brief is made. It uses the open-item helpers status holds.
"""

USES = ("baseline", "findings", "housefiles", "recordstore", "status")

from . import baseline, findings, housefiles, recordstore, status

# ---------------------------------------------------------------------------
# Who owes what (ADR 0033): the open items grouped by the person who owes them, for `Waiting on:` and the chasers.
# ---------------------------------------------------------------------------

def _who_owes(store, owed):
    """({person: [(kind, thing)]}, [(kind, thing)]): what each named person owes, people in order of first appearance
    (open questions, assumptions, then sign-offs; each in store order, a name matched without regard to case and shown
    as first written), and the items nobody owns."""
    people, shown, nobody = {}, {}, []

    def add(name, entry):
        name = name.strip()
        if name:
            people.setdefault(shown.setdefault(name.lower(), name), []).append(entry)
        else:
            nobody.append(entry)
    for q in status._open_questions(store):
        add(recordstore.value(q, "owner"), ("question", q))
    for q in status._assumptions(store):
        add(recordstore.value(q, "owner"), ("assumption", q))
    for r in status._awaiting_verdict(store):
        add(recordstore.value(r, "owner"), ("observed", r))
    for name, item, approval in owed:
        add(name, ("sign-off", (item, approval)))
    return people, nobody


_OWED_WORDS = {"question": "question", "assumption": "assumption", "observed": "observed behaviour"}


def _entry_age(kind, thing):
    """The days an owed item has waited, or None when it has no date or none that can be aged."""
    if kind == "sign-off":
        return status._age(thing[0]["date"]) if thing[0] else None
    return status._age(recordstore.value(thing, "raised"))


def _summary(entries, oldest=True):
    """`1 question, 1 assumption, sign-off; oldest 21 days`: what is owed, and how long the oldest dated item has waited."""
    kinds = [k for k, _ in entries]
    parts = [status._plural(kinds.count(k), word) for k, word in _OWED_WORDS.items() if k in kinds]
    parts += ["sign-off"] if "sign-off" in kinds else []
    ages = [n for n in (_entry_age(k, x) for k, x in entries) if n is not None]
    return ", ".join(parts) + ("; oldest " + status._days(max(ages)) if oldest and ages else "")


def _waiting_on(store, people, nobody):
    """The `Waiting on:` section: one line for each person, the items nobody owns, and where the chasers are."""
    if not (people or nobody):
        return []
    out = ["Waiting on:"] + ["  %s: %s" % (n, _summary(e)) for n, e in people.items()]
    if nobody:
        out.append("  nobody named: %s. Add '- Owner: <who can answer>' to: %s" % (
            _summary(nobody, False), "; ".join(x["name"] for _, x in nobody)))
    return out + (["Chasers, one message for each person: %s status --chasers%s" % (findings.BA, findings.FOLDER)] if people else [])


def _chaser_item(store, n, kind, thing, house):
    """The lines of one numbered item of a chaser. Every word is the helper's: the record's own sentences, its dates
    and what it holds up, set in fixed text (ADR 0033)."""
    out = [""]
    if kind == "question":
        out.append("%d. %s" % (n, thing["name"]))
        out += ["   " + recordstore.value(thing, "context")] if recordstore.value(thing, "context") else []
        out += ["   " + t for t in (status._when(recordstore.value(thing, "raised"), "Open since"),) if t]
        up, about = status.held_up(store, thing), status._about_names(store, thing)
        out += ["   Until it is answered, this is held up: %s." % "; ".join(up)] if up else \
               ["   It is about: %s." % "; ".join(about)] if about else []
    elif kind == "assumption":
        out += ["%d. Please confirm or correct: %s" % (n, recordstore.value(thing, "working answer")), "   The question was: " + thing["name"],
                "   " + (status._when(recordstore.value(thing, "raised"), "We have been working on this basis since") or
                          "We are working on this basis until you say.")]
        about = status._about_names(store, thing)
        out += ["   It is about: %s." % "; ".join(about)] if about else []
    elif kind == "observed":
        out += ["%d. Is this meant to happen? %s" % (n, recordstore.value(thing, "behaviour")),
                "   This is what was seen to happen today. Please say which it is: intended, accidental, or a defect."]
        out += ["   " + t for t in (status._when(recordstore.value(thing, "raised"), "Noted"),) if t]
        bears = status.held_up(store, thing) or status._about_names(store, thing)
        out += ["   It bears on: %s." % "; ".join(bears)] if bears else []
    else:
        item, approval = thing
        out.append("%d. Your decision on the sign-off brief%s" % (n, ": " + item["link"] if item else "."))
        out += ["   " + t for t in (status._when(item["date"], "Sent") if item else "",) if t]
        if approval and approval["decision"] == "approved":
            out.append("   You approved an earlier version on %s. What has changed since is listed near the top of the "
                       "brief; only that needs your yes." % approval["date"])
        out.append("   " + house.words().get(housefiles.APPROVE))
    return out


def _chasers(store, work, people, nobody):
    """`status --chasers` as lines: one message for each named person, then the items nobody owns. It is not a face:
    it has no template, no stamp and no place to go, and ba sends nothing."""
    if not (people or nobody):
        return ["Nobody named owes anything, so there is no message to send."]
    out = ["Chasers for: " + (work["name"] if work else "none yet")]
    if people:
        out.append("%s, one for each person who owes something. Copy each from the line after its '=== To' line down to "
                   "the next '===' line." % status._plural(len(people), "message"))
    else:
        out.append("Nobody named owes anything, so there is no message to send.")
    house = housefiles._house(store["folder"], work or recordstore._new_record("work", "", "work.md", 1), None)[0]
    for name, entries in people.items():
        out += ["", "=== To: %s (%s) ===" % (name, _summary(entries)), "Hello %s," % name, "",
                'For "%s", %s waiting on you:' % (work["name"] if work else "this work", "this is" if len(entries) == 1 else "these are")]
        for n, (kind, thing) in enumerate(entries, 1):
            out += _chaser_item(store, n, kind, thing, house)
    if nobody:
        out += ["", "=== Nobody to ask ===", "%s no one who can answer, so no message was drafted. Add '- Owner: <name>' to:" % (
            status._plural(len(nobody), "open item") + (" names" if len(nobody) == 1 else " name"))]
        out += ["  - " + x["name"] for _, x in nobody]
    out += ["", "===", "ba sends nothing and records nothing about these messages."]
    left = len(status._waiting_on_reply(store))
    out += ["%s already asked %s left out." % (status._plural(left, "item"), "is" if left == 1 else "are")] if left else []
    if any(k in ("question", "assumption") for _, entries in people.items() for k, _ in entries):
        out.append("If the person says a message went, add to each question in it: - Asked: " + baseline._today())
    return out
