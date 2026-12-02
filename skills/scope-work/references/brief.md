# The Scope brief

1. Unless it is there, add the Question "Does <sponsor> agree the scope of this work?", its `Owner` the sponsor. Done when: `work.md` holds it.
2. Run `python3 <skill folder>/../../helper/ba.py bundle scope`. Done when: it wrote `faces/scope.md`.
3. Read `faces/scope.md` to the end. Put your passage in place of each slot, its quoted lines included. Done when: no line starts `> {slot:`.
4. Run `python3 <skill folder>/../../helper/ba.py check` and do each fix. Done when: it reports nothing under `faces/scope.md`.
5. Reply with your passages, the file, what is still open and who is to agree it.
