"""The aicad MCP server (spec §6): `aicad mcp serve --stdio`.

Each worker action is an MCP tool: `build`, `test`, `inspect`, `measure`,
`query`, `render`, `export`, `drawing` (M9), `catalog` and `compare` (`options`,
a list of `{"name", "file", "overrides"}`, two or more, plus `root`, `out`
and `debug`). `find` (`words`: a string or a list) is `aicad help --find`,
the search over every reference page, exported name, skill, guide and
example (`aicad.help.find`), run in this process: it is pure. `run` (`task`,
`target`, `root`, `level`, `only`, `skip`, `on`, `fail_fast`, `overrides`) is `aicad run --json`: a project's task
(`aicad.tasks`) read in this process, each step a `build` (and an `export`) request to the worker under the task's
timeout; no task lists them. `run` with `async_` (and `new`) is `aicad run --async`: the job started (`aicad.jobs`,
the CLI's line and key) and its record returned at once, `{"job", "started"}`. `jobs` (`action`: list, show, wait,
cancel; `id`, `timeout`, `tail`, `root`) is `aicad jobs --json`, read in this process; `wait` waits at most the
server's limit per request (`server_timeout`), then returns the job as it stands. Their parameters mirror the CLI:
the building tools take `file`, `overrides`, `root` and `debug` plus the
action's own. A relative `file` (or `out`) is relative to `root` when given,
else to the server's working directory; the project root is found from
`file` as the CLI finds it.

Every reply is a `CallToolResult`:

- **text**: the CLI's text form (`aicad.replies`), which is compact, with
  sources relative to the project root. When the build is not ok it starts
  with a one-line status (`build FAILED — 1 error (bad-override), 0 checks
  passed`) and ends with the build's text form, whose own first line is its
  counts line (L1); passing checks are only counted unless `build` or `test` is given
  `checks="all"`. `inspect`, `measure`, `query` and `render` do not run
  the model's checks unless given `checks=true` (`render` with
  `highlight=["diagnostics"]` does, unless `checks=false`), as the CLI's
  `--checks`. The `build` tool's text ends with the
  skills block (`replies.skills_lines`: the skills the build points to and
  their Check items, M2d), then the cards block (`replies.cards_lines`:
  the cards it follows and their conventions as Check items, M2e), as
  `aicad build`'s does; no other tool's does. `skills=false` leaves both
  blocks out (D1), as `aicad build --no-skills` does.
- **structured content**: the CLI's `--json` payload. For a building tool
  it carries `build: {"ok", "errors", "warnings", "failed_checks"}` next
  to the action's output, so an action that worked on a failed build never
  reads as success; with `"checked": false` when the checks did not run.
- **images**: `render` and `query` with `render=true` return one PNG
  (`ImageContent`) per view, and also write it to `<root>/out/` (or `out`)
  as the CLI does. `compare` returns the CLI's text (the table, errors,
  failed checks, differences and the files written) and the sheet, the
  renders side by side, as one PNG; a failed option is a row, not an
  error, and fewer than two options is `bad-request`. `drawing` (M9)
  returns its first drawing's PNG, its files written under
  `<root>/out/drawings/` as the CLI writes them.

`isError` is set for an invalid request or an aicad-internal failure, and
only then (`REQUEST_ERRORS`, `_request_error`): a malformed param
(`bad-request`), an unknown file, class or part (`bad-target`), a refused
override (`bad-override`, `unknown-param`, or `unit-mismatch` naming an override key), a bad
expression, selector, path, view or export argument, a write failure under
the request's own `out`, or `worker-error` (the worker would not start, or
an aicad bug; the reply still carries the `build` block). A failed build or
failed checks is a normal result, as are `needs-body` and `not-measurable`
(an action on a failed build), `export-blocked`, and a worker crash,
timeout or cancellation: those come back with their diagnostic code
(`kernel-crash`, `kernel-timeout`, `worker-exit`, `cancelled`) and never
raise out of the server.

The server owns one `WorkerClient` (its limit per request `AICAD_TIMEOUT`
in the server's environment, else the CLI's default,
`aicad.supervise.DEFAULT_TIMEOUT`, 600s; 0 for none: `server_timeout`;
a timeout's message names the variable); the builds run in its worker process,
so this process never imports OCP or the kernel (the meta-test checks).
Requests are served one at a time. A cancelled MCP request calls
`WorkerClient.cancel()`, which kills the worker under it; the next request
starts a new one. A request cancelled before its worker call is in flight
is only marked and skips the call; while the worker starts, one helper
thread retries until the call is in flight or over. Logs go to stderr;
stdout carries only the protocol.

The reference resources are made from the help's topics, never listed here: `aicad://reference/<topic>` is the
text of `aicad help <topic>` for every `aicad.help.pages.TOPICS` entry, the core's (each with the description
`_CORE_TOPICS` gives it) and each kit's (from the help file the kit ships, `aicad.help.kit_files`, so the core names no
kit), read through `aicad.help.pages.topic_text`; `aicad://reference` is the index of `aicad help` alone
(`help_index_text`); all are `text/plain` (tests/test_help_discovery.py checks one per topic). The skills (M2d,
`aicad.skills`, pure): `aicad://skills` is the index (`aicad skill`,
`text/plain`), and the templates `aicad://skills/{name}` a skill's
`SKILL.md` (`aicad skill NAME`, `text/markdown`),
`aicad://skills/{name}/resources/{file}` one of its resources (`aicad skill
NAME FILE`, `text/markdown`) and `aicad://skills/{name}/example` its example
project (`aicad skill NAME --example`, `text/plain`), each byte-equal to the
CLI's output. A skill, resource or example that does not exist is a
not-found resource error whose message lists what there is; a skill that
does not load is a resource error naming its folder. The spec cards (M2e,
`aicad.cards`, pure): `aicad://cards` is the index (`aicad card`,
`text/plain`) and the template `aicad://cards/{name}` one card (`aicad card
NAME`, `text/plain`: indented text, not Markdown), the same text
(`replies.card_index_text`, `card_text`); a name no card has is a
not-found resource error naming the close matches; a card module that does
not import is listed as broken in the index, the others still served, and
reading it (or a card that cannot be described) is a resource error. The prompts `design`
(`object`, and optionally `process` and `material`: read and follow the
`designing-an-object` skill) and `review-structure` (`file`: review it
against the Check items of the skills its build lists) are `aicad.prompts`.

With `AICAD_MCP_DEBUG=1` in the environment the server also has an
`aicad_debug` tool that reports its pid, its worker's pid, and whether OCP
or the kernel is loaded in the server process (the end-to-end test uses
it)."""
import logging
import os
import sys
import threading
from functools import partial
from pathlib import Path
from typing import Annotated, Literal, NotRequired, TypedDict

import anyio
import anyio.to_thread
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ResourceError, ResourceNotFoundError
from mcp.types import CallToolResult, ImageContent, TextContent, ToolAnnotations
from pydantic import Field

from aicad import feedback, jobs
from aicad import trace
from aicad.cli.jobs_command import TAIL, show_lines
from aicad.cli.jobs_command import row as job_row
from aicad.cli.jobs_command import tail as job_tail
from aicad.client import WorkerClient, WorkerError, project_root, synthetic_reply
from aicad.diagnostics import ERROR, Diagnostic
from aicad.skills import SkillError, UnknownSkillError, example_text, resource_text, skill_text
from aicad.skills import index_text as skills_index_text
from aicad.supervise import MAX_TIMEOUT, TimeoutSettingError, parse_timeout, resolve_timeout
from aicad.profile import find_root
from aicad.project_state import LinkedStateError
from aicad.settings import ProfileError
from aicad.tasks import (NoTargetError, UnknownTaskError, header, listing, listing_lines, plan, read_tasks, step_exit,
                         step_target, with_flags)
from aicad.prompts import design_prompt, review_structure_prompt
from aicad.help.pages import help_index_text, load_project_kits, topic_resources, topic_text
from aicad.compare import sheet_text as compare_sheet_text
from aicad.cards import CardError
from aicad.replies import (FRAMES, MAX_FRAMES, MIN_FRAMES, animation_file, animation_text, build_status, build_summary, card_index_text, card_text, cards_lines, catalog_text,
                           compare_files, drawing_text, error_text, export_text, inspect_text, legend_text, measure_text,
                           not_exploded_text, parse_section, part_path, query_text, render_file, section_error,
                           short_tree, skills_lines, test_dir, test_text, write_png)

log = logging.getLogger("aicad.mcp")

SCHEMA = 1
BAD_REQUEST_CODE = "bad-request"  # a malformed param: what `aicad.actions.validate` refuses
INTERNAL_CODE = WorkerError.code  # the worker could not serve the request: it would not start, or an aicad bug
# The codes that mean the request itself was wrong (`isError`). Everything else (a failed build or failed
# checks, `needs-body`, `not-measurable`, `export-blocked`, a crash, timeout or cancel) is a normal result.
REQUEST_ERRORS = frozenset({"bad-expression", "bad-query", "unknown-path", "bad-render-args", "bad-export-args",
                            "bad-pose", "bad-drawing-args", "bad-target", "bad-catalog", BAD_REQUEST_CODE})
UNKNOWN_CHECK = "unknown-check"  # a build's `only` or `skip` prefix that starts no check's name: the request's
# Build errors that are the request's when they name one of its `overrides`.
OVERRIDE_ERRORS = frozenset({"bad-override", "unknown-param", "unit-mismatch"})
WRITE_FAILED = "export-failed"  # the request's when it names the directory (`out`)

INSTRUCTIONS = """aicad builds parametric CAD parts written in Python (parts/*.py in a project holding project.toml).
Edit the part files with your own file tools, then call `build` to see diagnostics and checks. Use `inspect` for the
part tree, `measure` and `query` for geometry, `render` to look at it, `export` for STL/3MF/STEP, and `compare` to
build two or more options side by side (the numbers and differences an options docstring cites). Every building
tool's structured reply carries `build.ok`: an action can succeed on a failed build, so read it (`inspect`,
`measure`, `query` and `render` skip the checks unless checks=true and say `build.checked: false`: `build` is the
verdict). isError is set only for a request that was wrong (a bad param, file, override, expression, selector, path
or view) or an aicad-internal failure (`worker-error`); a failed build, failed checks or a crashed build is a normal
result to read and fix.
For a part made to a standard (VESA, NEMA, ...), aicad://cards lists the spec cards and aicad://cards/NAME shows one:
its sourced values, roles, rules and conventions; follow it with self.follows(spec, ...) so the build checks it.
For gears (a gearbox, spur, helical or ring gears, a worm or a rack), aicad://reference/gears is the kit: start at
mech.Planetary.options, mech.WormPair or mech.Mesh.
For a belt drive (GT2 pulleys, an open belt clamped at a carriage, a tensioner, a plotter's axis),
aicad://reference/belts: mech.Belt, belt_ok, mech.belt_clamp, drives, sag and lifts.
For a ball-screw drive (an SFU on BK/BF supports, a NEMA 23 by model and supply), aicad://reference/screws:
mech.BallScrewPair and drives' speed, thrust and holding. For a machine's travel, reach, chains, feet and frame,
aicad://reference/machines: turns(allow=), covers_ok, cnc.DragChain, feet_ok, Extrusion. For a machine tool's spindle,
cutter and cut (the CNC kit), aicad://reference/cutting: cutting_force (state the force you design to).
For the cables (a motor's or a spindle's to its controller, through a drag chain), aicad://reference/cables: Cable,
junctions before the chain, yield from cables_ok(self, by=[...]), aicad export --format cables. To hold them,
aicad://reference/clips: Clip("HT_MB4A", on=self.base, face="+z", at=xyz(...), along="x"), a catalogue clip that cuts
its own mount; span's proposals to paste; cables that run together sharing a clip.
For a supply, stepper drivers, a spindle controller, limit switches and the current through every cable,
aicad://reference/electrics: power= on ports, electrics_ok, cables_ok's current, mech.trips_ok. Which core lands on which
terminal (pins, a pinout, terminal tables, a wiring diagram, FluidNC's pins), aicad://reference/wiring: pins= on
ports, Cable(wiring=), yield from wiring_ok(self).
For a CNC machine's motion controller (steps/mm, rates, homing, soft limits; its firmware's files: the CNC kit),
aicad://reference/controller: controller_ok.
For a part that moves by bending (a printed flexure, a compliant gripper or guide), aicad://reference/flex:
flex.Mechanism, flex.make at a pose, flex.checks.
To plot a reading (a pressure, a strain, a force, a gap) as a pose, a load or a size changes, aicad://reference/sim:
a part's probes() and the aicad sim command.
For what a builder needs from the model (a BOM with every screw's length, a file per made part in its shop frame, the
assembly STEP, hole tables, a cut list, a verified build order, and a GAPS list), aicad://reference/fab: buy(...),
step_note(...), build_order(self), aicad export --format fab. To read a made part back as a machinist would (its
views, sections and title block as SVG, PDF and PNG), `drawing` (aicad://reference/drawing).
For a screw, insert, shaft or panel-part hole, aicad://reference/holes is the vocabulary: hole.clearance(M3) and
the rest.
For heights, offsets and measures, aicad://reference/layout: Stack, xyz, measuring a feature, gap() to a datum.
For a screw thread (a printed bolt or nut, a lead screw), aicad://reference/threads: thread.metric, Thread,
hole.tapped, threads_mate.
For a printed part larger than the bed, or one that bends across its layers, aicad://reference/fdm: fdm.split, its
seams, the across-layer rule.
For a frame that must hold its loads (a belt loop's towers and base, a bracket, a tab), aicad://reference/structure:
structure.holds_ok(), Load, Support (aicad.kits.structure), the bounds, allowables and joints; type no force the model
already has. For how far a point deflects under a load (a bracket's end, a jaw under its clamp),
aicad://reference/stiffness: structure.stiffness_ok with a stated tolerance and force, its band, the terms that decide
it and their fixes; a machine tool's tip under its cut is the CNC kit's tip_ok (aicad://reference/tip).
Bought-in parts (motors, couplers, lead screws, rods, linear and ball bearings, rails) are the mech kit's (aicad.kits.mech),
the joining hardware aicad.parts', each with sourced sizes: aicad catalog lm8uu. How faces, patterns and points are named: aicad://reference/addressing.
project.toml's keys (the printer, fits, materials), each with its default: aicad://reference/project; every
reference page, a line each: aicad://reference.
A project's named runs are its tasks (project.toml's [tasks], aicad://reference/tasks): `run` with no task lists
them, `run` task="verify" (the heavy build) is the done gate. A heavy run outlasts a call: `run` async_=true starts
it as a job and returns at once; carry on at the fast level, then `jobs` action="wait" (aicad://reference/jobs).
To find a name or a rule, call `find` (one search over every reference page, exported name, skill, guide and
example) before grepping or reading aicad's Python.
Start with the designing-an-object skill (aicad://skills/designing-an-object); a build's reply lists the skills that
apply and their Check items: answer each. aicad://reference/frames explains u, v and n; aicad://reference/lints the
lints."""

# --- parameter types (their descriptions reach the AI through the tool schema) --------------------------

File = Annotated[str, Field(description="the part file, e.g. parts/enclosure.py, or parts/enclosure.py:Lid for a "
                                        "class; relative to `root` if given, else to the server's working directory")]
Overrides = Annotated[dict[str, str] | None, Field(
    description="parameter overrides for a what-if build without editing the file, e.g. "
                "{\"wall\": \"3mm\", \"enclosure.lid.thickness\": \"2mm\"}")]
Root = Annotated[str | None, Field(description="the project root (default: the nearest directory above the file "
                                               "holding project.toml)")]
Debug = Annotated[bool, Field(description="attach the exception chain to each error diagnostic")]
_ExportFormat = Literal["stl", "3mf", "step", "cables", "fab"]  # export's `format` (F1: fab)
Checks = Annotated[Literal["failed", "all"], Field(
    description="'all' also lists the passing checks (by default they are only counted)")]
RunChecks = Annotated[bool | None, Field(
    description="true runs the model's checks too, as build does, and adds the failures after the output; by default "
                "they do not run (only the geometry and the lints: a cold build is mostly checks), and the structured "
                "build block says \"checked\": false")]
Only = Annotated[str | list[str] | None, Field(
    description="run only the checks (and card rules) whose names, or the functions that declared them (\"tip_ok\" "
                "keeps tip_ok(..., name=\"wood\")), start with one of these prefixes, e.g. \"cables_ok,turns\" or "
                "[\"cables_ok\", \"turns\"]: a partial build, never ok (`build.ok` false, `partial.passed` whether what "
                "ran passed), its counts line `4 of 156 checks run (--only cables_ok)`; a prefix that starts no check's "
                "name nor function is refused (unknown-check), listing the prefixes they start with")]
Skip = Annotated[str | list[str] | None, Field(
    description="do not run the checks (and card rules) whose names, or the functions that declared them, start "
                "with one of these prefixes, e.g. \"reach\": partial, as `only`, which it narrows when both are given")]
On = Annotated[str | list[str] | None, Field(
    description="run only the checks declared on these parts and below, paths full or relative to the root, e.g. "
                "\"engine.lubrication\" or [\"x\", \"y\"]: partial, as `only`, which it narrows when both are "
                "given; a path that names no part is refused (unknown-path)")]
Level = Annotated[Literal["edit", "fast", "medium", "heavy"], Field(
    description="the check level (aicad://help/levels): edit (build's default, every build while working: the "
                "checks about one part or one joint), fast (test's default: every check, cheap and coarse), medium "
                "(closer, after a group of changes), heavy (exact: the full sweeps, build_order and the analyses; "
                "before calling the design done). A lower level may miss a problem, never invents one; the counts "
                "line says the level and the line under it what a heavier one would still check (current, out of date, never run). Only a heavy pass is a pass of the design")]
Skills = Annotated[bool, Field(
    description="false leaves the skills block (each skill's Check items) and the cards block out of the text; the "
                "structured reply keeps \"skills\" and \"cards\" (test's text never has the blocks)")]
# the views `aicad.kernel.render` draws: the seven named ones, then along an axis, then from a corner
VIEWS = ("iso", "front", "back", "left", "right", "top", "bottom",
         *(f"along{s}{a}" for a in "xyz" for s in "+-"),
         *(f"from{x}x{y}y{z}z" for x in "+-" for y in "+-" for z in "+-"))
View = Annotated[Literal[VIEWS], Field(
    description="iso (from +x+y+z), front (looking along +y), back, left, right, top, bottom; along+x ... along-z "
                "(looking along an axis); from+x-y+z (an iso from that corner, any signs: from+x-y+z sees the "
                "front, from+x-y-z the underside)")]
Pixels = Annotated[int, Field(ge=16, le=8192)]
Size = Annotated[list[Pixels] | None, Field(min_length=2, max_length=2,
                                            description="image size in pixels, [width, height] (default [800, 600])")]
Out = Annotated[str | None, Field(description="the directory files are written to (default: <root>/out)")]
Part = Annotated[str | None, Field(description="a sub-part's dotted path, full or relative to the root part, "
                                               "e.g. lid")]
Pose = Annotated[str | None, Field(
    description="the model at a pose of its motions, nothing rebuilt: a pose a check names (mech.poses_ok(names=)), or "
                "motion ports' values (fold=90deg,x.travel=20mm); a file written says it (<part>-<pose>-iso.png)")]


class CompareOption(TypedDict):
    """One option of `compare`: a label (null: the file's stem), a part file
    (relative to `root` if given, else to the server's working directory)
    and its overrides as `KEY=VALUE` strings."""

    name: NotRequired[str | None]
    file: str
    overrides: NotRequired[list[str]]


READ_ONLY = ToolAnnotations(read_only_hint=True, open_world_hint=False)
WRITES = ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
OPEN_WORLD_WRITES = ToolAnnotations(read_only_hint=False, destructive_hint=True, open_world_hint=True)


class _Request:
    """One worker call as the cancel path sees it."""

    def __init__(self):
        self.started = False  # `_run` began (its thread may never start if cancelled first)
        self.cancelled = False
        self.done = threading.Event()


def _trace_target(action: str, params: dict, file: str | None) -> str:
    """What the call names, as the CLI's record names it."""
    if file is not None:
        return file
    if action == "test":
        return params["dir"]
    if action == "catalog":
        return params["query"]
    if action == "compare":
        return params["options"][0]["file"]
    return ""


def _trace_root(action: str, params: dict, root: str | None, file: str | None):
    if action == "test":
        return params["dir"]
    if action in ("catalog", "compare"):
        return None
    return project_root(root, file)


def server_timeout() -> float:
    """The server's limit per request, in seconds `AICAD_TIMEOUT` in its environment,
    else the CLI's default (600s), as the CLI reads it (`aicad.supervise.resolve_timeout`); 0, or more than
    `MAX_TIMEOUT`, is no limit (`MAX_TIMEOUT` itself, the worker's watchdog needing a number). A value that is no
    number of seconds raises `TimeoutSettingError`."""
    limit = resolve_timeout(None)
    return MAX_TIMEOUT if limit is None else limit


class AicadTools:
    """The MCP tools, as plain async methods (the tests call them without
    a transport). `client` is the `WorkerClient` they share (default: a new
    one, started on the first call)."""

    def __init__(self, client: WorkerClient | None = None):
        self.client = client if client is not None else WorkerClient(timeout=server_timeout())  # as the CLI's
        self._serial = threading.Lock()  # one worker call at a time
        self._state = threading.Lock()  # guards `_current`
        self._current: _Request | None = None

    # --- calling the worker, cancellably -----------------------------------------------------------------

    async def _call(self, action: str, params: dict, timeout_scale: float = 1.0) -> dict | None:
        """`client.call(action, **params)` on a thread. If the MCP request is
        cancelled while it runs, the worker call is cancelled too
        (`WorkerClient.cancel()`) and the cancellation propagates; the
        abandoned call then returns `cancelled` to nobody."""
        request = _Request()
        try:
            return await anyio.to_thread.run_sync(partial(self._run, request, action, params, timeout_scale),
                                                  abandon_on_cancel=True)
        except anyio.get_cancelled_exc_class():
            if not self._cancel_now(request):
                threading.Thread(target=self._cancel_later, args=(request,), name="aicad-mcp-cancel",
                                 daemon=True).start()
            raise

    def _run(self, request: _Request, action: str, params: dict, timeout_scale: float = 1.0) -> dict | None:
        with self._state:
            request.started = True
        try:
            with self._serial:
                with self._state:
                    if request.cancelled:
                        return None  # cancelled while it waited its turn
                    self._current = request
                try:
                    if timeout_scale != 1.0:
                        return self.client.call(action, timeout_scale=timeout_scale, **params)
                    return self.client.call(action, **params)
                finally:
                    with self._state:
                        self._current = None
        finally:
            request.done.set()

    def _cancel_now(self, request: _Request) -> bool:
        """Mark `request` cancelled and, if its worker call is in flight,
        cancel it. True when nothing is left to do: it never started, is
        still waiting its turn (`_run` sees the mark and skips the call), has
        finished, or was cancelled now. False while the worker is starting,
        when `cancel()` cannot act yet."""
        with self._state:
            request.cancelled = True
            if not request.started or self._current is not request:
                return True
            if self.client.cancel():
                log.info("cancelled a worker call")
                return True
            return False

    def _cancel_later(self, request: _Request) -> None:
        """Retry `_cancel_now` until it is done: the worker was starting. Ends
        with the request at the latest."""
        while not request.done.wait(0.05):
            if self._cancel_now(request):
                return

    # --- replies -----------------------------------------------------------------------------------------

    @staticmethod
    def _result(text: list[str], structured: dict, *, error: bool = False, images=()) -> CallToolResult:
        content = [TextContent(type="text", text="\n".join(text))]
        content += [ImageContent(type="image", data=png, mime_type="image/png") for png in images]
        return CallToolResult(content=content, structured_content=structured, is_error=error)

    @classmethod
    def _refused(cls, message: str) -> CallToolResult:
        error = {"code": BAD_REQUEST_CODE, "message": message}
        return cls._result(error_text(error), {"schema": SCHEMA, "error": error}, error=True)

    async def _reply(self, action: str, params: dict, file: str | None, root: str | None,
                     timeout_scale: float = 1.0) -> tuple[dict, bool]:
        """`_answer`, traced (`aicad.trace`, when `AICAD_TRACE` is set)."""
        call = None
        if trace.enabled():  # unset: nothing is computed
            try:
                call = trace.start("mcp", action, _trace_target(action, params, file), params.get("overrides"),
                                   _trace_root(action, params, root, file))
            except Exception:  # builtin-ok: the trace is never an error of the call (1e spec §2)
                call = None
        reply, internal = await self._answer(action, params, file, root, timeout_scale)
        if call is not None:
            try:
                call.attach(result=reply.get("result"), out=reply.get("action"))
                code = trace.exit_code(action, reply.get("result"), reply.get("action"))
            except Exception:  # builtin-ok: as above
                pass
            else:
                call.finish(code)
        return reply, internal

    async def _answer(self, action: str, params: dict, file: str | None, root: str | None,
                      timeout_scale: float = 1.0) -> tuple[dict, bool]:
        """`(worker reply, internal)`: when the worker cannot serve the
        request (it would not start, or an aicad bug), a reply shaped like a
        crash's whose one error is `worker-error`, and `internal` True."""
        try:
            return await self._call(action, params, timeout_scale), False
        except WorkerError as err:
            log.warning("%s failed: %s", action, err)
            target = file or action
            reply = synthetic_reply(Diagnostic(ERROR, INTERNAL_CODE, target, str(err)), root, file)
            if action != "build":
                reply["action"] = None
            return reply, True

    @staticmethod
    def _params(file, overrides, root, debug, **extra) -> dict:
        params = {"target": file, "overrides": dict(overrides or {}), "root": root, "debug": debug}
        return {**params, **{k: v for k, v in extra.items() if v is not None}}

    @staticmethod
    def _out_dir(out: str | None, root: str | None, project: Path | None, *, confine: Path | None = None) -> Path:
        base = Path(root) if root is not None else Path.cwd()
        target = (base / out).resolve() if out else ((project or Path.cwd()) / "out").resolve()
        if confine is not None and not target.is_relative_to(confine.resolve()):
            raise WorkerError(f"out path {out!r} is outside {confine.resolve()}")
        return target

    async def _building(self, action: str, file: str, root: str | None, params: dict, text, *, images=None,
                        out_arg: str | None = None):
        """Run a building action: `text(out, project)` gives the action's
        lines (an `error` in `out` is handled here), `images(out, tree,
        project)` pulls its PNGs out of `out` (writing them, and replacing
        them by paths) and returns them. `out_arg` is the tool's `out`: a
        write failure there is the request's."""
        try:
            _validate(action, params)
        except WorkerError as err:
            return self._refused(str(err))
        project = project_root(root, file)
        reply, internal = await self._reply(action, params, file, root)
        result, build_text = reply["result"], reply["text"]
        summary = build_summary(result)
        out = reply.get("action")
        pngs = []
        if out is None:  # the worker never answered: a crash, timeout or cancel is the build's one error
            first = next(d for d in result["diagnostics"] if d["level"] == ERROR)
            out = {"schema": SCHEMA, "error": {"code": first["code"], "message": first["message"]}}
            lines = []
        elif "error" in out:
            lines = None
        else:
            if images is not None:
                pngs, failed = images(out, result["tree"], project)
                if failed:
                    out = {"schema": out["schema"], "error": {"code": WRITE_FAILED, "message": failed}}
            lines = None if "error" in out else text(out, project)
        if lines is None:
            source = params.get("expr") or params.get("selector")
            lines = error_text(out["error"], source)
        code = out["error"]["code"] if "error" in out and reply.get("action") is not None else None
        if code is None:  # a list of expressions: the request is wrong when one of them is (fix round 1)
            code = next((item["error"]["code"] for item in out.get("results", ())
                         if "error" in item and item["error"]["code"] in REQUEST_ERRORS), None)
        flagged = internal or _request_error(code, result, params, out_given=bool(out_arg))
        if not summary["ok"]:
            lines = [build_status(build_text), *lines, build_text]
        return self._result(lines, {**out, "build": summary}, error=flagged, images=pngs)

    # --- the tools ---------------------------------------------------------------------------------------

    async def build(self, file: File, overrides: Overrides = None, root: Root = None,
                    debug: Debug = False, checks: Checks = "failed", skills: Skills = True, only: Only = None,
                    skip: Skip = None, on: On = None, level: Level = "edit") -> CallToolResult:
        """Build a part file and report its diagnostics and checks. Call it at checkpoints (a sub-assembly done, a
        batch of edits made, before exporting); inspect, measure and render without checks answer faster between them.
        `only` and `skip` run some of the checks, by name prefix (only="cables_ok": the cable rules alone, in the time
        the geometry and those checks take; skip="reach": all but the reach checks, about 31s of the router's 94s
        cold build): a partial build, never ok, so build without them before calling the design done. `on` keeps the
        checks declared on some parts and below (partial too). `level` (edit by default: the checks about one part or
        one joint) runs each check at its heaviest form at or below it: edit while working, heavy before calling the design done.

        Returns the short part tree (a line per part: path, params with values, port count), then the counts line
        (`ok — 18 checks passed, 1 warning` or `FAILED — 1 error (bad-override), ...`: the first error's code is on it),
        then one row per error, failed check (with what it measured and needs), warning and info
        (`source  path  level  code  message`; the passing checks too with `checks="all"`), and last the skills that apply to the design
        (`skills: designing-an-object, ... (aicad skill NAME, aicad://skills/NAME)`), each with why and its
        Check items (`[ ] intake: ...`): read each skill and answer each item (`skills=false` leaves them out of
        the text once read, and the cards block with them). Structured: `BuildResult.to_dict()`
        (`ok`, `diagnostics`, `checks`, `tree`, `cache`, `profile`: the project's default `process` and
        `material`, `skills`: `[{"name", "uri", "why", "checks": [{"id", "text"}]}]`, `cards`: the spec cards it
        follows, `[{"name", "specs", "why", "checks": [{"id", "text", "source"}]}]`, after the skills in the text,
        each card's conventions to answer too; with `only` or `skip`, `partial`: `{"only",
        "skip", "run", "of", "passed"}`; `level` and `above`: `{"<level>": {"current", "stale", "never",
        "uncached"?}}`, what each heavier level would still check) plus the `build` counts. No images: use `render`."""
        params = {**self._params(file, overrides, root, debug, only=_prefix_list(only), skip=_prefix_list(skip),
                                 on=_prefix_list(on)),
                  "checks": checks == "all", "level": level}
        try:
            _validate("build", params)
        except WorkerError as err:
            return self._refused(str(err))
        reply, internal = await self._reply("build", params, file, root)
        result, build_text = reply["result"], reply["text"]
        summary = build_summary(result)
        lines = [*(short_tree(result["tree"]) if result["tree"] else []), build_text]
        if not summary["ok"]:
            lines.insert(0, build_status(build_text))
        if skills:  # D1: the cards block goes with it
            lines += skills_lines(result.get("skills", []))
            lines += cards_lines(result.get("cards", []))
        return self._result(lines, {**result, "build": summary},
                            error=internal or _request_error(None, result, params))

    async def inspect(self, file: File, path: Annotated[str | None, Field(
            description="a dotted path, full or relative to the root part: lid, floor.top, enclosure.top")] = None,
            overrides: Overrides = None, root: Root = None, debug: Debug = False,
            checks: RunChecks = None, depth: Annotated[int | None, Field(ge=0, description=(
                "the levels of parts below the path to list (0: the node alone); a part cut off ends "
                "\"(+N parts below: inspect PATH)\""))] = None,
            kinds: Annotated[list[Literal["part", "feature", "port", "param"]] | None, Field(
                min_length=1, description="what each part lists (default all): part (its child parts), feature, "
                "port, param (its params, kind and placement, process and material)")] = None) -> CallToolResult:
        """The part tree, or the part, feature, port or face at `path`. Use it to learn the names to measure,
        query, highlight or override. Works on a failed build (the tree as far as it was recorded). The model's
        checks do not run unless `checks`.

        Returns a part's class, source line, its process and material with where each comes from
        (`process fdm (own)  material petg 1.27g/cm³ (inherited from enclosure)`; each part is linted for its
        own process), params with values, ports (`port a.top -> a.floor.top`), features
        and sub-parts; a feature's roles, each with the direction its face points (`face foot.top  n -z`), or
        why it has no face; a port's face. A face gives its frame, the one `.on(face, offset=(u, v))` and `Holes`
        use: `frame  origin (0, 120, 18)mm  n +z  u +x  v +y`. n is the outward normal; u is to your right as you
        face the face and v is up (world +Z; world +Y for a horizontal face). Role names follow the feature's
        placed orientation, not the world: a Box placed `.on(x.bottom)` has its `top` pointing down (-z).
        A tree over 9 KB pages (M6c): alike pattern instances print once as a range (`screws[0-119] (CapScrew
        x120)`), then the tree is depth-limited (and sheds kinds down to a line per part), with a summary line
        (`parts 300 (12 classes, 250 in patterns)  features 602  ports 0`), a count per class (`classes:
        CapScrew x152, Washer x40, ...`) and a last line saying how (`tree: 300 parts, patterns collapsed,
        ...`); every node stays reachable: `inspect` its path, or ask for `depth` and `kinds`.
        Structured: `{"path", "kind", "node"}`; a face's node has `"frame": {"origin": [quantities], "n", "u",
        "v"}`, a feature's `"faces": [{"role", "path", "faces", "n"?, "curved"?, "note"?}]`; never cut: when the
        text pages, its parts gain `"collapsed"` (the range they print as) and `"below"` (leaf parts below), the
        node `"classes"` (`{class: leaf parts}`)."""
        params = self._params(file, overrides, root, debug, path=path, checks=checks, depth=depth, kinds=kinds)
        return await self._building("inspect", file, root, params, inspect_text)

    async def measure(self, file: File, expr: Annotated[str | list[str] | None, Field(
            description="one expression or a list (measured from one build, a line each), e.g. "
                        "enclosure.lid.volume, distance(enclosure.lid.plate.bottom, enclosure.floor.top), "
                        "angle(a.top, b.side), bbox(enclosure), mass(enclosure), area(enclosure.floor.top)")] = None,
            overrides: Overrides = None, root: Root = None, debug: Debug = False,
            checks: RunChecks = None, clearances: Annotated[str | None, Field(
                description="in place of expr: a motion port's path (cycle, x.travel; several comma-separated, "
                            "swept as one list): every pair its sweep would check, at the build pose, nearest "
                            "first")] = None,
            all_pairs: Annotated[bool, Field(description="with clearances: every pair, not the nearest 20")] = False,
            pose: Pose = None) -> CallToolResult:
        """Measure one or more expressions on a fresh build: a value with units, and where it was measured.
        Functions: distance(a, b) (the nearest distance between two parts or faces: what a gap() check reads),
        angle(a, b), bbox(x), volume(x), area(x), mass(x); a path's property (.volume, .area, .center (the
        centroid of the faces as cut), .bbox_center (of faces or a part: the middle of its box), .normal,
        .diameter, .axis, .count). A feature or pattern instance measures as its faces, a face split by later
        cuts as its pieces; the reply's note says so. The model's checks do not run unless `checks`.

        Returns `EXPR = 4800mm³  at (0, 0, 1)`, a line per expression. Structured: `{"expr", "value": {"value",
        "unit"}, "location", "note"?}` (mm, mm2, mm3, deg, g); for a list, `{"results": [...]}`, one such reply
        each. A bad expression is an error pointing at its column (in a list, that expression's reply, and the
        whole reply is an error, as the CLI exits 1).

        `clearances` (in place of expr; before a long `turns` sweep): every pair the sweep of that motion port would
        check (`mech.turns_ok(root, motion)`, a tied motion's whole family), each pair's exact least distance at the
        build pose, nearest first, `touch` at or under the sweep's clear, `overlap` where the solids share volume:
        the nearest 20 and a count of the rest with the least they can be apart (`all_pairs`: every pair).
        Structured: `{"clearances": {"motion", "check", "clear", "pairs": [{"a", "b", "distance", "flag"?}], "of",
        "more"?: {"count", "at_least"}}}`."""
        params = self._params(file, overrides, root, debug, expr=expr, checks=checks, pose=pose,
                              **({"clearances": clearances} if clearances is not None else {}),
                              **({"all": True} if all_pairs else {}))
        return await self._building("measure", file, root, params, lambda out, _: measure_text(out))

    async def query(self, file: File, selector: Annotated[str, Field(
            description="e.g. faces(enclosure.lid, normal=+z), faces(enclosure, type=cylinder)")],
            render: Annotated[bool, Field(description="also return a PNG with the faces highlighted")] = False,
            view: Annotated[View, Field(description="the view of the PNG")] = "iso",
            size: Size = None, out: Out = None, overrides: Overrides = None, root: Root = None,
            debug: Debug = False, checks: RunChecks = None) -> CallToolResult:
        """The faces a selector matches, with their type, area, center, normal and tags (the names to use in
        joints, checks and highlights). `tag=<glob>` matches tag paths, i.e. feature names, not op names:
        `faces(bracket, tag=*sink*)` finds the Chamfer named `sink`. A face ref with no face adds a `note` saying
        why.

        With `render`, also a preview PNG with them highlighted, returned as an image. It is the one file
        `query` writes: an idempotent preview at <root>/out/<part>-query-<view>.png (or under `out`), which is why
        the tool still counts as read-only. The model's checks do not run unless `checks`. Structured:
        `{"selector", "faces", "note"?, "path"?}`."""
        params = self._params(file, overrides, root, debug, selector=selector, render=render, view=view, size=size,
                              checks=checks)
        if out:
            bound = project_root(root, file) or (Path(root) if root is not None else Path(file).parent)
            try:
                self._out_dir(out, root, bound, confine=bound)
            except WorkerError as err:
                return self._refused(str(err))

        def images(output, tree, project):
            if "png" not in output:
                return [], None
            png = output.pop("png")
            bound = project or (Path(root) if root is not None else Path(file).parent)
            path = self._out_dir(out, root, bound, confine=bound) / f"{part_path(tree, None)}-query-{view}.png"
            failed = write_png(png, path)
            output["path"] = str(path)
            return [png], failed

        def text(output, _):
            return query_text(output) + ([f"wrote {output['path']}"] if "path" in output else [])

        return await self._building("query", file, root, params, text, images=images, out_arg=out)

    async def render(self, file: File, views: Annotated[list[View] | None, Field(
            description="the views, one PNG each (default [iso, front, top])")] = None,
            part: Part = None, size: Size = None, highlight: Annotated[list[str] | None, Field(
                description="face, feature or part paths to draw red, full or relative to the root part "
                            "(lid.top); ['diagnostics'] alone for the build's findings (not mixed with "
                            "paths)")] = None,
            labels: Annotated[bool, Field(description="number the faces and list them in the legend")] = False,
            section: Annotated[str | None, Field(description="cut with a plane, PLANE[:OFFSET] in mm along its normal: "
                                                         "xy (normal z), yz (normal x), xz (normal y), e.g. xz:5; "
                                                         "each view removes the half on its side, so the cut face "
                                                         "faces the camera; written as "
                                                         "<part>-<view>-section-<plane>[-<offset>mm][-flip].png "
                                                         "(-5mm as m5mm), so the plain views are kept")]
            = None,
            flip: Annotated[bool, Field(description="with section, remove the other half: the camera sees the "
                                                    "outside of the half nearer it")] = False,
            ghost: Annotated[list[str] | None, Field(
                description="parts to draw translucent (and all below them), so what they hide shows through: "
                            "part or sub-assembly paths, full, or relative to the root part or to `part`; written as "
                            "<part>-<view>-ghost.png (an animation's -ghost too); not with print_pose")] = None,
            print_pose: Annotated[bool, Field(description="render part's own body in its print pose, as export "
                                                          "each= writes it (its print_direction up, on z = 0), "
                                                          "written as <part>-print-<view>.png; needs part, not "
                                                          "a machined (cnc) one")] = False,
            explode: Annotated[float | None, Field(
                description="an exploded view, written as <part>-explode-<view>.png: each part pulled off along the "
                            "way its verified build order took it off (its sub-assemblies' parts within them), every "
                            "distance times this factor (1 is the usual, 0 moves nothing). It reads the build "
                            "orders, running them after the build when it ran none (through the check cache); "
                            "what it leaves in place is listed as `not exploded: <path> (<why>)`. Not with section or "
                            "print_pose, nor highlight unless explode is 0")] = None,
            explode_depth: Annotated[int | None, Field(
                description="with explode, how many levels of sub-assemblies to pull apart (default: all); deeper "
                            "ones move whole")] = None,
            steps: Annotated[bool, Field(
                description="with explode, number each moved part by its build step (2.3: step 3 of step 2's "
                            "sub-assembly) and list them in the legend: `N  <part>  off along +z, 16mm`; not with "
                            "labels")] = False,
            show_flexible: Annotated[bool, Field(
                description="with explode, draw the cables and belts (hidden by default), riding with their "
                            "assembly, not pulled off")] = False,
            animate: Annotated[str | None, Field(
                description="an animation a view, written as <part>-animate-<view>.gif: the build moved through "
                            "a motion port's whole range and back (its path from the root: folding, x.travel; "
                            "several comma-separated move together), the pose written in each frame, the first "
                            "frame returned as the image; section cuts every frame at its plane and ghost draws "
                            "parts see-through, so a mechanism in a housing is seen working. Only views, size, "
                            "frames, format, camera, field, section, flip and ghost combine with it")] = None,
            frames: Annotated[int | None, Field(
                ge=MIN_FRAMES, le=MAX_FRAMES, description=f"with animate, the poses one way ({MIN_FRAMES} to {MAX_FRAMES}, default {FRAMES})")] = None,
            format: Annotated[Literal["gif", "webp", "mp4", "webm"] | None, Field(
                description="with animate or camera, the file: gif (default), webp (smaller), mp4 (H.264) or webm "
                            "(VP9); mp4 and webm need ffmpeg")] = None,
            camera: Annotated[str | None, Field(
                description="move the camera while it plays: 'orbit' (one turn about z from each view), or views "
                            "to move between and back ('iso,front,top', one animation); without animate it turns "
                            "the build as built")] = None,
            field: Annotated[Literal["stress", "deflection"] | None, Field(
                description="colour the parts by a field the model solves, with a colour bar: a flex kit "
                            "mechanism's leaf stress (MPa) or deflection (mm) at the pose it is built in; written "
                            "as <part>-<field>-<view>.png. Not with explode, labels or print_pose")] = None,
            out: Out = None, overrides: Overrides = None, root: Root = None, debug: Debug = False,
            checks: RunChecks = None, pose: Pose = None) -> CallToolResult:
        """Render the part: one PNG per view, returned as images and written to <root>/out/<part>-<view>.png.
        Use it to check what you built looks right; `highlight` and `labels` show where faces are. With `part`,
        `print_pose` draws that part alone in its print pose, written to <root>/out/<part>-print-<view>.png.
        The model's checks do not run unless `checks`, or `highlight=['diagnostics']` (it marks the failed
        checks) without `checks=false`. `explode` draws an exploded view from the build orders (with `steps`,
        numbered), written to <root>/out/<part>-explode-<view>.png. `animate` draws a motion's range as a GIF a view.

        Returns a line per view (`iso  800x600  /abs/out/enclosure-iso.png`) with the numbered legend under it
        when labelled, then each `not exploded: <path> (<why>)` and `overlaps in the exploded view: <a> / <b>` when
        exploded. Structured: `{"views": [{"view", "width", "height", "path", "markers", "legend"}]}` (a marker's
        `number` an int for a face label, a string for a step, `"2.3"`), exploding adds `"not_exploded": [{"path",
        "why"}]`, `"overlaps": [{"a", "b"}]` (parts drawn through each other that were not as built) and, for each
        build order that failed, `"build_orders_failed": [{"path", "message"}]` (a `build order failed: <path>: ...`
        line each)."""
        cut = None
        if section:
            cut = parse_section(section)
            if cut is None:
                return self._refused(f"section {section_error(section)}")
            cut.update({"flip": True} if flip else {})
        params = self._params(file, overrides, root, debug, views=views, part=part, size=size, highlight=highlight,
                              labels=labels, section=cut, print_pose=print_pose, checks=checks, pose=pose,
                              explode=explode, explode_depth=explode_depth, steps=steps, show_flexible=show_flexible,
                              **{k: v for k, v in (("animate", animate), ("frames", frames), ("format", format),
                                                   ("camera", camera), ("field", field), ("ghost", ghost)) if v})

        def images(output, tree, project):
            directory, name, pngs = self._out_dir(out, root, project), part_path(tree, part, pose), []
            for shown in output.get("animations", ()):
                png = shown.pop("png")
                path = directory / animation_file(name, shown["view"], shown["format"], shown["camera"], cut,
                                                  bool(ghost))
                failed = write_png(shown.pop("data"), path)
                if failed:
                    return pngs, failed
                shown["path"] = str(path)
                pngs.append(png)
            for shown in output.get("views", ()):
                png = shown.pop("png")
                path = directory / render_file(name, shown["view"], cut, print_pose, explode is not None, field,
                                               bool(ghost))
                failed = write_png(png, path)
                if failed:
                    return pngs, failed
                shown["path"] = str(path)
                pngs.append(png)
            return pngs, None

        def text(output, _):
            lines = []
            for shown in output.get("animations", ()):
                lines.append(animation_text(shown, shown["path"]))
            for shown in output.get("views", ()):
                lines.append(f"{shown['view']}  {shown['width']}x{shown['height']}  {shown['path']}")
                lines += legend_text(shown["legend"], steps=steps)
            return lines + not_exploded_text(output)

        return await self._building("render", file, root, params, text, images=images, out_arg=out)

    async def export(self, file: File, format: Annotated[_ExportFormat, Field(
            description="the file format; cables: the cut list and WireViz harness, under <out>/cables/, from "
                        "cables_ok's records; fab: the fab pack under <out>/fab/ (BOM, a file per made part in its "
                        "shop frame, the assembly STEP, hole tables, cut list, build order, GAPS.md; "
                        "aicad://reference/fab)")],
                     part: Part = None, out: Out = None, overrides: Overrides = None, root: Root = None,
                     debug: Debug = False,
                     each: Annotated[bool, Field(description="one file per part with a body, each in its print "
                                                             "pose, under <root>/out/print/; a machined part "
                                                             "(process cnc) its STEP as modelled, under "
                                                             "<root>/out/machine/, whatever the format; alike "
                                                             "pattern instances are one file; bought-in parts "
                                                             "(process none) beside made ones skipped")] = False,
                     checks: Annotated[bool | None, Field(
                         description="false skips the model's checks for stl, 3mf or step (a large model's checks are "
                                     "most of its build); cables and fab refuse it (they read the checked build)")] = None, pose: Pose = None,
                     fail_fast: Annotated[bool, Field(description="stop at the first failing check")] = False) -> CallToolResult:
        """Write the part as STL, 3MF or STEP to <root>/out/ (or `out`), or (`cables`) its cables' cut list
        and WireViz harness under <root>/out/cables/, or (`fab`) the whole fab pack under <root>/out/fab/. Refused
        (`export-blocked`) while the build has errors, and for `cables` while a `cables_ok` line fails, for `fab`
        while any check fails (a failing `build_order` with its own message); `fab` also refuses `part`, `each` and
        `checks=false`. It builds at the heavy check level (`build_order` and the full sweeps: minutes on a large
        model; what is current replays from the check cache), so a pack never ships on a coarse pass. `each`:
        per-piece print files, and a machined part's STEP. `step` of an assembly is structured (M6c): a product per
        part class and body, named `<Class> <first instance path>`, an instance per placement named by its path, a product per
        alike sub-assembly, so a pattern stores its body once; a single part's STEP is flat, a product per solid.

        Returns `wrote /abs/out/enclosure.stl  27484 bytes` (a structured STEP: `wrote /abs/out/m.step: 14
        products, 300 instances, 413 KB`), then triangles, warnings and failed checks; with `each`, a line per
        file naming its part, count and triangles. Structured: `{"format", "files": [{"path" (absolute),
        "bytes", "format", "part", "products"?, "instances"?}], ...}`, and with `each` `"each": true`, each file's `count`
        and `triangles` (a machined file's `"process": "cnc"`), and `"skipped": [{"part", "process", "why"}]`."""
        project = project_root(root, file)
        out_dir = str(self._out_dir(out, root, project)) if out else None
        params = self._params(file, overrides, root, debug, format=format, part=part, out_dir=out_dir, each=each,
                              checks=checks, pose=pose, fail_fast=fail_fast)
        return await self._building("export", file, root, params, lambda output, _: export_text(output),
                                    out_arg=out)

    async def drawing(self, file: File, part: Annotated[str | None, Field(
            description="the made part to draw: its dotted path, full or relative to the root part, e.g. left; "
                        "default every made part, one drawing each (a bought part, an assembly or a tool is "
                        "refused, the made parts listed)")] = None,
            sheet: Annotated[Literal["A4", "A3", "A2", "A1", "A0"] | None, Field(
                description="the sheet (default: the smallest that holds the views at 1:2 or larger, else 1:5 or "
                            "larger, else A2, else A1 or A0 for a part A2 cannot hold)")] = None,
            scale: Annotated[str | None, Field(description="an ISO 5455 scale, e.g. \"1:2\", \"2:1\" or \"0.5\" "
                                                           "(default: the largest that fits)")] = None,
            views: Annotated[list[Literal["front", "top", "right", "left", "back", "bottom", "iso"]] | None, Field(
                description="the views in the part's shop frame (default front, top, right and iso; a plate "
                            "leaves right out when it shows nothing new)")] = None,
            sections: Annotated[list[str] | None, Field(
                description="sections, each LABEL:PLANE=AT[:VIEW]: A:x=80 cuts on the plane x = 80mm of the part's "
                            "own axes and coordinates (as its model reads), turned into its shop frame; its cut line "
                            "on VIEW (a shop-frame view, default front, which must see the plane edge on), the view "
                            "labelled A-A; needs part when the model has several made parts")] = None,
            details: Annotated[list[str] | None, Field(
                description="details, each LABEL:X,Y:RADIUS:SCALE[:VIEW]: B:30,40:8:5 circles (30, 40) of VIEW "
                            "(default top, mm in that view) with radius 8 and draws it at 5:1 (larger than the "
                            "sheet's scale)")] = None,
            formats: Annotated[list[Literal["svg", "pdf", "png", "dxf"]] | None, Field(
                description="the files to write (default the profile's [drawing] formats, else svg, pdf and png; "
                            "dxf: the views at 1:1 in model mm, the plan's origin at the shop origin)")] = None,
            width: Annotated[int | None, Field(ge=200, le=8000, description="the PNG's width in pixels (default "
                                                                           "1600 for A3, scaled for the others)")]
            = None,
            assembly: Annotated[bool | str | None, Field(
                description="true for the assembly drawing instead (M9c): the root in iso with a balloon on each "
                            "BOM row in view and the BOM table (continued on more sheets), written as "
                            "drawings/assembly.pdf, .svg and .png (assembly-2.svg for sheet 2); or an assembly's "
                            "path for that one's. Takes no part, views, sections or details")] = None,
            wiring: Annotated[bool | None, Field(
                description="true for the wiring diagram instead (W5): each part with a landed port a box of its "
                            "pins, each pin labelled with where its cores land (destination addressing), each cable "
                            "a line, in columns by circuit stage, on A3 sheets: drawings/wiring.pdf, .svg and .png "
                            "(wiring-2.svg for sheet 2). Takes no part, views, sections, details, scale or "
                            "assembly")] = None,
            out: Out = None, overrides: Overrides = None, root: Root = None, debug: Debug = False,
            checks: RunChecks = None) -> CallToolResult:
        """Draw a made part as an ISO drawing (M9): exact hidden-line views in its shop frame (the frame its fab-pack
        file is in), centre lines and cosmetic threads from its hole features, sections and details, and a title
        block (BOM id, designation, material, mass, scale, git revision). Writes <root>/out/drawings/<id>-<part>.svg,
        .pdf and .png, named by BOM id as the fab pack names part files (aicad://reference/drawing). Use it to read
        a part back as a machinist would, with its automatic and declared dimensions (M9b).

        Returns the first drawing's PNG as an image and a line per drawing (`P18 left  A3 1:2  /abs/out/drawings/
        P18-left.svg`), its other files and its notes (what it left out and why) under it. Structured:
        `{"drawings": [{"id", "part", "designation", "number", "sheet", "scale", "files", "removed", "notes",
        "diagnostics"}]}`, `removed` the stale files of formats not written now, `diagnostics` each feature the drawing
        neither locates nor sizes (info `undimensioned-feature`) and each declared dimension measuring outside its own
        limits (warning `drawing-tolerance`). With `assembly`, one row, `"id": "ASM"`, with `"sheets"`; with `wiring`, one row, `"id": "WIR"`. Refused
        (bad-drawing-args): a part that is not made, a section plane that misses the body or that the view sees
        face on, a detail that holds nothing or does not enlarge, a reused label, a scale not in ISO 5455."""
        from aicad.drawing.decl import DETAIL_FORM, SECTION_FORM, parse_detail, parse_section

        cuts, circles = [], []
        for text in sections or ():
            got = parse_section(text)
            if got is None:
                return self._refused(f"section: expected {SECTION_FORM}, got {text!r}")
            cuts.append(got)
        for text in details or ():
            got = parse_detail(text)
            if got is None:
                return self._refused(f"detail: expected {DETAIL_FORM}, got {text!r}")
            circles.append(got)
        project = project_root(root, file)
        out_dir = str(self._out_dir(out, root, project)) if out else None
        params = self._params(file, overrides, root, debug, part=part, sheet=sheet, scale=scale, views=views,
                              sections=cuts or None, details=circles or None, formats=formats, out_dir=out_dir,
                              width=width, assembly=assembly, wiring=wiring, checks=checks)

        def images(output, tree, project):
            pngs = [d.pop("png") for d in output["drawings"] if "png" in d]
            return pngs[:1], None

        return await self._building("drawing", file, root, params, lambda output, _: drawing_text(output),
                                    images=images, out_arg=out)

    async def catalog(self, query: Annotated[str | None, Field(
            description="a size, a name or a kind, e.g. M3, 608, heatset, drag chain; null for the kinds, each with "
                        "its count and a query to try")] = None,
                      root: Annotated[str | None, Field(description="the project whose profile sets the fits "
                                                                    "(default: the server's working directory)")]
                      = None,
                      origin: Annotated[str | None, Field(
                          description="only the parts catalog's entries of this origin: builtin or local (your "
                                      "project's own part classes)")] = None,
                      show: Annotated[str | None, Field(
                          description="one parts catalog entry by name or id: its params, file and use line")] = None,
                      sources: Annotated[bool, Field(description="the parts catalog's sources and counts")] = False,
                      ) -> CallToolResult:
        """Hardware dimensions and hole sizes: bolts (with clearance holes per fit), nuts, heat-set inserts,
        bearings (with housing fits). Use it before sizing a hole or pocket. Then the parts catalog (aicad help
        catalog): the part classes aicad and its kits export and your project's own, each with the line that uses it.

        Returns a line per item, then the parts catalog's entries, then the spec cards the query names (`cards: vesa
        (aicad card vesa)`). A miss names the nearest kinds and names, or a part aicad has none of yet and how to
        write your own. Structured: `{"query", "items": [...], "fits", "cards": [{"name", "title"}], "parts":
        [entry]}`, dimensions as `{"value", "unit"}`; a miss adds `"nearest": {"kinds", "names"}` and `"not_yet"`;
        no query, `"kinds": [{"kind", "count", "try", "names"}]`; `show`, `{"entry"}`; `sources`, `{"sources"}`.
        A remote part is used pinned: library.get(id, version=...)."""
        return await self._plain("catalog", {"query": query, "root": root, "origin": origin, "show": show,
                                             "sources": sources}, catalog_text)

    async def catalog_manage(self, manage: Annotated[dict, Field(
            description="change the project's remote catalogs: add_source, remove_source, refresh, install, "
                        "install_locked, update, uninstall, publish")], root: Root = None) -> CallToolResult:
        """Change a project's remote parts catalogs (`catalog.toml`, `catalog.lock`, `.aicad/catalog/`).
        Separate from read-only `catalog` because it writes local files and contacts configured remote indexes.
        A token goes only to the server the person bound it to in the environment (`$<token_env>_ORIGIN`), and a
        `publish`'s package and target folder must be inside the project."""
        return await self._plain("catalog", {"query": None, "root": root, "manage": {**manage, "confined": True}},
                                 catalog_text)

    async def find(self, words: Annotated[str | list[str], Field(
            description="the words to look for, e.g. \"nut trap\" or [\"nut\", \"trap\"] (any case, part of a "
                        "word too): the lines near all of them rank first")]) -> CallToolResult:
        """Search everything aicad says about itself, in one call: every reference page (aicad://reference/*), every
        exported class's and function's page (signature, docstring, fields), the skills and their resources,
        docs/guide and the examples' docstrings. Use it before grepping or reading Python to find a name or a rule.

        Returns `source:line` hits, best first, each with a snippet: `help gears:42` is line 42 of `aicad help gears`
        (aicad://reference/gears), `help mech.Swing:3` line 3 of `aicad help mech.Swing`, `skill S:N` and `skill S
        F:N` lines of aicad://skills/S and aicad://skills/S/resources/F, a path a file of the aicad repository. At
        most 15 hits, 3 from a source, then the rest counted by source; none says so and lists the topics.
        Structured: `{"words", "all_words", "hits": [{"source", "line", "text", "line_text"}], "total", "more"}`."""
        from aicad.help.find import find, find_text

        items = [w for chunk in ([words] if isinstance(words, str) else words) for w in str(chunk).split()]
        if not items:
            return self._refused("find takes a word at least: words=\"nut trap\" or [\"nut\", \"trap\"]")
        result = await anyio.to_thread.run_sync(find, items)
        return self._result([find_text(result)], result)

    async def test(self, dir: Annotated[str | None, Field(
            description="the project root (default: the server's working directory's project)")] = None,
            determinism: Annotated[bool, Field(description="also check each part builds the same twice")] = False,
            debug: Debug = False, root: Root = None, checks: Checks = "failed",
            skills: Skills = True, level: Level = "fast") -> CallToolResult:
        """Build every parts/*.py main part of a project, as CI does. `root` is the same as `dir` (either one).

        Returns a line per file (`parts/a.py  ok — 2 checks passed`, a failed file's rows under it, every file's
        passing checks too with `checks="all"`, `skipped (no part)` for a helper module), then the total.
        `skills` is taken as build takes it; test's text never has the skills block. `level` as build's. Structured:
        `{"root", "ok", "parts", "skipped", "level"}`."""
        if dir is not None and root is not None and test_dir(dir) != test_dir(root):  # the same project
            return self._refused("give the project as dir or root, not both")
        params = {"dir": str(test_dir(root if root is not None else dir)), "debug": debug,
                  "determinism": determinism, "checks": checks == "all", "level": level}
        return await self._plain("test", params, lambda out: test_text(out, checks=checks == "all"))

    async def compare(self, options: Annotated[list[CompareOption], Field(
            description="two or more options to compare, each {\"name\": a label or null (the file's stem), "
                        "\"file\": a part file, \"overrides\": [\"KEY=VALUE\", ...]}; one file may be several "
                        "options under different overrides")],
            root: Root = None, out: Out = None, debug: Debug = False) -> CallToolResult:
        """Build two or more design options and compare them on one sheet: use it to choose between structural
        options (a finger joint or a rebate, a bracket or a cleat), separate files or one file under different
        overrides. An override changes only a Length or Angle param (or a catalog type, by name): a different
        structure is a subclass in a second file, and an option that cannot build stays out of `parts/`. Each option is built and its iso view rendered, all at one scale.

        Returns a table (`option  status  size  mass  parts  checks  lints`: size and mass of the root, the
        part count without tools, checks passed of total, lint counts and `allowed ×n`), each option's errors and
        failed checks, then `differences:` (size or mass beyond 1%, parts in only some options, process, material,
        kit calls matched by the parts they join such as `front+left: wood.finger_joint (a) vs wood.rebate (b)`,
        params, feature counts), and the files written; plus
        the sheet as an image: the renders side by side, labelled. It writes <root>/out/compare/ (or under
        `out`): compare.png, compare.md and each <name>-iso.png. A failed build is a row, not an error, and is
        left out of the differences. The time limit is the server's per build, times two (a build and a render)
        times the number of options; running out of it ends the whole comparison (no sheet). Structured: `{"options": [{"name", "file", "overrides", "target", "status",
        "size", "mass", "parts", "checks", "lints", "allowed", "errors", "render"}], "differences" (every line),
        "difference_kinds", "sheet"}`; the text shows at most 8 lines of each kind of difference."""
        from aicad.compare import OptionError, options_from

        items = [dict(o) for o in options]
        params = {"options": items, "root": root, "out": None, "debug": debug}
        try:
            _validate("compare", params)
            first = options_from(items)[0].file
        except (WorkerError, OptionError) as err:
            return self._refused(str(err))
        if out:
            params["out"] = str(self._out_dir(out, root, project_root(root, first)))
        # one request builds and renders every option: its time limit is the server's per build and per render
        reply, internal = await self._reply("compare", params, None, root, timeout_scale=2 * len(items))
        output = reply.get("action")
        if output is None:  # the worker never answered, or could not serve it
            first_error = next(d for d in reply["result"]["diagnostics"] if d["level"] == ERROR)
            output = {"schema": SCHEMA, "error": {"code": first_error["code"], "message": first_error["message"]}}
            return self._result(error_text(output["error"]), output, error=internal)
        if "error" in output:
            code = output["error"]["code"]
            flagged = code in REQUEST_ERRORS or (code == WRITE_FAILED and bool(out))
            return self._result(error_text(output["error"]), output, error=flagged)
        png = output.pop("png")
        lines = [compare_sheet_text(output["options"], output["differences"], output.get("difference_kinds")),
                 *compare_files(output)]
        return self._result(lines, output, images=[png])

    async def run(self, task: Annotated[str | None, Field(
            description="the task to run, by name: build, check, verify, fab, or one of the project's [tasks] "
                        "(null: list them)")] = None,
            target: Annotated[str | None, Field(
                description="the part file every step builds, relative to the root (default: the task's target, "
                            "else [tasks] target, else the one parts/*.py)")] = None,
            root: Root = None,
            level: Annotated[Literal["edit", "fast", "medium", "heavy"] | None, Field(
                description="the check level, over the task's (a fab export stays heavy)")] = None,
            only: Only = None, skip: Skip = None, on: On = None,
            fail_fast: Annotated[bool | None, Field(
                description="true stops each step at its first failing check, over the task's")] = None,
            overrides: Overrides = None, debug: Debug = False,
            async_: Annotated[bool, Field(
                description="start the run as a job of its own (aicad run TASK --async) and reply with it at once, "
                            "{\"job\": <record>}; a running job of the same task, target and flags is returned "
                            "instead. Read it with the jobs tool (aicad://reference/jobs)")] = False,
            new: Annotated[bool, Field(
                description="with async_: start a new job even when the same run is running")] = False,
    ) -> CallToolResult:
        """Run a project's task by name (aicad://reference/tasks): its `depends` first, each once, then its build at
        the task's level with its only, skip, on, fail_fast and overrides, then its export (`fab`: the pack) when
        the build passed in full (a partial one's is not run). The project says what its runs are: `verify` (heavy)
        is the done gate, `build` the quick look, and its own tasks in project.toml's [tasks]. A param given wins over the task's field; `overrides` adds to the task's key by key.
        The first step that fails stops the run. Each step's limit is the task's timeout, else the server's.
        A heavy run (`verify`) outlasts a tool call: `async_=true` starts it as a job (`aicad run TASK --async`), a
        process of its own that outlives the call, and returns at once; carry on at `edit` and read it with the `jobs`
        tool (`wait`).

        Returns a header per step (`> verify: parts/engine.py at heavy`), `up to date` when it measured nothing (every
        part from the build cache, every check replayed), its build's text, an export's lines, and the steps not run.
        Structured: `{"task", "target", "steps": [{"task", "target", "level", "up_to_date", "build": {"ok",
        "errors", "warnings", "failed_checks", ...}, "export"?}], "not_run", "ok"}`; with no task, `{"tasks":
        [{"name", "builtin", "description", "depends", "target", "line"}]}`; with `async_`, `{"job": <the job's
        record, as aicad jobs --json gives it>, "started": bool, "root": <the project root, the jobs tool's root>}`."""
        project = project_root(root, target) if root is not None or target is not None else find_root(Path.cwd())
        try:
            tasks = read_tasks(project)
            if task is None:
                rows = listing(project, tasks)
                return self._result(listing_lines(rows), {"tasks": rows})
            steps = [with_flags(t, level=level, only=_prefix_list(only), skip=_prefix_list(skip),
                                on=_prefix_list(on), fail_fast=fail_fast, overrides=overrides)
                     for t in plan(tasks, task)]
            targets = [step_target(project, tasks, t, target) for t in steps]
        except (ProfileError, UnknownTaskError, NoTargetError) as err:
            error = {"code": err.code, "message": err.message}
            return self._result(error_text(error), {"schema": SCHEMA, "error": error}, error=True)
        if new and not async_:
            return self._refused("new goes with async_: it starts a new job even when the same run is running")
        if async_:
            return await anyio.to_thread.run_sync(partial(
                self._start_job, project, task, target, steps, targets, level=level, only=only, skip=skip, on=on,
                fail_fast=fail_fast, overrides=overrides, debug=debug, new=new))
        lines, records, not_run, code, flagged = [], [], [], 0, False
        for i, (step, step_on) in enumerate(zip(steps, targets)):
            lines.append(header(step, step_on))
            limit = None if step.timeout is None else (step.timeout or MAX_TIMEOUT)
            scale = 1.0 if limit is None else limit / self.client.timeout
            params = {**self._params(step_on, step.overrides, str(project), debug, only=list(step.only) or None,
                                     skip=list(step.skip) or None, on=list(step.on) or None),
                      "checks": False, "level": step.level, "fail_fast": step.fail_fast}
            try:
                _validate("build", params)
            except WorkerError as err:  # refused mid-run: the steps before it kept, as the CLI keeps them
                records.append({"task": step.name, "target": step_on, "level": step.level, "up_to_date": False,
                                "build": None, "error": {"code": "bad-request", "message": str(err)}})
                lines.append(f"aicad run: {err}")
                code, flagged, not_run = 2, True, [t.name for t in steps[i + 1:]]
                break
            reply, internal = await self._reply("build", params, step_on, str(project), timeout_scale=scale)
            result = reply["result"]
            summary = build_summary(result)
            up_to_date = bool((reply.get("cache") or {}).get("up_to_date"))
            record = {"task": step.name, "target": step_on, "level": step.level, "up_to_date": up_to_date,
                      "build": summary}
            records.append(record)
            lines += [*(["up to date"] if up_to_date else []), reply["text"]]
            flagged = flagged or internal or _request_error(None, result, params)
            code = step_exit(summary)
            if step.export is not None and code != 0:  # a partial build (exit 3): an export runs after a full pass
                if code != 1:
                    record["export"] = None
                    lines.append(f"{step.export} export not run: a partial build (an export runs only after a full "
                                 "pass)")
            elif step.export is not None:
                params = self._params(step_on, step.overrides, str(project), debug, format=step.export, part=None,
                                      out_dir=None, each=False, checks=None, level=step.level)
                reply, internal = await self._reply("export", params, step_on, str(project), timeout_scale=scale)
                out = reply.get("action")
                if out is None:  # the worker never answered: a crash, timeout or cancel is the build's one error
                    first = next(d for d in reply["result"]["diagnostics"] if d["level"] == ERROR)
                    out = {"schema": SCHEMA, "error": {"code": first["code"], "message": first["message"]}}
                built = build_summary(reply["result"])
                record["export"] = {**out, "build": built}
                lines += error_text(out["error"]) if "error" in out else export_text(out)
                if not built["ok"]:
                    lines.append(reply["text"])
                flagged = flagged or internal
                code = 1 if ("error" in out or not built["ok"]) else 0
            if code == 1:
                not_run = [t.name for t in steps[i + 1:]]
                if not_run:
                    lines.append(f"not run: {', '.join(not_run)} ({step.name} failed)")
                break
        return self._result(lines, {"task": task, "target": target or targets[-1], "steps": records,
                                    "not_run": not_run, "ok": code == 0 and not not_run}, error=flagged)

    def _start_job(self, project: Path, task: str, target: str | None, steps: list, targets: list[str], *, level,
                   only, skip, on, fail_fast, overrides, debug: bool, new: bool) -> CallToolResult:
        """`run(async_=true)`: each step's build request checked as the worker will (a bad one refused, nothing
        started), then `aicad run TASK --async`'s job started (`aicad.jobs.start`, the CLI's line and key:
        `jobs.run_flags`), or the running job of the same run returned (unless `new`)."""
        if not jobs.SUPPORTED:
            return self._refused(jobs.UNSUPPORTED)
        for step, step_on in zip(steps, targets):
            params = {**self._params(step_on, step.overrides, str(project), debug, only=list(step.only) or None,
                                     skip=list(step.skip) or None, on=list(step.on) or None),
                      "checks": False, "level": step.level, "fail_fast": step.fail_fast}
            try:
                _validate("build", params)
            except WorkerError as err:
                return self._refused(str(err))
        flags = jobs.run_flags(level=level, only=_prefix_list(only), skip=_prefix_list(skip), on=_prefix_list(on),
                               overrides=overrides, fail_fast=fail_fast)
        argv = jobs.run_argv(task, target, project, flags, ["--debug"] if debug else [])
        try:
            job, started = jobs.start(project, argv, task=task, target=jobs.job_target(target or targets[-1], project),
                                      key=jobs.run_key(task, targets, flags, project), reuse=not new)
        except LinkedStateError as err:
            return self._refused(str(err))
        if started:
            line = (f"job {job.id} started: {task} on {job.record['target']} at {steps[-1].level} (the jobs tool: "
                    f"action=\"wait\", id={job.id}, root={str(project)!r})")
        else:
            line = (f"job {job.id} already running: {job.record['task']} on {job.record['target']} (the jobs tool: "
                    f"id={job.id}, root={str(project)!r}; new=true starts another)")
        return self._result([line], {"job": job.record, "started": started, "root": str(project)})

    async def jobs(self, action: Annotated[Literal["list", "show", "wait", "cancel"], Field(
            description="list: the project's jobs, newest first; show: one job, its steps so far and its log's last "
                        "lines; wait: block until it ends (at most timeout, and at most this server's limit per "
                        "call), then show it; cancel: stop it")] = "list",
            id: Annotated[int | None, Field(ge=1, description="the job's id (show, wait and cancel)")] = None,
            timeout: Annotated[float | str | None, Field(
                description="wait: stop waiting after this long, seconds or a time like 90s or 20min (default, 0 "
                            "and at most: this server's limit per call); the job is returned as it stands")] = None,
            tail: Annotated[int, Field(ge=0, le=2000, description="show and wait: the last N lines of the job's "
                                                                  "log")] = TAIL,
            root: Root = None) -> CallToolResult:
        """The project's jobs (aicad://reference/jobs): the runs started by `run` with async_=true, or by `aicad run
        TASK --async`, each a process of its own that outlives the call that started it. States: running, passed,
        partial, failed, cancelled, died. Start `verify` async when a design is ready, carry on at `fast`, then
        `wait` on it: a wait longer than this server's limit per call returns the job still `running`, so wait
        again.

        Returns the CLI's text (`aicad jobs`, `aicad jobs show ID`). Structured: list `{"jobs": [<record>]}`; show
        and wait the job's record (`{"id", "task", "target", "argv", "pid", "started", "updated", "finished",
        "state", "exit", "steps": [<a step's record as run gives it>], "step", "of"}`) with `"log"`, its last lines,
        and wait's `"waited_out"` (true when it still runs); cancel the record. An unknown id is a bad-request."""
        stop = threading.Event()  # set when the call is cancelled, so its wait ends with it
        try:
            return await anyio.to_thread.run_sync(partial(self._jobs, action, id, timeout, tail, root, stop),
                                                  abandon_on_cancel=True)
        finally:
            stop.set()

    def _jobs(self, action: str, id: int | None, timeout, tail: int, root: str | None,
              stop: threading.Event) -> CallToolResult:
        """`jobs`, on a thread of its own: it reads files and processes, and may wait."""
        project = Path(root).resolve() if root is not None else find_root(Path.cwd())  # as run's and aicad jobs'
        try:
            jobs.jobs_dir(project)
        except LinkedStateError as err:
            return self._refused(str(err))
        if action == "list":
            found = jobs.listing(project)
            text = [job_row(job) for job in found] or ["no jobs (run with async_=true starts one)"]
            return self._result(text, {"jobs": [job.record for job in found]})
        if id is None:
            return self._refused(f"jobs {action}: which job? give id (action=\"list\" lists them)")
        job = jobs.find(project, id)
        if job is None:
            return self._refused(f"jobs {action}: no job {id} in {project} (action=\"list\" lists them)")
        if action == "cancel":
            was = job.state
            job = jobs.cancel(job)
            said = f"job {job.id} cancelled" if was == jobs.RUNNING else f"job {job.id} had already ended: {job.state}"
            return self._result([said], job.record)
        extra = {}
        if action == "wait":
            try:
                given = None if timeout is None else parse_timeout(timeout, "timeout")
                limit = self.client.timeout if not given else min(given, self.client.timeout)  # 0: no limit of its own
            except TimeoutSettingError as err:
                return self._refused(str(err))
            job = jobs.wait(job, limit, stop=stop)
            extra = {"waited_out": job.state == jobs.RUNNING}
        lines = job_tail(job, tail)
        return self._result(show_lines(job, lines), {**job.record, "log": lines, **extra})

    async def feedback(self, action: Annotated[Literal["list", "draft", "show"], Field(
            description="list: the project's feedback drafts; draft: write one; show: one draft as it would be "
                        "sent")] = "list",
            kind: Annotated[Literal["bug", "gap", "slow", "test"] | None, Field(
                description="draft: bug (wrong result, crash, misleading message), gap (can't model, check or make "
                            "it), slow (works but costs too much time), test (fails without a code change)")] = None,
            title: Annotated[str | None, Field(
                description="draft: a plain statement of the problem, under about 90 characters, naming the API, "
                            "command or lint: \"passages_ok reads a sealed gland as a leak on a face seal\"")] = None,
            body: Annotated[str | None, Field(
                description="draft: markdown with ISSUES.md's headings, in order: '## Where it was found' (command, "
                            "version), '## What happens' (the smallest repro, fenced, and its output), '## Expected', "
                            "'## Why it matters', optional '## Options' and '## Related'. Write a small repro of "
                            "your own; don't paste the person's part files")] = None,
            areas: Annotated[list[Literal[feedback.AREAS]] | None, Field(
                description="draft: the areas it touches")] = None,
            id: Annotated[int | None, Field(ge=1, description="show: the draft's id")] = None,
            root: Root = None) -> CallToolResult:
        """Report a problem with aicad itself (aicad, not the design being built) as a GitHub issue draft in
        ISSUES.md's format. The draft is scrubbed before it is saved: the home and project directories, the user's
        and the machine's names, emails, IP addresses, tokens, keys and passwords, and other absolute paths are
        replaced. It is saved in the project's .aicad/feedback and nothing is sent: this tool can't send. Tell the
        person the draft's id; they read it and send it themselves with `aicad feedback send ID`, which opens it on
        GitHub for them to submit.

        Returns the draft's text, what was scrubbed (kinds and counts) and the send command. A bad kind, area or
        heading, a missing required heading, or what still looks like a secret after scrubbing is a bad-request: fix
        the text and draft again. Structured: list `{"drafts": [<draft>]}`; draft and show the draft's record
        (`{"id", "kind", "title", "areas", "fields", "replaced", "created", "opened"}`) with `"url"` (the prefilled
        page) and `"search_url"` (search for a duplicate first)."""
        project = Path(root).resolve() if root is not None else find_root(Path.cwd())
        try:
            text, out = await anyio.to_thread.run_sync(lambda: feedback.tool_reply(
                project, action, kind=kind, title=title, body=body, areas=areas, id=id))
        except (feedback.FeedbackError, LinkedStateError) as err:
            return self._refused(str(err))
        return self._result(text, out)

    async def _plain(self, action: str, params: dict, text) -> CallToolResult:
        """A tool that does not build: `catalog`, `test`."""
        try:
            _validate(action, params)
        except WorkerError as err:
            return self._refused(str(err))
        reply, internal = await self._reply(action, params, None, None)
        out = reply.get("action")
        if out is None:  # the worker never answered, or could not serve it
            first = next(d for d in reply["result"]["diagnostics"] if d["level"] == ERROR)
            out = {"schema": SCHEMA, "error": {"code": first["code"], "message": first["message"]}}
            return self._result(error_text(out["error"]), out, error=internal)
        if "error" in out:
            return self._result(error_text(out["error"]), out, error=out["error"]["code"] in REQUEST_ERRORS)
        return self._result(text(out), out)

    async def debug_info(self) -> CallToolResult:
        """The server's own state (enabled by AICAD_MCP_DEBUG=1): its pid, its worker's pid, and whether OCP or
        the kernel is loaded in the server process (it never should be)."""
        state = {"pid": os.getpid(), "worker_pid": self.client.pid, "ocp_loaded": "OCP" in sys.modules,
                 "kernel_loaded": "aicad.kernel" in sys.modules}
        return self._result([" ".join(f"{k}={v}" for k, v in state.items())], state)


def _validate(action: str, params: dict) -> None:
    """Check a request as the worker will (`aicad.actions.validate`, which
    is pure at import): a `WorkerError` naming the bad field."""
    from aicad.actions import ACTIONS, validate

    validate(action, ACTIONS[action], params)


def _prefix_list(value: str | list[str] | None) -> list | None:
    """`only`'s or `skip`'s prefixes as the build action takes them: a comma-separated string split, each
    stripped (an empty one is left for `validate` to refuse)."""
    if value is None:
        return None
    items = value.split(",") if isinstance(value, str) else value
    return [p.strip() if isinstance(p, str) else p for p in items]


def _request_error(code: str | None, result: dict, params: dict, *, out_given: bool = False) -> bool:
    """Whether the request itself was wrong (`isError`): the action's error
    `code` is a request error (`REQUEST_ERRORS`), or a write failure under
    the `out` it gave; or the build could not load the target
    (`bad-target` with no tree: raised by the part's own code, a tree was
    recorded and it is the model's failure), or refused one of its
    `overrides` (`bad-override`, `unknown-param`, or `unit-mismatch` naming an override key), or its `only` or
    `skip` (`unknown-check`), or its `on` (`unknown-path`)."""
    if code in REQUEST_ERRORS or (code == WRITE_FAILED and out_given):
        return True
    overrides = params.get("overrides") or {}
    unloaded = result.get("tree") is None
    for d in result["diagnostics"]:
        if d["level"] != ERROR:
            continue
        if (d["code"] == "bad-target" and unloaded) or (d["code"] in OVERRIDE_ERRORS and d["path"] in overrides) or (
                d["code"] == UNKNOWN_CHECK) or (d["code"] == "unknown-path" and params.get("on")):
            return True
    return False


TOOLS = ("build", "test", "inspect", "measure", "query", "render", "export", "drawing", "catalog", "catalog_manage",
         "compare", "find", "run", "jobs", "feedback")
FEATURES_URI = "aicad://reference/features"  # `aicad help features`, as a resource (spec §6)
FRAMES_URI = "aicad://reference/frames"  # `aicad help frames`
LINTS_URI = "aicad://reference/lints"  # `aicad help lints` (M2d)
HOLES_URI = "aicad://reference/holes"  # aicad help holes (M6a)
LAYOUT_URI = "aicad://reference/layout"  # aicad help layout (L1)
THREADS_URI = "aicad://reference/threads"  # aicad help threads (G2a)
ADDRESSING_URI = "aicad://reference/addressing"  # aicad help addressing (D1)
API_URI = "aicad://reference/api"  # aicad help api (D1)
MATERIALS_URI = "aicad://reference/materials"  # aicad help materials (D1)
TRAITS_URI = "aicad://reference/traits"  # aicad help traits (part traits)
CATALOG_URI = "aicad://reference/catalog"  # aicad help catalog: the parts catalog (aicad.library)
def _topic_page(name: str):
    """An `aicad help` topic (`aicad.help.pages.TOPICS`) as a resource's function: read on first use."""
    def page() -> str:
        return topic_text(name)

    page.__name__ = f"{name}_text"
    return page


MACHINES_URI = "aicad://reference/machines"  # aicad help machines (E7: a machine's travel, chains, feet and frame)
CABLES_URI = "aicad://reference/cables"  # aicad help cables (W1)
CLIPS_URI = "aicad://reference/clips"  # aicad help clips (W2)
ELECTRICS_URI = "aicad://reference/electrics"  # aicad help electrics (W3)
WIRING_URI = "aicad://reference/wiring"  # aicad help wiring (W5)
FAB_URI = "aicad://reference/fab"  # aicad help fab (F1)
RENDER_URI = "aicad://reference/render"  # aicad help render (X1)
DRAWING_URI = "aicad://reference/drawing"  # aicad help drawing (M9)
STRUCTURE_URI = "aicad://reference/structure"  # aicad help structure (E1)
STIFFNESS_URI = "aicad://reference/stiffness"  # aicad help stiffness (R2)
PROJECT_URI = "aicad://reference/project"  # aicad help project
SIM_URI = "aicad://reference/sim"  # aicad help sim: simulation mode
ANALYSES_URI = "aicad://reference/analyses"  # aicad help analyses: the analysis layer's facets
REFERENCE_URI = "aicad://reference"  # aicad help alone: the topics' index
SKILLS_URI = "aicad://skills"  # `aicad skill`: the index
SKILL_TEMPLATE = "aicad://skills/{name}"  # `aicad skill NAME`
SKILL_RESOURCE_TEMPLATE = "aicad://skills/{name}/resources/{file}"  # `aicad skill NAME FILE`
SKILL_EXAMPLE_TEMPLATE = "aicad://skills/{name}/example"  # `aicad skill NAME --example`
CARDS_URI = "aicad://cards"  # `aicad card`: the index (M2e)
CARD_TEMPLATE = "aicad://cards/{name}"  # `aicad card NAME`
TOOL_ANNOTATIONS = {
    "build": READ_ONLY, "test": READ_ONLY, "inspect": READ_ONLY, "measure": READ_ONLY, "query": READ_ONLY,
    "catalog": READ_ONLY, "find": READ_ONLY, "render": WRITES, "export": WRITES, "drawing": WRITES,
    "compare": WRITES, "run": WRITES, "jobs": WRITES, "feedback": WRITES, "catalog_manage": OPEN_WORLD_WRITES,
}


class SkillResourceError(SkillError, ResourceError):
    """A skill that cannot be served, as the SDK's anticipated resource
    error, so the client reads its message (any other exception reaches the
    client as a bare `Error reading resource <uri>`)."""


class UnknownSkillResourceError(SkillResourceError, UnknownSkillError, ResourceNotFoundError):
    """A skill, resource or example that does not exist; its message lists what there is."""


def _skill_resource(read, target: str, *args) -> str:
    """`read(*args)`, as a resource, traced as a skill read of `target` (`aicad.trace`)."""
    call = trace.start("mcp", "skill", target)
    try:
        text = read(*args)
    except SkillError as err:
        if call is not None:
            call.finish(2 if isinstance(err, UnknownSkillError) else 1)
        cls = UnknownSkillResourceError if isinstance(err, UnknownSkillError) else SkillResourceError
        raise cls(err.message, path=err.path, code=err.code) from err
    if call is not None:
        call.finish(0)
    return text


def _skills_index() -> str:
    return _skill_resource(skills_index_text, "")


def _skill(name: str) -> str:
    return _skill_resource(skill_text, trace.skill_target(name), name)


def _skill_file(name: str, file: str) -> str:
    return _skill_resource(resource_text, trace.skill_target(name, file), name, file)


def _skill_example(name: str) -> str:
    return _skill_resource(example_text, trace.skill_target(name, example=True), name)


class CardResourceError(CardError, ResourceError):
    """A card that cannot be served (a card module that does not import, or a card that cannot be described), as the
    SDK's anticipated resource error."""


class UnknownCardResourceError(CardResourceError, ResourceNotFoundError):
    """`aicad://cards/<name>` of a name no card has; its message names the close matches."""


def _card_resource(read, target: str, *args) -> str:
    """`read(*args)`, as a resource, traced as a card read of `target` (`aicad.trace`)."""
    call = trace.start("mcp", "card", target)
    try:
        text = read(*args)
    except CardError as err:
        if call is not None:
            call.finish(2 if err.code == "unknown-card" else 1)
        cls = UnknownCardResourceError if err.code == "unknown-card" else CardResourceError
        raise cls(err.message, path=err.path, code=err.code) from err
    if call is not None:
        call.finish(0)
    return text


def _cards_index() -> str:
    return _card_resource(card_index_text, "")


def _card(name: str) -> str:
    from aicad.cards import get_card

    return _card_resource(lambda: card_text(get_card(name)), name)


def create_server(tools: AicadTools | None = None) -> MCPServer:
    """An `MCPServer` serving `tools` (default: a new `AicadTools`)."""
    tools = tools if tools is not None else AicadTools()
    on = feedback.enabled()  # $AICAD_FEEDBACK=off: no feedback tool, and the instructions don't mention it
    server = MCPServer("aicad", instructions=INSTRUCTIONS + (feedback.MCP_INSTRUCTION if on else ""), log_level="WARNING")
    for name in (n for n in TOOLS if on or n != "feedback"):
        server.add_tool(getattr(tools, name), name=name, annotations=TOOL_ANNOTATIONS[name])
    if os.environ.get("AICAD_MCP_DEBUG"):
        server.add_tool(tools.debug_info, name="aicad_debug", annotations=READ_ONLY)
    for name, description in topic_resources():  # every topic, the core's and each kit's (`aicad.help.pages`)
        server.resource(f"{REFERENCE_URI}/{name}", name=name, mime_type="text/plain",
                        description=description)(_topic_page(name))
    server.resource(REFERENCE_URI, name="reference", mime_type="text/plain",
                    description="the reference pages, a line each (the text of aicad help)")(help_index_text)
    server.resource(SKILLS_URI, name="skills", mime_type="text/plain",
                    description="the skills: each one's name, what it matches and when to use it (the text of "
                                "aicad skill)")(_skills_index)
    server.resource(SKILL_TEMPLATE, name="skill", mime_type="text/markdown",
                    description="one skill's SKILL.md: when to use it, its steps, its Check items and its "
                                "resources (aicad skill NAME)")(_skill)
    server.resource(SKILL_RESOURCE_TEMPLATE, name="skill-resource", mime_type="text/markdown",
                    description="one of a skill's resources: decision tables, numbers with sources, what a "
                                "request sounds like (aicad skill NAME FILE)")(_skill_file)
    server.resource(SKILL_EXAMPLE_TEMPLATE, name="skill-example", mime_type="text/plain",
                    description="a skill's example aicad project, each file under a '# file: <path>' line (aicad "
                                "skill NAME --example)")(_skill_example)
    server.resource(CARDS_URI, name="cards", mime_type="text/plain",
                    description="the spec cards (VESA, NEMA, ...): each one's name, title and keywords (the text "
                                "of aicad card)")(_cards_index)
    server.resource(CARD_TEMPLATE, name="card", mime_type="text/plain",
                    description="one spec card: its specs, their helpers (signatures and what each gives), values "
                                "with sources, roles, rules and conventions, and the follows() line (aicad card "
                                "NAME)")(_card)
    server.prompt(name="design", description="design an object with aicad: read and follow the designing-an-object "
                                             "skill for it")(design_prompt)
    server.prompt(name="review-structure", description="review a part file against the Check items of the skills "
                                                       "its build lists; report only")(review_structure_prompt)
    server.aicad_tools = tools
    return server


def serve_stdio() -> int | None:
    """Serve MCP over stdin/stdout until the client closes it (the CLI's
    `aicad mcp serve --stdio`). Logs go to stderr."""
    logging.basicConfig(stream=sys.stderr, level=logging.WARNING, format="aicad mcp: %(message)s")
    try:
        tools = AicadTools()
    except TimeoutSettingError as err:  # a bad AICAD_TIMEOUT stops the server at start, naming it
        print(f"aicad mcp serve: {err}", file=sys.stderr)
        return 2
    # the working directory's project: its own kits' topics are resources, and its sections, lints and materials
    # are on the core's pages (`aicad help` does the same)
    load_project_kits()
    try:
        create_server(tools).run("stdio")
    except KeyboardInterrupt:
        pass
    finally:
        tools.client.close()
    return None
