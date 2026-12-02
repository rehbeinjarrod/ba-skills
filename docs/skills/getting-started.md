# Install it, and do a first small job

The BA skills are nine skills for an AI assistant, in Cursor or Claude Code. They turn what was said in a meeting into requirements, keep track of what is unanswered, and make the documents each reader needs.

This page takes you from nothing to a first brief. Do the steps in order. Each step ends with what you should see when it worked. Each grey block is something to type or paste, exactly as shown.

## 1. What you need

- Cursor or Claude Code, signed in.
- Python 3, a free program the skills use for counting and checking. To see whether you have it, open a terminal (the window where you type commands; in Cursor, the menu Terminal, then New Terminal) and type:

```
python3 --version
```

You should see `Python 3` and a number. If you see an error, install Python 3 from python.org and try again.

## 2. Install in Cursor

You install it yourself, and you update it yourself (step 5). Cursor loads any plugin it finds in a folder called `.cursor/plugins/local` inside your home folder.

1. Put a copy of the release in that folder, under the name `jarrodrehbein`. In a terminal:

```
git clone https://github.com/rehbeinjarrod/ba-skills ~/.cursor/plugins/local/jarrodrehbein
```

`git` is the program that copies a repository, a folder of files kept with its history. You do not need it. There are two other ways:

- **A ZIP file.** Download the repository from that address as a ZIP file, or use the ZIP file you were handed, and unzip it.
- **A folder you were handed.** Use it as it is.

Either way, make the folder `.cursor/plugins/local` inside your home folder if it is not there, copy the plugin's folder into it, and rename the copy `jarrodrehbein`. If your organisation gave you its own copy, use that copy in place of the public address.

You should see a folder `jarrodrehbein` there, and directly inside it `README.md`, `helper`, `skills` and `shared`. The `helper` folder holds `ba.py` beside two folders, `ba_parts` and `house`. The helper needs all three, so copy the whole plugin folder and never `ba.py` alone.

2. Check the copy. In the terminal:

```
cd ~/.cursor/plugins/local/jarrodrehbein
```

```
python3 helper/ba.py --version
```

You should see one line that starts `ba-skills ` and then the number of the release, such as `ba-skills 0.4.0`. Then type:

```
python3 helper/ba.py
```

You should see a first line "ba, the BA skills helper. Every operation it has, each run as: python3 helper/ba.py <operation>", then the release again, then a list of 16 operations, one sentence each. The helper is the small program the skills run. If both commands answer, the copy is whole. If the first says a file is missing, a part of the `helper` folder did not come across: copy the plugin's folder again.

3. Restart Cursor.

4. Choose the model yourself. In the chat panel, open the model picker (the menu that names the model). If it says Auto, Cursor is choosing the model for you, and to save cost it can hand a job to a small model. Pick a larger model by name in its place. Some jobs are known to go wrong on a small model: they are listed, with what you would see, under "Known problems" at the top of [the changelog](../../CHANGELOG.md).

You should see the name of the model you picked in the picker, and not Auto.

Do not ask the assistant which release you have. It can answer from the wrong place and give a number that is not yours. The release is the line the helper printed in step 2, and running that command again is how you find it later.

Three things to know in Cursor:

- A skill you start by typing `/` and its name applies to one message. For a job that takes several turns, use a custom mode (Alt+Enter; Option+Enter on a Mac), so the same skill carries on.
- If your organisation manages Cursor, loading a plugin from a folder may be switched off. Ask whoever manages it to allow local plugins, or to add the plugin for the team.
- Cursor can also import a plugin from a repository: Customize, then "From GitHub Repository". The build has not tried that route.

### Try it in Cursor, by hand

Nothing has been run inside Cursor by the people who build the plugin, so a try by a person is how it is known to work. These steps take about fifteen minutes after step 4. Use the made-up library notes, not real ones, so that whatever you write down can be shared.

1. Open Customize in the sidebar, then Skills. You should see the nine skills listed on [the chooser](README.md).
2. Open a new chat and type `Which BA skills do you have?` You should see the nine skills named.
3. In a terminal, run `python3 helper/ba.py --version` from your copy's folder, as in step 2. You should see the same line as then. Write it down: it is the release you are trying.
4. Do steps 1 to 3 of [A first small job](#7-a-first-small-job). You should see a draft, then, after `confirm`, a `work.md` whose records say `- Status: confirmed`.
5. In the same chat, ask `Where does this work stand?` You should see what is confirmed, the questions still open with Priya, the librarian in the made-up notes, and what to do next. Nothing is sent anywhere.
6. If a step does not go as written, write down which step it was, what you typed, what came back in your own words, and the release line from step 3. [Reporting a problem](../../FEEDBACK.md) says what a useful report holds. A way you found round the problem is part of the report, not a fix: say what you did.

## 3. Install in Claude Code

In a Claude Code session, type these two lines, one at a time:

```
/plugin marketplace add rehbeinjarrod/ba-skills
```

```
/plugin install jarrodrehbein@ba-skills
```

If you were given a copy as a folder, give the folder's full path in place of `rehbeinjarrod/ba-skills`.

Then start a new session and type `/plugin`. You should see `jarrodrehbein` under the installed plugins. Ask "Which BA skills do you have?": you should see the nine skills named. If your session's model is chosen for you, choose a larger one yourself with `/model`, for the reason in step 2.

To see which release you have, ask the helper, not the assistant: the assistant can answer from the wrong place and give a number that is not yours. Claude Code keeps an installed plugin inside your home folder, under `.claude/plugins/cache`, in a folder named for the release. In a terminal:

```
ls ~/.claude/plugins/cache/ba-skills/jarrodrehbein
```

You should see a folder named with a number, such as `0.4.0`. If there are several, an earlier install left the others behind: use the highest number. Then, with that name in place of `0.4.0`:

```
python3 ~/.claude/plugins/cache/ba-skills/jarrodrehbein/0.4.0/helper/ba.py --version
```

You should see one line that starts `ba-skills `, as in step 2. That line is your release. If the folder is not there, your copy of Claude Code keeps plugins somewhere else: search your home folder for a folder called `jarrodrehbein` that holds `helper`, and run the same command there.

## 4. Install all of it, and leave it whole

Install the whole plugin. A skill cannot be installed alone: every skill uses the one helper and the one set of shared rules.

Do not remove the folders of skills you do not want. An update puts them back, or stops because your copy has changed, and what is left can still point the assistant at a skill that is no longer there. A skill you never ask for does nothing and costs you nothing.

## 5. Update, and see what changed

In Cursor, from a terminal:

```
cd ~/.cursor/plugins/local/jarrodrehbein
```

```
git pull
```

Then restart Cursor. If your copy came from a ZIP file or a folder you were handed, `git pull` does not work on it: delete the folder `jarrodrehbein` and do step 2 again with a new download or a new copy. Your work is not in that folder, so nothing of yours is lost.

In Claude Code:

```
/plugin marketplace update ba-skills
```

```
/plugin update jarrodrehbein@ba-skills
```

To see which release you now have, run the helper's `--version` command again: in Cursor as in step 2, in Claude Code as in step 3. You should see a higher number than before. Do not ask the assistant; it can give a number that is not yours.

To see what changed, read the top of [the changelog](../../CHANGELOG.md). The first time you ask where your work stands after an update, the helper also says, once, which release it is and where that file is.

Nothing tells you a new release is out. Look at the repository when you want to know.

### One way an organisation may do it

Some organisations do not let people install from a public address. One way such an organisation may handle it: someone copies the public release, runs the organisation's dependency and security scans on it and fixes what they find, and proposes the result to an internal repository. From there it is pushed to people's machines, and updates arrive without anyone acting. If that is how yours works, you do not do steps 2, 3 or 5; ask whoever looks after the internal copy which release it holds.

## 6. What leaves your machine, and what stays

**The plugin sends nothing by itself.** It is text files and the one helper. The helper reads and writes files on your machine and connects to nothing: no report, no usage count, nothing to the people who build it.

**What stays on your machine**, in the folder you are working in:

- `work.md`: the records, meaning every requirement, question and process step. A large job also has a folder `records/`.
- `faces/`: each brief, as a file.
- `outbox/`: the copy of a brief prepared for sending, with a note saying where it goes.
- `backup/` and `baselines/`: copies made before a repair, and the versions you froze for sign-off.
- `.ba-release`: a small file that remembers which release last told you what changed.
- If the helper itself fails, it writes the detail of its own fault to a file in your machine's temporary folder and says where.

**What goes to the model.** The assistant is run by Cursor or Claude Code, and it works by sending text to an AI model on the internet. Everything you type or paste, and every file the assistant reads while helping you, goes there: your notes, a transcript, `work.md`, a brief. So does whatever the assistant fetches from Confluence or Jira: a page, a tracker item, a comment. This is true of the assistant with or without this plugin. Who receives the text, and how long they keep it, is set by the agreement you or your organisation has with the company that provides the assistant, not by the plugin.

**What goes to Confluence or Jira.** Only what you ask for, through connections you or your organisation have set up in your session:

- When you ask the assistant to send a brief, it sends that brief to the place your house names. A house is your organisation's words, layout and destinations, set with [adopt-house](adopt-house.md). With no connection, nothing is sent and the brief stays in `outbox/` for you to place by hand.
- Sending can do more than write one page. Depending on the brief and your house, it can make a page or change one it made before, make tracker items for a feature and link them, attach a file to an item, and add a label that names the release of these skills. The assistant tells you what it sent and where.
- If you choose to keep your records or your house on a Confluence page, the assistant fetches that page and saves to it as the records change.

**Before you give it a transcript with people's names in it**, ask your own organisation three questions:

1. Am I allowed to put meeting transcripts with names into this AI tool?
2. Where does the text go and how long is it kept?
3. Must I remove names first?

## 7. A first small job

The material here is made up: a public library that wants members to be able to reserve a book that is out on loan. Use it as it is the first time. It takes about ten minutes and three messages.

1. Make a new, empty folder for the job, called `library-reservations`, and open it: in Cursor, File, then Open Folder; in Claude Code, start the session in that folder. You should see an empty folder.

Do not make it inside a folder that already holds a `work.md`, or inside any folder within one. The helper looks upward for a `work.md`, so a job started there joins that work and these library notes would be written into it. Make the folder somewhere else, such as directly inside your Documents folder.

2. Open a new chat and paste this, all of it:

```
Here are my notes. Capture them.

Notes, meeting with Priya Nair (branch librarian, Marlow Street Library), Thursday 12 Nov

- Priya wants members to be able to reserve a book that is out on loan. Today they fill in a paper slip at the desk.
- About 30 slips a week. Slips get lost, and members come in to ask if their book is back yet.
- A member who has reserved a book must be told when it is ready to collect. Priya: "They should not have to come in to find out."
- The book is held for 5 days once it is back. After that it goes to the next person waiting, or back on the shelf.
- Example she gave: book comes back Monday, member is told Monday, not collected by Saturday, so it goes to the next member.
- A member can have 3 reservations at a time. Priya called that a should, not a must.
- Sam on the desk puts returned books aside when someone is waiting. That stays as it is.
- How is the member told: text message or email? Priya did not know which the members would want. She will ask at the next members' evening.
- Priya approves this herself. Only the desk team is involved.
- She wants it in place before the summer reading scheme starts.
```

The assistant may ask leave to run a command or write a file. Say yes: it is running the helper and writing in your folder.

You should see a draft, in that one reply: what was captured, each requirement close to Priya's own words; the assumptions made; a size, Small; and questions for Priya, such as whether members are told by text message or email. It ends by asking you to confirm. In your folder there is now a file `work.md`, and each record in it has the line `- Status: draft`.

This was run three times for this page, on a small model. Each time the records held five or six requirements and two to five questions. In one of the three the steps of holding a returned book were also written down as a process.

3. Reply:

```
confirm
```

You should see a reply that says the records are confirmed and lists what is still open with Priya. In `work.md` the records now say `- Status: confirmed`. The questions stay open: nobody has answered them. There is also a folder `backup/`, a copy the helper made before it tidied the file.

4. Ask for the brief. The form named here is a table that groups the requirements by priority: must, should, could and won't.

```
I need something to send the approvers for sign-off. Use the MoSCoW table form.
```

You should see a reply that names the file `faces/signoff.md` and says what is still open. Open that file. It is the brief for Priya, under these headings: What you are asked to approve, What changes for whom, Stakeholders, Open Questions, Assumptions, Out of scope, Requirements, What waiting costs, Approval and Trace. If a process was captured there is also How it works. Most requirements show no priority, because the notes gave one only for the limit of three reservations.

That is a whole small job: notes in, a brief out, and a record of what is still open. Nothing was sent anywhere. Your wording will differ from run to run; the files and what they hold should not.

If a reply looks like the assistant answering on its own, with no draft and no `work.md`, name the skill: "Use the capture-requirements skill on these notes."

## 8. Where to go next

- [Which skill do I reach for?](README.md): the nine skills, one page each, and how to tell each is working.
- The six methods of questioning the assistant names as it uses them, on the same page, each with this library as its worked example.
- [Known problems and what is coming](../../CHANGELOG.md): the top entry of the changelog.
- [Reporting a problem](../../FEEDBACK.md): what a useful report says, and what must never be in one.
