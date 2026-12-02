"""Command line: the four verbs, the table of operations, argument parsing, and what a tool fault looks like.

Owns VERBS, OPERATIONS (the one account of what the helper does, ADR 0051), main, and the
one-line fault message. Must not know: the work any operation does.
"""

USES = ("baseline", "bundle", "check", "facetable", "findings", "head", "outbox", "recordstore", "status", "workspace")

import argparse
import hashlib
import os
import re
import shlex
import sys
import tempfile
import traceback

from . import baseline, bundle, check, facetable, findings, head, outbox, recordstore, status, workspace

# The verb list. One table. Lint counts operations, not verbs (ADR 0060): 18 rows of OPERATIONS.
VERBS = {
    "status": ("Show where the work stands.", "python3 <skill folder>/../../helper/ba.py status"),
    "check": ("Check the records and say how to fix each finding.", "python3 <skill folder>/../../helper/ba.py check"),
    "bundle": ("Make a brief from the records, with slots left to fill.",
               "python3 <skill folder>/../../helper/ba.py bundle signoff"),
    "baseline": ("Freeze the approved version.", "python3 <skill folder>/../../helper/ba.py baseline"),
}


# Every operation the helper has (ADR 0051). One table: the list a person sees is printed from it, the page
# docs/skills/helper.md is made from it (tools/build.py), and nothing runs that is not a row here with a sentence.
# A row is: the operation as it is typed after `ba`, then (one plain sentence, the function that does it, and, for
# an operation chosen by an option, how that option is read). An option that only adjusts an operation (--house,
# --form, --baseline, --waive) is not a row; it is in main. A brief is not written here: its row is made from its entry
# in FACES. Lint holds the table and the page together by their names.
OPERATIONS = {
    "status": ("Say where the work stands, what to do next and who owes what.", status.status, None),
    "status --chasers": (
        "Print a message to chase each person who owes an answer or a sign-off; nothing is sent.", status.status,
        {"action": "store_true",
         "help": "print one message for each person who owes an answer or a sign-off, and the items nobody "
                 "owns. Nothing is sent and nothing is written"}),
    "check": ("Read the records and list each finding with its exact fix; nothing is changed.", check.check, None),
    "check --shape": (
        "Print a filled-in example of a kind of record, to copy.", check.check,
        {"nargs": "?", "const": "", "metavar": "KIND",
         "help": "print a filled-in record of that kind to copy: work, requirement, "
                 "question, flow or feature; or all, for all five. With no kind, list the kinds"}),
    "check --fix": (
        "Give an ID to each record that has none, after writing a backup.", check.check,
        {"action": "store_true",
         "help": "assign IDs to records that have a handle or none, and rewrite those handles in "
                 "About lines. Writes a backup to backup/ first and changes nothing else"}),
    "check --split": (
        "Move each feature's own records into a file for that feature, after writing a backup.", check.check,
        {"action": "store_true",
         "help": "file each Feature, and the records that belong to it alone, in records/<Feature ID>.md, so "
                 "work.md stops growing. Writes a backup first and moves each record's lines unchanged"}),
    "check --adopt": (
        "Check a house before it is used: what it holds, what its templates cover and where its briefs go.", check.check,
        {"metavar": "HOUSE",
         "help": "check a house, a folder or a pack, before it is used: what it holds, what its templates "
                 "cover and where its briefs go. Needs no workspace and writes nothing"}),
    **{"bundle " + f["name"]: (f["sentence"], bundle.bundle, None) for f in facetable.faces_in_order()},  # a brief is a row of FACES (ADR 0063)
    "bundle landing": (
        "Write made-up test content for each place a house sends briefs to, to prove the place before a real brief "
        "goes there.", outbox.landing, None),
    "bundle --outbox": (
        "With a brief: also write the copy to send, a picture of each diagram, and a note saying where each goes; nothing "
        "is sent.", bundle.bundle,
        {"action": "store_true",
         "help": "also write the copy to send, a picture of each diagram and a note to outbox/, and print the note: where "
                 "the brief and its pictures go and what to record once it is sent"}),
    "baseline": ("List the baselines and what has changed since the latest.", baseline.baseline, None),
    "baseline <name>": ("Freeze the records under a name, as the approved version.", baseline.baseline, None),
}


def operations():
    """The rows of OPERATIONS that can run: those with a sentence."""
    return {name: row for name, row in OPERATIONS.items() if row[0].strip()}


def operation_of(args):
    """The name in OPERATIONS of what a parsed command asks for."""
    if args.verb == "bundle":
        return "bundle %s" % args.face
    if args.verb == "baseline" and args.name:
        return "baseline <name>"
    return args.verb


def release_said():
    """Which release this helper is, as it is said to a person: `ba-skills 0.5.0`, or what it is when it is no release."""
    return "ba-skills " + head.RELEASE


def changelog():
    """The file inside the release that says what changed, or '' where there is none (the workshop keeps its own
    elsewhere, and a helper copied out alone has none)."""
    path = os.path.join(os.path.dirname(head.HERE), "CHANGELOG.md")
    return path if os.path.isfile(path) else ""


SAID = ".ba-release"  # in a workspace: the release, and a checksum of its entry of the changelog, last told there


def whats_new(folder):
    """A notice to print once in a workspace: which release this is and the file whose top entry says what changed.
    The entry itself is not printed: it runs to over a thousand words, on a job's first call. '' when this folder has
    been told of this entry, or there is no changelog beside the helper. It writes what it said to the folder; a
    folder that cannot be written is told again next time."""
    path = changelog()
    if not path or not folder:
        return ""
    try:
        with open(path, encoding="utf-8") as f:
            entries = re.split(r"^## .*\n", f.read(), flags=re.M)
        entry = entries[1].strip() if len(entries) > 1 else ""
        mark = "%s %s\n" % (release_said(), hashlib.sha256(entry.encode("utf-8")).hexdigest()[:8])
        at = os.path.join(folder, SAID)
        if not entry or (os.path.isfile(at) and open(at, encoding="utf-8").read() == mark):
            return ""
    except (OSError, UnicodeDecodeError):
        return ""
    try:
        with open(at, "w", encoding="utf-8") as f:
            f.write(mark)
    except OSError:
        pass
    return "\nThis is %s. What changed in it is at the top of %s\nSaid once in this folder.\n" % (release_said(), path)


def _the_list():
    """Every operation and its sentence, as the lines shown when the helper is run with no command."""
    rows = operations()
    width = max(len(name) for name in rows)
    said = "Release: %s." % release_said() + (" What changed in it: %s" % changelog() if changelog() else "")
    return "\n".join(["ba, the BA skills helper. Every operation it has, each run as: %s <operation>" % findings.BA, said, ""]
                     + ["  %s  %s" % (name.ljust(width), row[0]) for name, row in rows.items()]
                     + ["", "The options of each, with an example: %s <verb> --help   where the verb is %s."
                        % (findings.BA, ", ".join(VERBS)), "Example: " + VERBS["check"][1], ""])


def _reads_alone(args):
    """True for what may run on a Work made by a later release (ADR 0064): `status` and `check`, which say so as a finding,
    and what needs no workspace. Everything else writes records, makes a brief, or reckons what changed since a baseline
    or who owes a yes, which a later release may reckon another way."""
    name = operation_of(args)
    return (name == "status" and not args.chasers) or (name == "check" and not (args.fix or args.split)) or \
        (name == "check" and (args.shape is not None or args.adopt)) or name == "bundle landing"


def _later_format(args):
    """The message that stops an operation on a Work made by a later release, or ''."""
    if _reads_alone(args):
        return ""
    folder = workspace.find_workspace(args.folder)
    work = next((r for r in workspace.read_workspace(folder)["records"] if r["kind"] == "work"), None) if folder else None
    later = recordstore.later_format(work)
    if not later:
        return ""
    return ("ba %s was not run: %s (its Work says '- Format: %s', and this copy reads format 1). %s Nothing was changed."
            % (operation_of(args), recordstore.LATER_FORMAT, later, recordstore.UPDATE_FIRST))


def run(args):
    """Run what was asked for, from its row in OPERATIONS. What has no row with a sentence does not run."""
    name = operation_of(args)
    stop = _later_format(args)
    if stop:
        print(stop, file=sys.stderr)
        return 2
    row = operations().get(name)
    if row is None and args.verb == "bundle":
        return bundle.no_such_brief(args)
    if row is None:
        print("ba %s was not run: it is not in the helper's table of operations with a sentence. That is a fault in "
              "the tool, not in your records: OPERATIONS in helper/ba_parts/cli.py needs the row. Tell whoever looks after your copy of the plugin."
              % name, file=sys.stderr)
        return 2
    code = row[1](args)
    if name in ("status", "check") and not any(getattr(args, o, None) is not None and getattr(args, o) is not False
                                               for o in ("shape", "adopt", "chasers")):
        sys.stdout.write(whats_new(workspace.find_workspace(args.folder)))
    return code


def _fault(exc):
    """One line for the screen; the traceback goes to a file, and names each part and line it passed through."""
    detail = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
    try:
        fd, path = tempfile.mkstemp(prefix="ba-fault-", suffix=".txt")
        with os.fdopen(fd, "w") as f:
            f.write(detail)
        where = "The detail is in %s." % path
    except OSError:
        where = "The detail could not be saved."
    print("ba hit a fault in the tool itself (%s), not in your records. %s To carry on by hand, read and edit "
          "work.md and the files in records/ directly; a backup from --fix, if one was made, is in backup/. "
          "Tell whoever looks after your copy of the plugin." % (type(exc).__name__, where), file=sys.stderr)
    return 1


def _run_from_the_plugin(command):
    """The message when the current folder is inside the plugin's own folders, or ''.

    The workspace is the folder the session started in. A model that changes into a skill's folder to run the
    helper from there would look for records where there are none. Only skills/, helper/ and shared/ under the
    plugin folder count, so the workshop repository's own root and sample/ still run the helper as before."""
    if os.path.basename(head.HERE) != "helper":
        return ""
    plugin, cwd = os.path.realpath(os.path.dirname(head.HERE)), os.path.realpath(os.getcwd())
    if not any(cwd == os.path.join(plugin, d) or cwd.startswith(os.path.join(plugin, d) + os.sep)
               for d in ("skills", "helper", "shared")):
        return ""
    return ("ba was not run: you are inside the plugin's own folder (%s), which never holds records. Go back to the "
            "folder your work is in, the folder this session started in, and run the same command there, with the "
            "helper's full path: %s %s" % (cwd, "python3 " + shlex.quote(os.path.join(head.HERE, "ba.py")), command))


def main(argv=None):
    name = sys.argv[0] if sys.argv and sys.argv[0] else "ba.py"
    findings.BA = "python3 %s" % shlex.quote(name)
    findings.CHECK, findings.BUNDLE, findings.FOLDER = findings.BA + " check", findings.BA + " bundle signoff", ""
    parser = argparse.ArgumentParser(
        prog="ba",
        description="BA skills helper. Verbs: %s." % ", ".join(VERBS),
    )
    parser.format_help = _the_list  # with no command, and with --help: the table, and nothing said a second way
    parser.add_argument("--version", action="version", version=release_said())
    sub = parser.add_subparsers(dest="verb", metavar="verb")
    for verb, (summary, example) in VERBS.items():
        p = sub.add_parser(
            verb,
            help=summary,
            description=summary,
            epilog="Example: " + example if verb != "bundle" else
            "Examples, one for each brief:\n" + "\n".join("  " + example.replace("bundle signoff", face["usage"] + face["target"])
                                                          for face in facetable.listed_faces()),
            formatter_class=argparse.RawDescriptionHelpFormatter if verb == "bundle" else argparse.HelpFormatter,
        )
        for name, row in operations().items():  # an option that is an operation is known only from its row
            if name.startswith(verb + " --"):
                p.add_argument(name.split(" ", 1)[1], **row[2])
        if verb == "check":
            p.add_argument("folder", nargs="?",
                           help="the workspace folder (default: this folder, or the nearest one above holding work.md)")
            p.add_argument("--house", metavar="FOLDER",
                           help="the house the briefs in faces/ were made with, if not the Work's House line")
        if verb == "status":
            p.add_argument("folder", nargs="?",
                           help="the workspace folder (default: this folder, or the nearest one above holding work.md)")
        if verb == "baseline":
            p.add_argument("name", nargs="?", help="the name to freeze the records under, for example v1. "
                           "With no name, list the baselines and what changed since the latest")
            p.add_argument("folder", nargs="?",
                           help="the workspace folder (default: this folder, or the nearest one above holding work.md)")
            p.add_argument("--waive", metavar="REASON",
                           help="freeze although the records have findings, and record this reason with the baseline "
                                "and on every brief made from it")
        if verb == "bundle":
            p.add_argument("face", nargs="?", help="the brief to make: " + ", ".join(f["name"] for f in facetable.listed_faces()[:-1]) + ", or " + facetable.listed_faces()[-1]["name"])
            p.add_argument("more", nargs="*", metavar="feature folder",
                           help="for handover, the Feature (its ID, handle or name; with none given the Features are "
                                "listed) and then the workspace folder; for the others, the workspace folder. The default "
                                "folder is this one, or the nearest one above holding work.md")
            p.add_argument("--form", metavar="FORM",
                           help="which form of the brief: moscow (a priority table) or process-map (the flow first, "
                                "each step described). Default: the Work's 'Sign-off form' line, else moscow")
            p.add_argument("--house", metavar="FOLDER",
                           help="a folder of house words and templates, for this run only. Default: the Work's "
                                "House line, else the shipped house")
            p.add_argument("--baseline", metavar="NAME",
                           help="make the brief from the baseline of this name, not from the working records; "
                                "the stamp names the baseline")
            p.add_argument("--page", metavar="PAGE_ID",
                           help="with --outbox, when the brief's title is already used in the space and the person said "
                                "to update that page: the note updates the page of this ID")
            p.add_argument("--title", metavar="NAME",
                           help="with --outbox, on a first sending: the page is made under this name, the person's own or "
                                "the one they gave when the brief's title was already used in the space")
            p.add_argument("--holds", metavar="FEATURES",
                           help="with --outbox: what the page, read as markdown, lists as lost features (comma-separated, or "
                                "none); the note then sends the whole body, or stops if the page holds what the helper never writes")
            p.add_argument("--picture", metavar="NAME=FILEID", action="append",
                           help="with --holds: a picture's file name and its fileId, or none")
            p.add_argument("--comment", metavar='ID="WORDS"', action="append",
                           help="with --holds: an approver's inline comment, as the page read as HTML shows it: the span's "
                                "data-annotation-id and the words inside it, or none; the body keeps it round those words")
            p.add_argument("--arrived", metavar="FILE",
                           help="with --outbox: the page or item read back as markdown after sending, saved to this file; "
                                "prints whether it holds the brief as prepared")
    args = parser.parse_args(argv)
    if not args.verb:
        parser.print_help()
        return 0
    stuck = None if getattr(args, "folder", None) else _run_from_the_plugin(
        " ".join(shlex.quote(a) for a in (sys.argv[1:] if argv is None else argv)))
    if stuck:
        print(stuck, file=sys.stderr)
        return 2
    if args.verb == "bundle":
        more = list(args.more)
        args.feature = args.folder = None
        made = facetable.FACES.get(args.face) or {}
        if made.get("for") and not (len(more) == 1 and os.path.isfile(os.path.join(more[0], "work.md"))):
            args.feature = more.pop(0) if more else None  # a lone word that is a folder holding work.md is the folder
        args.folder = more[0] if more else None
    if args.verb in ("check", "bundle", "baseline", "status") and args.folder:
        findings.FOLDER = " " + shlex.quote(args.folder)
    if args.verb == "bundle":
        findings.FOLDER = findings.FOLDER or ""
    try:
        return run(args)
    except workspace.Unreadable as e:
        print("ba could not read %s: it is not saved as UTF-8 text. Nothing was changed. "
              "Save that file as UTF-8 and run the command again." % e.args[0], file=sys.stderr)
        return 2
    except OSError as e:
        print("ba could not read or write %s (%s). That is the folder or the file, not your records and not a "
              "fault in ba. Check the file is there and can be written, then run the command again."
              % (e.filename or "a file", e.strerror or type(e).__name__), file=sys.stderr)
        return 2
    except Exception as e:  # noqa: BLE001 - anything unexpected is the tool's fault, said plainly
        return _fault(e)
