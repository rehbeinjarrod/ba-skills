"""Workspace: finding work.md on disk and reading its files as text.

Owns find_workspace, read_workspace, read_text and the sentence for "there is no workspace here".
Must not know: what is in the files (records and validate read the text this module hands over).
"""

USES = ("recordstore", "validate")

import os

from . import recordstore, validate

class Unreadable(Exception):
    """A workspace file the helper cannot read as UTF-8 text. args[0] is its path."""



def find_workspace(start=None, cwd=None):
    """The folder holding work.md: `start` if given, else `cwd` (default: here) or the nearest above it."""
    if start is not None:
        start = os.path.abspath(start)
        return start if os.path.isfile(os.path.join(start, "work.md")) else None
    folder = os.path.abspath(cwd or os.getcwd())
    while True:
        if os.path.isfile(os.path.join(folder, "work.md")):
            return folder
        parent = os.path.dirname(folder)
        if parent == folder:
            return None
        folder = parent


def _no_workspace(given):
    """Where there is no workspace: where it was looked for, as words."""
    if given:
        return "in %s" % given
    return "in %s or in any folder above" % os.path.realpath(os.getcwd())


def read_workspace(folder):
    """Read work.md, then records/*.md in name order."""
    names = ["work.md"]
    extra = os.path.join(folder, "records")
    if os.path.isdir(extra):
        names += ["records/" + n for n in sorted(os.listdir(extra))
                  if n.endswith(".md") and os.path.isfile(os.path.join(extra, n))]
    sources = []
    for name in names:
        try:
            with open(os.path.join(folder, name), encoding="utf-8", newline="") as f:
                sources.append((name, f.read()))
        except UnicodeDecodeError:
            raise Unreadable(os.path.join(folder, name)) from None
    store = validate.read_store(sources, folder)
    store["records"] = filed_order(store["records"]) if len(sources) > 1 else by_id_within_kind(store["records"])
    return store


def by_id_within_kind(records):
    """The records of a one-file workspace as they are written, except that the records of one kind that have a numbered ID
    stand in the order of those numbers, in the places records of that kind hold (ADR 0049). A file written in ID order,
    which is nearly every file, is read as written. So a table in a brief lists its rows the same way before the records
    are filed by feature and after."""
    out, slots = list(records), {}
    for i, r in enumerate(records):
        if recordstore._ASSIGNED.match(r["id"] or ""):
            slots.setdefault(r["kind"], []).append(i)
    for kind, at in slots.items():
        for i, r in zip(at, sorted((records[i] for i in at), key=lambda r: int(r["id"].split("-")[1]))):
            out[i] = r
    return out


def filed_order(records):
    """The records of a workspace that has files in records/, in one order whichever file each is in (ADR 0049): the Work,
    then each kind in turn, each by the number of its ID; a record with no number keeps its reading order after those.
    So a brief, a list and the records version do not move when a record is filed. A one-file workspace is read in the
    order it is written, as it always was."""
    def key(item):
        i, r = item
        m = recordstore._ASSIGNED.match(r["id"] or "")
        return (r["kind"] != "work", recordstore.KINDS.index(r["kind"]), 0 if m else 1, int(r["id"].split("-")[1]) if m else 0, i)
    return [r for _, r in sorted(enumerate(records), key=key)]


def _bytes(path):
    with open(path, "rb") as f:
        return f.read()


def read_text(path):
    try:
        with open(path, encoding="utf-8", newline="") as f:
            return f.read()
    except UnicodeDecodeError:
        raise Unreadable(path) from None
