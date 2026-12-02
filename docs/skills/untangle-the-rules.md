# Untangle the rules

A method the assistant uses in [define-feature](define-feature.md). When it does, its reply has the line "Method: Untangle the rules".

## When the assistant reaches for it

When two conditions bear on the same step, or two rules give different answers for the same case.

## Why it works

People state rules one at a time, and each is clear by itself. The trouble is where two meet, and nobody has thought about every meeting.

The method makes that a matter of counting. Each condition is put as a question with a yes or no answer. Two conditions give four combinations, three give eight, and each combination is a case. Because the cases can be counted, none can be missed, and you know when you have finished: when the last one has an answer.

For each case it asks: "What happens here, and who decides?" Some cases turn out to have the same answer, and those are joined into one branch. Some the person says cannot happen; those are struck out, with their reason, so the next reader can see it was considered. And usually one case makes the person stop and say "we have never decided that". That case is what the method is for.

With four conditions or more the cases are too many to ask about, so it starts with the two that matter most.

## What it gives you

- One decision step, with a way out for each different answer and its condition.
- A requirement for each rule.
- An example for each case, which is what a tester will later check.
- A clear place to stop: every case has an answer, or is an open question naming who can give one.

## A worked example

The example is made up, and is the same on all six method pages: a public library that wants members to be able to reserve a book that is out on loan.

Priya, the branch librarian, has said two things: "A member who owes more than ten pounds in fines cannot reserve," and "You reserve a book when every copy is out."

Two conditions, as questions: does the member owe more than ten pounds? Is every copy out on loan?

Four cases:

1. Owes nothing much, every copy out. "They can reserve."
2. Owes more than ten pounds, every copy out. "Refused, and told what they owe."
3. Owes more than ten pounds, a copy is on the shelf. "Refused as well."
4. Owes nothing much, a copy is on the shelf. A pause. "At the desk they just take it. From home... we have never decided that."

Cases 2 and 3 have the same answer, so they are one branch: a member who owes more than ten pounds is refused, whatever the shelf holds. Case 1 is the second branch. Case 4 is an open question for Priya: can a member at home reserve a copy that is sitting on the shelf?

That question would otherwise have been found by a member, on the first day.
