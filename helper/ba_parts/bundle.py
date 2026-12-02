"""Bundle: the `bundle` verb. Resolve what to make, build the face, write it to faces/, carry earlier passages.

Every face goes through the same path; the descriptor says what differs. Must not know: how a template is read
(faces) or how a brief is checked (facecheck).
"""

USES = ("adopt", "baseline", "check", "facetable", "findings", "fix", "housefiles", "outbox", "recordstore", "status", "workspace")

import os
import shlex
import sys

from . import adopt, baseline, check, facetable, findings, fix, housefiles, outbox, recordstore, status, workspace


def no_such_brief(args):
    """`ba bundle` with no brief named, or with a word that is no row of OPERATIONS: say which briefs there are."""
    faces = facetable.listed_faces()
    others = lambda folder: "".join("   or: %s %s%s%s" % (findings.BA, f["usage"], f["target"], folder) for f in faces[1:])
    if not args.face:
        said = ["%s, %s%s" % (f["name"], f["who"], ", one for each Feature" if f["for"] else "") for f in faces]
        print("The briefs ba can make: %s; and %s. Make them with: %s%s" % ("; ".join(said[:-1]), said[-1], findings.BUNDLE,
                                                                         others(findings.FOLDER)))
        return 0
    names = [f["name"] for f in faces]
    print("There is no brief called '%s'. The ones ba can make are %s and %s. Try: %s%s" % (
        args.face, ", ".join(names[:-1]), names[-1], findings.BUNDLE, others("")), file=sys.stderr)
    return 2


def _title_answer_refused(args, face, record, folder):
    """Why --page or --title cannot be taken here, or None. They answer a title already used in the space, for a brief
    sent as a page that has no page yet (ADR 0069)."""
    page, title = getattr(args, "page", None), getattr(args, "title", None)
    if page is None and title is None:
        return None
    flag = "--page" if page is not None else "--title"
    if page is not None and title is not None:
        return "give one of --page and --title: --page when the person said to update the page that has the title, " \
               "--title with the name they gave. Fix: run it again with one of them."
    if not args.outbox:
        return "%s goes with --outbox. Fix: run it again with --outbox." % flag
    if record is not None:
        return "%s is for a brief sent as a page; the %s is sent as a tracker item. Fix: run it again without %s." % (
            flag, face["title"], flag)
    if title is not None and not title.strip():
        return "--title needs the name the person gave. Fix: ask them for it, then run it again with --title \"<their name>\"."
    if page is not None and not page.strip().isdigit():
        return "--page needs the page's ID, a number. Fix: run it again with --page <its page ID>."
    work = next((r for r in workspace.read_workspace(folder)["records"] if r["kind"] == "work"), None)
    sent = outbox.last_sent(work).get(face["name"])
    if sent:
        return "the %s was already sent to page %s, so it is updated there. Fix: run it again without %s." % (
            face["title"], sent["page"], flag)
    return None


def bundle(args):
    """`ba bundle <face> ...`: work out what the face is made from, build it, write it to faces/. The test landing of
    a house's places (ADR 0026) is not a face and has its own row in OPERATIONS."""
    face = facetable.FACES[args.face]
    kept = _baseline_of_brief(args, face)
    if kept:  # sending the page is not making it again from other records: it is the page that was frozen (ADR 0034)
        args.baseline = kept
    got, code = _bundle_target(args, face)
    if got is None:
        return code
    store, folder, record, house, problems, name, path = got
    wrong = _title_answer_refused(args, face, record, folder)
    for flag in ("holds", "picture", "comment", "arrived"):
        if getattr(args, flag, None) and not args.outbox:
            wrong = wrong or "--%s goes with --outbox. Fix: run it again with --outbox." % flag
    if wrong:
        print("ba bundle: " + wrong, file=sys.stderr)
        return 2
    if getattr(args, "arrived", None):  # what was sent is compared, nothing is made again (ADR 0067)
        args.plain_again = ""
        return outbox.arrived(args, got, face)
    if args.outbox:
        again = "%s %s%s%s%s --outbox%s" % (findings.BA, face["usage"], " " + record["id"] if record else "",
                                           " --baseline " + shlex.quote(args.baseline) if args.baseline else "",
                                           " --house " + shlex.quote(args.house) if args.house else "", findings.FOLDER)
        args.plain_again = again  # the command with neither answer to a title already used, for the note to add one to
        page, title = getattr(args, "page", None), getattr(args, "title", None)
        again += " --page " + shlex.quote(page) if page else ""
        again += " --title " + shlex.quote(title) if title is not None else ""
        ask = outbox._fetch_house_first(args, store, folder, house, again)
        if ask:
            print(ask, file=sys.stderr)
            return 2
    skeleton = facetable.build_face(store, house.template(face, name).replace("\r\n", "\n"), name, house.words(), where=path,
                          feature=record, face=face, house=house)
    code = _write_face(store, folder, house, problems, name, skeleton, facetable.face_file(face, record), findings.CHECK, show=not args.outbox, face=face)
    if code == 0 and face is facetable.FACES["handover"] and has_summary(house):
        # A house with a template for the feature summary gets it made beside the engineers' brief (ADR 0048).
        other = facetable.FACES["summary"]
        sk = facetable.build_face(store, house.template(other, other["template"]).replace("\r\n", "\n"), other["template"], house.words(),
                        where=house.where("templates/" + other["template"]), feature=record, face=other, house=house)
        _write_face(store, folder, house, [], other["template"], sk, facetable.face_file(other, record), findings.CHECK, show=not args.outbox, face=other,
                    second=True)
    if kept and code == 0:
        print("Made from baseline %s, as the brief in faces/ was." % kept)
    return outbox.send(args, got, face, again) if args.outbox and code == 0 else code


def _baseline_of_brief(args, face):
    """With --outbox and no --baseline: the baseline the brief in faces/ was made from, by its stamp, when that baseline
    is still in baselines/; else ''. Plain `bundle` still makes a brief from the working records (ADR 0013)."""
    if not args.outbox or args.baseline or not face["baselines"]:
        return ""
    folder = workspace.find_workspace(args.folder)
    if folder is None:
        return ""
    rel = facetable.face_file(face)
    if face["for"]:
        found = recordstore.feature_named(workspace.read_workspace(folder)["records"], args.feature) if args.feature else None
        if found is None or not found["id"]:
            return ""
        rel = facetable.face_file(face, found)
    how, m = status._stamp_of({"folder": folder}, rel)
    name = m.group("b") if how == "stamped" else ""
    return name if name and baseline._manifest(folder, name) else ""


def _bundle_target(args, face):
    """Resolve what `bundle` needs for this face. Returns (store, folder, the record it is made for or None, the house,
    house problems, template name, template path) and 0, or None and an exit code after printing why it cannot
    go on."""
    command = "%s %s" % (findings.BA, face["usage"])
    folder = workspace.find_workspace(args.folder)
    if folder is None and args.folder and workspace.find_workspace(None):
        # A folder was named that holds no records, and the records are here: say so, so nobody copies them there.
        print("ba bundle: '%s' holds no work.md, so it is not where the records are, and nothing was written. The records are in "
              "%s. Fix: run the command without a folder: %s%s" % (
                  args.folder, workspace.find_workspace(None), command, " " + shlex.quote(args.feature) if getattr(args, "feature", None) else ""),
              file=sys.stderr)
        return None, 2
    if folder is None:
        where = workspace._no_workspace(args.folder)
        print("No work.md %s, so there is nothing to make a brief from. Fix: create work.md with a "
              "Work record (%s --shape work), or give the folder: %s%s <folder>" % (where, findings.CHECK, command, face["target"]),
              file=sys.stderr)
        return None, 2
    live = workspace.read_workspace(folder)
    work = next((r for r in live["records"] if r["kind"] == "work"), recordstore._new_record("work", "", "work.md", 1))
    house, problems, error = housefiles._house(folder, work, args.house)
    if error:
        print("ba bundle: " + error, file=sys.stderr)
        return None, 2
    if args.baseline and not face["baselines"]:
        print("ba bundle: the %s is made from the working records: a baseline does not hold the Delivery and Actuals "
              "sections. Fix: leave out --baseline." % face["title"], file=sys.stderr)
        return None, 2
    store, record, code = MADE_FROM[face["for"]](args, live, folder)
    if store is None:
        return None, code
    why = face["needs"](store) if face["needs"] else None
    if why:
        print("ba bundle: " + why, file=sys.stderr)
        return None, 2
    form = (args.form or recordstore.value(work, "sign-off form")) if face["forms"] else ""
    name, path = housefiles._pick_template(face, house, form)
    if name is None:
        line = (", or change line %d of work.md to '- Sign-off form: <one of those>'"
                % work["fields"]["sign-off form"]["line"]) if not args.form and form else ""
        print("ba bundle: %s Fix: %s" % (path, face["no_template_fix"].format(line=line, ba=findings.BA)), file=sys.stderr)
        return None, 2
    return (store, folder, record, house, problems, name, path), 0


def _whole_work(args, live, folder):
    """What a face made for the whole work is made from: the records, or the baseline --baseline names.
    Returns (store, None, 0), or (None, None, an exit code) after printing why not."""
    if not args.baseline:
        return live, None, 0
    store, why = baseline._read_baseline(live, args.baseline)
    if store is None:
        print("ba bundle: " + why, file=sys.stderr)
        return None, None, 2
    return store, None, 0


def _heading_of(slot):
    return "'%s'" % (slot["heading"].lstrip("#").strip() or "the top")


def _carry(skeleton, old_text):
    """Find the passages written into the slots of an earlier brief, so they can go into this skeleton.

    Each slot is matched by its position among the template's slots. Its place in the earlier brief is found
    the way `check` finds fixed pieces: the fixed lines on either side of the slot are looked for, in order.
    A line that holds a value from the Work (the goal) sits between them and is skipped; anything built
    from the records there would make the place uncertain, and then the slot is left out.
    Returns {slot number: [lines of the passage]} for the slots found filled."""
    raw = recordstore._LINE.findall(old_text)
    old = facetable._texts(raw)
    texts = [t for _, t in old]
    end = len(old) - 1 if old and facetable._STAMP.match(old[-1][1]) else len(old)
    sk = [(t, k) for t, k in zip(skeleton["lines"], skeleton["kinds"]) if t and k != "stamp"]
    spans = []  # for each slot, the first and one past the last of its lines in sk
    for idx in range(len(skeleton["slots"])):
        at = [i for i, (_, k) in enumerate(sk) if k == idx]
        spans.append((at[0], at[-1] + 1))
    found, pos = {}, 0
    for idx, (a, b) in enumerate(spans):
        floor = spans[idx - 1][1] if idx else 0
        ceiling = spans[idx + 1][0] if idx + 1 < len(spans) else len(sk)
        left = next((i for i in range(a - 1, floor - 1, -1) if sk[i][1] == "fixed"), None)
        right = next((i for i in range(b, ceiling) if sk[i][1] == "fixed"), None)
        before = sk[(left + 1 if left is not None else floor):a]
        after = sk[b:right if right is not None else ceiling]
        if (left is None and idx) or (right is None and idx + 1 < len(spans)) or after \
                or any(k != "work" for _, k in before):
            continue
        li = -1
        if left is not None:
            li = next((x for x in range(pos, end) if texts[x] == sk[left][0]), None)
            if li is None:
                continue
        ri = end
        if right is not None:
            ri = next((x for x in range(li + 1, end) if texts[x] == sk[right][0]), None)
            if ri is None:
                continue
        pos = ri
        region = old[li + 1 + len(before):ri]
        if region and not any(t.startswith("> {slot:") for _, t in region):
            found[idx] = [x.rstrip() for x in raw[region[0][0] - 1:region[-1][0]]]
    return found


def _fill(skeleton, passages):
    """The text of the face with each carried passage in place of its slot."""
    lines = list(skeleton["lines"])
    for idx in sorted(passages, reverse=True):
        slot = skeleton["slots"][idx]
        lines[slot["start"]:slot["end"]] = passages[idx]
    return "\n".join(lines) + "\n"


def _earlier_brief(target):
    """The text of the brief already in faces/, or None when there is none or it is not UTF-8."""
    if not os.path.isfile(target):
        return None
    try:
        return workspace.read_text(target)
    except workspace.Unreadable:
        return None


def has_summary(house):
    """True when the house holds its own template for the feature summary: only then is one made (ADR 0048)."""
    return bool(house.templates(facetable.FACES["summary"], own_only=True))


def _whose_template(house, face, name):
    """How bundle says whose template a brief was made from, so a house sees at once when its own was not used."""
    if not house.own:
        return "the shipped template %s" % name
    if name in house.templates(face, own_only=True):
        return "the house's template %s (house: %s)" % (name, house.own.path)
    return "the shipped template %s (this house has none of its own)" % name


def _write_face(store, folder, house, problems, name, skeleton, rel, check_cmd, show=True, face=None, second=False):
    """Write a brief to faces/, carrying the passages of an earlier one, and say what was done. `second`: it is made
    beside another brief by the same command, so the lines about the workspace and the records are not said twice."""
    problems += skeleton["problems"]
    target = os.path.join(folder, *rel.split("/"))
    earlier = _earlier_brief(target)
    carried = _carry(skeleton, earlier.replace("\r\n", "\n")) if earlier is not None else {}
    text = _fill(skeleton, carried) if carried else skeleton["text"]
    kept = same = ""
    if os.path.isfile(target) and workspace._bytes(target) != text.encode("utf-8"):
        kept = "A copy of the brief it replaced is in %s/%s." % (fix._backup_and_write(folder, {rel: text}), rel)
    elif not os.path.isfile(target):
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "w", encoding="utf-8", newline="") as f:
            f.write(text)
    else:
        same = "%s was already up to date with the records." % rel
    out = ["Workspace: " + folder, same or "Wrote %s from %s." % (rel, _whose_template(house, face or facetable.FACES["signoff"], name))]
    out += ["In the house, %s %s" % (p["message"], p["fix"]) for p in adopt._unread(house)] if not second else []
    if kept:
        out.append(kept)
    out += _carried_lines(skeleton, carried, earlier is not None, same)
    base = store.get("baseline")
    if base:
        out.insert(1, "Made from baseline %s, frozen %s, not from the working records." % (base["name"], base["date"]))
    if base and skeleton["count"]:
        out.append("The baseline was frozen with %d finding(s)%s." % (
            skeleton["count"], "; the waiver is on its stamp" if base["waiver"] else ""))
    elif skeleton["count"]:
        out.append("The records have %d finding(s); the brief carries them as written. %s%s lists them." % (
            skeleton["count"], findings.CHECK, findings.FOLDER))
    unread = [p for p in check._findings(store) if p.get("key") == "Actuals"] if rel == facetable.face_file(facetable.FACES["delivery"]) else []
    if unread:  # what an Actuals line says is not in the plan, and its feature shows as not started: say so
        out += ["", "An Actuals line could not be read, so the plan leaves it out and shows that feature as not started:"] + findings._show(unread)
    out += _nowhere_to_read(store, skeleton)
    if problems:
        out += ["", "The template or word list needs attention:"] + findings._show(problems)
    left = len(skeleton["slots"]) - len(carried)
    if second:
        out = out[1:2] + ([kept] if kept else []) + (["Next: fill the %d slot(s) in %s too." % (left, rel)] if left else [])
        if show:
            print("\n".join(out))
        return 0
    if not skeleton["slots"]:  # a template with no passage to write: the brief is finished as made
        out += ["", "Next: %s has no slot to fill. Check it: %s%s" % (rel, check_cmd, findings.FOLDER)]
        if show:
            print("\n".join(out))
        return 0
    out += ["", "Next: fill the %d slot(s) in %s. Each starts '> {slot:' and the quoted lines under it say what to "
            "write. Then run: %s%s" % (left, rel, check_cmd, findings.FOLDER)]
    if show:
        print("\n".join(out))
    return 0


def _one_feature(args, live, folder):
    """What a face made for one Feature is made from: the Feature the command names, in the records or in the
    baseline --baseline names. Returns (store, the Feature, 0), or (None, None, an exit code) after printing why
    not (a list of the Features, with code 0, when none is named)."""
    features = [r for r in live["records"] if r["kind"] == "feature"]
    given = args.feature
    cmd = "%s bundle handover <feature>%s   (the feature's ID, handle or name)" % (findings.BA, findings.FOLDER)
    if not features:
        if given:
            print("ba bundle: there is no Feature record, so there is no Feature '%s'. Fix: write one (see the shape: "
                  "%s --shape feature), then run: %s" % (given, findings.CHECK, cmd), file=sys.stderr)
            return None, None, 2
        print("Workspace: %s\nThere are no Feature records yet, so there is no handover brief to make. See the shape: "
              "%s --shape feature" % (folder, findings.CHECK))
        return None, None, 0
    if not given:
        print("\n".join(["Workspace: " + folder, "Features, and the handover brief of each:"] + _feature_list(live) +
                         ["", "Make one with: " + cmd]))
        return None, None, 0
    f = recordstore.feature_named(live["records"], given)
    same = [r for r in features if recordstore.status_of(r) != "withdrawn" and r["name"].strip().lower() == given.strip().lower()]
    if f is not None and len(same) > 1 and (f["id"] or "").lower() != given.strip().lower():
        ids = [r["id"] for r in same if r["id"]]
        print("ba bundle: Two Features are named '%s'%s. ba will not choose between them. Fix: %s" % (
            f["name"], ": " + " and ".join(ids) if len(ids) == len(same) else "",
            "run it again with the ID of the one you mean: %s bundle handover %s%s" % (findings.BA, ids[0], findings.FOLDER) if ids else
            "rename one, or run %s --fix to give each an ID" % (findings.CHECK + findings.FOLDER)), file=sys.stderr)
        return None, None, 2
    if f is None:
        print("ba bundle: There is no Feature '%s'. The Features are:\n%s\nFix: run it again with the ID, handle or "
              "name of one of them." % (given, "\n".join(_feature_list(live))), file=sys.stderr)
        return None, None, 2
    store = live
    if args.baseline:
        store, why = baseline._read_baseline(live, args.baseline)
        if store is None:
            print("ba bundle: " + why, file=sys.stderr)
            return None, None, 2
        held = next((r for r in store["records"] if r["kind"] == "feature" and f["id"] and r["id"] == f["id"]), None)
        if held is None:
            parent = recordstore.feature_named(live["records"], recordstore._parts(recordstore.value(f, "sliced from"))[0]) if recordstore._parts(recordstore.value(f, "sliced from")) else None
            inside = parent is not None and any(r["kind"] == "feature" and r["id"] == parent["id"] for r in store["records"])
            print("ba bundle: %s is not in baseline %s.%s Fix: freeze a new baseline (%s) and get it approved, or leave "
                  "out --baseline to make the brief from the working records." % (
                      " ".join(x for x in (f["id"], f["name"]) if x), args.baseline,
                      " It was sliced from %s, which is." % " ".join(x for x in (parent["id"], parent["name"]) if x) if inside else "",
                      baseline._baseline_cmd(baseline._next_name(folder, args.baseline))), file=sys.stderr)
            return None, None, 2
        f = held
    if recordstore.kept_original(store, f):
        print("ba bundle: %s was sliced into: %s. Each has a brief of its own. Fix: make the brief of one of them." % (
            " ".join(x for x in (f["id"], f["name"]) if x),
            "; ".join(" ".join(x for x in (p["id"], p["name"]) if x) for p in recordstore._parts_of(store, f))), file=sys.stderr)
        return None, None, 2
    if recordstore.status_of(f) == "withdrawn":
        parts = recordstore._parts_of(store, f)
        print("ba bundle: %s is withdrawn.%s Fix: make the brief of %s." % (
            " ".join(x for x in (f["id"], f["name"]) if x),
            " It was sliced into: %s." % "; ".join(" ".join(x for x in (p["id"], p["name"]) if x) for p in parts) if parts else "",
            "one of them" if parts else "another Feature: " + cmd), file=sys.stderr)
        return None, None, 2
    if not f["id"]:
        print("ba bundle: Feature '%s' has no ID, and a brief is named by it. Fix: run %s   It gives every record "
              "an ID and writes a backup first." % (f["name"], findings._fixcmd()), file=sys.stderr)
        return None, None, 2
    if not status._feature_reqs(store, f):
        live = recordstore.live_features(store)
        loose = check._loose(store)
        print("ba bundle: %s has no requirements, so there is no brief to write, and nothing was written. Fix: add "
              "'- Feature: %s' to a requirement that belongs in it%s, then run: %s" % (
                  " ".join(x for x in (f["id"], f["name"]) if x), check._feature_shown(f, live),
                  " (for example one that is in no feature: %s)" % ", ".join("'%s'" % r["name"] for r in loose[:4])
                  + (", and %d more" % (len(loose) - 4) if len(loose) > 4 else "") if loose else "",
                  "%s bundle handover %s%s" % (findings.BA, f["id"], findings.FOLDER)), file=sys.stderr)
        return None, None, 2
    return store, f, 0


# What each kind of face is made from (the `for` of its descriptor): a function that returns (store, record, code).
MADE_FROM = {None: _whole_work, "feature": _one_feature}


def _feature_list(store):
    """One line a Feature: what it is, and where its handover brief stands."""
    out = []
    for f in store["records"]:
        if f["kind"] != "feature":
            continue
        ref = " ".join(x for x in (f["id"], f["name"]) if x)
        if recordstore.status_of(f) == "withdrawn":
            parts = recordstore._parts_of(store, f)
            out.append("  %s (withdrawn): no brief%s" % (ref, "; sliced into " + ", ".join(
                p["id"] or p["name"] for p in parts) if parts else ""))
            continue
        if recordstore.kept_original(store, f):
            out.append("  %s (%s): no brief; kept, sliced into %s" % (ref, recordstore.status_of(f), ", ".join(p["id"] or p["name"] for p in recordstore._parts_of(store, f))))
            continue
        state, rel = status._handover_state(store, f)
        stands = {"none": "no brief yet" if f["id"] else "no ID yet, so no brief: run %s --fix" % findings.CHECK,
                  "older": "%s, older than the records" % rel, "current": "%s, up to date" % rel,
                  "unknown": "%s, with no stamp" % rel}[state]
        out.append("  %s (%s): %s" % (ref, recordstore.status_of(f), stands))
    return out


def _carried_lines(skeleton, carried, had_earlier, same):
    """What bundle says about the passages of an earlier brief."""
    if not had_earlier or not skeleton["slots"]:
        return []
    out = []
    if carried and not same:
        out.append("Carried over from the earlier brief: %s. They were written for the earlier records, so "
                   "re-read each one against the records as they are now." % ", ".join(
                       _heading_of(skeleton["slots"][i]) for i in sorted(carried)))
    missed = [_heading_of(s) for i, s in enumerate(skeleton["slots"]) if i not in carried]
    if missed and not same:
        out.append("Not carried over: %s (nothing was written there, or its place in the earlier brief could "
                   "not be found; the earlier brief is in backup/)." % ", ".join(missed))
    return out


def _nowhere_to_read(store, skeleton):
    """What bundle says when a brief names requirements for the whole work and neither the sign-off brief nor the Scope
    brief has been sent: the brief's reader has nowhere to open them, and the next step is to send one (ADR 0045)."""
    work = next((r for r in store["records"] if r["kind"] == "work"), None)
    if not skeleton["sizes"].get("whole work") or any(k in outbox.last_sent(work) for k in ("signoff", "scope")):
        return []
    return ["", "This brief names requirements that hold for the whole work, and its reader has nowhere to read them in full: no "
            "sign-off brief or Scope brief has been sent. The brief says so. To send one: %s bundle signoff --outbox%s   Then make "
            "this brief again and it carries the link." % (findings.BA, findings.FOLDER)]
