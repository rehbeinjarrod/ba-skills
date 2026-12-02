"""Blocks: the tables and passages copied from the records into a brief, one method for each block kind.

_Brief builds the blocks of the sign-off brief and _HandoverBrief those of the handover brief (ADR 0018, 0022).
Every fact is copied; nothing here rewrites a sentence. Must not know: templates, slots, files or stamps. A
brief is given a store, a word list and, if its face is built for one record, that record.
"""

USES = ("baseline", "facetable", "forecast", "outbox", "picture", "recordstore", "status")

from . import baseline, facetable, forecast, outbox, picture, recordstore, status

PRIORITY_ORDER = ("must", "should", "could", "wont")
# Mermaid reads these inside a quoted label as markup, so each is written as its entity code.
_MERMAID = {"#": "#35;", '"': "#quot;", "|": "#124;", "<": "#lt;", ">": "#gt;", "`": "#96;"}


def _esc(text):
    """Text typed in a record, made safe to put in a brief (ADR 0018): a pipe would end a table cell, angle
    brackets would be read as markup, and a leading # would start a heading. Everything else is as typed."""
    text = text.replace("|", "\\|").replace("<", "&lt;").replace(">", "&gt;")
    return "\\" + text if text.startswith("#") else text


def _row(cells):
    return "| " + " | ".join(cells) + " |"


def _mermaid(text):
    return '"' + "".join(_MERMAID.get(c, c) for c in text) + '"'


class _Brief:
    """What the blocks are built from: the store, in the order ADR 0018 gives."""

    def __init__(self, store, words, record=None):
        self.store, self.L, self.words = store, words.get, words
        # What joins values inside one table cell: " / ", because Confluence shows <br> as text (ADR 0026, one text).
        self.br = " / "
        self.flow_styles = self.time_styles = ()  # the house's `Process map style` and `Timeline style` lines (ADR 0041)
        self.pictures = {}  # {a diagram's source lines: (what it is of, the SVG drawn from the same records)} (ADR 0067)
        self.trace_kinds = recordstore.KINDS
        recs = store["records"]
        self.work = next((r for r in recs if r["kind"] == "work"), recordstore._new_record("work", "", "work.md", 1))
        self.all = recs
        self.names = {}  # {ID or handle: the record's name}
        for r in recs:
            if r["id"]:
                self.names.setdefault(r["id"], r["name"])
        live = [r for r in recs if recordstore.status_of(r) != "withdrawn"]
        rank = lambda r: PRIORITY_ORDER.index(recordstore.value(r, "priority")) if recordstore.value(r, "priority") in PRIORITY_ORDER else 4
        self.reqs = sorted([r for r in live if r["kind"] == "requirement"], key=rank)
        qs = [r for r in recs if r["kind"] == "question"]
        # A Question with a working answer and no answer is an assumption: listed with the assumptions.
        self.assumed = [q for q in qs if recordstore.value(q, "working answer") and not recordstore.value(q, "answer")]
        qs = [q for q in qs if q not in self.assumed]
        self.qs = [q for q in qs if not recordstore.value(q, "answer")] + [q for q in qs if recordstore.value(q, "answer")]
        self.flows = [r for r in live if r["kind"] == "flow"]

    def draft(self, rec):
        return recordstore.status_of(rec) == "draft"

    def fixed(self, key, rec):
        """The label of a fixed value; a value outside the allowed ones is shown as written."""
        v = recordstore.status_of(rec) if key == "status" else recordstore.value(rec, key)
        return self.L(v) if v in recordstore.FIXED[key] else _esc(v)

    def table(self, head, rows):
        if not rows:
            return [self.L("None recorded") + "."]
        return [_row(head), _row(["---"] * len(head))] + [_row(r) for r in rows]

    def rowtable(self, rows):
        if not rows:
            return []
        out = [_row(["**" + _esc(a) + "**", b]) for a, b in rows]
        return [out[0], _row(["---", "---"])] + out[1:]

    def example(self, ex):
        return _esc(ex["text"]) if ex["mark"] == "said" else "**%s:** %s" % (self.L("proposed"), _esc(ex["text"]))

    def people(self, depth):
        return self.rowtable([(p["role"], _esc(p["name"])) for p in self.work["people"]]) or [self.L("None recorded") + "."]

    def assumptions(self, depth):
        L = self.L
        out = ["- " + _esc(a["text"]) for a in self.work["assumptions"]]
        for q in self.assumed:
            who = "%s %s" % (L("To confirm with"), _esc(recordstore.value(q, "owner"))) if recordstore.value(q, "owner") else L("proposed")
            out.append("- %s (%s)" % (_esc(recordstore.value(q, "working answer")), who))
        return out or [L("None recorded") + "."]

    def out_of_scope(self, depth):
        return ["- " + _esc(a["text"]) for a in self.work["out of scope"]] or [self.L("None recorded") + "."]

    def requirements(self, depth):
        L, rows = self.L, []
        for r in self.reqs:
            first = "**%s**" % _esc(r["name"]) + (" (%s)" % L("draft") if self.draft(r) else "")
            first += self.br + _esc(recordstore.value(r, "statement"))
            for key in ("measure", "threshold"):
                if recordstore.value(r, key):
                    first += self.br + "%s: %s" % (L(key), _esc(recordstore.value(r, key)))
            rows.append([first, self.fixed("priority", r), _esc(recordstore.value(r, "why")),
                         self.br.join(self.example(e) for e in r["examples"]), _esc(recordstore.value(r, "priority notes"))])
        return self.table([L("Requirement"), L("Priority"), L("Why"), L("Example"), L("Notes")], rows)

    def cards(self, depth):
        L, out = self.L, []
        for r in self.reqs:
            rows = [(L("Requirement"), _esc(recordstore.value(r, "statement"))), (L("Priority"), self.fixed("priority", r)),
                    (L("Status"), self.fixed("status", r))]
            rows += [(L(k), _esc(recordstore.value(r, k))) for k in ("why", "measure", "threshold")]
            rows += [(L("Example"), self.example(e)) for e in r["examples"]]
            rows.append((L("Notes"), _esc(recordstore.value(r, "priority notes"))))
            rows = [(a, b) for a, b in rows if b or a == L("Status")]
            out += ["#" * (depth + 1) + " " + _esc(r["name"]), ""] + self.rowtable(rows) + [""]
        return out or [L("None recorded") + "."]

    def diagram(self, flow):
        """The Mermaid text: every step once, every Go to once, labels quoted and escaped (ADR 0018)."""
        trigger, steps = recordstore.value(flow, "trigger"), flow["steps"]
        ids = {}
        for i, s in enumerate(steps, 1):
            ids.setdefault(s["name"].lower(), "s%d" % i)
        out = [s for s in self.flow_styles if s.startswith("%%{")] + ["flowchart TD"]
        out += ["    " + s for s in self.flow_styles if not s.startswith("%%{")]
        if trigger:
            out.append("    start([%s])" % _mermaid(trigger))
        for i, s in enumerate(steps, 1):
            shape = "{%s}" if len(s["go to"]) > 1 else "[%s]" if s["go to"] else "([%s])"
            out.append("    s%d" % i + shape % _mermaid(s["name"]))
        if trigger and steps:
            out.append("    start --> s1")
        for i, s in enumerate(steps, 1):
            for g in s["go to"]:
                if g["to"].lower() in ids:
                    out.append("    s%d -->%s %s" % (i, "|%s|" % _mermaid(g["when"]) if g["when"] else "",
                                                    ids[g["to"].lower()]))
        return out

    def flow_head(self, fl, depth, in_words=False):
        """A flow's heading, overview and diagram. The diagram has its label before it (Confluence shows the source
        as code, ADR 0026) and, when `in_words`, its steps in words after it."""
        out = ["#" * (depth + 1) + " " + _esc(fl["name"]) + (" (%s)" % self.L("draft") if self.draft(fl) else ""), ""]
        if recordstore.value(fl, "overview"):
            out += [_esc(recordstore.value(fl, "overview")), ""]
        out += [self.L("Diagram source"), ""]
        source = self.diagram(fl)
        self.pictures[tuple(source)] = (fl["id"] or fl["name"], picture.flow_svg(fl))
        out += ["```mermaid"] + source + ["```", ""]
        if in_words:
            out += ["**%s**" % self.L("Steps in words"), ""]
            for i, s in enumerate(fl["steps"], 1):
                where = "%s: %s" % (self.L("Go to"), "; ".join(_esc(g["text"]) for g in s["go to"])) if s["go to"] else self.L("End")
                out.append("%d. **%s**. %s." % (i, _esc(s["name"]), where))
            out.append("")
        return out

    def step_block(self, fl, i, s, depth):
        """A step's heading and row-label table. The first step of a flow also shows the flow's trigger."""
        L, rows = self.L, []
        if i == 0 and recordstore.value(fl, "trigger"):
            rows.append((L("Trigger"), _esc(recordstore.value(fl, "trigger"))))
        rows += [(L(k), _esc(recordstore.value(s, k))) for k in recordstore.STEP_FIELDS if recordstore.value(s, k)]
        rows.append((L("Go to"), self.br.join(_esc(g["text"]) for g in s["go to"]) or L("End")))
        return ["#" * (depth + 2) + " " + _esc(s["name"]), ""] + self.rowtable(rows) + [""]

    def flow(self, depth, steps=False):
        out = []
        for fl in self.flows:
            out += self.flow_head(fl, depth, in_words=not steps)
            if steps:
                for i, s in enumerate(fl["steps"]):
                    out += self.step_block(fl, i, s, depth)
        return out

    def flow_with_steps(self, depth):
        return self.flow(depth, True)

    def question_cell(self, q):
        """The question, then on lines of their own its Context and the names of what it is About (never IDs)."""
        cell = _esc(q["name"])
        if recordstore.value(q, "context"):
            cell += self.br + "%s: %s" % (self.L("Context"), _esc(recordstore.value(q, "context")))
        names = [self.names[ref] for ref in q["about"] if ref in self.names]
        if names:
            cell += self.br + "%s: %s" % (self.L("About"), ", ".join(_esc(n) for n in names))
        return cell

    def questions(self, depth):
        L = self.L
        return self.table([L("Question"), L("Raised by"), L("Answer"), L("Answered by")],
                          [[self.question_cell(q), _esc(recordstore.value(q, "raised by")),
                            _esc(recordstore.value(q, "answer")) if recordstore.value(q, "answer") else "**%s**" % L("Open"),
                            _esc(recordstore.value(q, "answered by"))] for q in self.qs])

    def counts(self, depth):
        L = self.L
        open_q = sum(1 for q in self.qs if not recordstore.value(q, "answer"))
        draft = sum(1 for r in self.reqs + self.flows if self.draft(r))
        proposed = sum(1 for r in self.reqs for e in r["examples"] if e["mark"] == "proposed")
        return [_row([L("Still open"), L("Count")]), _row(["---", "---"]),
                _row([L("Open questions"), str(open_q)]), _row([L("Draft records"), str(draft)]),
                _row([L("Proposed examples"), str(proposed)]), _row([L("Assumptions awaiting owner"), str(len(self.assumed))])]

    def approval(self, depth):
        L = self.L
        role = {}
        for p in self.work["people"]:
            role.setdefault(p["name"].lower(), p["role"])
        names = [n.strip() for n in recordstore.value(self.work, "approvers").split(",") if n.strip()]
        version, said = baseline.version_of(self.store), {}
        for a in self.work["approvals"]:
            said[a["name"].lower()] = a  # the last one written is the one that counts
        rows = []
        for n in names:
            a = said.get(n.lower())
            here = a and baseline.approval_stands(self.store, a)  # an answer that no longer stands is not an answer to this one (ADR 0038)
            rows.append([_esc(n), _esc(role.get(n.lower(), "")), L(a["decision"]) if here else "",
                         _esc(a["date"]) if here else ""])
        return self.table([L("Approver"), L("Role"), L("Decision"), L("Date")], rows)

    def changes(self, depth):
        """What changed since the approval, in words (ADR 0034): one sentence and a table, the old wording beside the new,
        for the baseline that some approver approved, or nothing when there is none or nothing differs. No ID appears."""
        L, show = self.L, self.words.show
        base, approvals, found = baseline.changes_for(self.store)
        if not found:
            return []

        def cell(key, how_text):
            how, text = how_text
            if how == "confirm":
                return "**%s:** %s" % (L("proposed"), _esc(text))
            if how == "open":
                return "**%s**" % L("Open")
            if how == "withdrawn":
                return "%s: %s" % (L("Withdrawn"), _esc(text)) if text else L("Withdrawn")
            return show(text) if key in recordstore.FIXED and text in recordstore.FIXED[key] else _esc(text)
        word = {"changed": L("Changed"), "added": L("Added"), "withdrawn": L("Withdrawn")}
        rows = []
        for r in found:
            what = show(r["what"]) if r["set"] == "changed" else show(recordstore.label(r["rec"]["kind"]))
            rows.append([word[r["set"]], "**%s**%s%s" % (_esc(r["rec"]["name"]), self.br, _esc(what)),
                         cell(r["key"], r["was"]), cell(r["key"], r["now"])])
        count = lambda s: len({baseline._key(r["rec"]) for r in found if r["set"] == s})
        who = "; ".join("%s, %s" % (_esc(a["name"]), _esc(a["date"])) for a in approvals)
        return ["**%s %s** (%s): %d %s, %d %s, %d %s." % (
            L("Since the approval of"), _esc(base["name"]), who, count("changed"), word["changed"].lower(), count("added"),
            word["added"].lower(), count("withdrawn"), word["withdrawn"].lower()), ""] + self.table(
                [L("Change"), L("What"), L("Was"), L("Now")], rows)

    def trace(self, depth):
        L, rows = self.L, []
        for kind in self.trace_kinds:
            for r in self.all:
                if r["kind"] != kind:
                    continue
                shown = L(recordstore.label(kind)) + (" (%s)" % _esc(self.words.show(recordstore.value(r, "category")))
                                          if recordstore.value(r, "category") else "")
                if kind == "question":
                    status = L("Answered") if recordstore.value(r, "answer") else L("Assumed") if r in self.assumed else L("Open")
                elif kind == "observed":
                    status = L(recordstore.standing_of(r))
                else:
                    status = self.fixed("status", r)
                rows.append([r["id"], shown, _esc(r["name"]), _esc(recordstore.value(r, "feature")), status,
                             _esc(recordstore.value(r, "raised by" if kind in ("question", "observed") else "source")), _esc(recordstore.value(r, "about"))])
        return self.table([L("ID"), L("Kind"), L("Name"), L("Feature"), L("Status"), L("Source"), L("About")], rows)

    def block(self, kind, depth):
        name = {"out of scope": "out_of_scope", "requirement cards": "cards", "flow with steps": "flow_with_steps"}
        return getattr(self, name.get(kind, kind))(depth)


class _HandoverBrief(_Brief):
    """The blocks of the handover brief for one Feature (ADR 0022). Everything is built for `feature`."""

    def __init__(self, store, words, feature):
        super().__init__(store, words, feature)
        self.feature = feature
        recs = self.all
        rank = lambda r: PRIORITY_ORDER.index(recordstore.value(r, "priority")) if recordstore.value(r, "priority") in PRIORITY_ORDER else 4
        mine = recordstore.belongs_to(store, feature)  # the one definition of what belongs to a Feature (ADR 0045)
        # Every requirement that names the feature, withdrawn ones too (only the trace shows those).
        self.of = mine["requirements"]
        # A requirement held back from this Feature is in none of its tables: it is listed with its reason (ADR 0046).
        self.held = [r for r in self.of if recordstore.status_of(r) != "withdrawn" and recordstore.held_back(r)]
        self.reqs = sorted([r for r in self.of if recordstore.status_of(r) != "withdrawn" and not recordstore.held_back(r)], key=rank)
        self.flows, self.fq, self.observed = mine["flows"], mine["questions"], mine["observed"]
        self.listed = [i["text"].lower() for i in feature["flow steps"]]

    def block(self, kind, depth):
        if kind in ("people", "out of scope"):
            return super().block(kind, depth)
        return getattr(self, "h_" + kind.replace(" ", "_"))(depth)

    def steps_of(self, fl):
        """[(position in the flow, step)] of the feature's steps in this flow: its listed ones, or all of them."""
        return [(i, s) for i, s in enumerate(fl["steps"]) if not self.listed or s["name"].lower() in self.listed]

    def h_version(self, depth):
        L, f, work = self.L, self.feature, self.work
        origin = recordstore.feature_named(self.all, recordstore._parts(recordstore.value(f, "sliced from"))[0]) if recordstore._parts(recordstore.value(f, "sliced from")) else None
        base = self.store.get("baseline")
        parent = recordstore._parts(recordstore.value(f, "sliced from"))
        held = None
        if origin is None and base and len(parent) == 1:
            # A baseline holds only what was confirmed, so a withdrawn original is not in it: its name is in the manifest.
            held = next((x for k, x in base["names"].items() if parent[0].lower() in (k, x[1].strip().lower())), None)
        if held:
            sliced = "%s %s" % (_esc(held[0]), _esc(held[1]))
        else:
            sliced = (" ".join(x for x in (origin["id"], _esc(origin["name"])) if x) if origin else _esc(recordstore.value(f, "sliced from")))
            if origin and recordstore.value(origin, "tracker") and recordstore.kept_original(self.store, origin):  # the item its original still has
                sliced += " (%s %s)" % (L("Tracker item"), _esc(recordstore.value(origin, "tracker")))
        version, said, shown = baseline.version_of(self.store), {}, []
        for a in work["approvals"]:
            said[a["name"].lower()] = a  # the last one written is the one that counts
        for n in recordstore._parts(recordstore.value(work, "approvers")):
            a = said.get(n.lower())
            if a and baseline.approval_stands(self.store, a):
                there = baseline.approved_baseline(self.store, a)  # an approval of earlier records says which baseline it was of
                shown.append("%s: %s, %s%s" % (_esc(n), L(a["decision"]), _esc(a["date"]), ", %s %s" % (
                    L("Baseline"), _esc(there["name"])) if there and not baseline.same_version(self.store, baseline._approved_version(self.store, a)) else ""))
            else:
                shown.append("%s: %s" % (_esc(n), L("Not yet approved")))
        rows = [(L("Feature"), _esc(f["id"])), (L("Status"), self.fixed("status", f)), (L("Sliced from"), sliced),
                (L("Tracker item"), _esc(recordstore.value(f, "tracker"))),
                (L("Business item"), _esc(recordstore.value(f, "business item"))), (L("Work"), _esc(work["name"])),
                (L("Baseline"), "%s, frozen %s" % (_esc(base["name"]), base["date"]) if base else L("No baseline")),
                (L("Approval"), self.br.join(shown) or L("Not yet approved")), (L("Changed since approval"), self.changed_here()),
                (L("Records version"), version)]
        return self.rowtable([(a, b) for a, b in rows if b])

    def changed_here(self):
        """The `Changed since approval` cell, only when an approval is read against an earlier baseline: `None in this
        Feature`, or one line for each requirement or flow of this Feature that differs and is not grouping (ADR 0038)."""
        base, _, found = baseline.changes_for(self.store)
        if not base:
            return ""
        mine = {r["id"] for r in self.of + self.flows if r["id"]}
        lines = []
        for row in found:
            line = "%s: %s" % ({"changed": self.L("Changed"), "added": self.L("Added"), "withdrawn": self.L("Withdrawn")}[row["set"]],
                               " ".join(x for x in (row["rec"]["id"], _esc(row["rec"]["name"])) if x))
            if row["rec"]["id"] in mine and line not in lines:
                lines.append(line)
        return self.br.join(lines) or self.L("None in this Feature")

    def h_glossary(self, depth):
        L = self.L
        return self.table([L("Word"), L("Meaning")], [[_esc(g["word"]), _esc(g["meaning"])] for g in self.work["glossary"]])

    def h_actors(self, depth):
        L, seen = self.L, {}
        for fl in self.flows:
            for _, s in self.steps_of(fl):
                for who in recordstore._parts(recordstore.value(s, "stakeholders")):
                    seen.setdefault(who.lower(), [who, []])[1].append(s["name"])
        return self.table([L("Who"), L("Takes part in")],
                          [[_esc(w), self.br.join(_esc(x) for x in steps)] for w, steps in seen.values()])

    def h_feature_requirements(self, depth):
        L, rows = self.L, []
        for r in self.reqs:
            name = "**%s**" % _esc(r["name"]) + (" (%s)" % L("draft") if self.draft(r) else "")
            rows.append([r["id"], name, _esc(recordstore.value(r, "statement")), _esc(self.words.show(recordstore.value(r, "category"))),
                         self.fixed("priority", r) if recordstore.value(r, "priority") else "", _esc(recordstore.value(r, "why")),
                         _esc(recordstore.value(r, "priority notes"))])
        return self.table([L("ID"), L("Requirement"), L("Statement"), L("Category"), L("Priority"), L("Why"), L("Notes")], rows)

    def h_measures(self, depth):
        L = self.L
        return self.table([L("ID"), L("Measure"), L("Threshold")],
                          [[r["id"], _esc(recordstore.value(r, "measure")), _esc(recordstore.value(r, "threshold"))]
                           for r in self.reqs if recordstore.value(r, "measure") or recordstore.value(r, "threshold")])

    def h_examples(self, depth):
        L, rows = self.L, []
        for r in self.reqs:
            if not r["examples"]:
                rows.append([r["id"], "", L("None recorded"), ""])
            for n, e in enumerate(r["examples"], 1):
                rows.append([r["id"], str(n), _esc(e["text"]), L(e["mark"])])
        return self.table([L("ID"), L("No."), L("Example"), L("Standing")], rows)

    def h_feature_flow(self, depth):
        L, out = self.L, []
        for fl in self.flows:
            out += self.flow_head(fl, depth)
            mine = self.steps_of(fl)
            if self.listed and mine:
                out += ["**%s:** %s" % (L("Steps delivered here"), _esc("; ".join(s["name"] for _, s in mine))), ""]
            for i, s in mine:
                out += self.step_block(fl, i, s, depth)
        return out

    def h_decisions(self, depth):
        L = self.L
        return self.table([L("ID"), L("Question"), L("Answer"), L("Answered by"), L("About")],
                          [[q["id"], _esc(q["name"]), _esc(recordstore.value(q, "answer")), _esc(recordstore.value(q, "answered by")),
                            _esc(recordstore.value(q, "about"))] for q in self.fq if recordstore.value(q, "answer")])

    def h_other_features(self, depth):
        return ["- " + " ".join(x for x in (r["id"], _esc(r["name"])) if x) + (" (%s)" % self.L("draft") if self.draft(r) else "")
                for r in recordstore.live_features(self.store) if r is not self.feature] \
            or [self.L("None recorded") + "."]

    def h_plain_assumptions(self, depth):
        return ["- " + _esc(a["text"]) for a in self.work["assumptions"]] or [self.L("None recorded") + "."]

    def h_held_back(self, depth):
        """The requirements held back from this Feature (ADR 0046): the ID and name, then the reason and who gave it, both
        exactly as written on the record. Nothing when none is held back."""
        L = self.L
        if not self.held:
            return []
        return ["%s:" % L("Held back"), ""] + self.table(
            [L("ID"), L("Requirement"), L("Held back because"), L("Held back by")],
            [[r["id"], _esc(r["name"]), _esc(recordstore.value(r, "held back because")), _esc(recordstore.value(r, "held back by"))] for r in self.held])

    def whole_work(self):
        """The requirements that bear on every Feature (ADR 0045): not withdrawn, their `Feature` line says `all`, and
        they do not also name this Feature (those are printed in full)."""
        return [r for r in self.all if r["kind"] == "requirement" and recordstore.status_of(r) != "withdrawn" and recordstore.holds_for_all(r)
                and not any(r is x for x in self.of)]

    def h_whole_work(self, depth):
        """What bears on every Feature, by name and never in full (ADR 0045): the requirements whose `Feature` line says
        `all`, one line a category with its count, then where a reader can open them in full: the link of the sign-off
        brief and the Scope brief as last sent, from the Work's `### Published`. With neither sent it says so and names
        nobody's folder: a brief never points its reader at a private place (ADR 0014). Nothing else recorded against the
        whole work is here: a question or an assumption that does not name this Feature does not bear on it. So a brief's
        length follows its feature and not the size of the Work."""
        L, groups = self.L, {}
        for r in self.whole_work():
            groups.setdefault(recordstore.value(r, "category").lower(), []).append(r)
        if not groups:
            return []
        out = ["- %s (%d): %s" % (_esc(self.words.show(c)) if c else L("Requirements"), len(rs), "; ".join(
            _esc(r["name"]) + (" (%s)" % L("draft") if self.draft(r) else "") for r in rs)) for c, rs in groups.items()]
        sent = outbox.last_sent(self.work)
        links = ["%s, %s" % (L(facetable.FACES[k]["word"]), sent[k]["link"]) for k in ("signoff", "scope") if k in sent]
        return out + ["", "%s: %s" % (L("Stated in full in"), "; ".join(links)) if links else L("Not yet sent to read in full")]

    def h_feature_questions(self, depth):
        L, rows = self.L, []
        open_ = [q for q in self.fq if not recordstore.value(q, "answer")]
        for q in [x for x in open_ if not recordstore.value(x, "working answer")] + [x for x in open_ if recordstore.value(x, "working answer")]:
            rows.append([q["id"], _esc(q["name"]), _esc(recordstore.value(q, "about")),
                         L("Not blocking") if recordstore.value(q, "working answer") else "**%s**" % L("Blocking"),
                         _esc(recordstore.value(q, "working answer")), _esc(recordstore.value(q, "owner") or recordstore.value(q, "raised by"))])
        return self.table([L("ID"), L("Question"), L("About"), L("Standing"), L("Meanwhile"), L("Owner")], rows)

    def h_still_open(self, depth):
        """What is still open on this Feature, one line each (ADR 0062): the Questions with no answer, those that block first,
        as the Open table above lists them. Nothing when none is open, so the section that holds it is left out."""
        open_ = [q for q in self.fq if not recordstore.value(q, "answer")]
        return ["- %s %s" % (q["id"], _esc(q["name"])) for q in
                [x for x in open_ if not recordstore.value(x, "working answer")] + [x for x in open_ if recordstore.value(x, "working answer")]]

    def h_observed(self, depth):
        """What the present system was seen to do and what the business has said of it, for this feature (ADR 0035): the
        Observed records, not withdrawn, whose `About` names the Feature, one of its requirements or one of its Flows.
        Unconfirmed first, then the rest. `Seen in` is left out: the brief carries no repository detail."""
        L = self.L
        found = [r for r in self.observed if recordstore.standing_of(r) != "withdrawn"]
        reqs = {x["id"].lower(): x for x in self.all if x["kind"] == "requirement" and x["id"]}
        rows = []
        for r in sorted(found, key=lambda r: recordstore.standing_of(r) != "unconfirmed"):
            standing = recordstore.standing_of(r)
            named = recordstore.value(r, "requirement")
            there = reqs.get(named.lower()) or next((x for x in self.all if x["kind"] == "requirement"
                                                     and x["name"].strip().lower() == named.strip().lower()), None)
            shown = L(standing) if standing != "unconfirmed" else "**%s**" % L(standing)
            if named and standing in ("intended", "defect"):
                shown += ": " + _esc((there or {}).get("id") or named)
            rows.append([r["id"], "**%s**%s%s" % (_esc(r["name"]), self.br, _esc(recordstore.value(r, "behaviour"))), shown,
                         _esc(recordstore.value(r, "verdict by") or recordstore.value(r, "owner") or recordstore.value(r, "raised by"))])
        return self.table([L("ID"), L("Behaviour"), L("Standing"), L("Owner")], rows) if rows else []

    def h_left_to_engineering(self, depth):
        return ["- %s (%s)" % (_esc(i["text"]), r["id"] or _esc(r["name"])) for r in self.reqs for i in r["left to engineering"]] \
            or [self.L("None recorded") + "."]

    def h_feature_trace(self, depth):
        L, rows = self.L, []

        def row(r, kind, status, source):
            rows.append([r["id"], kind, _esc(r["name"]), status, _esc(source)])
        row(self.work, L("Work"), self.fixed("status", self.work), "")
        row(self.feature, L("Feature"), self.fixed("status", self.feature), "")
        for r in self.of:
            kind = L("Requirement") + (" (%s)" % _esc(self.words.show(recordstore.value(r, "category"))) if recordstore.value(r, "category") else "")
            row(r, kind, self.fixed("status", r), recordstore.value(r, "source"))
        for q in self.fq:
            row(q, L("Question"), L("Answered") if recordstore.value(q, "answer") else L("Assumed") if recordstore.value(q, "working answer") else L("Open"),
                recordstore.value(q, "raised by"))
        for fl in self.flows:
            row(fl, L("Flow"), self.fixed("status", fl), recordstore.value(fl, "source"))
        return self.table([L("ID"), L("Kind"), L("Name"), L("Status"), L("Source")], rows)


class _ScopeBrief(_Brief):
    """The blocks of the Scope brief (ADR 0029). Six are the sign-off brief's; five are its own. None reads the
    size: a block with nothing to show prints nothing, and a section whose blocks all print nothing is left out. Its trace
    has no Observed record: nobody agrees the scope by agreeing what the present system does (ADR 0038)."""

    def __init__(self, store, words, record=None):
        super().__init__(store, words, record)
        self.trace_kinds = tuple(k for k in recordstore.KINDS if k != "observed")

    def block(self, kind, depth):
        if kind in facetable.SCOPE_NEW:
            return getattr(self, "s_" + kind.replace(" ", "_"))(depth)
        return super().block(kind, depth)

    def mark(self, rec):
        """` (Draft)` after a draft record's name, else nothing."""
        return " (%s)" % self.L("draft") if self.draft(rec) else ""

    def live_features(self):
        return recordstore.live_features(self.store)

    def s_top_requirements(self, depth):
        L = self.L
        rows = [["**%s**%s%s%s" % (_esc(r["name"]), self.mark(r), self.br, _esc(recordstore.value(r, "statement"))),
                 self.fixed("priority", r), _esc(recordstore.value(r, "why"))]
                for r in self.reqs if recordstore.value(r, "category") == "business"]
        return self.table([L("Requirement"), L("Priority"), L("Why")], rows)

    def s_features(self, depth):
        L = self.L
        rows = [["**%s**%s" % (_esc(f["name"]), self.mark(f)), _esc(recordstore.value(f, "intent")), str(len(status._feature_reqs(self.store, f)))]
                for f in self.live_features()]
        return self.table([L("Feature"), L("Intent"), L("Requirements")], rows)

    def s_feature_map(self, depth):
        L, live, out = self.L, self.live_features(), []
        if not any(f["flows"] for f in live):
            return []
        for fl in self.flows:
            rows = []
            for s in fl["steps"]:
                on = [_esc(f["name"]) + self.mark(f) for f in live
                      if fl["id"] and fl["id"].lower() in [x.lower() for x in f["flows"]]
                      and (not f["flow steps"] or s["name"].lower() in [i["text"].lower() for i in f["flow steps"]])]
                rows.append([_esc(s["name"]), self.br.join(on) or L("None recorded")])
            out += ["#" * (depth + 1) + " " + _esc(fl["name"]), ""] + self.table([L("Step"), L("Feature")], rows) + [""]
        return out[:-1]

    def s_stakeholders(self, depth):
        rows = []
        for item in self.work["stakeholders"]:
            who, _, rest = item["text"].partition(":")
            say, _, needs = rest.partition(",")
            rows.append([_esc(who.strip()), _esc(say.strip()), _esc(needs.strip())])
        return self.table([self.L("Stakeholder"), self.L("Say"), self.L("Needs")], rows) if rows else []

    def s_tolerances(self, depth):
        return ["- " + _esc(t["text"]) for t in self.work["tolerances"]]


class _DeliveryBrief(_Brief):
    """The blocks of the Delivery plan (ADR 0031): two are the sign-off brief's, five are its own, drawn from the
    figures forecast_for works out. Nothing here works out a date."""

    def __init__(self, store, words, record=None):
        super().__init__(store, words, record)
        self.fc = forecast.forecast_for(store)

    def block(self, kind, depth):
        if kind in facetable.DELIVERY_NEW:
            return getattr(self, "d_" + kind.replace(" ", "_"))(depth) if self.fc["ok"] else []
        return super().block(kind, depth)

    def range(self, row):
        """One date when the fastest and the slowest pace end in the same week, as one velocity figure always does."""
        return forecast.show_date(row["early"]) if row["early"] == row["late"] else "%s to %s" % (forecast.show_date(row["early"]), forecast.show_date(row["late"]))

    def against(self, key):
        return self.L({"earlier": "Earlier than the forecast", "within": "Within the forecast", "later": "Later than the forecast"}[key])

    def name_of(self, row):
        return _esc(row["feature"]["name"]) + (" (%s)" % self.L("draft") if self.draft(row["feature"]) else "")

    def d_forecast_summary(self, depth):
        fc, L, rows = self.fc, self.L, self.fc["rows"]
        out = [(L("Forecast finish"), self.range({"early": rows[-1]["early"], "late": rows[-1]["late"]}))]
        if fc["read"]:
            out += [(L("Features finished"), "%d of %d" % (fc["finished"], len(rows))),
                    (L("Pace date"), "%s (%s)" % (forecast.show_date(fc["last"][0]), self.against(fc["last"][1])) if fc["last"] else L("Too early to say")),
                    (L("Actuals read"), forecast.show_date(fc["read"]) + (", " + _esc(fc["read_rest"]) if fc["read_rest"] else ""))]
        return self.rowtable(out)

    def standing(self, row):
        L = self.L
        if row["finished"]:
            return "%s %s (%s)" % (L("Finished"), forecast.show_date(row["finished"]), self.against(row["against"]))
        got = ["%s %s" % (L("Started"), forecast.show_date(row["started"]))] if row["started"] else []
        got += ["%d of %d %s" % (row["items"][0], row["items"][1], L("items done"))] if row["items"] else []
        return ", ".join(got) or L("Not started")

    def d_forecast(self, depth):
        L, fc = self.L, self.fc
        rows = [[self.name_of(r), self.range(r), self.standing(r),
                 forecast.show_date(r["pace"]) if r["pace"] else L("Too early to say") if fc["read"] and not r["finished"] and not fc["pace"] else ""]
                for r in fc["rows"]]
        return self.table([L("Feature"), L("Forecast finish"), L("Standing"), L("Pace date")], rows)

    def d_timeline(self, depth):
        fc, L = self.fc, self.L
        clean = lambda text: text.replace(":", ",").replace(";", ",").replace("#", "")
        out = ["```mermaid"] + [s for s in self.time_styles if s.startswith("%%{")] + ["gantt", "    dateFormat YYYY-MM-DD", "    axisFormat %d %b", "    section " + L("Forecast")]
        before = fc["start"]
        for i, r in enumerate(fc["rows"], 1):
            out.append("    %s :f%d, %s, %s" % (clean(r["feature"]["name"]), i, before, r["late"]))
            before = r["early"]
        done = []
        for i, r in enumerate(fc["rows"], 1):
            name = clean(r["feature"]["name"])
            if r["finished"] and r["started"]:
                done.append("    %s :done, a%d, %s, %s" % (name, i, r["started"], r["finished"]))
            elif r["finished"]:
                done.append("    %s :milestone, a%d, %s, 0d" % (name, i, r["finished"]))
            elif r["started"] and fc["read"]:
                done.append("    %s :active, a%d, %s, %s" % (name, i, r["started"], fc["read"]))
        if fc["read"] and done:
            out += ["    section " + L("Delivered")] + done
        self.pictures[tuple(out[1:])] = ("timeline", picture.timeline_svg(fc, L))
        return [L("Timeline source"), ""] + out + ["```"]

    def d_delivery_basis(self, depth):
        fc, L = self.fc, self.L
        out = [(L("Start"), forecast.show_date(fc["start"])), (L("Period"), "%d %s" % (fc["weeks"], L("week") if fc["weeks"] == 1 else L("weeks"))),
               (L("Velocity"), "%s %s %s" % (fc["velocity"], L("Feature") if fc["low"] == fc["high"] == 1 else L("Features"), L("a period")))]
        if fc["shown_pace"]:
            out.append((L("Pace so far"), "%s %s %s, over %d days" % (fc["shown_pace"], L("Features"), L("a period"), fc["days"])))
        elif fc["read"]:
            out.append((L("Pace so far"), L("Too early to say")))
        out.append((L("Order"), self.br.join("%d. %s" % (i, _esc(r["feature"]["name"])) for i, r in enumerate(fc["rows"], 1))))
        return self.rowtable(out)

    def d_feature_items(self, depth):
        L = self.L
        return self.table([L("ID"), L("Feature"), L("Status"), L("Tracker item")],
                          [[r["feature"]["id"], _esc(r["feature"]["name"]), self.fixed("status", r["feature"]),
                            _esc(recordstore.value(r["feature"], "tracker"))] for r in self.fc["rows"]])
