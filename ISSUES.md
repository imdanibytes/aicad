# Writing issues

How to open an issue on aicad, for people and for AI agents alike. An issue is read cold: by someone who wasn't
there when it was found, months later, often by an agent that will try to fix it. Write it so that reader can
reproduce the problem, knows what done looks like, and can find the code without asking.

[Back to the README](README.md) · [CONTRIBUTING.md](CONTRIBUTING.md) · security problems go to [SECURITY.md](SECURITY.md), not an issue.

Issue numbers in `docs/superpowers/` and in commit messages before 2026-12-19 refer to the project's private
predecessor repository. Its open issues were recreated here, each naming its old number under Related.

## Before you open one

- **Search first**, open and closed (`gh issue list --search "<words>" --state all`). If one exists, add your case to
  it as a comment instead of opening a second.
- **One issue, one problem.** A list of five gaps found on one build is five issues, each linking the others under
  Related. A problem with parts that can land separately is still one issue with numbered parts only when they share
  one fix.
- **Reproduce it on the latest `master`** (or the latest release), and say which commit or version you used.

## The kinds

Every issue is one of four kinds, each with its label and title form.

| Kind | Label | It is | Title says |
|---|---|---|---|
| Bug | `bug` | aicad crashes, raises, gives a wrong number or a misleading message | what goes wrong, where: "`passages_ok` reads a sealed gland as a leak on a face seal" |
| Gap | `gap` | something aicad can't yet model, check or make | what can't be done: "No wire-EDM process: sharp inside corners read as CNC undercuts" |
| Slow | `slow` | it works but costs too much time or memory | the command, the object and the number: "`aicad measure --clearances` takes 6 min warm on the engine" |
| Test | `test` | a test that fails without a code change: flaky, load-dependent, platform-dependent | the test and how it fails: "`test_check_pool` fails under load: a worker misses its deadline" |

Titles are a plain statement of the problem, not a request ("Add X") or a label ("Belts"). Keep them under about 90
characters, and name the public API, command or lint where there is one.

## The body

Use these headings, in this order. Leave out a heading only where the template marks it optional.

```markdown
## Where it was found
The object or example, the command, and the commit or version. (`examples/engine`, `aicad build parts/engine.py`
at 5f00793.)

## What happens
What aicad does today. For a bug: the smallest part file or command that shows it, fenced, and the output it gives.
For a gap: what you tried to write and why it can't be said. For slow: the time or memory, the machine (cores,
OS), cold or warm, and a profile if you have one. For a test: the failing assertion and how often it fails.

## Expected
What should happen instead, from the model author's side: the call you would like to write, the number the
standard gives, the time you'd accept.

## Why it matters
What the problem costs now: a wrong part that would be made, a part-wide allow, a hand-written copy of the maths,
a check that can't be written, minutes on every build.

## Options (optional)
Ways to build it that you can see, with what each costs or rules out, and the files and functions it touches.

## Related (optional)
Other issues, specs (`docs/superpowers/specs/`), roadmap items, OpenCascade entries (`OCCT-NNN`).
```

Write it the way the guide is written ([writing-docs.md](docs/guide/writing-docs.md)): plain sentences, units on
every number, file paths and names in backticks, and a reading you can rerun rather than an impression. Don't
paste private hostnames, home directories, tokens or anyone's email.

## Labels

Each issue carries its kind and one or more areas. The areas match the test markers (`tests/<area>/`), so a fixer
knows which tests to run:

`kernel` (geometry and OpenCascade), `occt` (an OpenCascade bug with a repro), `core` (the modelling API),
`mech` (mechanisms, drives, fits), `structure` (frames, plates, stiffness), `fluid`, `electrics`, `drawing`,
`fab` (fab pack and export), `process` (processes and their lints: cast, mould, sheet, wood, ...), `catalog`
(parts, fasteners, cards), `cli` (commands, MCP, jobs), `docs`.

Add `good first issue` when the fix is small and the issue says where it goes.

## For AI agents

- Working in someone's project with aicad installed, draft the issue with `aicad feedback draft --kind <kind>
  --title ... --area <area> --body-file <file>` (or the MCP server's `feedback` tool), the body in the format above.
  The draft is scrubbed of paths, user and machine names, emails, addresses and keys, and saved in the project; tell
  the person its id. Only they send it: `aicad feedback send ID` shows it and opens GitHub's new-issue page filled in,
  for them to read and submit.
- Working on aicad itself, with your own access, open issues with `gh issue create --title ... --body-file ...
  --label <kind> --label <area>`, the body in the format above. One `gh` call per issue.
- When a build or a task hits a gap that isn't yours to fix, open an issue for it and carry on; say in your report
  which issues you opened.
- Name what you measured and how. Don't guess at causes you didn't check: write "not yet profiled" rather than a
  likely culprit stated as fact.
- End the body with the footer your tool adds, if it adds one; don't add a signature of your own.

## Closing an issue

An issue closes with the commit that fixes it: say "Fixes #NN" in the commit or pull request, or comment with the
commit, the test that now covers it, and, for a gap, the line of the spec's `## Outcome` that records it. A gap
closed only in part stays open, with a comment saying what is left. An issue that can't or won't be fixed closes with
the reason.
