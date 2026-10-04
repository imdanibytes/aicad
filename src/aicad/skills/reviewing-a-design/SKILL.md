---
name: reviewing-a-design
description: Use when a design is modelled and you are about to say it is done: review it as a stranger would, or hand this skill to a sub-agent to review it for you.
---

# Reviewing a design

A design that builds and passes its checks is not yet a design a maker
would accept. Before you say it is done, review it as a stranger would:
someone who did not write the model, reads the user's words first, then
measures and walks the object rather than trusting the code. The misses
that matter are found that way: a size read from a param, not the model;
a screw that runs into another; a part that cannot be put in or taken out.

## Check

- [ ] intake: The intake (the docstring) was re-read against the user's words: every size, purpose and constraint they gave is in the model, or the departure is stated; the alternative compared is one the user's words leave open, and each fact about a bought part (a size, a layout, a behaviour) names its datasheet or catalog.
- [ ] views: The views a stranger would need were rendered and looked at (iso, front, and a section through each joint or opening that matters), and each is named in the answer.
- [ ] sizes: Each size the user gave is measured on the built model (aicad measure), with the command and its result in the answer; a wall is measured between features (each hole's, insert's and boss's wall to the nearest outside face and the nearest other cut), not taken from min_wall().
- [ ] evidence: For every Check item of every listed skill the evidence was found (a check() by name, a measure, a render, a line of code), or what is missing is said; every fastener is followed end to end (its head's seat, its clearance, its thread or insert, its length, its far end), and a check that compares params with params counts as no evidence about the model.
- [ ] break-checks: Each check() was tried against a broken model: a param that should fail it was overridden (aicad build FILE -o key=value) and the check failed; a check that cannot fail is rewritten, or its margin justified.
- [ ] objections: The objections a reviewer would raise are listed in the answer, and each is answered or fixed; the object's life is walked (made, put together and installed, used, taken apart), and each reach or removal is shown on the model, not argued.

## Decide first

| what you review | what a stranger needs to see | in aicad |
|---|---|---|
| any object | the whole, from a corner and from the front | `aicad render FILE --views iso,front` |
| a joint, a groove, a lid's lip | a section through it, square to the joint line | `--section xy:20` (the plane, then its offset in mm) |
| an opening, a socket, a hole for a screw | a section through its axis | `--section xz:0`, or `--highlight PATH` |
| a fit, a sliding part | the gap, measured | `aicad measure FILE "distance(a, b)"` |
| a size the user gave | the built model's size | `"bbox(part)"`, `"distance(a, b)"` |
| a check() | it fails when its param is broken | `aicad build FILE -o key=value` |

Rules in `resources/decisions.md` (its "Lenses" section: five habits that
find what reading misses); numbers in `resources/numbers.md`.

## Steps

1. **Re-read the intake.** Put the user's words beside the docstring. Tick
   each size, purpose and constraint they gave against the model; a
   departure is stated, not hidden. An option compared must be one their
   words leave open (a fixed divider is no option when they asked to lift
   it out). A bought part's size, layout or behaviour (a board's connector
   positions, a screw's head height) names its datasheet or catalog, never
   memory: `aicad catalog M3` prints the catalog's.
2. **Render the views a stranger would need.** `aicad render FILE --views
   iso,front`, then a section through each joint or opening that matters:
   `--section xz:0` cuts on the xz plane at y = 0mm. Look at each image, and
   name each in your answer with what it shows.
3. **Measure each size the user gave** on the built model:
   `aicad measure FILE "bbox(desk_tray.tray)"`, `"distance(a, b)"`. Put the
   command and its result in the answer. Measure walls between features too:
   each hole's, insert's and boss's wall to the nearest outside face and the
   nearest other cut. `min_wall()` passing is not that measurement.
4. **For each Check item, find the evidence**, for every skill the build
   lists: a check() by name, a measure, a render, a line of code; or say what
   is missing. Follow every fastener end to end: its head sits whole and flat
   (not running off a curved face), it clears each part it passes, it ends in
   a thread or insert, its length covers what it clamps plus the blind hole's
   depth, and nothing else is in its far end's path (a screw's tip meets a
   pocket cut from above, or another screw's hole). Each piece that
   carries or is carried has a port that states its load (`aicad inspect`).
   A bought part's size names its datasheet or catalog. A check that
   compares params with params says nothing about the model.
5. **Try to break each check.** Override a param past the limit the check
   guards, build, and see the check fail:
   `aicad build FILE -o desk_tray.slide=0.1mm`. A check that still passes
   cannot fail as written: rewrite it to measure the model (a `gap()`, a
   measure), or justify its margin in its name. A `gap()` is a distance,
   blind to the side it is on: pair it with `no_interference`.
6. **List the objections, then answer or fix each one.** Ask what a maker,
   a buyer and the user would. Walk the object's life: how each part is made
   (each feature reached in a named setup, or printed the way the docstring
   says), how it goes together and is installed (each part reaches its place
   along a real path: lowered in, slid in, passed through a hole), how it is
   used, how it comes apart; each fastener too, driven along a real path to
   a far end that meets nothing. Show a reach or a removal on the model: the
   thing modelled, its path measured (`"bbox(part.groove)"` open to the
   rim). Fix what fails; answer the rest in the answer.

## Handing it to a sub-agent

A fresh agent sees what you no longer can. Give it:

- the project's path and the part file;
- the user's words, as they gave them;
- this skill: `aicad skill reviewing-a-design`.

Ask back the six Check items above, each with its evidence: the command
and its result, the render's file, or the line of code; and the objections,
each answered or left open. The reviewer edits nothing: it reads, builds,
renders and measures (`-o` overrides change no file), and reports. You
decide the fixes, make them, and review again.

## Sounds like

| the user says | they mean |
|---|---|
| "check it over", "is this right?" | this skill, all six items |
| "would a carpenter build it like that?" | the objections: walk its life as a maker would |
| "are you sure it fits?" | measure it; break the check that guards it |

More in `resources/sounds-like.md`.

## Known limits

- A review finds what a stranger can see and measure. It does not replace a
  test print, a test fit or a datasheet: say which of those is still due.

## Resources

- `resources/decisions.md`: what to show per kind of object, when a check's margin is right, and the five lenses.
- `resources/numbers.md`: the views per joint, a check's tolerance, how far to break a check, with sources.
- `resources/sounds-like.md`: a user's words, and the review they ask for.
- `example/`: a printed desk tray with a lift-out divider, its docstring ending with the review.
