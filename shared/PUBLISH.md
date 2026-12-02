# Sending a brief

The person asked to send a brief. That request is the yes: send without asking again. The helper's note is the only source of a place.

## 1. Prepare

Run `python3 <skill folder>/../../helper/ba.py bundle <face> --outbox`, with the face the step that sent you here gave.

Done when: it prints a note. A printout that begins "Fetch" asks for a house page: do what it says, then run this step again.

## 2. Read the note

Done when: you can name each page to find or create and each `Create`, `Before creating`, `Update`, `Get the page`, `Attach`, `Comments`, `Link` and `Check` line it holds, or that it holds none.

## 3. Hand over, when there is nothing to send to

With no line to do, or no Confluence or Jira tools in this session, give the person the copy and the note, and say where the note says the brief belongs. This is the end.

Done when: the reply names both files and that place.

## 4. Send

Do each line in the note's order, with the IDs, project, type, title and parent as written:

- Make no call that no line names.
- A line that names a file as the body: send the file's whole text, character for character, in the format the line names.
- An `Attach` line: attach the file as it is. A reply that hands back a command to run has not attached the file: run the command, as the line after it says.
- A line that says to save what you read to a file: write the body the reply holds to that file exactly as it came. Correct nothing, even if it looks wrong: a difference is what the check is for.

Done when: each call has succeeded and you hold each reply's ID or key, version and link. A failed call is told to the person, and nothing is recorded. A `Before creating` line that finds its title, or a `Stop` line, ends the sending: reply as the note's next-to-last line says, record nothing, and run the person's answer as the note says.

## 5. Record

Add each line the note says to add, where it says, filled in from the replies. Run `python3 <skill folder>/../../helper/ba.py check` and do each fix it states.

Done when: the check reports nothing on those lines.

## 6. Run again, when the note says to

A note with a "Then run this command again" line has not sent the brief yet. Run that command now, in this turn, and do steps 2 to 5 with the note it prints.

Done when: the last note you followed had no such line.

## 7. Check what arrived

Do the last note's `Check` line: read back what was sent, save it, and run the command it gives.

Done when: you hold what it prints, and have done what its first line says.

## 8. Tell the person

Say what went where: each page or item by its title, the place the note named, and its link. Give the note's `Diagram` line when it has one. Say the page is a copy: an edit made there by hand is replaced by the next sending. End with the lines the check's first line names, word for word, as that line says.

Done when: the reply holds a link for each thing sent and ends with those lines.
