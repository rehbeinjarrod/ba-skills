"""Fix: `check --fix`, which gives records IDs after a backup, and `check --split`, which files each Feature's records
in a file of its own (ADR 0011, 0049). Once a workspace has a records/ folder, --fix files new records too.

Owns the plan (_plan_ids, _plan_filing), applying it to the lines of the files, and the backup. Must not know: findings or briefs.
"""

USES = ("check", "recordstore", "status", "validate", "workspace")

import os
import re
import shutil
import time

from . import check, recordstore, status, validate, workspace

def _highest_numbers(store):
    """The highest number held for each ID letter, in the records and in baselines/ if it exists."""
    top = {}
    def note(rid):
        m = re.match(r"^([A-Z]{1,2})-(\d+)$", rid or "")
        if m:
            top[m.group(1)] = max(top.get(m.group(1), 0), int(m.group(2)))
    for r in store["records"]:
        note(r["id"])
    base = os.path.join(store["folder"], "baselines")
    for where, _, names in os.walk(base):
        for name in names:
            if name.endswith(".md"):
                try:
                    with open(os.path.join(where, name), encoding="utf-8", newline="") as f:
                        for r in validate.read_store([(name, f.read())])["records"]:
                            note(r["id"])
                except (OSError, UnicodeDecodeError):
                    pass
    return top


def _set_value(raw, key, new):
    """`raw` (a line with its ending) with the value of its `key` line replaced; None if it is not that line."""
    body = raw.rstrip("\r\n")
    m = re.match(r"(?i)^((?:\ufeff|\s)*(?:[-*+]\s+)?(?:\*\*)?%s(?:\*\*)?\s*:(?:\*\*)?)(\s*)(.*?)(\s*)$" % re.escape(key), body)
    if not m:
        return None
    return m.group(1) + (m.group(2) or " ") + new + m.group(4) + raw[len(body):]


def _plan_ids(store):
    """What --fix would do: ({file: {line: new text}}, {file: {after line: new line}}, [what changed])."""
    skip = check._ambiguous_ids(store)
    top = _highest_numbers(store)
    todo = [r for r in store["records"] if id(r) not in skip and not recordstore._ASSIGNED.match(r["id"])]
    replace, insert, notes, new_ids = {}, {}, [], {}
    for r in todo:
        letter = recordstore.ID_LETTER[r["kind"]]
        top[letter] = top.get(letter, 0) + 1
        rid = "%s-%d" % (letter, top[letter])
        if r["id"]:
            new_ids[r["id"]] = rid
        lines = store["files"][r["file"]]
        where = "%s '%s'" % (recordstore.label(r["kind"]), r["name"])
        line = r["fields"]["id"]["line"] if "id" in r["fields"] else r["empty"].get("id")
        edited = _set_value(lines[line - 1], "ID", rid) if line else None
        if edited is not None:
            replace.setdefault(r["file"], {})[line] = edited
            notes.append("%s line %d: ID '%s' -> %s (%s)" % (r["file"], line, r["id"], rid, where)
                         if r["id"] else "%s line %d: ID line filled in: %s (%s)" % (r["file"], line, rid, where))
        else:
            eol = re.search(r"(\r\n|\r|\n)$", lines[r["line"] - 1])
            eol = eol.group(1) if eol else "\n"
            # Where a person would write it: the first field, after the blank line under the heading if there is one.
            at = r["line"]
            while at < len(lines) and not lines[at].strip():
                at += 1
            alone = at >= len(lines) or lines[at].lstrip().startswith("#")  # no field follows: keep a blank line after
            if at == r["line"] or at >= len(lines):
                at, alone = r["line"], False
            insert.setdefault(r["file"], {})[at] = ("- ID: %s%s" % (rid, eol if alone else ""), eol)
            notes.append("%s after line %d: added '- ID: %s' (%s)" % (r["file"], at, rid, where))
    # A handle is rewritten wherever a record is named by it: About, a Feature line, Sliced from, Flow. A name is not.
    new_low = {k.lower(): v for k, v in new_ids.items()}
    for r in store["records"]:
        for key in ("about", "feature", "sliced from", "flow"):
            field = r["fields"].get(key)
            if not field or not any(x.lower() in new_low for x in recordstore._parts(field["value"])):
                continue
            lines = store["files"][r["file"]]
            new = re.sub(r"[^,]+", lambda m: m.group(0).replace(m.group(0).strip(), new_low.get(m.group(0).strip().lower(), m.group(0).strip()), 1)
                         if m.group(0).strip() else m.group(0), field["value"])
            edited = _set_value(lines[field["line"] - 1], recordstore.label(key), new)
            if edited is not None:
                replace.setdefault(r["file"], {})[field["line"]] = edited
                notes.append("%s line %d: %s '%s' -> '%s'" % (r["file"], field["line"], recordstore.label(key), field["value"], new))
    return replace, insert, notes


def _apply(store, replace, insert):
    """The new text of every file that changes: {file: text}."""
    out = {}
    for file in sorted(set(replace) | set(insert)):
        result = []
        lines = store["files"][file]
        for n, raw in enumerate(lines, 1):
            raw = replace.get(file, {}).get(n, raw)
            if n in insert.get(file, {}):
                text, eol = insert[file][n]
                last = n == len(lines) and not re.search(r"[\r\n]$", raw)
                result.append(raw if not last else raw + eol)
                result.append(text if last else text + eol)
            else:
                result.append(raw)
        out[file] = "".join(result)
    return out


def _backup_and_write(folder, changed):
    """Copy each file that will change into backup/<timestamp>/, then write the new text."""
    stamp, n = time.strftime("%Y%m%d-%H%M%S"), 1
    while True:
        dest = os.path.join(folder, "backup", stamp if n == 1 else "%s-%d" % (stamp, n))
        try:
            os.makedirs(dest)
            break
        except FileExistsError:
            n += 1
    for file in changed:
        target = os.path.join(dest, file)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        if os.path.isfile(os.path.join(folder, file)):  # a file that is new has nothing to keep
            shutil.copy2(os.path.join(folder, file), target)
    for file, text in changed.items():
        os.makedirs(os.path.dirname(os.path.join(folder, file)), exist_ok=True)
        with open(os.path.join(folder, file), "w", encoding="utf-8", newline="") as f:
            f.write(text)
    return "backup/" + os.path.basename(dest)


def feature_file(feature):
    """The file a Feature's records are filed in: records/<Feature ID>.md."""
    return "records/%s.md" % feature["id"]


def _plan_filing(store):
    """What filing by feature would move (ADR 0049): [(the Feature, its file, the records to move there, in order)] for each
    Feature that counts and has an ID. A record is moved when it is in work.md and belongs to that one Feature and to no
    other (`belongs_to`): the Feature itself, a requirement that names only it and does not say `all`, a flow only it names,
    a question or an Observed record about nothing outside it. Everything else stays in work.md."""
    live = [f for f in recordstore.live_features(store) if recordstore._ASSIGNED.match(f["id"] or "")]
    owners = {}
    for f in live:
        mine = recordstore.belongs_to(store, f)
        for r in mine["requirements"] + mine["flows"] + mine["questions"] + mine["observed"]:
            owners.setdefault(id(r), []).append(f)
    plan = []
    for f in live:
        def only_here(r):
            if owners.get(id(r)) != [f]:
                return False
            return not (r["kind"] == "requirement" and (recordstore.holds_for_all(r) or len(recordstore.features_of(store, r)) > 1))
        todo = [r for r in [f] + [x for x in store["records"] if x is not f and only_here(x)] if r["file"] == "work.md"]
        if todo:
            plan.append((f, feature_file(f), todo))
    return plan


def _apply_filing(store, plan):
    """The new text of work.md and of each feature's file: {file: text}. Each record's lines are moved byte for byte; one
    blank line stands between two records, and what stays in work.md stays in its order."""
    lines, gone, out = store["files"]["work.md"], set(), {}
    for f, dest, todo in plan:
        blocks = []
        for r in todo:
            gone.update(range(r["line"], r["end"] + 1))
            blocks.append("".join(lines[r["line"] - 1:r["end"]]).rstrip("\r\n") + "\n")
        have = "".join(store["files"].get(dest, []))
        out[dest] = (have.rstrip("\r\n") + "\n\n" if have.strip() else "") + "\n".join(blocks)
    kept = "".join(t for n, t in enumerate(lines, 1) if n not in gone)
    out["work.md"] = kept.rstrip("\r\n") + "\n"
    return out


def _file_by_feature(store, folder):
    """Do the filing: (the lines that say what was moved, the store read again), or ([], store) with nothing to move."""
    plan = _plan_filing(store)
    if not plan:
        return [], store
    before = len(store["files"]["work.md"])
    where = _backup_and_write(folder, _apply_filing(store, plan))
    after = workspace.read_workspace(folder)
    said = ["Backup of work.md and each file changed written to %s/" % where]
    for f, dest, todo in plan:
        kinds = [r["kind"] for r in todo]
        said.append("  %s: %s moved from work.md (%s)" % (dest, status._plural(len(todo), "record"), ", ".join(
            "%d %s" % (kinds.count(k), recordstore.label(k)) for k in recordstore.KINDS if kinds.count(k))))
    left = [r for r in after["records"] if r["file"] == "work.md"]
    said.append("  work.md: %s, %d lines (it had %d lines)" % (status._plural(len(left), "record"), len(after["files"]["work.md"]), before))
    return said, after

