"""The aicad MCP server (spec §6): `aicad mcp serve --stdio`.

Each worker action is an MCP tool: `build`, `test`, `inspect`, `measure`,
`query`, `render`, `export` and `catalog`. Their parameters mirror the CLI:
the building tools take `file`, `overrides`, `root` and `debug` plus the
action's own. A relative `file` (or `out`) is relative to `root` when given,
else to the server's working directory; the project root is found from
`file` as the CLI finds it.

Every reply is a `CallToolResult`:

- **text**: the CLI's text form (`aicad.replies`), which is compact, with
  sources relative to the project root. When the build is not ok it starts
  with a one-line status (`build FAILED — 1 error, 0 checks passed`) and
  ends with the build's text form.
- **structured content**: the CLI's `--json` payload. For a building tool
  it carries `build: {"ok", "errors", "warnings", "failed_checks"}` next
  to the action's output, so an action that worked on a failed build never
  reads as success.
- **images**: `render` and `query` with `render=true` return one PNG
  (`ImageContent`) per view, and also write it to `<root>/out/` (or `out`)
  as the CLI does.

`isError` is set only for an invalid request: a bad parameter, an unknown
target file (`bad-target`), or an action error caused by the input (a bad
expression, selector, path or view). A failed build or failed checks is a
normal result, as is a worker crash, timeout or cancellation: those come
back with their diagnostic code (`kernel-crash`, `kernel-timeout`,
`worker-exit`, `cancelled`) and never raise out of the server.

The server owns one `WorkerClient`; the builds run in its worker process,
so this process never imports OCP or the kernel (the meta-test checks).
Requests are served one at a time. A cancelled MCP request calls
`WorkerClient.cancel()`, which kills the worker under it; the next request
starts a new one. Logs go to stderr; stdout carries only the protocol.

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
from typing import Annotated

import anyio
import anyio.to_thread
from mcp.server.mcpserver import MCPServer
from mcp.types import CallToolResult, ImageContent, TextContent, ToolAnnotations
from pydantic import Field

from aicad.client import WorkerClient, WorkerError, project_root
from aicad.diagnostics import ERROR
from aicad.replies import (build_status, build_summary, catalog_text, error_text, export_text, inspect_text,
                           legend_text, measure_text, parse_section, part_path, query_text, section_error, short_tree,
                           test_dir, test_text, write_png)

log = logging.getLogger("aicad.mcp")

SCHEMA = 1
REQUEST_ERROR = WorkerError.code  # a request `aicad.actions.validate` refuses
# Action errors that are not the request's fault: the build failed, or a file could not be written.
NOT_REQUEST_ERRORS = frozenset({"export-blocked", "export-failed"})

INSTRUCTIONS = """aicad builds parametric CAD parts written in Python (parts/*.py in a project holding project.toml).
Edit the part files with your own file tools, then call `build` to see diagnostics and checks. Use `inspect` for the
part tree, `measure` and `query` for geometry, `render` to look at it, `export` for STL/3MF/STEP. Every building
tool's structured reply carries `build.ok`: an action can succeed on a failed build, so read it."""

# --- parameter types (their descriptions reach the AI through the tool schema) --------------------------

File = Annotated[str, Field(description="the part file, e.g. parts/enclosure.py, or parts/enclosure.py:Lid for a "
                                        "class; relative to `root` if given, else to the server's working directory")]
Overrides = Annotated[dict[str, str] | None, Field(
    description="parameter overrides for a what-if build without editing the file, e.g. "
                "{\"wall\": \"3mm\", \"enclosure.lid.thickness\": \"2mm\"}")]
Root = Annotated[str | None, Field(description="the project root (default: the nearest directory above the file "
                                               "holding project.toml)")]
Debug = Annotated[bool, Field(description="attach the exception chain to each error diagnostic")]
Size = Annotated[list[int] | None, Field(description="image size in pixels, [width, height] (default [800, 600])")]
Out = Annotated[str | None, Field(description="the directory files are written to (default: <root>/out)")]
Part = Annotated[str | None, Field(description="a sub-part's dotted path, full or relative to the root part, "
                                               "e.g. lid")]

READ_ONLY = ToolAnnotations(read_only_hint=True, open_world_hint=False)
WRITES = ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=True, open_world_hint=False)


class _Request:
    """One worker call as the cancel path sees it."""

    def __init__(self):
        self.cancelled = False
        self.done = threading.Event()


class AicadTools:
    """The MCP tools, as plain async methods (the tests call them without
    a transport). `client` is the `WorkerClient` they share (default: a new
    one, started on the first call)."""

    def __init__(self, client: WorkerClient | None = None):
        self.client = client if client is not None else WorkerClient()
        self._serial = threading.Lock()  # one worker call at a time
        self._state = threading.Lock()  # guards `_current`
        self._current: _Request | None = None

    # --- calling the worker, cancellably -----------------------------------------------------------------

    async def _call(self, action: str, params: dict) -> dict | None:
        """`client.call(action, **params)` on a thread. If the MCP request is
        cancelled while it runs, the worker call is cancelled too
        (`WorkerClient.cancel()`) and the cancellation propagates; the
        abandoned call then returns `cancelled` to nobody."""
        request = _Request()
        try:
            return await anyio.to_thread.run_sync(partial(self._run, request, action, params),
                                                  abandon_on_cancel=True)
        except anyio.get_cancelled_exc_class():
            threading.Thread(target=self._cancel, args=(request,), name="aicad-mcp-cancel", daemon=True).start()
            raise

    def _run(self, request: _Request, action: str, params: dict) -> dict | None:
        try:
            with self._serial:
                with self._state:
                    if request.cancelled:
                        return None  # cancelled while it waited its turn
                    self._current = request
                try:
                    return self.client.call(action, **params)
                finally:
                    with self._state:
                        self._current = None
        finally:
            request.done.set()

    def _cancel(self, request: _Request) -> None:
        """Cancel `request`'s worker call: at once if it is in flight, else as
        soon as it is (while the worker starts, `cancel()` cannot act yet),
        and not at all if it has finished or never started."""
        request.cancelled = True
        while not request.done.is_set():
            with self._state:
                if self._current is request and self.client.cancel():
                    log.info("cancelled the worker call for %s", request)
                    return
            request.done.wait(0.05)

    # --- replies -----------------------------------------------------------------------------------------

    @staticmethod
    def _result(text: list[str], structured: dict, *, error: bool = False, images=()) -> CallToolResult:
        content = [TextContent(type="text", text="\n".join(text))]
        content += [ImageContent(type="image", data=png, mime_type="image/png") for png in images]
        return CallToolResult(content=content, structured_content=structured, is_error=error)

    @classmethod
    def _refused(cls, err: WorkerError) -> CallToolResult:
        error = {"code": REQUEST_ERROR, "message": str(err)}
        return cls._result(error_text(error), {"schema": SCHEMA, "error": error}, error=True)

    @staticmethod
    def _params(file, overrides, root, debug, **extra) -> dict:
        params = {"target": file, "overrides": dict(overrides or {}), "root": root, "debug": debug}
        return {**params, **{k: v for k, v in extra.items() if v is not None}}

    @staticmethod
    def _out_dir(out: str | None, root: str | None, project: Path | None) -> Path:
        if out:
            base = Path(root) if root is not None else Path.cwd()
            return (base / out).resolve()
        return (project or Path.cwd()) / "out"

    async def _building(self, action: str, file: str, root: str | None, params: dict, text, *, images=None):
        """Run a building action: `text(out, project)` gives the action's
        lines (an `error` in `out` is handled here), `images(out, tree,
        project)` pulls its PNGs out of `out` (writing them, and replacing
        them by paths) and returns them."""
        try:
            _validate(action, params)
        except WorkerError as err:
            return self._refused(err)
        project = project_root(root, file)
        try:
            reply = await self._call(action, params)
        except WorkerError as err:  # the worker could not serve it: an aicad bug, or it would not start
            error = {"code": REQUEST_ERROR, "message": str(err)}
            return self._result(error_text(error), {"schema": SCHEMA, "error": error})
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
                    out = {"schema": out["schema"], "error": {"code": "export-failed", "message": failed}}
            lines = None if "error" in out else text(out, project)
        if lines is None:
            source = params.get("expr") or params.get("selector")
            lines = error_text(out["error"], source)
        request_error = "error" in out and out["error"]["code"] not in NOT_REQUEST_ERRORS and reply.get(
            "action") is not None
        if not summary["ok"]:
            lines = [build_status(build_text), *lines, build_text]
        return self._result(lines, {**out, "build": summary}, error=request_error or _bad_target(result),
                            images=pngs)

    # --- the tools ---------------------------------------------------------------------------------------

    async def build(self, file: File, overrides: Overrides = None, root: Root = None,
                    debug: Debug = False) -> CallToolResult:
        """Build a part file and report its diagnostics and checks. Call it after every edit.

        Returns the short part tree (a line per part: path, params with values, port count), then one row per
        error, failed check, warning and info (`source  path  level  code  message`), then the status line
        (`ok — 2 checks passed` or `FAILED — 1 error, ...`). Structured: `BuildResult.to_dict()` (`ok`,
        `diagnostics`, `checks`, `tree`, `cache`) plus the `build` counts. No images: use `render`."""
        params = self._params(file, overrides, root, debug)
        try:
            _validate("build", params)
        except WorkerError as err:
            return self._refused(err)
        try:
            reply = await self._call("build", params)
        except WorkerError as err:
            error = {"code": REQUEST_ERROR, "message": str(err)}
            return self._result(error_text(error), {"schema": SCHEMA, "error": error})
        result, build_text = reply["result"], reply["text"]
        summary = build_summary(result)
        lines = [*(short_tree(result["tree"]) if result["tree"] else []), build_text]
        if not summary["ok"]:
            lines.insert(0, build_status(build_text))
        return self._result(lines, {**result, "build": summary}, error=_bad_target(result))

    async def inspect(self, file: File, path: Annotated[str | None, Field(
            description="a dotted path, full or relative to the root part: lid, floor.top, enclosure.top")] = None,
            overrides: Overrides = None, root: Root = None, debug: Debug = False) -> CallToolResult:
        """The part tree, or the part, feature, port or face at `path`. Use it to learn the names to measure,
        query, highlight or override. Works on a failed build (the tree as far as it was recorded).

        Returns a part's class, source line, params with values, ports (`port a.top -> a.floor.top`), features
        and sub-parts; a feature's roles; a port's face. Structured: `{"path", "kind", "node"}`."""
        params = self._params(file, overrides, root, debug, path=path)
        return await self._building("inspect", file, root, params, inspect_text)

    async def measure(self, file: File, expr: Annotated[str, Field(
            description="e.g. enclosure.lid.volume, distance(enclosure.lid.plate.bottom, enclosure.floor.top), "
                        "bbox(enclosure), mass(enclosure), area(enclosure.floor.top)")],
            overrides: Overrides = None, root: Root = None, debug: Debug = False) -> CallToolResult:
        """Measure an expression on a fresh build: a value with units, and where it was measured.

        Returns `EXPR = 4800mm³  at (0, 0, 1)`. Structured: `{"expr", "value": {"value", "unit"}, "location"}`
        (mm, mm2, mm3, deg, g). A bad expression is an error pointing at its column."""
        params = self._params(file, overrides, root, debug, expr=expr)
        return await self._building("measure", file, root, params, lambda out, _: measure_text(out))

    async def query(self, file: File, selector: Annotated[str, Field(
            description="e.g. faces(enclosure.lid, normal=+z), faces(enclosure, type=cylinder)")],
            render: Annotated[bool, Field(description="also return a PNG with the faces highlighted")] = False,
            view: Annotated[str, Field(description="the view of the PNG: iso, front, back, left, right, top, "
                                                   "bottom")] = "iso",
            size: Size = None, out: Out = None, overrides: Overrides = None, root: Root = None,
            debug: Debug = False) -> CallToolResult:
        """The faces a selector matches, with their type, area, center, normal and tags (the names to use in
        mates, checks and highlights).

        With `render`, also a PNG with them highlighted (returned as an image and written to
        <root>/out/<part>-query-<view>.png). Structured: `{"selector", "faces", "path"?}`."""
        params = self._params(file, overrides, root, debug, selector=selector, render=render, view=view, size=size)

        def images(output, tree, project):
            if "png" not in output:
                return [], None
            png = output.pop("png")
            path = self._out_dir(out, root, project) / f"{part_path(tree, None)}-query-{view}.png"
            failed = write_png(png, path)
            output["path"] = str(path)
            return [png], failed

        def text(output, _):
            return query_text(output) + ([f"wrote {output['path']}"] if "path" in output else [])

        return await self._building("query", file, root, params, text, images=images)

    async def render(self, file: File, views: Annotated[list[str] | None, Field(
            description="iso, front, back, left, right, top, bottom (default [iso, front, top])")] = None,
            part: Part = None, size: Size = None, highlight: Annotated[list[str] | None, Field(
                description="face or feature paths to draw red; 'diagnostics' for the build's findings")] = None,
            labels: Annotated[bool, Field(description="number the faces and list them in the legend")] = False,
            section: Annotated[str | None, Field(description="cut with a plane, PLANE[:OFFSET] in mm, e.g. xz:5")]
            = None,
            flip: Annotated[bool, Field(description="with section, keep the other side")] = False,
            out: Out = None, overrides: Overrides = None, root: Root = None, debug: Debug = False) -> CallToolResult:
        """Render the part: one PNG per view, returned as images and written to <root>/out/<part>-<view>.png.
        Use it to check what you built looks right; `highlight` and `labels` show where faces are.

        Returns a line per view (`iso  800x600  /abs/out/enclosure-iso.png`) with the numbered legend under it
        when labelled. Structured: `{"views": [{"view", "width", "height", "path", "markers", "legend"}]}`."""
        cut = None
        if section:
            cut = parse_section(section)
            if cut is None:
                return self._refused(WorkerError(f"section {section_error(section)}"))
            cut.update({"flip": True} if flip else {})
        params = self._params(file, overrides, root, debug, views=views, part=part, size=size, highlight=highlight,
                              labels=labels, section=cut)

        def images(output, tree, project):
            directory, name, pngs = self._out_dir(out, root, project), part_path(tree, part), []
            for shown in output["views"]:
                png = shown.pop("png")
                path = directory / f"{name}-{shown['view']}.png"
                failed = write_png(png, path)
                if failed:
                    return pngs, failed
                shown["path"] = str(path)
                pngs.append(png)
            return pngs, None

        def text(output, _):
            lines = []
            for shown in output["views"]:
                lines.append(f"{shown['view']}  {shown['width']}x{shown['height']}  {shown['path']}")
                lines += legend_text(shown["legend"])
            return lines

        return await self._building("render", file, root, params, text, images=images)

    async def export(self, file: File, format: Annotated[str, Field(description="stl, 3mf or step")],
                     part: Part = None, out: Out = None, overrides: Overrides = None, root: Root = None,
                     debug: Debug = False) -> CallToolResult:
        """Write the part as STL, 3MF or STEP to <root>/out/ (or `out`). Refused (`export-blocked`) while the
        build has errors.

        Returns `wrote /abs/out/enclosure.stl  27484 bytes`, then triangles, warnings and failed checks.
        Structured: `{"format", "files": [{"path" (absolute), "bytes", "format", "part"}], ...}`."""
        project = project_root(root, file)
        out_dir = str(self._out_dir(out, root, project)) if out else None
        params = self._params(file, overrides, root, debug, format=format, part=part, out_dir=out_dir)
        return await self._building("export", file, root, params, lambda output, _: export_text(output))

    async def catalog(self, query: Annotated[str, Field(description="e.g. M3, 608, heatset")],
                      root: Annotated[str | None, Field(description="the project whose profile sets the fits "
                                                                    "(default: the server's working directory)")]
                      = None) -> CallToolResult:
        """Hardware dimensions and hole sizes: bolts (with clearance holes per fit), nuts, heat-set inserts,
        bearings (with housing fits). Use it before sizing a hole or pocket.

        Returns a line per item. Structured: `{"query", "items": [...]}`, dimensions as `{"value", "unit"}`."""
        return await self._plain("catalog", {"query": query, "root": root}, catalog_text)

    async def test(self, dir: Annotated[str | None, Field(
            description="the project root (default: the server's working directory's project)")] = None,
            determinism: Annotated[bool, Field(description="also check each part builds the same twice")] = False,
            debug: Debug = False) -> CallToolResult:
        """Build every parts/*.py main part of a project, as CI does.

        Returns a line per file (`parts/a.py  ok — 2 checks passed`, a failed file's rows under it, `skipped (no
        part)` for a helper module), then the total. Structured: `{"root", "ok", "parts", "skipped"}`."""
        params = {"dir": str(test_dir(dir)), "debug": debug, "determinism": determinism}
        return await self._plain("test", params, test_text)

    async def _plain(self, action: str, params: dict, text) -> CallToolResult:
        """A tool that does not build: `catalog`, `test`."""
        try:
            _validate(action, params)
        except WorkerError as err:
            return self._refused(err)
        try:
            reply = await self._call(action, params)
        except WorkerError as err:
            error = {"code": REQUEST_ERROR, "message": str(err)}
            return self._result(error_text(error), {"schema": SCHEMA, "error": error})
        out = reply.get("action")
        if out is None:  # the worker never answered
            first = next(d for d in reply["result"]["diagnostics"] if d["level"] == ERROR)
            out = {"schema": SCHEMA, "error": {"code": first["code"], "message": first["message"]}}
            return self._result(error_text(out["error"]), out)
        if "error" in out:
            return self._result(error_text(out["error"]), out, error=True)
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


def _bad_target(result: dict) -> bool:
    """Whether the build never loaded its target: no such file or class."""
    return result.get("tree") is None and any(
        d["level"] == ERROR and d["code"] == "bad-target" for d in result["diagnostics"])


TOOLS = ("build", "test", "inspect", "measure", "query", "render", "export", "catalog")
WRITING_TOOLS = frozenset({"render", "export"})


def create_server(tools: AicadTools | None = None) -> MCPServer:
    """An `MCPServer` serving `tools` (default: a new `AicadTools`)."""
    tools = tools if tools is not None else AicadTools()
    server = MCPServer("aicad", instructions=INSTRUCTIONS, log_level="WARNING")
    for name in TOOLS:
        server.add_tool(getattr(tools, name), name=name,
                        annotations=WRITES if name in WRITING_TOOLS else READ_ONLY)
    if os.environ.get("AICAD_MCP_DEBUG"):
        server.add_tool(tools.debug_info, name="aicad_debug", annotations=READ_ONLY)
    server.aicad_tools = tools
    return server


def serve_stdio() -> int | None:
    """Serve MCP over stdin/stdout until the client closes it (the CLI's
    `aicad mcp serve --stdio`). Logs go to stderr."""
    logging.basicConfig(stream=sys.stderr, level=logging.WARNING, format="aicad mcp: %(message)s")
    tools = AicadTools()
    try:
        create_server(tools).run("stdio")
    except KeyboardInterrupt:
        pass
    finally:
        tools.client.close()
    return None
