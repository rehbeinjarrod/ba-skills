# Reporting a problem

The people who build these skills learn what went wrong only from what a report tells them. This page says what a report needs to hold to be usable, and what must never be in one.

The plugin itself sends nothing. It has no way to report for you, and nothing in it passes your work to the people who build it.

## A useful report says four things

1. **Which release.** In a terminal, from the plugin's folder, run `python3 helper/ba.py --version`; from anywhere else, `python3 <plugin folder>/helper/ba.py --version`. Give the line it prints, such as `ba-skills 0.4.0`. The plugin folder is `~/.cursor/plugins/local/jarrodrehbein` in Cursor; in Claude Code it is `~/.claude/plugins/cache/ba-skills/jarrodrehbein/` and then a folder named for the release. Do not ask the assistant which release it has: it can give a number that is not yours.
2. **What you were trying to do.** A sentence or two, such as "I wanted a brief for engineers for one feature."
3. **What the tool did.** What you saw, in your own words. If you got the job done another way, say how: a workaround is treated as a fault in the tool.
4. **What you expected.**

First look under "Known problems" at the top of [CHANGELOG.md](CHANGELOG.md). It may already be there.

## A report must never contain anything from a workplace

- no real names of people
- no transcripts
- no briefs
- no screenshots
- no organisation's name

Show the problem with invented stand-ins: a made-up library that lends books, people called Sam and Priya, three made-up requirements. If it shows only on real material, describe the shape of that material and nothing more: "about 20 requirements in 12 features, and a house with one short template".

A report that holds workplace material cannot be used.

## If you use the plugin at work

What happened on a job at work belongs to your workplace, so do not post it on the public repository. Tell the person there who looks after your organisation's copy of the plugin, in the same four points. What leaves your workplace is theirs to decide.
