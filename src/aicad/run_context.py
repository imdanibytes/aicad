"""Every ContextVar aicad keeps, in one place (the design audit's P3): the ambient state of a build, a check run, a
lint or an action. Each is set for the length of one run (a `with`, a token reset) and read by the module named,
which imports it under its old name (`core.part._recording` is `part_recording`), so those names still work. A
worker gets them all through `contextvars.copy_context()`.

The check run's own state is one object, `aicad.check_run.CheckRun`, behind `check_run` here; the rest are hooks,
recorders and per-run stores too small to fold into it. A new piece of per-run state goes here, never into a
`ContextVar` of its own module (tests/architecture/test_audit.py). Pure Python: imports nothing of aicad."""
from collections.abc import Callable
from contextvars import ContextVar
from pathlib import Path

# --- the project and its profile ------------------------------------------------------------------------------------

# The root of the load running now (`project.build_file`, `project.load_part_class`).
project_root: ContextVar[Path | None] = ContextVar("project_root", default=None)
# The profile fields read while a part records (`Part.record()`): its cache key holds only these (spec §5.3).
profile_reads: ContextVar["set[str] | None"] = ContextVar("profile_reads", default=None)
# The profile in force (`profile.using`), None for the project's own.
active_profile: ContextVar["object | None"] = ContextVar("active_profile", default=None)
# Each project file read while a part records (`project.read_project_file` appends): `[root, path, sha256]`, the
# path joined to the root but not resolved, None for a file outside the root or that could not be read
# (`verdicts`).
verdict_reads: ContextVar[list[list[str | None]] | None] = ContextVar("verdict_reads", default=None)

# --- recording a part (core) ----------------------------------------------------------------------------------------

# The part whose `build()` is recording (`core.part`).
part_recording: ContextVar["object | None"] = ContextVar("recording", default=None)
# The overrides of the running `aicad.build()` (see `aicad.project`): an object with `apply(child)`, called when a
# child part is registered on its parent, before the child records. None outside a build with overrides.
build_overrides: ContextVar[object | None] = ContextVar("overrides", default=None)
# The features made while a part records (`core.graph`), so `record()` can name one made and never recorded
# (`self.x = []; self.x.append(Fillet(...))`, a bare `Fillet(...)` statement, a feature kept in a local or a custom
# object). None outside a build.
features_made: ContextVar[list | None] = ContextVar("made", default=None)
# `(frame, source)` while a Part class of the aicad package records (a kit's ready-made part, `mech.SpurGear`,
# `wood.ButtHinge`; `core.part.Part.record`; `errors.kit_recording`): its `record()` frame and the user's line that
# constructed it. A part records after the user's `build()` has returned, so below that frame the stack
# holds only aicad's caller (the CLI, a worker, a test), never the user's file.
kit_record: ContextVar[tuple | None] = ContextVar("_kit_record", default=None)
# The part whose checks() run (`kernel.measure._run_part` sets it while it declares and measures them;
# `core.declaration`).
checking_part: ContextVar = ContextVar("aicad_checking", default=None)

# --- hooks a build worker or the CLI installs -----------------------------------------------------------------------

# A progress hook (or None): `on_stage(stage, part)` is called as `part` starts to record (`"record"`, once per part:
# not again when a nested record returns to its parent), as the tree is linted (`"lint"`, the root), before each
# part's `checks()` (`"checks"`; again before each check it measures, with `check=`, its label, and `board=`, where
# checks run in parallel, the directory that says which are running, `aicad.board`) and before its `follows()` records'
# card rules (`"cards"`, M2e), from `core.part`.
# With `on_part` and `on_feature` (the `"evaluate"` stage, `kernel.evaluate`), the build worker reports them so a
# crash or timeout can say what was running (spec §5.6).
on_stage: ContextVar[Callable[..., None] | None] = ContextVar("on_stage", default=None)
on_part: ContextVar[Callable[[object], None] | None] = ContextVar("on_part", default=None)
on_feature: ContextVar[Callable[[object], None] | None] = ContextVar("on_feature", default=None)
# `on_test_file(target)` as `actions.run_tests` starts each part file (as `compare` starts each option's build
# and its render, and `sim` each step), so the CLI's time limit can bound each build (`aicad.supervise`).
on_test_file: ContextVar[Callable[[str], None] | None] = ContextVar("on_test_file", default=None)

# --- evaluating a part (the kernel) ---------------------------------------------------------------------------------

# `{feature: {PartPoint: (u, v)}}` of the part being evaluated (`kernel.evaluate._own_body` sets it;
# `kernel.points`), else None.
resolved_points: ContextVar[dict | None] = ContextVar("resolved_points", default=None)
# Each cutting feature's tool boxes while a part evaluates (`kernel.ops`): one box per tool (a `Holes` with several
# `at` points under one index has one per hole, not their union). `measure`'s `bbox()` of a feature clips a face the
# feature shares with another to them. None: not recording.
tool_boxes: ContextVar[dict | None] = ContextVar("tool_boxes", default=None)

# --- a check run ----------------------------------------------------------------------------------------------------

# The run being measured (`aicad.check_run.CheckRun`), None outside one.
check_run: ContextVar["object | None"] = ContextVar("aicad_check_run", default=None)
# The parallel checks (`kernel.check_pool`): the recipe set by `build_file` and taken by `_build`; the recipe this
# run may spread over; in a worker its `(tasks, out file)`; the `SplitCheck` being measured; and in a worker
# `(tasks, out file, root's line)`, taken by the worker's own `build_file` (never one its model code calls while
# loading).
check_recipe: ContextVar = ContextVar("aicad_check_recipe", default=None)
check_parallel: ContextVar = ContextVar("aicad_check_parallel", default=None)
check_work: ContextVar = ContextVar("aicad_check_work", default=None)
check_split: ContextVar = ContextVar("aicad_check_split", default=None)
check_order: ContextVar = ContextVar("aicad_check_order", default=None)
# Parallel part bodies (`kernel.part_pool`): in a worker `(tasks, out file, root's line)`, taken by the worker's own
# `build_file` (as `check_order`); that build's `(tasks, out file)`, taken by `_build`; the parent's `Fetch` while it
# evaluates; and `{path: seconds}` of each body the parent built itself, for the part times.
part_order: ContextVar = ContextVar("aicad_part_order", default=None)
part_work: ContextVar = ContextVar("aicad_part_work", default=None)
part_pending: ContextVar = ContextVar("aicad_part_pending", default=None)
part_timed: ContextVar[dict | None] = ContextVar("aicad_part_timed", default=None)
# `aicad.core.situation`: the case the checks and analyses are measuring now (a `Case`), None at rest
active_case: ContextVar["object | None"] = ContextVar("aicad_active_case", default=None)
# While something is measured in a case that runs in time, the times (s) at which what it reads is at its extremes.
case_moments: ContextVar[set | None] = ContextVar("aicad_case_moments", default=None)
# P4 (analysis layer spec §2.5): while a check measures, the assumptions of the solved facets it read
# (`analysis.kernel.backbone_reader` appends; `kernel.measure.run._run_declared` adds them to its record's inputs).
facet_inputs: ContextVar[list | None] = ContextVar("aicad_facet_inputs", default=None)
# With it, `(entity, why)` of each value it read that its analysis doubts: such a check does not pass (`not-shown`).
facet_doubts: ContextVar[list | None] = ContextVar("aicad_facet_doubts", default=None)

# --- lints and drawings ---------------------------------------------------------------------------------------------

# The build cache the CNC lints' findings are stored in while a build lints (`cnc_lints.storing`), else None.
cnc_findings_store: ContextVar = ContextVar("cnc_findings_store", default=None)
# While CNC findings are made: `(diagnostic, faces)` of each one made, for `cnc_lints._dump`'s face indices.
cnc_findings_faces: ContextVar[list | None] = ContextVar("cnc_findings_faces", default=None)
# The cables being humped over each other (`cables.kernel.crossings`), outermost first (a cable met again lies over
# itself, through others: a cycle).
crossings_laying: ContextVar[tuple] = ContextVar("aicad_crossings_laying", default=())
# `{part path: declarations}` a drawing gives instead of running the part's `drawing()` again
# (`drawing.kernel.drawing_dims.declarations_as`).
drawing_instead: ContextVar[dict | None] = ContextVar("aicad_drawing_instead", default=None)

# --- actions --------------------------------------------------------------------------------------------------------

# The build cache behind an action's build (the CLI's, the worker's: `aicad.cache.BuildCache`), so the build orders
# an exploded render runs replay from the check cache as `--only build_order` does; None without one.
action_cache: ContextVar = ContextVar("aicad_action_cache", default=None)


INHERITED = "part."  # a value a part inherits, as `aicad.profile.recording_reads` notes it: `part.material`


def note_inherited(attr: str) -> None:
    """Note a read of what a part and its owners declare as `attr` (`aicad.process._declared`), as `part.<attr>`
    beside the profile fields read (`aicad.profile.recording_reads`)."""
    reads = profile_reads.get()
    if reads is not None:
        reads.add(INHERITED + attr)
