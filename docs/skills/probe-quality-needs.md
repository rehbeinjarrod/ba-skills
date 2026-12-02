# Probe quality needs

A method the assistant uses in [define-feature](define-feature.md). When it does, its reply has the line "Method: Probe quality needs".

## When the assistant reaches for it

When a feature has requirements for what it does and none for how well it must do it. The second kind is often called a non-functional requirement: how fast, how many, how private, for how long.

## Why it works

Asked what they need, people describe what a thing does. How well it must do it goes unsaid, because to them it is obvious, and it is found out late, when changing it costs most.

"Does it need to be fast?" does not help: everyone says yes. So the method asks five fixed questions about two steps of the process, the one that happens most often and the last one:

- how long it may take
- how many happen on the busiest day
- what people do when it cannot be done
- who must not see it
- how long its result is kept

Five questions cover the usual kinds, and asking them one at a time, about one step, makes each answerable. A number in the answer is what makes it a requirement: "within an hour" can be tested, "quickly" cannot. For a word like "fast" or "always" the assistant suggests a number from what the records already say and asks whether it is right.

"It does not matter" is a real answer, and it is taken. Not every feature needs every kind.

## What it gives you

- Requirements that say how well, each with what is measured and the figure it must meet. An answer with no number in it is kept in the person's words.
- An open question for each number somebody has to go and find.
- A clear place to stop: all five asked once, or three in a row that did not matter.

## A worked example

The example is made up, and is the same on all six method pages: a public library that wants members to be able to reserve a book that is out on loan.

The feature "Ready notices" tells a member their reserved book is back. Its most frequent step, and its last, is sending the notice.

- How long may it take? Priya, the branch librarian: "Quickly." The records say the hold shelf is cleared every hour, so: within an hour of the book going on the hold shelf? "Yes."
- How many on the busiest day? "The first Monday after the school holidays. I would have to look it up." An open question for Priya.
- What do staff do when a notice cannot be sent? "Ring the member, the way we do now."
- Who must not see it? "Nobody else should learn what a member is reading. The notice should not name the book on the outside."
- How long is it kept? "It does not matter." Taken as the answer.

That leaves one requirement with a figure in it (a notice within an hour of the book reaching the hold shelf), two answers kept in Priya's words, one number still to come, and one thing that did not matter.
