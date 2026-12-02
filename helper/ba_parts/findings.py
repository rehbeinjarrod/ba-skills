"""Findings: the catalogue of kinds, how a finding is worded, and how this run was started.

Owns CATALOGUE (ADR 0019), the command strings a fix may quote (BA, CHECK, BUNDLE, FOLDER, set by main), and
_problem, which words one finding from the catalogue.
Must not know: what a record, a brief or a baseline is. It sees a record only as a dict with file, kind and name.
"""

USES = ()

# The kinds of finding (ADR 0019). One table; lint counts the keys. Budget: 12 in all,
# 8 for records and 4 held back for the lints on faces, which join this table with `ba bundle`.
# Each entry is (level, message, fix). The {names} are filled from what the parser found.
# {check} and {fixcmd} are the commands as this run was started, so a skill's path is kept.
# Exit code 0 whatever is found: findings are advice (ADR 0019).
CATALOGUE = {
    # A line, heading or record that is needed and not there.
    "missing": ("finding", "There is no {what}.", "In {file}, add {at}: {add}"),
    # A value outside what the line takes, or a name that points at nothing.
    "bad-value": ("finding", "'{key}' is '{value}'. {why}", "In {file}, change {where} to: {write}"),
    # Two readings and no way to pick: reported with two options, never resolved by the tool.
    "ambiguous": ("finding", "{what} ba will not choose between them.", "Option 1: {one} Option 2: {two} Then run: {check}"),
    # Lines that are in the file but are not read as the records they look like.
    "not-read": ("finding", "{what}", "{how}"),
    # A line, key or sub-heading ba does not use. Kept as written.
    "hand-edit": ("info", "{count} line(s) here are not ones a {kind} uses (lines {lines}). They are kept as written.",
                  "{renamed}{nothing} ba keeps them and --fix never changes them. If one was meant as a field, "
                  "write it '- Key: value' with a key from: {keys}."),
    # An optional line that is worth having and is not there. Never a finding.
    "not-given": ("info", "'{key}' is not given.",
                  "If {unknown} is not known, leave the line out; do not write a placeholder. If it is: in {file}, "
                  "add after line {after}: {add}"),
    # Something made or said before what it rests on changed: a brief or an approval of earlier records
    # (the two versions are named), or a brief's approval table made before an approval was recorded; and a
    # defect called against a requirement that is still a draft: a verdict said before what it rests on is agreed.
    "stale": ("info", "{what}{versions}.", "{how}"),
    # Confirmed records that carry a handle or no ID: advice to run --fix. Drafts are not mentioned.
    "no-id": ("info", "{count} confirmed record(s) have a handle or no ID, the first at line {first}.",
              "Run: {fixcmd}   It assigns the IDs and writes a backup first."),
}
# How to run check, as this run was started: main() sets these from the path and folder it was given.
BA = "python3 ba.py"
CHECK = "python3 ba.py check"
BUNDLE = "python3 ba.py bundle signoff"
FOLDER = ""


def _problem(code, record, line, **params):
    """One problem, worded from the catalogue.

    code     a key of CATALOGUE
    level    "finding" (something to fix) or "info" (kept, worth knowing)
    file, line, kind, name   where it is; kind and name are '' outside a record
    message  one plain line; fix  what to do about it, ending the finding
    params   what the wording used, kept for callers: key, value, allowed, lines, first
    """
    level, message, fix = CATALOGUE[code]
    level = params.pop("level", level)  # a caller may say a kind as information where nothing is to be fixed (ADR 0045)
    p = {"code": code, "level": level, "file": record["file"], "line": line,
         "kind": record.get("kind", ""), "name": record.get("name", "")}
    p.update(params)
    text = {k: ", ".join(str(x) for x in v) if isinstance(v, list) else v for k, v in p.items()}
    text.setdefault("check", CHECK + FOLDER)  # `check --adopt` says its own
    text.setdefault("fixcmd", _fixcmd())
    text["file"] = p.get("fixfile", p["file"])  # a fix may be an edit to another file than the finding's
    text.setdefault("unknown", "the name")
    text.setdefault("where", "line %s" % line)
    text.setdefault("renamed", "")
    text.setdefault("nothing", "Nothing to do.")
    text.setdefault("versions", " (version %s then, %s now)" % (p["old"], p["new"]) if "old" in p else "")
    p["message"] = message.format(**text)
    p["fix"] = p.get("says") or fix.format(**text)  # `says`: the fix as the ADR words it, for a case the catalogue's sentence does not fit
    return p


def _fixcmd():
    return CHECK + " --fix" + FOLDER


def _show(problems):
    """Findings as check shows them, for a command that is not check."""
    out = []
    for p in problems:
        out += ["  %s line %d: %s: %s" % (p["file"], p["line"], p["level"], p["message"]), "    Fix: " + p["fix"]]
    return out
