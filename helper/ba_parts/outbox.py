"""Outbox: what is sent, where it went, and the files and note that prepare a sending (ADR 0026).

Owns the reading of `### Published` (the last sending of each face, whether it is current), the copy of a brief
that is sent (brand lines, diagram label, steps in words), the tracker items' body, and the note that says where
each goes. The helper never sends: it writes outbox/ and prints a note, and the skill carries the file to the place
the note names. Must not know: how a brief is built (faces, blocks) beyond asking for it with the copy's changes, or
which tools carry it.
"""

USES = ("baseline", "blocks", "bundle", "facetable", "findings", "head", "housefiles", "pagehtml", "picture", "recordstore", "shapes", "status",
        "workspace")

import os
import re
import sys

from . import baseline, blocks, bundle, facetable, findings, head, housefiles, pagehtml, picture, recordstore, shapes, status, workspace


def last_sent(work):
    """{face: the last `### Published` item of that face}: the last one written is the current one."""
    out = {}
    for item in work["published"] if work else []:
        out[item["face"].lower()] = item
    return out


def sent_is_current(store, item):
    """True when the sending was made from the records as they are now: its records version is this one, or its
    baseline froze this version."""
    kind, _, name = item["from"].partition(" ")
    if kind.lower() == "baseline":
        m = baseline._manifest(store["folder"], name.strip())
        return bool(m) and baseline.same_version(store, m["records version"])
    return baseline.same_version(store, item["from"].split()[-1])


def sent_what(item):
    """`page 4512, version 3` or `item KD-140`."""
    return "page %s, version %s" % (item["page"], item["version"]) if item["page"] else "item " + item["item"]


def _brand(house):
    """{organisation, logo, header, footer}: what brand.md sets, '' for what it leaves out or says `not set`."""
    top = housefiles.read_destinations(house.text("brand.md") or "")["top"]
    return {k: (top[k][0] if k in top and housefiles.given(top[k][0]) else "") for k in ("organisation", "logo", "header", "footer")}


def _diagram_styles(house, name):
    """The `- <name>: <one line of Mermaid>` lines of brand.md, in order: `Process map style` or `Timeline style` (ADR 0041).
    `not set` and empty ones are left out. Nothing here reads or checks the Mermaid."""
    found = [m.group(1) for m in (re.match(r"^-\s*" + re.escape(name) + r"\s*:\s*(.*?)\s*$", l.strip(), re.I)
                                  for l in housefiles._blank_comments(house.text("brand.md") or "").replace("\r\n", "\n").split("\n")) if m]
    return [x for x in found if housefiles.given(x)]


def _brand_lines(house):
    """([lines above the brief], [lines below it]): the logo (or the name in bold) first, the header under it, and
    the footer last. A house that sets none adds nothing (ADR 0025)."""
    brand = _brand(house)
    top = ["![%s](%s)" % (brand["organisation"], brand["logo"]) if brand["logo"] else
           "**%s**" % brand["organisation"] if brand["organisation"] else ""]
    top += [brand["header"]] if brand["header"] else []
    return [y for x in top if x for y in (x, "")], (["", brand["footer"]] if brand["footer"] else [])


DIAGRAM_CREATE = ("Diagram: sent as its source. To show the picture, paste the source into the page's diagram tool and republish; "
                  "quote that page version when you record a yes.")
# With a picture placed by the note (ADR 0067): the picture is the helper's, drawn again at each sending. A picture put on
# by hand cannot be told from ours by a read as markdown, so the whole body takes it off (open question 2, built as accepted).
DIAGRAM_PLACED = ("Diagram: each diagram is on the page as a picture drawn from the records, above its source, and is drawn again "
                  "at each sending. A picture put on the page by hand is taken off by the next sending; a macro stops it. The check "
                  "after sending reads the page's text, which cannot show a picture.")


def _fetch_house_first(args, store, folder, house, again):
    """The sentence that asks for a house kept on a page to be fetched, or None when it is not needed."""
    work = next((r for r in store["records"] if r["kind"] == "work"), None)
    ref = recordstore.value(work, "house") if work else ""
    if args.house or not housefiles._LINK.match(ref) or os.path.isfile(os.path.join(folder, "house.md")):
        return None
    return ("Fetch the house first: %s\nThe page body is one fenced code block. Write the text between its first and last "
            "fence lines to house.md beside work.md, character for character, and never save to the page.\n"
            "Then run this command again: %s" % (ref, again))


def _got(dest):
    sec = dest["sections"].get("sign-off brief", {})
    return lambda k: sec[k][0] if k in sec and housefiles.given(sec[k][0]) else ""


def _space(dest):
    got = _got(dest)
    return "space %s (space ID %s)" % (got("space key"), got("space id")) if got("space key") else "space ID " + got("space id")


AS_PAGE = "Make it as a page, not a live document."


def _in_space(dest):
    """`space ID 65540 (space CHG)`: the ID first, as the tool that makes a page takes it."""
    got = _got(dest)
    if not got("space id"):
        return "space " + got("space key")
    return "space ID %s%s" % (got("space id"), " (space %s)" % got("space key") if got("space key") else "")


def _title_search(dest, title):
    """What to search for a title with: the space by its key, quoted (a key may begin with ~), since the search has no field
    for a space's ID (ADR 0069, as tried on the real site). With only an ID stored, the search is of the
    title alone and only a page in that space counts."""
    got, quoted = _got(dest), '"%s"' % title.replace("\\", "\\\\").replace('"', '\\"')
    if got("space key"):
        return 'search with the query space.key = "%s" AND type = page AND title = %s.' % (got("space key"), quoted)
    return "search with the query type = page AND title = %s; only a page it finds in space ID %s counts." % (quoted, got("space id"))


def _where_page(dest):
    """`page 4410 in space CHG (space ID 65540), <link>`: where the test landing's page goes."""
    got = _got(dest)
    return "page %s in %s%s" % (got("parent page id"), _space(dest), ", " + got("parent page") if got("parent page") else "")


def _create_under(dest, face):
    """([lines that make the pages the brief sits under], the `Create under:` line): flat
    under the parent page unless the house states an arrangement for the face; the pages the Work does not yet record are
    to be found or created, in order, and each ID is recorded so it is never looked up again (ADR 0038)."""
    titles = housefiles.page_path(dest, face)
    if not titles:
        link = _got(dest)("parent page")
        return [], "Create under: parent page ID %s, %s%s. %s" % (_got(dest)("parent page id"), _in_space(dest), ", " + link if link else "", AS_PAGE)
    pages = housefiles.resolve_path(dest, titles)
    need = [p for p in pages if not p[2]]
    if not need:
        return [], "Create under: parent page ID %s (%s), %s. %s" % (pages[-1][2], pages[-1][1], _in_space(dest), AS_PAGE)
    first = pages[len(pages) - len(need)]
    steps = ["Pages the brief goes under, to find or create first, in order. They hold no brief (find the page with that title "
             "directly under its parent; if there is none, create it with an empty body):"]
    lines = []
    for n, (title, path, _, parent) in enumerate(need, 1):
        steps.append('  %d. "%s", directly under %s' % (n, title, "page " + parent if parent else "the page made in %d" % (n - 1)))
        above = " / ".join(path.split(" / ")[:-1])
        lines.append("- Page: %s, page <page ID>, parent %s" % (path, parent or "<page ID of %s>" % above))
    record = ['Then add under "### Destinations" at the end of the Work record in work.md (make the heading if it is missing), '
              "filling each <page ID> from the reply:"] + lines
    return steps + record, ('Create under: the page "%s" made or found above, in %s. The brief is one more new page, beneath it, with the '
                             "Title above. %s" % (titles[-1], _in_space(dest), AS_PAGE))


def _made_line(store, skeleton, empty):
    base = store.get("baseline")
    return "Made: %s, from %s, %s, %s" % (
        baseline._today(), "baseline " + base["name"] if base else "records version " + skeleton["version"],
        status._plural(skeleton["count"], "finding"), status._plural(empty, "empty slot"))


def _then_add(lines, fill):
    return ["Then add under \"### Published\" at the end of the Work record in work.md (above its next \"## \" line; make the "
            "heading if it is missing), filling %s from the reply:" % fill] + lines


KEEP_TITLE = "Title: the page's own; send no title"  # an update never renames the page to a title another page may hold (ADR 0069)
# One action a line: the search, the stop, and each answer of the person's with its command (the fresh review of Phase 7).
SAY_TAKEN = ("Before creating: %s",
             "If the search finds a page: stop there; create nothing and send nothing.",
             'If the person then says "update that page", run: %s --page <its page ID>',
             'If the person then gives a name, run: %s --title "<the name they give>"')
# The words for the person are a line of their own, last in the note. The line before it says the reply is those words, without
# the line's prefix, and nothing else is offered (the model added choices of its own).
SAY_TAKEN_RULE = ('If the search found a page, your whole reply is the words after "Reply if taken: " on the next line, word for word: '
                  'leave out "Reply if taken:", add nothing and offer no other choice. Then wait.')
SAY_TAKEN_REPLY = ('Reply if taken: A page titled "%s" is already in %s: <its link>. Say "update that page" to send the brief over it, '
                   'or give the name to send it under.')
REPLY_LAST = ("If the search found a page,", "Reply if taken: ")


def _page_note(face, store, live_work, house, rel, skeleton, empty, title, answer=None, again=""):
    """The note for a brief that is a Confluence page (the sign-off brief, the Scope brief, the Delivery plan): a page
    to make, a page to update, or nothing to send to (ADR 0026, 0029, 0031). The three go under the parent the house
    stores for the sign-off brief, and each is recorded under its own name. `answer` is the person's answer to a title
    already used in the space, ("page", its ID) or ("title", their name), and `again` the command without it (ADR 0069)."""
    dest, key = house.places(), face["name"]
    before = last_sent(live_work).get(key)
    out = ["Note for: " + rel, _made_line(store, skeleton, empty)]
    base = store.get("baseline")
    kept = "baseline " + base["name"] if base else "records version " + skeleton["version"]
    if before is None and not housefiles.section_is_set(dest, "sign-off brief"):
        return out + ["Send as: nothing yet. This house has no place for the %s." % face["title"],
                      "Hand to the person: %s and this note." % rel, "To set a place: run the adopt-house skill."]
    page = answer[1].strip() if answer and answer[0] == "page" else None
    title = answer[1].strip() if answer and answer[0] == "title" else title
    out += ["Send as: a Confluence page", KEEP_TITLE if before or page else "Title: " + title]
    if before:
        out += ["Update: page %s, %s (last sent %s as version %s)" % (before["page"], before["link"], before["date"], before["version"])]
        line, fill = "- %s: page %s, version <version>, %s, %s, %s" % (key, before["page"], baseline._today(), kept, before["link"]), "<version>"
    elif page:
        out += ["Update: page %s, a page already in the space that this brief has not been sent to" % page]
        line, fill = "- %s: page %s, version <version>, %s, %s, <link>" % (key, page, baseline._today(), kept), "<version> and <link>"
    else:
        steps, under = _create_under(dest, face)
        out += steps + [under, SAY_TAKEN[0] % _title_search(dest, title), SAY_TAKEN[1], SAY_TAKEN[2] % again, SAY_TAKEN[3] % again,
                        SAY_TAKEN_RULE, SAY_TAKEN_REPLY % (title, _space(dest))]
        line, fill = "- %s: page <page ID>, version <version>, %s, %s, <link>" % (key, baseline._today(), kept), "<page ID>, <version> and <link>"
    return out + [MARKDOWN_BODY % rel] + _then_add([line], fill)


MARKDOWN_BODY = "Body: the whole text of %s, as a markdown body"


def _boards(house):
    """[(line key, item type, project key, which)] for the boards in play for a Feature: the delivery board first,
    then the business board. A board is in play when its section is set and the hierarchy gives a Feature type for it;
    the item types and projects come from those two files and nowhere else (ADR 0026)."""
    dest = house.places()
    business, delivery = housefiles.feature_types(house)
    out = []
    for key, kind, board, which in (("tracker", delivery, "delivery board", "Delivery"), ("business item", business, "business board", "Business")):
        if kind and housefiles.section_is_set(dest, board) and (key == "tracker" or out):
            out.append((key, kind, dest["sections"][board]["project key"][0], which))
    return out


ATTACH_FALLBACK = "If your tools cannot attach a file, give the person the file and say which item it belongs on."


def summary_copy(feature):
    """Where the copy of a Feature's summary is written for sending: a file a person can recognise on the item it is
    attached to, named by the Feature's ID and name."""
    slug = re.sub(r"[^a-z0-9]+", "-", feature["name"].lower()).strip("-")
    return "outbox/%s%s.md" % (feature["id"], "-" + slug if slug else "")


def _handover_note(face, store, live_work, house, rel, skeleton, empty, feature, again, attach=None):
    """(the note's lines, the business item's body or None) for a Feature's handover brief: one of the four states
    of ADR 0026, by what the house stores and what the Feature says. `attach` is the copy of the Feature's summary, when
    the house has one (ADR 0048): it is attached, as a file, to the item the brief is the body of."""
    out, base = ["Note for: " + rel, _made_line(store, skeleton, empty)], store.get("baseline")
    kept = "baseline " + base["name"] if base else "records version " + skeleton["version"]
    boards, who = _boards(house), feature["id"]
    tracker, business = recordstore.value(feature, "tracker"), recordstore.value(feature, "business item")
    if not boards:
        if not tracker:
            return out + ["Send as: nothing yet. This house has no place for the %s." % face["title"],
                          "Hand to the person: %s and this note." % ", ".join([rel] + ([attach] if attach else [])),
                          "To set a place: run the adopt-house skill."], None
        return out + ["Send as: a Jira item",
                      "Update: item %s, body: the whole text of %s" % (tracker, rel)] + _attach_lines(attach, tracker) + _then_add(
            ["- handover %s: item %s, %s, %s, <link>" % (who, tracker, baseline._today(), kept)] +
            (["- summary %s: item %s, %s, %s, <link>" % (who, tracker, baseline._today(), kept)] if attach else []),
            "each <link>" if attach else "<link>"), None
    have = {"tracker": tracker, "business item": business}
    need = [b for b in boards if not have[b[0]]]
    title = feature["name"]
    if need:
        out += ["Send as: " + ("Jira items" if len(need) > 1 else "a Jira item")]
        out += ['Create: an item of type %s in project %s, title "%s", body "Brief to follow."' % (kind, project, title)
                for _, kind, project, _ in need]
        lines = ["- %s: <%s>" % ({"tracker": "Tracker", "business item": "Business item"}[key], "key of the " + kind if len(boards) > 1 else "key")
                 for key, kind, _, _ in need]
        out += ["Then add to the Feature in work.md, among its own lines above its first \"###\" heading, filling %s from the reply:"
                % ("the key" if len(need) == 1 else "each key")] + lines
        out += ["Then run this command again: " + again]
        return out, None
    out += ["Send as: " + ("Jira items" if len(boards) > 1 else "a Jira item"),
            "Update: item %s, body: the whole text of %s" % (tracker, rel)] + _attach_lines(attach, tracker)
    body = None
    if len(boards) > 1:
        out += ["Update: item %s, body: the whole text of outbox/business-%s.md" % (business, who)]
        link = housefiles.read_hierarchy(house.text("hierarchy.md") or "")["link"]
        if link:
            out += ['Link: type "%s", from %s to %s. If your tools cannot link items, skip this: each body names the other.'
                    % (link[0], tracker, business)]
        body = _business_body(store, live_work, house, feature)
    lines = ["- handover %s: item %s, %s, %s, <link>" % (who, tracker, baseline._today(), kept)]
    if attach:
        lines.append("- summary %s: item %s, %s, %s, <link>" % (who, tracker, baseline._today(), kept))
    if body is not None:
        lines.append("- business %s: item %s, %s, %s, <link>" % (who, business, baseline._today(), kept))
    return out + _then_add(lines, "each <link>" if len(lines) > 1 else "<link>"), body


def _summary_note(store, house, rel, skeleton, empty, feature):
    """The note for a Feature's summary sent alone (ADR 0048): a file attached to the Feature's tracker item, or handed to
    the person when there is no item or no place."""
    out, base = ["Note for: " + rel, _made_line(store, skeleton, empty)], store.get("baseline")
    kept = "baseline " + base["name"] if base else "records version " + skeleton["version"]
    tracker = recordstore.value(feature, "tracker")
    if not tracker and _boards(house):
        return out + ["Send as: nothing yet. %s has no tracker item to attach this to." % feature["id"],
                      "Make the item first, with the engineers' brief: %s bundle handover %s --outbox%s" % (findings.BA, feature["id"], findings.FOLDER)]
    if not tracker:
        return out + ["Send as: nothing yet. This house has no place for the feature summary.",
                      "Hand to the person: %s and this note." % rel, "To set a place: run the adopt-house skill."]
    return out + ["Send as: a file attached to a Jira item"] + _attach_lines(rel, tracker) + _then_add(
        ["- summary %s: item %s, %s, %s, <link>" % (feature["id"], tracker, baseline._today(), kept)], "<link>")


def _attach_lines(attach, item):
    """The two lines of a note that say to attach the feature summary to an item, or none when there is no summary."""
    return ["Attach: %s to item %s, as a file" % (attach, item), ATTACH_FALLBACK] if attach else []


def _business_body(store, live_work, house, feature):
    """The business item's body: four lines at most and no requirement, built with no template (ADR 0026)."""
    words, work = house.words(), next((r for r in store["records"] if r["kind"] == "work"), None)
    sent = last_sent(live_work).get("signoff")
    parts = [("Intent", recordstore.value(feature, "intent")), ("Goal", recordstore.value(work, "goal") if work else ""),
             ("Requirements and sign-off", sent["link"] if sent else ""), ("Delivery item", recordstore.value(feature, "tracker"))]
    return "\n\n".join("%s: %s" % (words.get(k), blocks._esc(v)) for k, v in parts if v) + "\n"


# The briefs whose note gives the release as a label for the page or item the brief is sent to (ADR 0052) are those
# whose entry in FACES says `labelled`. The release is never in a brief's own text.


def release_label():
    """The release as a label: lower case, digits and hyphens only, which a Confluence page and a Jira item both take."""
    number = re.match(r"\d+\.\d+\.\d+", head.RELEASE)
    return "-".join(["ba-skills"] + ([number.group(0).replace(".", "-")] if number else [])
                    + (["unreleased"] if "unreleased" in head.RELEASE else []))


def _with_label(note, face, copy):
    """The note with a Label line under the line that sends the brief's own text, when it has one."""
    for i, line in enumerate(note):
        m = re.match(r"^(?:Body|Update: item (\S+), body): the whole text of %s\b" % (re.escape(copy[:-3]) + r"\.(?:md|html)"), line)
        if m and face["labelled"]:
            where = "item " + m.group(1) if m.group(1) else "the page"
            # On an update the label of an earlier release is taken off, so the labels still say which release made what the
            # page or item holds (ADR 0052). The real page tools add a label and cannot take one off: the person is told.
            old = [OLD_LABELS % (where, release_label(), where)] if any(l.startswith("Update: ") for l in note) else []
            return note[:i + 1] + ["Label: add the label %s to %s, keeping the labels already there." % (release_label(), where),
                                   LABEL_FALLBACK] + old + note[i + 1:]
    return note


LABEL_FALLBACK = "If your tools cannot add a label, skip the Label line."
# The real tools could add a label and neither list nor take one off (the run of 2 December), so the line works either way and
# asks the assistant to name no label it cannot see.
OLD_LABELS = ("Old labels: if your tools can list the labels of %s, take off each that begins ba-skills- other than %s; if they "
              "cannot, tell the person to take off any other label on %s that begins ba-skills-.")
PICK = "<its fileId, or none if your tools cannot attach a file>"


def _ends_with(lines):
    """The line that says which lines the reply ends with, and that each is given with the word that starts it."""
    starts = " and ".join('"%s"' % w for w in dict.fromkeys(l.split(" ", 1)[0] for l in lines))
    return ("Your reply ends with the next line, word for word, %s included." % starts if len(lines) == 1 else
            "Your reply ends with the next %d lines, word for word, %s included." % (len(lines), starts))


def _check_again(lines):
    return "Send the note's Body line again, once, and check again; if this comes again, " + _ends_with(lines)[0].lower() + _ends_with(lines)[1:]


def comments_file(copy):
    """Where the `Comment:` lines of the sending that wrote the body are kept, for `--arrived` to give again."""
    return copy[:-3] + ".comments.md"


def pictures_of(lines, sk):
    """[(the picture's file under outbox/, its bytes, the index of the line its figure goes before)]: one for each diagram
    in the copy whose source the brief drew a picture for (ADR 0067), in the copy's order. The figure goes before the
    diagram's label, the last line above its source."""
    out, before, i = [], None, 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("```mermaid"):
            end = next((j for j in range(i + 1, len(lines)) if lines[j].startswith("```")), len(lines))
            got = sk.get("pictures", {}).get(tuple(lines[i + 1:end]))
            if got:
                rel = "outbox/" + picture.file_name(got[0], got[1])
                if rel not in [p[0] for p in out]:
                    out.append((rel, got[1], before if before is not None and not lines[before].startswith("#") else i))
            i, before = end + 1, None
            continue
        if line.strip():
            before = i
        i += 1
    return out


def _hand_over_pictures(note, pics):
    """A note that hands the brief to the person hands them the pictures too, or None."""
    for i, line in enumerate(note):
        if line.startswith("Hand to the person: ") and line.endswith(" and this note."):
            given = line[len("Hand to the person: "):-len(" and this note.")]
            return note[:i] + ["Hand to the person: %s and this note." % ", ".join([given] + [p[0] for p in pics])] + note[i + 1:]
    return None


def _attach_to_item(note, copy, pics):
    """A tracker item's note with each picture attached to the item (a picture in a description was not tried), or None."""
    body = next((i for i, l in enumerate(note) if re.match(r"^Update: item (\S+), body: the whole text of %s\b" % re.escape(copy), l)), None)
    if body is None:
        return None
    item = re.match(r"^Update: item (\S+), body", note[body]).group(1)
    at = body + 1
    while at < len(note) and (note[at].startswith(("Label:", "Old labels:", "Attach:")) or note[at] in (ATTACH_FALLBACK, LABEL_FALLBACK)):
        at += 1
    add = ["Attach: %s to item %s, as a file" % (p[0], item) for p in pics]
    if note[at - 1] == ATTACH_FALLBACK:  # the summary is attached already: its fallback line stays last, said once
        return note[:at - 1] + add + note[at - 1:]
    return note[:at] + add + [ATTACH_FALLBACK] + note[at:]


def _check_line(copy, args, item=None):
    """The line that reads back what was sent and has the helper compare it with the file (ADR 0067). A page is read as
    markdown: that read gave back the markdown copy byte for byte, also of a page sent as HTML with a picture."""
    base = getattr(args, "plain_again", "")
    got = copy[:-3] + ".arrived.md"
    if item:
        return ("Check: read item %s's description as markdown and save only the description's text, not the whole reply, to %s exactly "
                "as it came, correcting nothing, even if it looks wrong, then run: %s --arrived %s" % (item, got, base, got))
    return ("Check: read the page as markdown, with its full body, and save only the text of its body, not the whole reply, to %s "
            "exactly as it came, correcting nothing, even if it looks wrong, then run: %s --arrived %s" % (got, base, got))


def _picture_args(args, pics):
    """({picture file name: its file ID, or "none"} from --picture, None), or (None, an error that says the fix)."""
    names, out = [p[0][len("outbox/"):] for p in pics], {}
    for given in getattr(args, "picture", None) or []:
        name, _, fid = given.partition("=")
        name = name.strip()[len("outbox/"):] if name.strip().startswith("outbox/") else name.strip()
        if name not in names:
            return None, ("--picture names %s, which is not a picture of this brief. Its pictures: %s. Fix: give each as "
                          "--picture <file name>=<its fileId>." % (name or "no picture", ", ".join(names) or "none"))
        if not (fid.strip() == "none" or re.match(r"^[0-9A-Za-z-]{8,}$", fid.strip())):
            return None, ("--picture %s needs the fileId the attachment's reply gave, or none. Fix: --picture %s=<its fileId>."
                          % (name, name))
        out[name] = fid.strip()
    return out, None


ASK_COMMENT = '--comment <its data-annotation-id>="<the words inside it>"'


def _comment_args(args):
    """([(the span's data-annotation-id, the words inside it)] from --comment, None), or (None, an error that says the fix).
    `--comment none` says the read found no span."""
    out = []
    for given in getattr(args, "comment", None) or []:
        if given.strip().lower() == "none":
            continue
        marker, eq, words = given.partition("=")
        words = words.strip()
        words = words[1:-1] if len(words) > 1 and words[0] == words[-1] == '"' else words
        if not eq or not marker.strip() or not words or " " in marker.strip():
            return None, ("--comment %s needs the span's id and its words. Fix: give each span of class \"annotation\" as %s, or "
                          "--comment none if the page read as HTML holds none." % (given, ASK_COMMENT))
        out.append((marker.strip(), words))
    return out, None


def _holds(given):
    """The features a read as markdown said it lost (`lostFeatures`), from --holds, in any of the ways a list is written; [] for
    none, None when --holds was not given."""
    if given is None:
        return None
    words = [w.strip().strip("\"'[]{}()") for w in re.split(r"[,\s]+", given)]
    return [w for w in dict.fromkeys(words) if w and w.lower() != "none"]


# What a read as markdown lists as lost (ADR 0067, as tried on the real site): our pictures are an image and an attachment,
# and an approver's inline comment is its marker. Anything else is not the helper's, and a whole body would take it off.
OURS = ("ac:image", "ri:attachment")
COMMENT_MARK = "ac:inline-comment-marker"
IN_WORDS = {"ac:structured-macro": "a macro", "ac:task-list": "a task list", "ac:layout": "a layout of columns",
            "ac:emoticon": "an emoticon"}
STOP = ('Stop: send nothing and record nothing. Your whole reply is the words after "Reply: " on the next line, word for word: leave '
        'out "Reply:", add nothing and offer no other choice.')
GET_PAGE = ("Get the page: read %s as markdown, with its full body, and keep its snapshot token: the next note's update needs it. "
            "Write nothing from the reply to a file.")
# A note that is not yet a sending says so first, names no place to send to and ends with the command to run again: in a look
# on the smallest model a first note that read like a sending was sent as it stood, and an approver's comment was lost.
NOT_YET = ("Not sent yet: this note gets what the helper needs to write the page's body. Leave the body as it is until the command "
           "on the last line has printed the note that sends it.")
IN_TWO = ("Sent in two notes: this one makes the page from its text and attaches its picture; the note that the command after it "
          "prints sends the body that places the picture. Do the lines in order.")
ASK_HOLDS = '--holds "<the lost features the reply lists, or none>"'
# Always attached, also when the page has a file of that name: the site keeps one name and gives a new fileId (ADR 0067). Attaching
# does not change the page's body, so it does not go against a note that says the body is not sent yet.
ATTACH = ("Attach: %s to the page, as a file, also when the page already has a file of that name; attaching does not change the "
          "page's body.")
# On the real tools the attach's answer is a command to run, and the fileId is in the command's answer (the run of 2 December).
ATTACH_THEN = ("If the attach's answer hands back a command: run it. Keep the fileId from whichever answer holds it, the attach's or "
               "the command's, and write nothing from either answer to a file.")


def _attach(whole, pics):
    """The Attach line of each picture, then the one line that says where its fileId is."""
    return [ATTACH % whole(p[0]) for p in pics] + ([ATTACH_THEN] if pics else [])
COMMENTS = ('Comments: an approver has commented on words of %s, and a whole body takes the comment off them unless it is '
            'given back. Read the page as HTML, with its full body, and find each span of class "annotation". Write nothing from '
            'the reply to a file.')


def _named(update):
    """`page 4512 (<link>)` from the note's `Update:` line, for a note that names the page without a line that reads as a sending."""
    m = re.match(r"^Update: page (\d+), (https?://\S+)?", update)
    return "page %s%s" % (m.group(1), " (%s)" % m.group(2) if m.group(2) else "")
GIVE = "Give the person: outbox/%s. It could not be attached, so the page shows that diagram as its source."
# How a comment that cannot be put back on its words is handled (ADR 0067): "tell" keeps the sending and says so. "stop" makes a
# comment whose words the brief no longer holds stop the sending and ask the person instead.
WHEN_A_COMMENT_LOSES_ITS_WORDS = "tell"


COMMENT_WHY = {"repeated": "could not be put back on its words, because they stand in more than one place in the brief",
               "crosses": "could not be put back on its words, because they run across bold text or a link in the brief",
               "gone": "has lost its sentence, because the sentence changed"}


def _lost_comment_lines(missed, page_id):
    """(the note's lines for the comments not put back on their words, whether they stop the sending). `missed` is
    [(the words, why)] as pagehtml.keep_comments gives it."""
    if not missed:
        return [], False
    gone = [w for w, why in missed if why == "gone"]
    if WHEN_A_COMMENT_LOSES_ITS_WORDS == "stop" and gone:
        words = ", ".join('"%s"' % w for w in gone)
        return ["Send as: nothing. Page %s holds a comment on %s, words this brief no longer holds." % (page_id, words), STOP,
                "Reply: Page %s holds a comment on %s, and the brief no longer holds those words, so sending it again would take the "
                "comment off the page's text; it would still be listed. Resolve the comment on the page, then ask me to send again."
                % (page_id, words)], True
    return ['Comment: the comment on "%s" %s; it is still listed on the page.' % (w, COMMENT_WHY[why]) for w, why in missed], False


def _page_steps(args, folder, note, copy, lines, pics, page_id, current=False):
    """(the note, the HTML body or None, an error or None) for a page made with pictures, or any page sent again (ADR 0067).
    The assistant reads only the page as markdown and gives the helper what that read lists as lost (--holds) and each
    picture's fileId (--picture); a page holding an approver's comment also gives each comment's id and words (--comment).
    The helper then stops (something it never writes is on the page), or writes the body: as HTML when the page holds a
    picture or comment or this brief has a picture, else the markdown copy."""
    head = note[:note.index("Send as: a Confluence page")]
    update = next((l for l in note if l.startswith("Update: page")), None)
    page = getattr(args, "page", None)  # "update that page" is not recorded until it is sent, so it is kept
    again = getattr(args, "plain_again", "") + (" --page " + page if page else "")
    given, wrong = _picture_args(args, pics)
    comments, wrong = (None, wrong) if wrong else _comment_args(args)
    if wrong:
        return None, None, wrong
    holds = _holds(getattr(args, "holds", None))
    short = lambda n: n[len("outbox/"):]
    whole = lambda rel: os.path.join(os.path.abspath(folder), *rel.split("/"))  # the attach tool runs it from anywhere
    pick = "".join(" --picture %s=%s" % (short(p[0]), PICK) for p in pics)
    if update is None:
        if holds is not None:
            return None, None, ('--holds is for a page this brief has been sent to, and work.md does not record one. Fix: add the `- %s:` '
                                'line the note gave under "### Published" in work.md, filled in from the reply that made the page, then '
                                'run this command again.' % os.path.basename(copy)[:-3])
        tail = _attach(whole, pics) + [GET_PAGE % "the page you made",
                                                            "Then run this command again: %s %s%s" % (again, ASK_HOLDS, pick)]
        body = [l for l in note if not l.startswith("Diagram:")]
        return body[:len(head)] + [IN_TWO] + body[len(head):] + tail, None, None
    named = _named(update)
    if holds is None:
        return head + [NOT_YET, GET_PAGE % named] + _attach(whole, pics) + [
            "Then run this command again: %s %s%s" % (again, ASK_HOLDS, pick)], None, None
    missing = [short(p[0]) for p in pics if short(p[0]) not in given]
    if missing:
        return None, None, ("--holds goes with each picture's fileId, and %s has none. The note's Attach line says how to get it. Fix: "
                            "run it again with %s." % (", ".join(missing), " ".join("--picture %s=%s" % (n, PICK) for n in missing)))
    foreign = [IN_WORDS.get(f, 'something the page calls "%s"' % f) for f in holds if f not in OURS + (COMMENT_MARK,)]
    if foreign:
        what = ", ".join(dict.fromkeys(foreign))
        return head + ["Send as: nothing. Page %s holds %s, which this brief does not hold." % (page_id, what), STOP,
                       "Reply: Page %s holds %s, put there by hand. Sending the brief again would remove it. Take it off the page, "
                       "then ask me to send again." % (page_id, what)], None, None
    if COMMENT_MARK in holds and getattr(args, "comment", None) is None:
        keep = ' --holds "%s"%s' % (",".join(holds), "".join(" --picture %s=%s" % (n, fid) for n, fid in given.items()))
        return head + [NOT_YET, COMMENTS % named,
                       "Then run this command again, with one --comment for each span (--comment none if there is none): %s%s %s"
                       % (again, keep, ASK_COMMENT)], None, None
    give = [GIVE % n for n, fid in given.items() if fid == "none"]
    # Our picture is ac:image with ri:attachment; a house's logo by its address is ac:image alone (the run of 2 December), so a
    # page holding only the logo is one markdown can hold.
    if not comments and "ri:attachment" not in holds and all(fid == "none" for fid in given.values()):
        # Nothing on the page that markdown cannot hold and no picture to place: the markdown copy goes, as before. A page
        # made from the records as they are already holds it, so nothing more is sent (ADR 0067).
        if pics and current:
            return head + ["Send as: nothing more. Page %s already holds the brief, as the markdown sending left it." % page_id] \
                + give + [_check_line(copy, args)], None, None
        return [l for l in note if not l.startswith("Diagram:")] + give + [_check_line(copy, args)], None, None
    figures = {p[2]: (short(p[0]), given[short(p[0])]) for p in pics if given[short(p[0])] != "none"}
    body, missed = pagehtml.keep_comments(pagehtml.write_html(lines, figures, page_id), comments)
    said, stop = _lost_comment_lines(missed, page_id)
    if stop:
        return head + said, None, None
    html_rel = copy[:-3] + ".html"
    out = [("Body: the whole text of %s, as an HTML body, with the snapshot token of your read of the page" % html_rel)
           if l == MARKDOWN_BODY % copy else l for l in note if not l.startswith("Diagram:")]
    return out + give + ([DIAGRAM_PLACED] if figures else []) + said + [_check_line(copy, args)], body, None


def arrived(args, got, face):
    """`bundle <face> --outbox --arrived <file>`: compare what a page or item holds, read back as markdown, with the copy that
    was sent to it, and print one line: as prepared, or each difference and the next step (ADR 0067). A page is compared
    exactly, apart from white space at the very end: a page read as markdown gave back the copy byte for byte, also when it
    was sent as HTML with a picture. A tracker item is compared by its blocks, as its tool writes lists its own way."""
    store, folder, record, house, _, name, path = got
    rel = facetable.face_file(face, record)
    copy = os.path.join("outbox", os.path.basename(rel))
    try:
        with open(os.path.join(folder, args.arrived), encoding="utf-8") as f:
            given = f.read().replace("\r\n", "\n")
        if record is None and given.lstrip().startswith("<"):
            print("ba bundle: %s holds HTML, and the check compares the page read as markdown. Fix: read the page as markdown, with "
                  "its full body, save only the text of its body there, changing nothing, then run this command again." % args.arrived,
                  file=sys.stderr)
            return 2
        if given.lstrip().startswith("{"):  # in the one-run look the whole reply of a read was saved, and took four calls to put right
            print("ba bundle: %s holds the whole reply, not the text it was to hold. Fix: save only the text of the page's body, or of "
                  "the item's description, changing nothing, then run this command again." % args.arrived, file=sys.stderr)
            return 2
        with open(os.path.join(folder, copy), encoding="utf-8") as f:
            text = f.read().replace("\r\n", "\n")
    except OSError as e:
        print("ba bundle: %s cannot be read. Fix: save what was read back there, then run it again." % e.filename, file=sys.stderr)
        return 2
    items = lambda t: pagehtml.copy_items(t.rstrip("\n").split("\n"))
    work = next((r for r in workspace.read_workspace(folder)["records"] if r["kind"] == "work"), None)
    if record is None:
        item = last_sent(work).get(face["name"])
        if not item:  # checked before the sending was recorded: the line would name no page
            print('ba bundle: work.md records no page for the %s, so the check cannot name it. Fix: add the `- %s:` line the note '
                  'gave under "### Published" in work.md, filled in from the reply that sent it, then run this command again.'
                  % (house.words().get(face["word"]), face["name"]), file=sys.stderr)
            return 2
        where = "Page %s" % item["page"]
        text = pagehtml.without_images(text)  # a read as markdown never shows a picture by its address, such as the logo
        found = [] if given.rstrip() == text.rstrip() else (pagehtml.differences(items(text), items(given)) or [_first_line(text, given)])
    else:
        where = "Item %s" % recordstore.value(record, "tracker")
        found = pagehtml.differences(items(text), pagehtml.read_page(given)["items"])
    # What the person is told is one short line, printed last, after the line that says the reply ends with it, the shape of the
    # other reply lines: in the one-run look the model gave a fragment of a longer line.
    # The `Comment:` lines the sending note gave are given again here, so the reply ends with them and the Arrived line.
    said = []
    if record is None and os.path.isfile(os.path.join(folder, comments_file(copy))):
        with open(os.path.join(folder, comments_file(copy)), encoding="utf-8") as f:
            said = [l for l in f.read().splitlines() if l.startswith("Comment: ")]
    if found:
        first = found[0] if len(found[0]) <= 140 else found[0][:137] + "..."
        last = "Arrived: not as prepared. %s: %s%s." % (where, first, "; and %d more" % (len(found) - 1) if len(found) > 1 else "")
        print("\n".join([_check_again(said + [last])] + said + [last]))
        return 0
    sent_html = os.path.join(folder, copy[:-3] + ".html")
    n = 0
    if record is None and os.path.isfile(sent_html):
        with open(sent_html, encoding="utf-8") as f:
            n = len([i for i in pagehtml.read_page(f.read())["items"] if i[0] == "picture"])
    last = "Arrived: as prepared. %s holds the brief%s." % (where, ", its %s with it" % status._plural(n, "picture") if n else "")
    print("\n".join([_ends_with(said + [last])] + said + [last]))
    return 0


def _first_line(want, got):
    """The first line where the read differs from the copy, for a difference the blocks do not show (white space inside a line)."""
    a, b = want.rstrip().split("\n"), got.rstrip().split("\n")
    cut = lambda s: s if len(s) <= 60 else s[:57] + "..."
    for i, (x, y) in enumerate(zip(a, b), 1):
        if x != y:
            return 'line %d: expected "%s", found "%s"' % (i, cut(x), cut(y))
    return "line %d: %s" % (min(len(a), len(b)) + 1, "the page holds more" if len(b) > len(a) else "the page ends there")


def send(args, got, face, again):
    """`bundle <face> --outbox`, after the brief is made: write the copy to send and the note, and print the note."""
    store, folder, record, house, _, name, path = got
    rel = facetable.face_file(face, record)
    words = house.words()
    with open(os.path.join(folder, *rel.split("/")), "rb") as f:
        sent = f.read()  # the brief in faces/ is the copy: one text (ADR 0026)
    final = sent.decode("utf-8").replace("\r\n", "\n")
    sk = facetable.build_face(store, house.template(face, name).replace("\r\n", "\n"), name, words, where=path, feature=record,
                    face=face, house=house)
    carried = bundle._carry(sk, final)
    lines = final.rstrip("\n").split("\n")
    live = workspace.read_workspace(folder)
    work = next((r for r in live["records"] if r["kind"] == "work"), None)
    empty = len(sk["slots"]) - len(carried)
    copy = summary_copy(record) if face is facetable.FACES["summary"] else os.path.join("outbox", os.path.basename(rel))
    files = {copy: sent}
    pics = pictures_of(lines, sk)
    if record is None:
        name_of_work = next((r["name"] for r in store["records"] if r["kind"] == "work"), "")
        page, title = getattr(args, "page", None), getattr(args, "title", None)
        answer = ("page", page) if page else ("title", title) if title is not None else None
        note = _page_note(face, store, work, house, copy, sk, empty, "%s: %s" % (name_of_work, words.get(face["word"])), answer,
                          getattr(args, "plain_again", again))
        to_page = "Send as: a Confluence page" in note
        update = any(l.startswith("Update: page") for l in note)
        if "```mermaid" in lines and to_page and not pics and not update:  # what the page will do to a picture drawn on it by hand (ADR 0038)
            note.append(DIAGRAM_CREATE)
        if to_page and (pics or update):
            sent_to = last_sent(work).get(face["name"])
            note, body, wrong = _page_steps(args, folder, note, copy, lines, pics, sent_to["page"] if sent_to else (page or ""),
                                            bool(sent_to) and not page and sent_is_current(store, sent_to))
            if wrong:
                print("ba bundle: " + wrong, file=sys.stderr)
                return 2
            if body is not None:
                files[copy[:-3] + ".html"] = body
            if pics and (any(l.startswith(("Attach:", "Give the person:")) for l in note) or body is not None):
                files.update((rel_, data) for rel_, data, _ in pics)
        elif to_page:
            note.append(_check_line(copy, args))
    elif face is facetable.FACES["summary"]:
        note = _summary_note(store, house, copy, sk, empty, record)
    else:
        attach = None
        thin = os.path.join(folder, *facetable.face_file(facetable.FACES["summary"], record).split("/"))
        if face is facetable.FACES["handover"] and bundle.has_summary(house) and os.path.isfile(thin):
            attach = summary_copy(record)  # the summary in faces/ is the copy, as the brief is: one text
            with open(thin, "rb") as f:
                files[attach] = f.read()
        note, business = _handover_note(face, store, work, house, copy, sk, empty, record, again, attach)
        if business is not None:
            files["outbox/business-%s.md" % record["id"]] = business
    note = _with_label(note, face, copy)
    if record is not None and face is not facetable.FACES["summary"]:
        item = next((m.group(1) for m in (re.match(r"^Update: item (\S+), body: the whole text of %s\b" % re.escape(copy), l)
                                          for l in note) if m), None)
        if pics and item:
            note = _attach_to_item(note, copy, pics)
            files.update((rel_, data) for rel_, data, _ in pics)
        if item:
            note.append(_check_line(copy, args, item))
    handed = _hand_over_pictures(note, pics) if pics else None
    if handed:
        note = handed
        files.update((rel_, data) for rel_, data, _ in pics)
    stale = os.path.join(folder, copy[:-3] + ".html")  # once the page is sent as markdown, an HTML body of an earlier sending is not its
    if copy[:-3] + ".html" not in files and os.path.isfile(stale) and any(  # body, so the Arrived line names no picture; a stop keeps it
            l == MARKDOWN_BODY % copy or l.startswith("Send as: nothing more") for l in note):
        os.remove(stale)
    for other in [k for k, v in files.items() if k != copy and isinstance(v, bytes) and b"\n> {slot:" in v]:
        thin_rel = facetable.face_file(facetable.FACES["summary"], record)  # the summary made beside the brief has a passage still to write
        note.insert(2, "Not ready to send: a slot in %s is still to be written. Write it there, then run this command again so "
                       "%s holds it: %s" % (thin_rel, other, again))
    if empty:  # a copy made before its passages are written is not the brief: say so, and how to make it again
        note.insert(2, "Not ready to send: %s in %s %s still to be written. Write %s there, then run this command again so the copy "
                       "holds %s: %s" % (status._plural(empty, "slot"), rel, "is" if empty == 1 else "are", "it" if empty == 1 else "them",
                                         "it" if empty == 1 else "them", again))
    note = [l for l in note if not l.startswith(REPLY_LAST)] + [l for l in note if l.startswith(REPLY_LAST)]
    files[copy[:-3] + ".note.md"] = "\n".join(note) + "\n"
    said = [l for l in note if l.startswith("Comment: ")]
    if said:
        files[comments_file(copy)] = "\n".join(said) + "\n"
    elif os.path.isfile(os.path.join(folder, comments_file(copy))) and any(l.startswith("Check:") for l in note):
        os.remove(os.path.join(folder, comments_file(copy)))  # a sending with no such line: the last one's are not this one's
    os.makedirs(os.path.join(folder, "outbox"), exist_ok=True)
    for rel_name, text in files.items():
        with open(os.path.join(folder, rel_name), "wb") as f:
            f.write(text if isinstance(text, bytes) else text.encode("utf-8"))
    print(files[copy[:-3] + ".note.md"], end="")
    return 0


# ---------------------------------------------------------------------------
# The test landing (ADR 0026): the helper's made-up records, made through the house, for the person to see
# on their own site before a place is trusted.
# ---------------------------------------------------------------------------

LANDING_LINE = "Landing test from the BA skills. Made-up content, safe to delete."
_LANDINGS = (("sign-off brief", "Sign-off brief", "signoff"), ("delivery board", "Delivery board", "handover"),
             ("business board", "Business board", "business"))


def _landing_bodies(house, store, feature):
    """{name: text} of the three test bodies through this house, each opening with the landing line."""
    words, out = house.words(), {}
    for key, face in ((k, facetable.FACES[k]) for k in ("signoff", "handover")):
        form = housefiles._pick_template(face, house, "")[0]
        sk = facetable.build_face(store, house.template(face, form).replace("\r\n", "\n"), form, words, where=house.where("templates/" + form),
                        feature=feature if face["for"] else None, face=face, house=house)
        filled = {i: ["A passage written for this brief goes here (landing test)."] for i in range(len(sk["slots"]))}
        out[key] = [LANDING_LINE, ""] + bundle._fill(sk, filled).rstrip("\n").split("\n")
    out["business"] = [LANDING_LINE, "", _business_body(store, None, house, feature).rstrip("\n")]
    return {k: "\n".join(v) + "\n" for k, v in out.items()}


def landing(args):
    """`ba bundle landing --house <house>`: write the test bodies of the sections not yet proved, and print the note."""
    if not args.house:
        print("ba bundle: landing needs --house <the house>: the folder, or the file that holds it as a pack, whose places "
              "are to be tested. Fix: %s bundle landing --house house.md" % findings.BA, file=sys.stderr)
        return 2
    own = housefiles._open(os.path.abspath(args.house))
    if own is None:
        print("ba bundle: --house names '%s', and there is no such folder or file. Give the house: a folder that holds "
              "words.md and templates/, or the file that holds them as a pack." % args.house, file=sys.stderr)
        return 2
    where = workspace.find_workspace(args.folder)  # a Work here may name its own parent page (ADR 0038)
    work = next((r for r in workspace.read_workspace(where)["records"] if r["kind"] == "work"), None) if where else None
    house = housefiles.House(os.path.abspath(args.house), own, work)
    store, feature = shapes._sample()
    dest, types = house.places(), dict(zip(("business board", "delivery board"), housefiles.feature_types(house)))
    sec = dest["sections"]
    proved, unset, todo = [], [], []
    for name, shown, key in _LANDINGS:
        if not housefiles.section_is_set(dest, name) or (name != "sign-off brief" and not types[name]):
            unset.append(name)
        elif housefiles.landing_state(dest, name, types.get(name))[0] == "proved":
            proved.append(name)
        else:
            todo.append((name, shown, key))
    out = ["Landing test: made-up content, safe to delete. Sections already proved are left out."]
    if proved:
        out.append("Already proved, left out: %s." % ", ".join(proved))
    if unset:
        out.append("Not set, so not landed: %s." % ", ".join(unset))
    if not todo:
        out.append("Nothing to land: every section that is set is proved.")
        print("\n".join(out))
        return 0
    bodies, words, files = _landing_bodies(house, store, feature), house.words(), {}
    got = lambda name, k: sec[name][k][0]
    for n, (name, shown, key) in enumerate(todo, 1):
        rel = "outbox/landing-%s.md" % key
        files[rel] = bodies[key]
        title = "%s (landing test, safe to delete)" % (words.get("Sign-off brief") if key == "signoff" else feature["name"])
        out += ["", "Landing %d: %s" % (n, name)]
        if key == "signoff":
            out += ["Title: " + title, "Create under: " + _where_page(dest), "Body: the whole text of %s, as written" % rel]
            fill, line = "<page ID> and <link>", "- Landed: %s, parent %s, test page <page ID>, <link>" % (baseline._today(), got(name, "parent page id"))
        else:
            out += ['Create: an item of type %s in project %s, title "%s", body: the whole text of %s' % (types[name], got(name, "project key"), title, rel)]
            fill, line = "<key> and <link>", "- Landed: %s, %s, %s, test item <key>, <link>" % (baseline._today(), got(name, "project key"), types[name])
        kept = 'destinations.md' if own.form != "a pack" else 'the "=== destinations.md ===" part of %s' % os.path.basename(own.path)
        verb, old = ("write", "in place of the Landed line there, ") if "landed" in sec[name] else ("add", "")
        if key == "signoff" and dest["own"]:  # the Work's own page: the proof is written on the Work, not in the house
            out += ['Then, once the person says yes, %s under "### Destinations" at the end of the Work record in work.md, %sfilling %s '
                    "from the reply:" % (verb, old, fill), line]
            continue
        out += ["Then, once the person says yes, %s under \"## %s\" in %s, %sfilling %s from the reply:" % (verb, shown, kept, old, fill), line]
    files["outbox/landing.note.md"] = "\n".join(out) + "\n"
    folder = os.path.abspath(args.folder or ".")
    os.makedirs(os.path.join(folder, "outbox"), exist_ok=True)
    for rel, text in files.items():
        with open(os.path.join(folder, rel), "w", encoding="utf-8", newline="") as f:
            f.write(text)
    print(files["outbox/landing.note.md"], end="")
    return 0
