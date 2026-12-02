"""Forecast: the figures of the Delivery plan, worked out from the Work's `### Delivery` and `### Actuals` (ADR 0031).

Owns the reading of the two sections and the arithmetic: whole days and exact fractions (Fraction), a Feature counted
as one, every date shown the Friday of its week. forecast_of takes the two lists of lines and the Features, reads
nothing else (no clock, no network, no file) and writes nothing; forecast_for is the one call that finds those in a
store. Must not know: how a figure is laid out in a brief (blocks), how a problem is worded (check), or what a
Feature record holds beyond being one.
"""

USES = ("recordstore",)

import datetime
import re
from fractions import Fraction

from . import recordstore

MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December")
_ISO_DATE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
_NUMBER = re.compile(r"^(\d+)(?:\.(\d{1,2}))?$")
_RANGE = re.compile(r"^(\S+)\s+to\s+(\S+)$", re.I)
_WEEKS = re.compile(r"^(\d+)\s+weeks?$", re.I)
_ITEMS_DONE = re.compile(r"^(\d+)\s+of\s+(\d+)\s+items\s+done$", re.I)
_DATED = re.compile(r"^(started|finished)\s+(\S+)$", re.I)
# The forms a line is written in, as a fix gives them.
START_FORM = "- Start: <YYYY-MM-DD>"
PERIOD_FORM = "- Period: <a whole number from 1> weeks"
VELOCITY_FORM = "- Velocity: <low> to <high>"
READ_FORM = "- Read: <YYYY-MM-DD>, <where it was read from, and by whom>"
ACTUAL_FORM = "- <a Feature>: started <YYYY-MM-DD>, finished <YYYY-MM-DD>, <d> of <t> items done"


def show_date(day):
    """A date as a table shows it: `8 May 2026`."""
    return "%d %s %d" % (day.day, MONTHS[day.month - 1], day.year)


def friday_of(day):
    """The Friday of the week (Monday to Sunday) a day falls in."""
    return day + datetime.timedelta(days=4 - day.weekday())


def _date(text):
    """A `YYYY-MM-DD` as a date, or None when it is not one."""
    m = _ISO_DATE.match(text.strip())
    try:
        return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else None
    except ValueError:
        return None


def _number(text):
    """A number above 0 with at most two decimal places, as a Fraction, or None."""
    m = _NUMBER.match(text.strip())
    if not m:
        return None
    n = Fraction(int(m.group(1)) * 100 + int((m.group(2) or "0").ljust(2, "0")), 100)
    return n if n > 0 else None


def _ceil(n):
    return -(-n.numerator // n.denominator)


def _issue(code, section, line, **more):
    more.update(code=code, section=section, line=line)
    return more


def _read_delivery(items, live, named, issues):
    """The `### Delivery` lines: ({key: value}, the Features named by Order, their lines)."""
    got, order = {}, []
    for item in items:
        key, _, val = item["text"].partition(":")
        key = " ".join(key.lower().split())
        if key in ("start", "period", "velocity", "order") and key not in got:
            got[key] = (val.strip(), item["line"])
    out = {"start": None, "weeks": 2, "low": None, "high": None, "velocity": ""}
    if "start" in got:
        val, line = got["start"]
        out["start"] = _date(val)
        if out["start"] is None:
            issues.append(_issue("bad-value", "delivery", line, key="Start", value=val, why="It is the first day of the first period, "
                                 "written year-month-day.", write=START_FORM))
    if "period" in got:
        val, line = got["period"]
        m = _WEEKS.match(val)
        if m and int(m.group(1)) >= 1:
            out["weeks"] = int(m.group(1))
        else:
            issues.append(_issue("bad-value", "delivery", line, key="Period", value=val, why="It is a whole number of weeks, from 1; "
                                 "with no line it is 2 weeks.", write=PERIOD_FORM))
    if "velocity" in got:
        val, line = got["velocity"]
        m = _RANGE.match(val)
        low, high = (_number(m.group(1)), _number(m.group(2))) if m else (_number(val), _number(val))
        if low is None or high is None or low > high:
            issues.append(_issue("bad-value", "delivery", line, key="Velocity", value=val, why="It is how many Features finish in a "
                                 "period, slowest to fastest: numbers above 0 with at most two decimal places, the low "
                                 "not above the high. One number is a range of one.", write=VELOCITY_FORM))
        else:
            out["low"], out["high"], out["velocity"] = low, high, val.strip()
    if "order" in got:
        val, line = got["order"]
        seen = []
        for part in [x.strip() for x in val.split(",") if x.strip()]:
            f = named(part)
            if f is None or not any(f is x for x in live):
                issues.append(_issue("bad-value", "delivery", line, key="Order", value=part, why="It names no Feature that is "
                                     "not withdrawn.", write="- Order: " + ", ".join(x["name"] for x in live)))
            elif any(f is x for x in seen):
                issues.append(_issue("bad-value", "delivery", line, key="Order", value=part, why="It names a Feature twice.",
                                     write="- Order: " + ", ".join(x["name"] for x in live)))
            else:
                seen.append(f)
        order = seen
    return out, order


_ACTUAL_HOLE = {"started": "started <YYYY-MM-DD>", "finished": "finished <YYYY-MM-DD>", "items": "<d> of <t> items done"}


def _actual_form(name, parts, bad):
    """A Feature's Actuals line in its form, with this line's own values: each part that reads is kept as written and
    each that does not is the form of the part it was meant to be (the first form the line still lacks, when it cannot
    be told)."""
    kind = lambda p: "started" if p.lower().startswith("started") else "finished" if p.lower().startswith("finished") else \
        "items" if re.search(r"\bof\b|\bitems?\b", p.lower()) else None
    if all(kind(p) is None for p in parts):  # nothing in the line says which part it is: the whole form, under its name
        return "- %s: %s" % (name, ", ".join(_ACTUAL_HOLE[k] for k in ("started", "finished", "items")))
    have, shown = {kind(p) for p in parts if p not in bad}, []
    for p in parts:
        if p not in bad:
            shown.append(p)
            continue
        k = kind(p) or next((k for k in ("items", "started", "finished") if k not in have), "items")
        have.add(k)
        shown.append(_ACTUAL_HOLE[k])
    return "- %s: %s" % (name, ", ".join(shown))


def _read_actuals(items, live, named, issues):
    """The `### Actuals` lines: (the Read line as (date, rest, line) or None, {id of a Feature: its figures})."""
    read, actual = None, {}
    for item in items:
        key, _, val = item["text"].partition(":")
        line = item["line"]
        if " ".join(key.lower().split()) == "read":
            day = _date(val.split(",", 1)[0])
            if day is None:
                issues.append(_issue("bad-value", "actuals", line, key="Read", value=val.strip(), why="It starts with the day the "
                                     "actuals were read, written year-month-day.", write=READ_FORM))
            elif read is None:
                read = (day, val.split(",", 1)[1].strip() if "," in val else "", line)
            continue
        f = named(key.strip())
        if f is None or not any(f is x for x in live):
            issues.append(_issue("bad-value", "actuals", line, key="Actuals", value=key.strip(), why="It names no Feature that is "
                                 "not withdrawn.", write="- <one of %s>: started <date>, finished <date>, <d> of <t> items done"
                                 % ", ".join(x["name"] for x in live)))
            continue
        if id(f) in actual:
            issues.append(_issue("bad-value", "actuals", line, key="Actuals", value=key.strip(), why="It names a Feature twice.",
                                 write=ACTUAL_FORM))
            continue
        got, ok, bad = {"started": None, "finished": None, "items": None}, True, []
        val = val.strip()
        val = val[:-1].rstrip() if val.endswith(".") else val  # a full stop ends a sentence; it is not part of a figure
        parts = [x.strip() for x in val.split(",") if x.strip()]
        for part in parts:
            dated, items_done = _DATED.match(part), _ITEMS_DONE.match(part)
            if dated and _date(dated.group(2)):
                got[dated.group(1).lower()] = _date(dated.group(2))
            elif items_done and int(items_done.group(2)) >= 1 and int(items_done.group(1)) <= int(items_done.group(2)):
                got["items"] = (int(items_done.group(1)), int(items_done.group(2)))
            else:
                ok = False
                why = ("The first number cannot be more than the second, and the second is at least 1." if items_done else
                       "A date is written year-month-day." if dated else
                       "A Feature's line takes started <date>, finished <date> and <d> of <t> items done, with commas between.")
                bad.append((part, why))
        for part, why in bad:
            issues.append(_issue("bad-value", "actuals", line, key="Actuals", value=part, why=why,
                                 write=_actual_form(key.strip(), parts, [p for p, _ in bad])))
        if got["started"] and got["finished"] and got["finished"] < got["started"]:
            ok = False
            issues.append(_issue("bad-value", "actuals", line, key="Actuals", value=val.strip(), why="It finished before it started.",
                                 write=ACTUAL_FORM))
        if ok:
            actual[id(f)] = got
    return read, actual


def forecast_of(delivery, actuals, live, named):
    """The figures of the Delivery plan.

    delivery, actuals  the two sections' items, [{"text", "line"}]
    live               the Features that are not withdrawn, in store order
    named              a function from a name, handle or ID to a Feature, or None

    Returns a dict:
      ok        True when there is a Start, a Velocity and a Feature, so the forecast can be worked out
      needs     when not ok, the lines to add to `### Delivery`, in their form
      issues    what is wrong with the lines, for check: {code, section, line, key, value, why, write}
      missing   the lines that are not there: "start", "velocity" (of Delivery), "read" (of Actuals)
      start, weeks, low, high, velocity (as written), read (date or None), read_rest
      rows      one for each Feature in order: {feature, early, late, started, finished, items, pace, against}
      days, done, pace (Fraction or None), shown_pace ("0.42" or None), finished (count), last (date, against) or None
    """
    issues = []
    d, order = _read_delivery(delivery, live, named, issues)
    read, actual = _read_actuals(actuals, live, named, issues)
    missing = [k for k, v in (("start", d["start"]), ("velocity", d["low"])) if v is None and not any(
        i["section"] == "delivery" and i["key"] == k.capitalize() for i in issues)]
    out = {"issues": issues, "missing": missing + (["read"] if read is None and not any(
        i["key"] == "Read" for i in issues) else []), "start": d["start"], "weeks": d["weeks"], "low": d["low"],
           "high": d["high"], "velocity": d["velocity"], "read": read[0] if read else None, "read_rest": read[1] if read else "",
           "rows": [], "days": None, "done": Fraction(0), "pace": None, "shown_pace": None, "finished": 0, "last": None}
    needs = ([START_FORM] if d["start"] is None else []) + ([VELOCITY_FORM] if d["low"] is None else [])
    out["needs"] = needs
    out["ok"] = not needs and bool(live)
    if not out["ok"]:
        return out
    start, n, low, high = d["start"], d["weeks"], d["low"], d["high"]
    features = order + [f for f in live if not any(f is x for x in order)]
    end = lambda k: friday_of(start + datetime.timedelta(days=k * 7 * n - 1))
    for i, f in enumerate(features, 1):
        a = actual.get(id(f), {"started": None, "finished": None, "items": None})
        early, late = end(_ceil(Fraction(i) / high)), end(_ceil(Fraction(i) / low))
        part = Fraction(1) if a["finished"] else Fraction(a["items"][0], a["items"][1]) if a["items"] else Fraction(0)
        against = None
        if a["finished"]:
            day = friday_of(a["finished"])
            against = "earlier" if day < early else "later" if day > late else "within"
        out["rows"].append({"feature": f, "early": early, "late": late, "started": a["started"], "finished": a["finished"],
                            "items": a["items"], "part": part, "pace": None, "against": against})
    out["finished"] = sum(1 for r in out["rows"] if r["finished"])
    out["done"] = sum((r["part"] for r in out["rows"]), Fraction(0))
    if out["read"]:
        days = (out["read"] - start).days + 1
        out["days"] = days
        if days >= 7 * n and out["done"] > 0:
            out["pace"] = out["done"] * 7 * n / days
            out["shown_pace"] = "%d.%02d" % divmod(int((out["pace"] * 100 + Fraction(1, 2)) // 1), 100)
            left = Fraction(0)
            for r in out["rows"]:
                if r["finished"]:
                    continue
                left += 1 - r["part"]
                r["pace"] = friday_of(out["read"] + datetime.timedelta(days=_ceil(left * days / out["done"])))
            paced = [r for r in out["rows"] if r["pace"]]
            if paced:
                last = out["rows"][-1]
                day = paced[-1]["pace"]
                out["last"] = (day, "earlier" if day < last["early"] else "later" if day > last["late"] else "within")
    if out["last"] is None and out["read"] and out["finished"] == len(out["rows"]):
        last = out["rows"][-1]  # every Feature is finished: the plan is what happened
        out["last"] = (last["finished"], last["against"])
    return out


def forecast_for(store):
    """forecast_of for the Work in a store: its two sections and its Features that are not withdrawn."""
    work = next((r for r in store["records"] if r["kind"] == "work"), None)
    live = recordstore.live_features(store)
    return forecast_of(work["delivery"] if work else [], work["actuals"] if work else [], live,
                       lambda part: recordstore.feature_named(store["records"], part))
