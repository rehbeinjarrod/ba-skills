# Ladder to the need

A method the assistant uses in [scope-work](scope-work.md) and [define-feature](define-feature.md). When it does, its reply has the line "Method: Ladder to the need".

## When the assistant reaches for it

When someone names a thing to build and not what a person needs: a screen, a system, a fix. "We need an app" is the usual form.

## Why it works

A solution is one answer to a need, and it is the answer people say first because it is easy to picture. If you write it down as the requirement, two things go wrong: nobody can tell whether the work succeeded, because an app can be delivered and the problem remain; and the engineers lose every other way of meeting the need, some of them cheaper.

The method climbs from the thing to the result one rung at a time, by asking the same question of each answer: "What would that let them do that they cannot do today?" Three rungs is nearly always enough. More than that and the answers stop being about a person: "so the X is better", which is true of everything, or "because the manager or the regulator said to".

Then it tests what it found: "If that happened another way, would it do?" A yes shows the solution was only one way. A no shows the solution really is required, and the useful question becomes who requires it.

## What it gives you

- One requirement stated as a need: a result for a named kind of person, with no solution in it.
- The solution kept, in the speaker's words, as a note for the engineers ("left to engineering"), so nothing they said is lost.
- A clear place to stop: when the statement makes sense without the solution, or when the person says the solution is required. In the second case the requirement records who requires it.

## A worked example

The example is made up, and is the same on all six method pages: a public library that wants members to be able to reserve a book that is out on loan.

Priya, the branch librarian, says: "We need a reservations app."

- What would that let members do that they cannot do today? "Reserve a book without coming in to fill out a slip."
- And what would that let them do? "Not make a wasted trip. Today they come in to ask if it is back yet."
- So the result is? "They know when their book is ready."

Said back as a requirement: "A member who has reserved a book is told when it is ready to collect." Priya agrees.

The test: if members were told by a text message, with no app, would that do? "Yes, if they still do not have to come in." So the app goes to the engineers as her suggestion, and the requirement stands without it.

Had she answered "No, the council has already paid for the app", the app would stay, recorded as required by the council.
