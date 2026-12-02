# BA skills

Nine skills for Claude Code and Cursor that do a business analyst's grunt work between the conversation and the build: they turn what was said into requirements, keep track of what is unanswered and who owes it, and make the documents each audience needs, in the form your organisation expects.

They stop where engineering starts. They carry goals, business rules, examples and quality needs. They do not choose how anything is built.

## The nine skills

Say what you want in your own words; the assistant picks the skill. There is a page for each, and [a chooser](docs/skills/README.md).

| Skill | Reach for it when you want to |
|---|---|
| [capture-requirements](docs/skills/capture-requirements.md) | turn notes, a transcript or a document into requirements, process steps and open questions |
| [scope-work](docs/skills/scope-work.md) | be asked the right questions to pin down what a piece of work is |
| [define-feature](docs/skills/define-feature.md) | work through one feature: who does what, and what happens when it goes another way |
| [slice-requirements](docs/skills/slice-requirements.md) | group requirements into features and give engineers a brief to start from |
| [prepare-signoff-brief](docs/skills/prepare-signoff-brief.md) | send something for approval, or record an approver's yes |
| [forecast-delivery](docs/skills/forecast-delivery.md) | say when it will be delivered, and show progress against that |
| [report-status](docs/skills/report-status.md) | see where the work stands, what is next and who you are waiting on, with messages to chase them |
| [ask-records](docs/skills/ask-records.md) | check what was agreed, with the record behind each statement |
| [adopt-house](docs/skills/adopt-house.md) | make briefs read like your organisation's own documents, and set where they are sent |

There is no setup step. The first thing you capture starts your records, in a file called `work.md` in the folder you are working in.

## Start here

[Install it, and do a first small job](docs/skills/getting-started.md) is one page to follow from top to bottom: installing in Cursor or Claude Code, with what you should see at each step; how to update and tell which release you have; what leaves your machine and what stays; and a first job from notes to a brief, with made-up material.

Three things from it, in short:

- Install the whole plugin and leave it whole. A skill is not installable alone, and a skill folder you remove comes back at an update, or gets in its way.
- Choose the model yourself. A tool that picks the model for you, to save cost, can hand a job to a small one, and some jobs are known to go wrong there.
- The plugin sends nothing by itself. What you type goes to the model your assistant uses, and a brief goes to Confluence or Jira only when you ask.

## What is coming, and known problems

[CHANGELOG.md](CHANGELOG.md) says what changed in each release. Its top entry also lists the changes made that no release holds yet, each as you will see it, the problems known, with which jobs can go wrong on a small model and what to do, and what was decided against.

The list is as old as the copy you are reading. To see which release that is, run `python3 helper/ba.py --version` from the plugin's folder; [the page to start from](docs/skills/getting-started.md) says where that folder is. Do not ask the assistant: it can give a number that is not yours.

## What is in this repository

- `skills/`: the nine skills.
- `helper/`: the one helper the skills run, with the default house (words and templates) beside it.
- `shared/`: the rules, the Confluence note and the method cards every skill reads.
- `docs/skills/`: the pages for people: the one to start from, one for each skill, one for the helper, and one for each of the six methods of questioning the assistant names as it uses them.
- `.claude-plugin/` and `.cursor-plugin/`: what lets each tool install the plugin.
- `FEEDBACK.md`: what a useful report of a problem says, and what must never be in one.
- `CHANGELOG.md`: what changed in each release, and at its top what is coming and the problems known.
- `MANIFEST.sha256`: a list of every file in the release with its checksum.

Every file here is built from a private workshop and replaced whole at each release, so changes are not made here. Before you report a problem, read [what a useful report says](FEEDBACK.md), and what must never be in one.

## Licence

Apache License 2.0. See [LICENSE](LICENSE).
