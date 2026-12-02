"""Shapes: one filled-in example of each kind of record, printed by `check --shape` (ADR 0011).

Pure text, and `_sample`: the same examples read as a store, for the commands that need records and have no
workspace (`check --adopt`, `bundle landing`). Must not know: anything else. It changes when the grammar in
records.py does.
"""

USES = ("baseline", "recordstore", "validate")

from . import baseline, recordstore, validate

# ---------------------------------------------------------------------------
# Shipped examples: one filled-in record of each kind (Work, Requirement, Question, Flow, Feature). `check --shape <kind>`
# prints one. These are what an agent copies, so they change with ADR 0011.
# ---------------------------------------------------------------------------

# Printed first, whatever shape is asked for: a cheap model took the example Work for the workspace's own.
SHAPE_NOTE = ("Made-up example records, to copy the shape of. They are not this workspace's records: the leave-booking "
              "work, its people and its IDs exist nowhere. This workspace's records are the ones in work.md.\n\n")

SHAPES = {
    "work": """\
## Work: Leave booking for shift staff

<!-- One per workspace, in work.md. Leave out any line you have nothing for. The last five lines take yes or no. -->
<!-- "### Out of scope" is for what the work does not touch: an area, a system, a group of people. Behaviour someone asked for and will not get is a Requirement with "- Priority: wont", not a line here. -->
<!-- Fixed values. Status: draft | confirmed | withdrawn. The five size lines take yes | no:
More than one approver: more than one person must say yes before this goes ahead.
More than one team: people outside the requester's own team must change how they work.
Regulation or contract: a law, regulation or contract sets rules this work must follow.
Data from an old system: information must be moved or read from a system that is being replaced.
Several features: the goal needs several features that are scoped and forecast together. -->
<!-- Where its pages go, and documents another team keeps: "### Destinations" with - Parent page: <link>, - Parent page ID: <number>, - Space key: <key>, - Space ID: <number>; "### Linked documents" with - <name>: <link>, kept by <who>. A linked document is never copied or published. -->
<!-- When an approver answers, add "### Approvals" with: - <name>: approved, <date>, records version <the brief's version>, "<their words>" (or changes asked). -->
<!-- More lists, each optional: "### Stakeholders" with - <name>: <decides, consulted or told>, <what they need from this work>   and   "### Tolerances" with - <what may change without going back to the approvers, and how far>. -->
<!-- The forecast: "### Delivery" with - Start: <YYYY-MM-DD>, - Period: <n> weeks, - Velocity: <low> to <high> (Features finished in a period), - Order: <Feature names, commas between>; "### Actuals" with - Read: <date>, <where from, by whom> and a line for each Feature: - <Feature>: started <date>, finished <date>, <d> of <t> items done. -->
- ID: leave-booking
- Status: draft
- Format: 1
- Goal: Shift staff book leave themselves and managers stop keeping paper diaries.
- Tracker: HR-212
- Approvers: Maria Okafor
- More than one approver: no
- More than one team: yes
- Regulation or contract: no
- Data from an old system: no
- Several features: no

### People

- Sponsor: Maria Okafor
- Product owner: Dana Whitlock
- Business analyst: Lee Tran

### Assumptions

- Agency staff stay on timesheets.

### Out of scope

- Sick leave.
""",
    "requirement": """\
## Requirement: Overlap warning

<!-- Statement and Source are needed; leave out any other line you have nothing for.
ID: lower-case words joined by hyphens. Status: draft | confirmed | withdrawn (draft until the BA confirms).
A withdrawn record is kept, and may say why on a "- Withdrawn because: <reason>" line.
Category is an optional line, "- Category: <value>", added only when the material makes it plain. Usual values:
functional | non-functional | business | compliance | transition, or the house's own.
Feature is an optional line, "- Feature: <name>": add it only when the material itself groups requirements under a
named capability, in the material's words. "- Feature: all" says the requirement holds for the whole work, and
"- Feature: none (<reason>)" that it will never be in any feature. With no line it is not yet in a feature, which is no fault.
A requirement a person takes out of a feature, or keeps out of it, for now is held back: whether or not it was in the feature
yet, name that feature on its Feature line and add two lines: "- Held back because: <the person's own sentence, copied as they said it>" and
"- Held back by: <their name, and the date>". The name is the one they give, else the name on the Work's "Business analyst"
line. With neither, leave that line out and ask them their name; when they give it, write it there and add
"- Business analyst: <their name>" under the Work's "### People", so it is asked once. Deleting both lines puts it back.
Priority (must | should | could | wont) is the value the material gives this requirement, and each requirement has its
own: copy the one given, and with none given leave the line out. Something asked for that will not be delivered is still a
Requirement, with "- Priority: wont" and a Priority notes line saying who decided and when (the second example).
Other lines, only when the material has them: Priority notes, and for a non-functional need Measure and Threshold.
Each example is a concrete case: a named person and numbers. It starts "said:" (a person gave it) or "proposed:" (you suggested it). -->
- ID: overlap-warning
- Status: draft
- Priority: must
- Statement: As a shift manager I want a warning when a leave request overlaps approved leave on my ward so that I do not leave a shift short.
- Source: Dana Whitlock, workshop 3 November
- Why: Two night shifts ran short last quarter because nobody noticed overlapping leave.

### Examples

- said: Ward 4 has 6 nurses and needs 4 on each night shift. Aisha is approved for 12 December, and Ben asks for the same night. Dana, the ward manager, sees a warning that names Aisha.
- proposed: Chen on Ward 6 asks for 12 December, the night Aisha is off on Ward 4. Dana sees no warning, because Chen works on another ward.

## Requirement: Leave booked by text message

- ID: text-booking
- Status: draft
- Priority: wont
- Priority notes: Maria Okafor decided against it on 3 November: every member of staff already has the rostering app.
- Statement: As a member of shift staff I want to book leave by text message so that I do not need the rostering app.
- Source: Dana Whitlock, workshop 3 November
""",
    "question": """\
## Question: Can leave be booked in half days?

<!-- The heading is the question. Raised by and Context are optional: leave a line out when you do not know it.
About names the IDs of the records it concerns, separated by commas.
Owner is who can answer it; About names the Feature or Requirement it concerns.
Raised is the day the question came up; today's date is shown, so change it only for a question that came up earlier.
Add the Answer and Answered by lines only once someone has answered.
When the person says they have asked it, add a "- Asked: <today's date>" line: it is then left out of the chasers until it is answered.
An assumption is a question with a "- Working answer: <what is taken as true meanwhile, a statement that stands alone>"
line and an "- Owner: <who can confirm it>" line, and no Answer. -->
- ID: half-days
- Raised by: Dana Whitlock
- Raised: <today>
- Context: Two ward managers asked for it when the paper diary was retired.
- About: overlap-warning
- Answer: Yes, in half shifts.
- Answered by: Maria Okafor
""",
    "feature": """\
## Feature: Overlap warning for ward managers

<!-- A feature groups the requirements that are built and handed over together. A requirement names it on its
"- Feature:" line, by this name or its ID, or several separated by commas. Intent is one line: what a named person
can do or see once the feature is built. Flow names the flows it runs through, by ID or handle; "### Flow steps"
lists the steps of those flows that this feature delivers (with no list it takes every step). Status: draft |
confirmed | withdrawn; a withdrawn one that was not sliced may say why on a "- Withdrawn because: <reason>" line.
Optional lines, only when they apply: "- Sliced from: <the feature this was cut from>" and
"- Tracker: <the tracker item the brief is published to>". -->
- ID: overlap-feature
- Status: draft
- Intent: A ward manager who asks for leave that overlaps approved leave on their ward sees a warning that names who is off.
- Flow: requesting-leave

### Flow steps

- Manager decides
""",
    "flow": """\
## Flow: Requesting leave

<!-- One "### Step: <name>" per step, each with a Description.
"Go to" names the next step exactly as its heading does. A decision has one "Go to" line per branch.
A step with no "Go to" line ends the flow.
Fixed values. Status: draft | confirmed | withdrawn. -->
- ID: requesting-leave
- Status: draft
- Source: Dana Whitlock, workshop 3 November
- Overview: How a leave request goes from a member of staff to an answer.
- Trigger: A member of staff wants time off.

### Step: Staff member asks for leave

- Description: The staff member picks the dates and sends the request.
- Inputs: Dates wanted
- Outputs: Leave request
- Stakeholders: Shift staff
- Tools: Rostering system
- Go to: Manager decides

### Step: Manager decides

- Description: The manager checks the request against the ward roster.
- Go to: Leave approved (when the ward is still covered)
- Go to: Leave declined (when the ward would be short)

### Step: Leave approved

- Description: The leave goes on the roster and the staff member is told.

### Step: Leave declined

- Description: The staff member is told why and may ask for other dates.
""",
    "observed": """\
## Observed: Leave of more than ten days waits for a second manager

<!-- Something an existing system or document was seen to do. It is not a requirement.
The heading and Behaviour say what happens and to whom, in the business's own words, with no name of a file,
function, table, field or screen. Seen in is where it was seen: the one line that may hold such a name.
Add Verdict (intended | accidental | defect) and Verdict by only once a person has said which.
A defect is behaviour that departs from a requirement someone has stated: name it. If none has been stated, raise a
question and leave the verdict off. Intended or defect, then name the Requirement here on a "- Requirement: <its ID>" line. -->
- ID: second-manager
- Behaviour: A request for more than ten days of leave is not granted until a second manager has agreed it.
- Seen in: rota system code, leave/approve.py lines 40 to 62, read by Sam Okoro's team
- Raised by: Sam Okoro
- Raised: <today>
- About: overlap-warning
- Owner: Maria Okafor
""",
}


def shape_text(kind):
    """The shape of one kind as `check --shape` prints it: a date in it is the day's (`_today`, which
    SOURCE_DATE_EPOCH fixes), so a skill that copies the line has the right date without a word about it."""
    return SHAPES[kind].replace("<today>", baseline._today())


def _sample():
    """The helper's own made-up records, the ones `check --shape all` prints, with the requirement in the Feature,
    so every block of every face has something to show. Returns (store, the Feature)."""
    store = validate.read_store([("work.md", SHAPE_NOTE + "\n".join(shape_text(k) for k in recordstore.FIRST_FIVE))], "")
    feature = next(r for r in store["records"] if r["kind"] == "feature")
    for r in store["records"]:
        if r["kind"] == "requirement":
            r["fields"]["feature"] = {"value": feature["name"], "line": r["line"]}
    return store, feature
