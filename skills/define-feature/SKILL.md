---
name: define-feature
description: Defines one feature in depth, with each job it does as a draft flow, its branches, and every open question each turn, each with a recommended answer. Use when the person names a feature to define, go through or question, asks for its flow or picture, or answers its questions. What a feature covers is ask-records.
---

First read [RULES.md](../../shared/RULES.md).

A reply starts at step 6.

"Picture": run `python3 <skill folder>/../../helper/ba.py bundle handover <the Feature's ID>`, reply with each `mermaid` block of the brief it wrote, unchanged, and end the turn.

## 1. Read

Run `python3 <skill folder>/../../helper/ba.py check --shape all`; read `work.md` and the feature's file in `records/`. A feature with no record gets a draft Feature, its `Intent` the person's words.

Done when: you hold the shapes, the Feature, its requirements and Flows.

## 2. Jobs

A job is one named person, in one situation, wanting one result, found in the Feature's `Intent` and requirements. Each job with no Flow gets a draft:

- `Trigger` is the situation, `Overview` the job in one sentence, `Source` its requirement's.
- Its steps are what a person or team does or receives, the first and last at least.
- Where a requirement says "if", "unless" or a limit, the step before is a decision: a `Go to` line with its `(when ...)` for each way.

A new branch goes into its job's Flow: a `Go to` in from the step it follows, and one back.

Done when: the `Flow` line names a Flow of two steps or more for every job.

## 3. Gaps

1. a Flow whose last step is no one's result
2. a decision's `Go to` with no condition
3. a condition with no Requirement stating its rule
4. a rule with no example on one side of its condition
5. nothing on how well it must work: read [shared/cards/probe-quality-needs.md](../../shared/cards/probe-quality-needs.md)

On "it depends" or a job passing between people, read [shared/cards/walk-a-process.md](../../shared/cards/walk-a-process.md). On two conditions on one step, read [shared/cards/untangle-the-rules.md](../../shared/cards/untangle-the-rules.md).

Write each gap as a Question: `About` the Flow or Requirement, `Working answer` your recommended answer, `Owner` the Work's business analyst. Ask every gap answerable now; hold one back only when its answer depends on an unanswered Question.

Done when: each gap is a Question with those lines, or held back.

## 4. Check

Run `python3 <skill folder>/../../helper/ba.py check --fix` and do each fix for the records.

Done when: none is left.

## 5. Reply

Reply with this, filled from the records.

```
**<feature name>**: <its intent>

**<flow name>**: <who> wants <what>, when <the trigger>
1. <step> (<who does it>)
2. <step>: when <condition>, <next step>; when <condition>, <next step>

**Rules found** <omit when none>
- <requirement name>: <statement>
  - To confirm: <an example you added>

Method: <titles of cards read; omit with none>

**Questions** <omit when none>
1. <question>
   Recommended: <its working answer>. "Yes" takes it.

These are drafts. Answer by number, or say "picture".
```

Done when: the reply is the filled template. End the turn.

## 6. Answers

On a reply to your questions, read [references/answers.md](references/answers.md) and do each of its steps.

Done when: each Question answered has `Answer` and `Answered by`, and every answer shows in a Flow or Requirement.

After "yes" to every question, or "stop", do step 7; else steps 3 to 5.

## 7. Stop asking

Do step 4. With all your Questions answered, set `Status: confirmed` on the Feature's Flows. Say `slice-requirements` makes the handover brief. End the turn.

Done when: the reply asks nothing.
