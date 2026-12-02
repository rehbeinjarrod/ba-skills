# The helper

The nine skills share one small program, the helper, in `helper/ba.py`. The assistant runs it; you do not need to. This page is for whoever answers for the tool, or is asked to agree to a copy of it: it says everything the helper does.

**What it is.** One file of Python that uses only what comes with Python. There is nothing to install.

**What it touches.** It reads and writes plain text files in the folder your work is in, and reads the house you point it at. It makes no network connection. Anything that leaves your machine is sent by the assistant, or by you, from files the helper has prepared, and each operation below that prepares one says so.

**What it never does.** It does not write your records for you: the assistant and you do that, as ordinary edits. The two operations that change records, `check --fix` and `check --split`, write a backup first. It does not judge wording.

**Which release it is.** `python3 helper/ba.py --version` prints the release, and the list below, as the helper prints it, says the same. What changed in each release is in `CHANGELOG.md`, at the top of the plugin's folder. The first time `status` or `check` runs in a folder of work after an update, the helper says once which release it is and where that file is, without printing the entry, and writes a small file, `.ba-release`, in that folder so it does not say it again. A brief never names the release in its text; where a brief is sent to a page or a tracker item, the note the helper prints names a label for it, such as `ba-skills-0-4-0`.

## Every operation

The assistant runs each as `python3 helper/ba.py` followed by the operation. Run with no operation, the helper prints this same list.

<!-- operations: made from the table inside the helper, not edited by hand -->

| Operation | What it does |
|---|---|
| `ba status` | Say where the work stands, what to do next and who owes what. |
| `ba status --chasers` | Print a message to chase each person who owes an answer or a sign-off; nothing is sent. |
| `ba check` | Read the records and list each finding with its exact fix; nothing is changed. |
| `ba check --shape` | Print a filled-in example of a kind of record, to copy. |
| `ba check --fix` | Give an ID to each record that has none, after writing a backup. |
| `ba check --split` | Move each feature's own records into a file for that feature, after writing a backup. |
| `ba check --adopt` | Check a house before it is used: what it holds, what its templates cover and where its briefs go. |
| `ba bundle signoff` | Make the sign-off brief, for the approvers, from the records. |
| `ba bundle scope` | Make the Scope brief, for the business owner, from the records. |
| `ba bundle delivery` | Make the Delivery plan, the forecast as dates for each feature. |
| `ba bundle handover` | Make the handover brief for one feature, for the engineers. |
| `ba bundle summary` | Make the feature summary for one feature, from the house's own template for it. |
| `ba bundle landing` | Write made-up test content for each place a house sends briefs to, to prove the place before a real brief goes there. |
| `ba bundle --outbox` | With a brief: also write the copy to send, a picture of each diagram, and a note saying where each goes; nothing is sent. |
| `ba baseline` | List the baselines and what has changed since the latest. |
| `ba baseline <name>` | Freeze the records under a name, as the approved version. |

<!-- end of operations -->

The list is made from the table inside the helper that every operation is run from, so an operation that is not listed here cannot be run.

## Options that adjust an operation

These choose how an operation is done, and are not operations themselves.

- `--house <folder>`, on `check` and `bundle`: which house's words and templates to use.
- `--form <form>`, on `bundle`: which form of the sign-off brief to make.
- `--baseline <name>`, on `bundle`: make the brief from a frozen version, not from the working records.
- `--waive "<reason>"`, on `baseline <name>`: freeze although the records have findings, with the reason kept and shown on every brief made from that version.

Each of `status`, `check`, `bundle` and `baseline` takes the folder of the work as a last word, and prints its options and an example with `--help`.

## How it reports

- A finding on unfinished work is advice, not an error, and every finding states its fix.
- The helper exits with 0 whenever it ran, 2 when a command could not be run as asked, and 1 for a fault in the helper itself, which it says in one line.
