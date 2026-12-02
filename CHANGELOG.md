# Changelog

Each release has a number of three parts. While the plugin is being piloted the first part is 0. The middle part goes up when a skill, or a brief it makes, gains or changes something a person would notice. The last part goes up for a fix that changes nothing a person has to learn.

The top entry is also where to look for what is coming. Each change is written here when it is made, so until a release holds them the list stands under "Not yet released"; at the release that heading becomes the release's number. Under it are the problems known at the time and what was decided against. This file travels inside every copy of the plugin, so it is as old as the copy you are reading: to see which release that is, run `python3 helper/ba.py --version`.

## 0.5.0

- **The page on installing has a short way to try it in Cursor by hand**, with what you should see at each step and what to write down if one does not go as written; it also says the helper needs its whole folder, not `ba.py` alone.
- **A page title already used in the space stops the sending.** Nothing is made; you are told where that page is and asked whether to update it or which name to send under. The assistant never picks a name, and a page sent again keeps its own title. You can also give a page a name of your own the first time it is sent.
- **A brief's diagrams arrive as pictures.** Each process map and timeline is drawn as a picture file beside the copy. On a page it shows above the diagram's source, and sending again puts it there again; on a tracker item it is attached. If your tools cannot attach a file, the page is sent as before and you are given the pictures.
- **After sending, you are told whether the brief arrived as prepared.** The page or item is read back as text and compared with what was sent; anything that differs is named, with what to do. You are told in one short line; the read cannot show a picture, and the note about diagrams says so.
- **Sending a page again needs no long read of it.** The assistant reads the page as text, as small as the brief, instead of a copy three times its size, so a small model can carry it. A page with an approver's comment on it is read once in full, to keep the comment on its words.
- **An approver's comment on a sentence stays on it when the brief is sent again.** If the sentence has changed, or its words stand in more than one place in the brief or run across bold text or a link, you are told which comment could not be put back and why; it is still listed on the page.
- **A macro put on a page by hand stops the next sending**, and you are told what it is. A picture put on a page by hand is taken off by the next sending; it stays among the page's attachments and in its history.

- **The helper is now a few files in `helper/` rather than one.** The command is the same; copy the plugin's whole folder, never `ba.py` alone.
- **Checking a house says what "Sign-off brief: not set" means.** It is not set in the house, a piece of work may name its own parent page, and `status` shows it.
- **Older work is kept up one step at a time.** When you ask where the work stands, the reply offers at most one piece of upkeep, first a glossary of the business's words when the work has none, then, once it has one, filing a long `work.md` by feature; say "yes" and it is done with you, and an approval already recorded still stands.
- **A line that sets where a brief goes beneath other pages is no longer ignored in silence when it is in the wrong place.** Checking a house says which section it belongs under, and the note at the top of the shipped file says the same.
- **A piece of work now says which format it is in.** New work starts with a `Format` line on the Work; for work made on an earlier release, `check` says in one line which line to add and where, and reads it as before: an approval already recorded still stands, and nothing is changed for you. Work made by a later release than your copy is read but not changed, and no brief is made from it: you are told to update the plugin.
- **The page on reporting a problem no longer names an issue on the public repository as a route.** It says what a useful report holds, and to tell whoever looks after your organisation's copy if you use the plugin at work.
- **The handover brief is smaller.** It no longer has a "Who is involved" section or a "Not yours to decide" section: how to ask is said once, in the opening paragraph, and "Seen in the present system" tells engineers to copy nothing from it and to ask first where they would have to rely on something it does that the requirements do not cover.
- **You can tell which release you have.** The helper says which release it is (`python3 helper/ba.py --version`), and so does the list it prints of everything it does.
- **That something changed is told once.** The first time you ask where the work stands, or have the records checked, after an update, the helper says which release it is and where this file is, once for each folder of work. It does not print the entry. To remember it has told you, the helper keeps a small file, `.ba-release`, in that folder.
- **A brief that is sent is labelled with the release that made it**, where the page or tracker item can take a label, as `ba-skills-0-5-0`. The release is never in the text of a brief.
- **What is coming and what is known to go wrong are in this file**, at its top, and the front page says so.
- **The assistant names the method it is using, and each method has a page.** When scoping a piece of work or defining a feature, a reply that used one of the six methods of questioning has a line that starts "Method:". The pages are in `docs/skills/`, listed on its first page: when the assistant reaches for the method, why it works, what it gives you, and a worked example.
- **There is one page to start from**, `docs/skills/getting-started.md`, and the front page leads to it: installing in Cursor and in Claude Code with what you should see at each step, how to update and see what changed, what leaves your machine and what stays, three questions to ask your organisation before giving the assistant a transcript with names in it, and a first small job from notes to a brief, with made-up material.
- **A Delivery plan's timeline is labelled truthfully**: the dates are in the table above it. A plan made before this is reported as behind until you ask for it again.
- **The note for sending a brief again says what happens when something has been placed on the page by hand**, and what to do.
- **Where you set up, the page tells you to choose the model yourself**, and why: a tool that chooses it for you can hand a job to a small model.
- **The advice to remove the folders of skills you do not want is withdrawn.** Install the whole plugin and leave it whole: an update puts a removed folder back, or stops on it.
- **What a useful report of a problem says is on a page**, `FEEDBACK.md`: which release, what you were trying to do, what the tool did and what you expected, and nothing from a workplace.

### Known problems

Each was measured by the build, with made-up material. Where a figure is given, it is the number of runs that went right, and it is named as unsteady (2 or 3 runs of 5) or failing (0 or 1 of 5); a trial that went right in 4 of 5 or more is not listed.

On a small model. The tests were run on the smallest current model. If your tool chooses the model for you, to save cost, it can hand a job to a small one. For the jobs below, choose a larger model yourself. A larger model was not measured on each of these jobs; on a whole large job it made none of the slips measured there.

- **Asking what the records say** (the ask-records trial: every question of the set right in 0 runs of 5; failing). A question about how something is built can be answered without the skill, so the answer does not say plainly what no record holds; in one run a question was written into the records, which asking should never do. Ask which record a statement comes from, and look at `work.md` if a reply says it recorded something.
- **Pasting an engineer's question with nothing else** (the engineer's-question trial: recorded in the first turn in 0 runs of 5; failing). The assistant offers to record it and does so when you say yes. Say "record this question" with the paste.
- **Correcting a word your house uses** (the adopt-house correction trial: 0 runs of 5; failing). Told that a word should read differently, the assistant changes it in the word list and may also reword sentences in your templates that used it. Look at what it says it changed, and say to change the word list only.
- **Naming the method when scoping** (the method trial for scoping: 1 run of 5; failing). The assistant may read a method and leave it out of the "Method:" line. The questions and the records are not affected.
- **Sending again over a page with an approver's comment** (the comment scenario: 1 run of 3; failing. The comment was kept on its sentence in every run that sent). The assistant may stop and ask whether to go on, though asking to send is the yes: say yes. When a commented sentence has changed, or its words stand in more than one place, the helper names the comment that could not be put back, and the assistant may put that in its own words or leave it out. After sending again over a page with comments, look at the page's comments.
- **Linking tracker items** (the scenario that sends to a tracker which links items: 1 run of 3; failing). The assistant may say it has no way to link the items and leave them unlinked; it tells you so. Ask it to link them, or link them yourself.
- **The helper's words given in the assistant's own** (a macro stopping a sending, and a title already used with a name given: each 2 runs of 3; unsteady). Where the helper gives the sentence for you word for word, the assistant may reword it or add a line. Nothing is sent that should not be; the choices are the two the helper gives, whatever the reply adds.
- **Freezing the records for sign-off** (the baseline trial: 3 runs of 5; unsteady. The upkeep scenario, which asks for the same thing in the middle of a longer job: 0 runs of 3). Asked to send a brief for sign-off, the assistant may make the brief without freezing the records as a version first. An approval is then recorded against records that can still change, and a later change is not shown as "Changed since approval". Before you send a brief for sign-off, look at its "Version" row: it should name a version, such as v1, and not only a records version. If it does not, say "freeze this as a version" and make the brief again.
- **Scoping through to the Scope brief** (the scope trial to the brief: 2 runs of 5; unsteady. The first turn alone: 4 of 5). A question shown in a reply may not be kept in the records, or your yes may confirm nothing. Ask "which questions are open?" before you ask for the brief.
- **Drafting a house from your documents** (the adopt-house trial, first turn: 3 runs of 5; unsteady). The reply may give the house file's whole path where it should say `house.md`, and may take fewer of the labels your forms show. Read the draft against one of your forms.
- **Saying what a system does today** (the Observed trial: 3 runs of 5; unsteady). After you say whether a behaviour is intended or a fault, the verdict may be recorded against the wrong record, or a requirement written where none was meant. Look at what was recorded after you reply, and say what is missing.
- **One handover brief asked for by name** (the single-brief trial: 3 runs of 5; unsteady). The reply may come in the assistant's own layout, without the "Handover briefs" heading. The brief itself is right.

Not measured as a trial, and known:

- **Who a question is put to.** When defining a feature the assistant names the business analyst as the `Owner` of each question it raises; everywhere else `Owner` means whoever can answer. If someone else is to answer, change the `Owner` line.
- **A picture put on a page by hand** is taken off the page when the brief is sent again; it stays among the page's attachments and in its history. A macro put on by hand stops the sending, and a picture attached for that sending may be left among the attachments, not placed.
- **The check after sending reads the page's text.** It cannot show that a picture is on the page.
- **A macro put on a page by hand stops the sending only if the assistant passes on correctly what the page holds.** If it does not, the sending replaces the macro; the page's history keeps what a sending replaced.
- **A house whose briefs carry a logo by its address** was tried on a real site only with a logo put on a page by hand. A page read back as text never shows a logo, so the check after sending does not look for it.

On any model:

- **Installing in Cursor has not been tried by the build.** The steps on the page to start from are from Cursor's own documentation. If one does not match what you see, that is a problem worth reporting.
- **A brief that is sent is labelled with its release only if your session's tools can add a label.** This has not been tried on a small model. Sending again takes off the label of an earlier release where your tools can; on a Confluence page the tools seen so far can add a label and can neither list nor take one off, so the assistant asks you to take off any other label beginning `ba-skills-`, and the page keeps both until you do.

### Decided against

- **The plugin sends nothing about your work to the people who build it**, and has no way to report a problem for you. What you do with it stays where you are.
- **A line in a brief saying which release made it.** A brief is for its readers; the release is a label where the brief is sent.

## 0.4.0

From a large job done with 0.3.0: about 23 requirements, 30 constraints and 12 features.

- **Features can be cut one at a time.** A requirement not yet in a feature is counted, not reported: `status` says how many are in a feature, hold for the whole work, are deliberately in none, or are not yet in one. Nothing asks you to put the rest of the project into the first feature, and freezing a baseline no longer waits for it.
- **A handover brief holds what belongs to its feature.** A requirement that bears on every feature says `- Feature: all`: each brief names it, by category, and gives the link where it is stated in full, once the sign-off brief or the Scope brief has been sent. A question or an assumption recorded against the whole work stays in those briefs and is no longer repeated in every feature's. To put a question in a feature's brief, say what it is about. A feature is called too large only for its own requirements, examples and flow.
- **A requirement can be held back from a feature.** Say which, and why. The record keeps your reason in your words with your name (asked once, then kept with the people on the Work); `status` counts it; the feature's brief lists it under "Not in this Feature". Delete the two lines and it is back.
- **A priority you give is kept and shown.** The draft that capture shows carries each requirement's priority, `check` lists it, and says which requirements have none when others do. Something asked for that will not be delivered is a requirement of its own, with priority won't and who decided.
- **A house may have a feature summary.** It is a second document, your own thin template, for the business going into build; the handover brief stays the engineers'. Give the template to `adopt-house` and say what it is for. It is then made beside each handover brief and attached to the feature's tracker item as a file; when the session cannot attach, you are given the file and told which item it belongs on. A house with no such template gets the handover brief alone. A section of the summary with nothing to show keeps its heading and says "None recorded".
- **The tool says whose template it used**, and names any template file in your house that no brief reads, with the name to give it.
- **A long `work.md` can be filed by feature.** `status` says when it has grown past 40 records and gives the command: `check --split` moves each feature's own records to `records/<Feature ID>.md`, unchanged, after a backup. `work.md` keeps the work itself, what holds for all of it, and what is not yet in a feature. No record changes, and briefs and approvals are not disturbed: the records version no longer depends on which file a record is in or what order records are written in. This is for a Work kept in a folder; one kept on a page stays in one file.
- A copy for sending that was made before its passages were written now says so, and how to make it again.

A workspace made with 0.3.0 reads unchanged, with one thing to know: if its `work.md` is not in the order of its IDs, its records version is now a different figure. Nothing changed in the records, and a brief or an approval that cites the old figure still stands; `check` says so once. Two things differ when its briefs are made again: questions and assumptions about the whole work are no longer in a feature's handover brief, and a requirement that named no feature is no longer a finding.

## 0.3.0

- A skill that questions in rounds now asks every question it can ask at that point, each with its recommended answer, instead of three a turn: `scope-work`, `define-feature`, and the questions that come with the first draft in `capture-requirements`. A question waits only when its answer depends on another not yet answered. You may answer some, all or none; an unanswered question stays open.

## 0.2.0

The first release after the pilot's first jobs.

- Install the whole plugin. Nothing is copied into a skill any more: the helper, the house's default words and templates, and the shared rules and method cards are each in the release once. To limit the plugin, remove the skill folders you do not want. A skill is not installable alone.
- A house now tailors the two diagrams it can draw by their own settings in `brand.md`: `Process map style` and `Timeline style` (the Gantt chart in the Delivery plan). Each applies only to its own diagram. The one `Diagram style` line is gone; a house that still carries it is told by `check --adopt` which line to rename or remove.
- The plugin is now named `jarrodrehbein`, so a skill is called as `jarrodrehbein:capture-requirements` where it was `ba:capture-requirements`. Install it as `jarrodrehbein@ba-skills`; if you installed `ba@ba-skills`, uninstall that one first.
- The helper says plainly, and does not run, when it is started from inside the plugin's own folders, and tells you to run it from the folder your work is in.

## 0.1.0

The first release, for a pilot.

- Nine skills: `capture-requirements`, `scope-work`, `define-feature`, `slice-requirements`, `prepare-signoff-brief`, `forecast-delivery`, `report-status`, `ask-records` and `adopt-house`.
- Four briefs made from the records: the Scope brief, the Sign-off brief (as a priority table or a process map), a Handover brief for each feature, and the Delivery plan.
- A page for people about each skill, and a chooser.
- Installs in Claude Code and in Cursor from this repository.
