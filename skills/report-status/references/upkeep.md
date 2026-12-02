# Upkeep

Do the one part for the line you gave. The helper is `python3 <skill folder>/../../helper/ba.py`, as in the skill.

## No glossary

1. Run the helper's `check` and keep its `Summary:` line. Read `work.md` and any file in `records/`. List the words the records use in this business's own sense: its roles, the things it handles, its terms. Done when: each word is listed as the records spell it.
2. Add a `### Glossary` section at the end of the Work record, above `### Approvals` when there is one, with one `- <word>: <what the business means by it>` line each, the meaning taken from the records' own wording. Done when: every listed word has its line.
3. Run `check`. Done when: it reports no more findings than in step 1.
4. Reply with the glossary as written, and ask what to change. Done when: the reply holds every line.

## A long work.md

1. Run the helper's `check --split`. Done when: it prints a `Records version:` line.
2. Run `check`. Reply with the files it wrote and the lines `work.md` had and has, from the printout of step 1. Done when: the reply names each file.
