# Walk a process

A method the assistant uses in [define-feature](define-feature.md), and in [capture-requirements](capture-requirements.md) when you are there to be asked. In define-feature its reply has the line "Method: Walk a process".

## When the assistant reaches for it

When a job runs through more than one person or step, or when the answer to a question is "it depends".

## Why it works

Ask someone how a thing is done and they describe an ordinary day. The other days are where most requirements are, and people do not leave them out on purpose: nobody remembers an exception until they are standing at the step where it happens.

So the method puts them at each step in turn. It asks what starts the job, what happens first, who does it and what they pass on. At every step it asks the question that brings the other days out: "Does this always go the same way?" Each "unless" or "if" in the answer is a branch, and the condition they said is written on it.

It follows one branch to its end before starting the next. Without that, three half-finished branches are open at once and both of you are lost.

It ends by asking what the last person holds when it is over, because a process that leaves nobody with a result is not finished.

## What it gives you

- One process (the records call it a Flow): what starts it, the steps in order, who does each, and each branch with its condition.
- A requirement for each rule that decides a branch.
- A clear place to stop: every branch reaches an end. Where the person cannot say what happens next, that is recorded as an open question, not guessed.

## A worked example

The example is made up, and is the same on all six method pages: a public library that wants members to be able to reserve a book that is out on loan.

"What happens when a reserved book comes back?" Tom, on the front desk: "It depends."

- What starts it? "Someone returns a book that has a reservation on it."
- What happens first, and who does it? "I scan it. The screen says it is reserved. I put a slip in it and put it on the hold shelf."
- Does that always go the same way? "Unless the member belongs to another branch. Then it goes in the van crate."

One branch to its end first. The van crate: "The van comes on Tuesdays and Fridays. Their desk puts it on their hold shelf." And then? "Same as here: the member is told, and collects it."

Back to the other branch. The member is told. Always the same way? "Unless they do not collect it in seven days. Then it goes to the next person waiting, or back on the shelf."

What does the last person hold? "The member has the book, on loan."

Two rules decided branches, so two requirements are drafted: a book reserved at another branch is sent there, and a book not collected in seven days is released.

Tom did not know what happens if the van misses a day. That is an open question for Priya, the branch librarian.
