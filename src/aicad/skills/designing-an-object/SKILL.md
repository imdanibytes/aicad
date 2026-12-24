---
name: designing-an-object
description: Use when designing any object with aicad, from a request in a user's own words to a finished, checked model: the workflow (intake, options, pieces, model, check, explain) that every other skill plugs into.
---

# Designing an object

The workflow for every design. Other skills say how one kind of thing is
conventionally made; this one says how to get from a request to a model a
maker would recognise, and how to show it holds. Read it first, then the
skills your build lists, and `working-to-a-standard` for a part made to a
published standard (a build lists it once a part follows a spec card or
names one; otherwise read it by name).

## Check

- [ ] intake: The part file's docstring records the purpose, what it holds or carries, how plain or fancy, and the known constraints (sizes, process, material, tools, fixings), each marked given or assumed.
- [ ] options: The docstring lists at least two options considered, the one chosen, and why; where two structures are both plausible (a finger joint or a rebate, a bracket or a cleat), both are modelled and the why cites aicad compare of them (its numbers and differences).
- [ ] pieces: One Part per physical piece, each with its process and material; an Assembly places them (one-piece objects are one Part).
- [ ] loads: Every port where the object carries something or is carried states load=, pointing into the face (the force the mating part puts on it), on a face that really bears there: no load-unsupported warning (inspect shows each port's load); a part carried on a hole-pattern port (which takes no load=) states it on a face port at the same interface; a lid resting on its box needs none.
- [ ] skills-answered: Every Check item of every skill the build lists is answered with evidence (a measure, a render, a check() or the line of code), or marked not applicable with the reason (a hook has no shelf to fix).
- [ ] checks-pass: The build is ok at edit while working, and `aicad run verify` (the heavy build of the project's target: aicad help tasks) is ok before calling the design done (only a heavy pass is a pass of the design: aicad help levels): start it as a job, `aicad run verify --async`, when a design is ready, carry on, and read it with `aicad jobs wait` (aicad help jobs); every check passes, and every warning is fixed or allowed narrowly (allow(..., on=port)) with a reason.
- [ ] measured: Each size the user gave is measured on the built model (aicad measure) and matches.
- [ ] explained: The answer says where the design departs from a skill's convention, and why.

## Decide first

- **Who decides what.** The user decides purpose, sizes and look; you decide
  structure, joints and fixings, from the skills. If the user gave no answer
  you need, assume the conventional one and mark it assumed.
- **The load decides the shape.** Before drawing, say where each force comes
  from and goes to. A shelf bracket, a hook, a printed part's orientation and
  a joint all follow from it (`mounting-and-bracing`).
- **Conventional first.** Model the object the way it is usually made
  (`resources/decisions.md`). A shortcut that builds is not the design: a
  plain butt corner, a hole sized to the socket, a bracket upside down.
- **Cheap evidence first.** A `check()` or `aicad measure` settles a size; a
  render settles orientation. Do not argue from the code alone.

## Steps

1. **Intake.** Write the docstring's intake (the Check's `intake`): purpose,
   what it holds or carries, plain or fancy, constraints. Mark each line
   `given` or `assumed`. `resources/intake.md` has the questions.
2. **Options.** Name two or more ways to make it (a different structure, joint
   or process), pick one, say why in the docstring. When two structures are
   both plausible, model each (two part files, or one file under different
   `-o` overrides when only sizes change) and compare them. `-o` overrides
   only a `Length` or `Angle` param (or a catalog type, `-o bolt=M4`); a
   plain attribute (`-o corner=finger`) is `unknown-param`, and a feature
   sized to nothing is `no-effect`. A different structure is a subclass in
   a second file passed to `compare`; keep an option that cannot build out
   of `parts/`, since `aicad test` builds every file there:
   `aicad compare parts/box.py --option "rebated parts/box_rebated.py"`
   builds both and writes one sheet: the renders side by side, size, mass,
   part count, which checks and lints pass, and what differs (parts, params,
   joints). Cite its numbers in the why. Mockups from image generation or
   a web search stay outside aicad.
3. **Pieces.** One `Part` per physical piece, bought-in ones too (`process =
   "none"`). An `Assembly` makes them, `attach()`es each to what holds it, in
   order (`examples/monitor_stand.py`), and `drill()`s what it stands on under
   its holes; a repeat is a list, `.at()` only for the first; no body of its own.
4. **Model.** For each piece, follow the skills that cover it: joints from the
   wood kit (`making-joints`), holes from a hole spec (`hole.clearance()`,
   `hole.insert()`: `aicad help holes`), `fit()` or a `Plug`
   (`fitting-parts`), boards in cases
   (`housing-electronics`), brackets and hooks (`mounting-and-bracing`),
   printed parts (`designing-for-fdm`), machined parts (`machining-parts`), castings (`designing-castings`),
   and a standard's sizes (`working-to-a-standard`).
   Declare a port wherever the object carries or is carried, with its load:
   `self.port("seat", self.body.side["seat"], load="down")`. The load
   points into the face, the force the mating part puts on it: `"down"` on
   a face something rests on, `"up"` on the underside of a part that rests
   on something (`resources/decisions.md`). A hole-pattern
   port (`self.port("fixings", self.screws, hardware=M4)`) takes no `load=`:
   state the load on a face port at the same interface, the face the holes
   pass through (`self.port("wall", self.plate.side["back"], load="up")`).
5. **Check.** Build at checkpoints, not after every edit: a build reruns the
   checks over what changed (a part edit: the plotter's 45s, a `measure` 4s), so settle
   each edit with `measure` or `render`, build once a batch is done, and fix
   every failure it lists before the next (`resources/when-to-build.md`).
   Add a `check()` for each rule aicad does not measure, with the rule in its
   name (`"arm 2/3 to 3/4 of the shelf's depth (typical)"`), computed from the
   model's own numbers; prefer a `gap()` or `aicad measure` where aicad can
   measure it. A trivially true `check("...", True)` proves nothing:
   bought-in hardware (hinges, a lid stay, anchors, screws) is a `buy(...)` in
   `checks()`, listed by `aicad export FILE --format fab`, not checked. A
   fastener the catalog lacks (a bed bolt, an anchor) is still modelled as its
   holes, as well as named: size them from a custom `Bolt(..., clearances=...)`
   and `clearance()` of it, or `fit(d, "clearance")`. The build's
   reply ends with the skills that apply and their Check items: answer every
   one, with evidence, or mark it not applicable and say why (a skill listed
   for a bolt has a bearing item).
6. **Explain.** In your answer: what you built, the evidence for each Check
   item, and where you departed from a convention, and why.

## Sounds like

| the user says | they mean |
|---|---|
| "make it strong", "it keeps breaking" | name the load and the joint or orientation that carries it |
| "simple", "nothing fancy" | the plainest conventional design, not a shortcut |
| "it must fit X" | a size given: measure it on the model |

More in `resources/sounds-like.md`.

## In aicad

- `aicad skill NAME` reads a skill; `aicad skill NAME --example` its example.
- `aicad inspect FILE` lists parts, processes, materials, ports and loads.
- `aicad measure FILE "distance(a, b)"`, `"bbox(part)"`, `"mass(part)"`.
- `aicad render FILE --views iso,front` and `--section xz:0`.
- `inspect`, `measure`, `render` run no checks: seconds. `aicad build` runs them
  all (`--only cables_ok`, `--skip reach`: partial, never a pass; `--brief`: no
  part tree, so no `| cut`): a sub-assembly alone (`aicad build lib/axis.py:Axis`),
  the whole at checkpoints, a long one in the background (`resources/when-to-build.md`).
- `aicad compare A.py B.py`, or `--option "thick FILE -o wall=3mm"`: options
  side by side, with their numbers and differences (`-o` takes Length and
  Angle params only; a structural option is a second file).
- `self.allow("code", reason="...", on=self.port_name)` covers one port only; a genuine misfire only, never a fix.
- In zsh on macOS: quote globs (`--include='*.md'`), write `echo ----` (never `echo ====`), give each `-o` its own word, edit files with the Edit tool (not GNU `sed -i`), and run a long build in the background, not after `sleep` (`docs/guide/claude-code.md`, "The shell").

## Resources

- `resources/intake.md`: the intake questions, and what to assume.
- `resources/decisions.md`: the workflow's decision rules.
- `resources/numbers.md`: the few numbers this skill uses, with sources.
- `resources/sounds-like.md`: a user's words, and the convention they mean.
- `resources/when-to-build.md`: which command answers which question, and when to build, with timings.
- `example/`: a printed wall hook with intake, options and loads.
