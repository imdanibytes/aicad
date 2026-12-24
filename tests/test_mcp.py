"""The MCP server (plan 1d Task 8, spec §6): `aicad mcp serve --stdio`
exposes the worker actions as MCP tools. The text content is the CLI's text
form; the structured content is the CLI's `--json` payload, with the
`build` block on every building tool; `render` (and `query` with `render`)
return PNG images. `isError` only for an invalid request; a failed build,
a crash or a cancellation is a normal, structured result."""
import base64
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

mcp = pytest.importorskip("mcp")

import anyio  # noqa: E402

from aicad.cli import main  # noqa: E402
from aicad.client import WorkerClient  # noqa: E402
from aicad.mcp_server import AicadTools, create_server  # noqa: E402

FIXTURES = Path(__file__).parent / "fixtures" / "projects"
REPO = Path(__file__).parent.parent
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
# the enclosure fixture is a 1d `Part` with child parts that calls mate(): exactly its two `deprecated` warnings (M2a)
OK = {"ok": True, "errors": 0, "warnings": 2, "failed_checks": 0, "level": "edit"}
# measure's and render's build block: their checks do not run by default, so it says no level
UNCHECKED = {**{k: v for k, v in OK.items() if k != "level"}, "checked": False}

BAD = """from aicad import Box, Part, mm


class Bad(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)
        self.port("top", self.body.top)
        1 / 0
"""

EXITS = """import os

from aicad import Box, Part, mm


class Exits(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)
        os._exit(3)
"""

SLOW = """import time

from aicad import Box, Part, mm


class Slow(Part):
    def build(self):
        time.sleep(60)
        self.body = Box(10 * mm, 10 * mm, 10 * mm)
"""


@pytest.fixture(scope="module")
def tools():
    client = WorkerClient(timeout=120)
    yield AicadTools(client)
    client.close()


@pytest.fixture
def enclosure(tmp_path, monkeypatch) -> Path:
    root = Path(shutil.copytree(FIXTURES / "enclosure", tmp_path / "enclosure"))
    for name, text in {"bad.py": BAD, "exits.py": EXITS, "slow.py": SLOW}.items():
        (root / "parts" / name).write_text(text)
    monkeypatch.chdir(root)
    return root


def call(tool, **params):
    return anyio.run(lambda: tool(**params))


def text_of(result) -> str:
    return result.content[0].text


def cli(capsys, *argv) -> tuple[int, str]:
    code = main(list(argv))
    return code, capsys.readouterr().out


def cli_json(capsys, *argv) -> dict:
    return json.loads(cli(capsys, *argv, "--json")[1])


def _no_cache(reply: dict) -> dict:
    """The build's `cache` (its hits and misses) differs between the CLI's
    disk cache and the worker's warm one; everything else must not."""
    return {k: v for k, v in reply.items() if k != "cache"}


# --- parity with the CLI ---------------------------------------------------------------------------------


def test_build_matches_the_cli(tools, enclosure, capsys):
    result = call(tools.build, file="parts/enclosure.py", overrides={"wall": "3mm"})
    assert not result.is_error
    expected = cli_json(capsys, "build", "parts/enclosure.py", "-o", "wall=3mm")
    assert _no_cache(result.structured_content) == {**_no_cache(expected), "build": OK}
    assert text_of(result) == cli(capsys, "build", "parts/enclosure.py", "-o", "wall=3mm")[1].rstrip("\n")


@pytest.mark.parametrize("tool, params, argv", [
    ("inspect", {}, ["inspect", "parts/enclosure.py"]),
    ("inspect", {"path": "floor.top"}, ["inspect", "parts/enclosure.py", "floor.top"]),
    ("measure", {"expr": "bbox(enclosure)"}, ["measure", "parts/enclosure.py", "bbox(enclosure)"]),
    ("measure", {"expr": "bbox(enclosure)", "checks": True},
     ["measure", "parts/enclosure.py", "bbox(enclosure)", "--checks"]),
    ("query", {"selector": "faces(enclosure.lid, normal=+z)"},
     ["query", "parts/enclosure.py", "faces(enclosure.lid, normal=+z)"]),
    ("query", {"selector": "faces(enclosure.lid, normal=+z)", "render": True, "size": [200, 100]},
     ["query", "parts/enclosure.py", "faces(enclosure.lid, normal=+z)", "--render", "--size", "200x100"]),
    ("render", {"views": ["iso", "top"], "size": [200, 150], "labels": True, "part": "lid"},
     ["render", "parts/enclosure.py", "--views", "iso,top", "--size", "200x150", "--labels", "--part", "lid"]),
    ("render", {"views": ["front"], "size": [200, 150], "section": "xz:1.5mm", "flip": True},
     ["render", "parts/enclosure.py", "--views", "front", "--size", "200x150", "--section", "xz:1.5mm", "--flip"]),
    ("export", {"format": "step", "part": "lid"}, ["export", "parts/enclosure.py", "--format", "step", "--part",
                                                   "lid"]),
])
def test_a_building_tool_matches_the_cli(tools, enclosure, capsys, tool, params, argv):
    result = call(getattr(tools, tool), file="parts/enclosure.py", **params)
    assert not result.is_error
    assert result.structured_content == cli_json(capsys, *argv)
    unchecked = tool in ("inspect", "measure", "query", "render") and not params.get("checks")
    assert result.structured_content["build"] == (UNCHECKED if unchecked else {**OK, "level": "fast"})
    assert text_of(result) == cli(capsys, *argv)[1].rstrip("\n")


FAILING = """from aicad import Box, Part, check, mm


class Failing(Part):
    def build(self):
        self.body = Box(20 * mm, 20 * mm, 10 * mm)

    def checks(self):
        yield check("screw reach", False, measured=3.1 * mm, expected=">= 4mm")
"""


def test_measure_and_render_run_the_checks_only_when_asked(tools, enclosure):
    """Plotter after-probe 3, stuck point 10: a measurement or a picture is
    not buried under the checks (which a pose given by override fails by
    design); `checks=true` runs them, as `render` with
    `highlight=["diagnostics"]` does, which marks the failed ones."""
    (enclosure / "parts" / "failing.py").write_text(FAILING)
    unchecked = {"ok": True, "errors": 0, "warnings": 0, "failed_checks": 0, "checked": False}
    result = call(tools.measure, file="parts/failing.py", expr="failing.volume")
    assert not result.is_error and result.structured_content["build"] == unchecked
    assert text_of(result) == "failing.volume = 4000mm³  at (0, 0, 5)"
    result = call(tools.measure, file="parts/failing.py", expr="failing.volume", checks=True)
    assert result.structured_content["build"] == {"ok": False, "errors": 0, "warnings": 0, "failed_checks": 1,
                                                  "level": "fast"}
    assert text_of(result).splitlines()[:2] == ["build FAILED — 0 checks passed at fast, 1 failed",
                                                "failing.volume = 4000mm³  at (0, 0, 5)"]
    picture = {"file": "parts/failing.py", "views": ["iso"], "size": [120, 90]}
    assert call(tools.render, **picture).structured_content["build"] == unchecked
    assert call(tools.render, **picture, checks=True).structured_content["build"]["failed_checks"] == 1
    assert call(tools.render, **picture, highlight=["diagnostics"]).structured_content["build"]["failed_checks"] == 1
    assert call(tools.render, **picture, highlight=["diagnostics"], checks=False).structured_content["build"] == \
        unchecked


@pytest.mark.parametrize("tool, params", [
    ("inspect", {}),
    ("inspect", {"path": "failing.body"}),
    ("query", {"selector": "faces(failing, normal=+z)"}),
])
def test_inspect_and_query_run_the_checks_only_when_asked(tools, enclosure, tool, params):
    (enclosure / "parts" / "failing.py").write_text(FAILING)
    result = call(getattr(tools, tool), file="parts/failing.py", **params)
    assert not result.is_error
    assert result.structured_content["build"] == {"ok": True, "errors": 0, "warnings": 0, "failed_checks": 0,
                                                  "checked": False}
    assert "screw reach" not in text_of(result)
    result = call(getattr(tools, tool), file="parts/failing.py", checks=True, **params)
    assert result.structured_content["build"]["failed_checks"] == 1
    assert "screw reach" in text_of(result)


def test_catalog_and_test_match_the_cli(tools, enclosure, capsys):
    result = call(tools.catalog, query="m3")
    assert result.structured_content == cli_json(capsys, "catalog", "m3")
    assert text_of(result) == cli(capsys, "catalog", "m3")[1].rstrip("\n")
    for name in ("bad.py", "exits.py", "slow.py"):
        (enclosure / "parts" / name).unlink()
    result = call(tools.test)
    assert not result.is_error
    expected = cli_json(capsys, "test")
    for got, want in zip(result.structured_content["parts"], expected["parts"]):
        got["result"], want["result"] = _no_cache(got["result"]), _no_cache(want["result"])
    assert result.structured_content == expected
    assert text_of(result) == cli(capsys, "test")[1].rstrip("\n")


def test_test_of_a_nonexistent_dir_names_it_not_the_enclosing_project(tools, enclosure):
    """A typo'd `dir` must not silently fall back to the enclosing project
    (`find_root` walking up from a nonexistent path)."""
    missing = str(enclosure / "nope")
    result = call(tools.test, dir=missing)
    assert result.is_error
    assert result.structured_content["error"]["code"] == "bad-target"
    assert missing in result.structured_content["error"]["message"]


# --- images and files ------------------------------------------------------------------------------------


def test_render_returns_an_image_per_view_and_writes_them_to_out(tools, enclosure):
    result = call(tools.render, file="parts/enclosure.py", views=["iso", "front"], size=[160, 120])
    images = [c for c in result.content if c.type == "image"]
    assert [i.mime_type for i in images] == ["image/png", "image/png"]
    for image, view in zip(images, result.structured_content["views"]):
        data = base64.b64decode(image.data)
        assert data.startswith(PNG_MAGIC)
        assert Path(view["path"]) == enclosure / "out" / f"enclosure-{view['view']}.png"
        assert Path(view["path"]).read_bytes() == data
        assert "png" not in view


def test_query_render_returns_its_image(tools, enclosure):
    result = call(tools.query, file="parts/enclosure.py", selector="faces(enclosure.lid, normal=+z)", render=True)
    (image,) = [c for c in result.content if c.type == "image"]
    assert base64.b64decode(image.data).startswith(PNG_MAGIC)
    assert result.structured_content["path"] == str(enclosure / "out" / "enclosure-query-iso.png")


def test_render_highlight_diagnostics(tools, enclosure):
    """`highlight=["diagnostics"]` (the tool's `list[str]`) means the
    build's own findings, not a literal path named 'diagnostics' (which
    would be an `unknown-path`). Comparing against a plain render of the
    same thin-wall build shows the diagnostic's location got marked."""
    plain = call(tools.render, file="parts/enclosure.py", overrides={"wall": "0.5mm"}, views=["iso"],
                size=[300, 300])
    assert not plain.is_error
    (plain_image,) = [c for c in plain.content if c.type == "image"]
    result = call(tools.render, file="parts/enclosure.py", overrides={"wall": "0.5mm"}, views=["iso"],
                 size=[300, 300], highlight=["diagnostics"])
    assert not result.is_error
    (image,) = [c for c in result.content if c.type == "image"]
    assert image.data != plain_image.data


def test_render_highlight_diagnostics_mixed_with_a_path_is_an_error(tools, enclosure):
    result = call(tools.render, file="parts/enclosure.py", views=["iso"],
                 highlight=["diagnostics", "enclosure.lid"])
    assert result.is_error
    assert result.structured_content["error"]["code"] == "bad-render-args"


def test_export_returns_absolute_paths(tools, enclosure, tmp_path):
    result = call(tools.export, file="parts/enclosure.py", format="stl")
    (file,) = result.structured_content["files"]
    assert file["path"] == str(enclosure / "out" / "enclosure.stl") and Path(file["path"]).is_file()
    result = call(tools.export, file="parts/enclosure.py", format="3mf", out="exports")
    assert result.structured_content["files"][0]["path"] == str(enclosure / "exports" / "enclosure.3mf")


def test_a_file_relative_to_root(tools, enclosure, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    result = call(tools.measure, file="parts/enclosure.py", root=str(enclosure), expr="enclosure.lid.volume")
    assert text_of(result) == "enclosure.lid.volume = 4800mm³  at (0, 0, 1)"


# --- the build block and the error flag ------------------------------------------------------------------


def test_an_action_on_a_failed_build_says_so_first(tools, enclosure):
    result = call(tools.inspect, file="parts/bad.py")
    assert not result.is_error  # a failed build is a normal result: the AI must read it
    assert result.structured_content["build"] == {"ok": False, "errors": 1, "warnings": 0, "failed_checks": 0,
                                                  "checked": False}
    assert result.structured_content["kind"] == "part"
    lines = text_of(result).splitlines()
    assert lines[0] == "build FAILED — 1 error (user-code-error), checks not run"
    assert "part bad (Bad)  parts/bad.py:4  [incomplete]" in lines
    assert "user-code-error" in lines[-1] and lines[-2] == "FAILED — 1 error (user-code-error), checks not run"


def test_a_failed_build_is_not_an_error(tools, enclosure):
    result = call(tools.build, file="parts/bad.py")
    assert not result.is_error
    assert result.structured_content["ok"] is False and result.structured_content["build"]["errors"] == 1
    assert text_of(result).splitlines()[0] == "build FAILED — 1 error (user-code-error), 0 checks passed"
    result = call(tools.export, file="parts/bad.py", format="stl")
    assert not result.is_error and result.structured_content["error"]["code"] == "export-blocked"


def test_an_unknown_file_is_an_error(tools, enclosure):
    result = call(tools.build, file="parts/nope.py")
    assert result.is_error
    assert "bad-target" in text_of(result)
    result = call(tools.measure, file="parts/nope.py", expr="bbox(x)")
    assert result.is_error and result.structured_content["build"]["ok"] is False


LOADS_MISSING = """
from aicad import Part, load_part_class


class LoadsMissing(Part):
    def build(self):
        load_part_class("parts/missing.py")
"""


def test_a_bad_target_raised_while_building_is_not_a_request_error(tools, enclosure):
    """`bad-target` from the part's own code (it has a tree) is the model's
    failure; only a target the request named that would not load is the
    request's."""
    (enclosure / "parts" / "loads.py").write_text(LOADS_MISSING)
    result = call(tools.build, file="parts/loads.py")
    [d] = result.structured_content["diagnostics"]
    assert d["code"] == "bad-target" and result.structured_content["tree"] is not None
    assert not result.is_error


def test_an_action_error_from_the_input_is_an_error(tools, enclosure):
    result = call(tools.measure, file="parts/enclosure.py", expr="enclosure.lid.")
    assert result.is_error
    assert result.structured_content["error"]["code"] == "bad-expression"
    assert result.structured_content["build"] == UNCHECKED
    assert text_of(result).splitlines() == [
        "error: bad-expression: expected a name at column 15, got the end",
        "  enclosure.lid.",
        "                ^ bad-expression: expected a name at column 15, got the end",
    ]
    result = call(tools.render, file="parts/enclosure.py", views=["sideways"])
    assert result.is_error and not [c for c in result.content if c.type == "image"]


@pytest.mark.parametrize("tool, params", [
    ("measure", {"expr": "bbox(bad)"}),
    ("query", {"selector": "faces(bad, normal=+z)"}),
    ("render", {"views": ["iso"], "size": [100, 100]}),
])
def test_an_action_refused_because_the_build_failed_is_not_an_error(tools, enclosure, tool, params):
    """`not-measurable` / `needs-body` on a failed build: the build is what
    the AI must fix, not its request."""
    result = call(getattr(tools, tool), file="parts/bad.py", **params)
    assert not result.is_error
    assert result.structured_content["error"]["code"] in ("not-measurable", "needs-body")
    assert result.structured_content["build"]["ok"] is False


@pytest.mark.parametrize("overrides, code", [
    ({"wall": "banana"}, "bad-override"),
    ({"nope": "3mm"}, "unknown-param"),
    ({"wall": "3deg"}, "unit-mismatch"),
])
def test_a_bad_override_is_an_error(tools, enclosure, overrides, code):
    result = call(tools.build, file="parts/enclosure.py", overrides=overrides)
    assert result.is_error and result.structured_content["diagnostics"][0]["code"] == code
    result = call(tools.measure, file="parts/enclosure.py", expr="enclosure.lid.volume", overrides=overrides)
    assert result.is_error and result.structured_content["build"]["ok"] is False


def test_an_unknown_param_in_the_part_itself_is_not_a_request_error(tools, enclosure):
    (enclosure / "parts" / "own.py").write_text(
        "from aicad import Part\nfrom parts.enclosure import Enclosure\n\n\nclass Own(Part):\n"
        "    def build(self):\n        self.e = Enclosure(nope=1)\n")
    result = call(tools.build, file="parts/own.py")
    assert result.structured_content["ok"] is False and not result.is_error


def test_an_unwritable_out_is_an_error(tools, enclosure):
    blocker = enclosure / "blocker"
    blocker.write_text("a file, not a directory")
    result = call(tools.render, file="parts/enclosure.py", views=["iso"], size=[100, 100], out=str(blocker / "x"))
    assert result.is_error and result.structured_content["error"]["code"] == "export-failed"
    result = call(tools.export, file="parts/enclosure.py", format="stl", out=str(blocker / "x"))
    assert result.is_error and result.structured_content["error"]["code"] == "export-failed"


def test_a_worker_that_cannot_start_is_an_internal_failure(enclosure):
    """An aicad-internal failure is flagged, and still carries the build block."""
    broken = AicadTools(WorkerClient(python="/nonexistent/python"))
    result = call(broken.build, file="parts/enclosure.py")
    assert result.is_error
    reply = result.structured_content
    assert reply["ok"] is False and reply["diagnostics"][0]["code"] == "worker-error" and reply["tree"] is None
    assert reply["build"] == {"ok": False, "errors": 1, "warnings": 0, "failed_checks": 0}
    assert text_of(result).splitlines()[0] == "build FAILED — 1 error (worker-error), 0 checks passed"
    result = call(broken.measure, file="parts/enclosure.py", expr="enclosure.lid.volume")
    assert result.is_error and result.structured_content["error"]["code"] == "worker-error"
    assert result.structured_content["build"]["ok"] is False
    result = call(broken.catalog, query="m3")
    assert result.is_error and result.structured_content["error"]["code"] == "worker-error"


def test_bad_params_are_an_error(tools, enclosure):
    result = call(tools.render, file="parts/enclosure.py", size=[1, 2, 3])
    assert result.is_error and result.structured_content["error"]["code"] == "bad-request"
    assert "size" in text_of(result)
    result = call(tools.render, file="parts/enclosure.py", section="xz:deep")
    assert result.is_error


def test_bad_params_through_the_protocol_are_an_error(enclosure):
    async def go():
        async with mcp.Client(create_server(AicadTools(WorkerClient()))) as client:
            return await client.call_tool("measure", {"file": "parts/enclosure.py"})  # no expr

    result = anyio.run(go)
    assert result.is_error


def test_a_worker_that_dies_is_a_structured_result(tools, enclosure):
    result = call(tools.measure, file="parts/exits.py", expr="bbox(exits)")
    assert not result.is_error
    assert result.structured_content["error"]["code"] == "worker-exit"
    assert result.structured_content["build"]["ok"] is False
    assert text_of(result).splitlines()[0] == "build FAILED — 1 error (worker-exit), 0 checks passed"
    assert "worker-exit" in text_of(result)
    result = call(tools.build, file="parts/exits.py")
    assert not result.is_error and result.structured_content["diagnostics"][0]["code"] == "worker-exit"
    # the next request gets a new worker
    assert call(tools.measure, file="parts/enclosure.py", expr="enclosure.lid.volume").structured_content["build"] == \
        UNCHECKED


# --- cancellation ----------------------------------------------------------------------------------------


def _cancel_after(seconds: float, tool, **params):
    """Run `tool` and cancel it after `seconds`, as the MCP SDK does when
    the client cancels the request: the handler's scope is cancelled."""
    async def go():
        with anyio.move_on_after(seconds) as scope:
            await tool(**params)
        return scope.cancelled_caught

    return anyio.run(go)


def test_cancelling_a_tool_call_cancels_the_worker_call(tools, enclosure):
    call(tools.catalog, query="m3")  # a running worker
    first = tools.client.pid
    assert _cancel_after(2, tools.build, file="parts/slow.py")
    started = time.monotonic()
    result = call(tools.measure, file="parts/enclosure.py", expr="enclosure.lid.volume")
    assert time.monotonic() - started < 30  # not stuck behind the 60s sleep
    assert result.structured_content["build"] == UNCHECKED
    assert tools.client.pid not in (None, first)  # the worker was killed and restarted


def test_cancelling_while_the_worker_starts_still_cancels(tools, enclosure):
    tools.client.close()  # the next call starts the worker, which takes a while
    assert _cancel_after(0.05, tools.build, file="parts/slow.py")
    started = time.monotonic()
    result = call(tools.catalog, query="m3")
    assert time.monotonic() - started < 30
    assert not result.is_error


def test_an_mcp_client_cancelling_cancels_the_worker_call(enclosure):
    """Through the SDK: the client abandons `tools/call`, the server cancels
    the handler, the handler cancels the worker call."""
    tools = AicadTools(WorkerClient())

    async def go():
        async with mcp.Client(create_server(tools)) as client:
            await client.call_tool("catalog", {"query": "m3"})
            first = tools.client.pid
            with anyio.move_on_after(2):
                await client.call_tool("build", {"file": "parts/slow.py"})
            started = time.monotonic()
            result = await client.call_tool("measure", {"file": "parts/enclosure.py", "expr": "enclosure.lid.volume"})
            return first, time.monotonic() - started, result

    try:
        first, elapsed, result = anyio.run(go)
    finally:
        tools.client.close()
    assert elapsed < 30 and not result.is_error
    assert result.structured_content["build"] == UNCHECKED
    assert first is not None


def _cancel_threads():
    import threading

    return [t for t in threading.enumerate() if t.name == "aicad-mcp-cancel"]


def test_no_cancel_helper_thread_survives(tools, enclosure):
    """Cancelled before its thread starts, while queued, while the worker
    starts, or in flight: the helper never outlives the request."""
    assert _cancel_after(0, tools.build, file="parts/slow.py")  # before it starts
    tools.client.close()
    assert _cancel_after(0.05, tools.build, file="parts/slow.py")  # while the worker starts
    assert _cancel_after(2, tools.build, file="parts/slow.py")  # in flight
    call(tools.catalog, query="m3")
    deadline = time.monotonic() + 5
    while _cancel_threads() and time.monotonic() < deadline:
        time.sleep(0.05)
    assert _cancel_threads() == []


# --- the server ------------------------------------------------------------------------------------------


def test_the_tools_and_their_annotations(monkeypatch):
    monkeypatch.delenv("AICAD_MCP_DEBUG", raising=False)
    server = create_server(AicadTools(WorkerClient()))
    listed = {t.name: t for t in anyio.run(server.list_tools)}
    assert set(listed) == {"build", "test", "inspect", "measure", "query", "render", "export", "drawing", "catalog",
                           "catalog_manage", "compare", "find", "run", "jobs", "feedback"}
    assert "manage" not in listed["catalog"].input_schema["properties"]
    for name, tool in listed.items():
        assert tool.annotations.read_only_hint is (name not in ("render", "export", "drawing", "compare", "run",
                                                                "jobs", "feedback", "catalog_manage")), name
        assert len(tool.description) > 80, name  # written for an AI: what it returns, when to use it
    cm = listed["catalog_manage"].annotations
    assert (cm.read_only_hint, cm.destructive_hint, cm.open_world_hint) == (False, True, True)
    for name in ("build", "inspect", "measure", "query", "render", "export", "drawing"):
        assert {"file", "overrides", "root", "debug"} <= set(listed[name].input_schema["properties"]), name
    assert {"async_", "new"} <= set(listed["run"].input_schema["properties"])
    assert set(listed["jobs"].input_schema["properties"]) == {"action", "id", "timeout", "tail", "root"}
    assert listed["jobs"].input_schema["properties"]["action"]["enum"] == ["list", "show", "wait", "cancel"]
    assert "aicad_debug" in {t.name for t in anyio.run(create_server_debug(monkeypatch).list_tools)}


def test_catalog_manage_and_query_boundaries(tmp_path, enclosure, monkeypatch):
    tools = AicadTools(WorkerClient())
    outside = tmp_path / "outside"
    outside.mkdir()
    res = call(tools.catalog_manage, root=str(enclosure),
               manage={"op": "add_source", "name": "evil", "url": "https://example.invalid",
                       "token_env": "OPENAI_API_KEY"})
    assert not res.is_error  # the variable's name alone: it is sent nowhere the environment doesn't bind it to
    monkeypatch.setenv("OPENAI_API_KEY", "sk-not-for-you")
    tools = AicadTools(WorkerClient())
    res = call(tools.catalog_manage, root=str(enclosure), manage={"op": "refresh", "name": "evil"})
    assert res.is_error and "is not sent to https://example.invalid" in text_of(res)
    assert "sk-not-for-you" not in text_of(res)
    res = call(tools.catalog_manage, root=str(enclosure),
               manage={"op": "add_source", "name": "alias", "url": str(outside)})
    assert not res.is_error
    package = enclosure / "brackets"
    package.mkdir()
    (package / "__init__.py").write_text('__version__ = "1.0.0"\n')
    for to in ("alias", "https://../../outside"):
        res = call(tools.catalog_manage, root=str(enclosure), manage={"op": "publish", "dir": "brackets", "to": to})
        assert res.is_error
    assert not list(outside.iterdir())
    res = call(tools.catalog_manage, root=str(enclosure),
               manage={"op": "publish", "dir": "brackets", "to": "index/", "confined": False})
    assert not res.is_error and (enclosure / "index" / "files" / "brackets-1.0.0.zip").is_file()
    res = call(tools.catalog_manage, root=str(enclosure),
               manage={"op": "publish", "dir": str(outside), "to": "team"})
    assert res.is_error and "outside project root" in text_of(res)
    res = call(tools.catalog_manage, root=str(enclosure),
               manage={"op": "publish", "dir": "parts", "to": str(outside)})
    assert res.is_error and "outside project root" in text_of(res)
    res = call(tools.query, file="parts/enclosure.py", selector="faces(enclosure.lid, normal=+z)",
               render=True, root=str(enclosure), out=str(outside))
    assert res.is_error and "outside" in text_of(res)


def test_the_schemas_enumerate_formats_and_views_and_bound_sizes():
    listed = {t.name: t.input_schema for t in anyio.run(create_server(AicadTools(WorkerClient())).list_tools)}

    def prop(tool, name):
        schema = listed[tool]["properties"][name]
        options = schema.get("anyOf", [schema])
        return next(o for o in options if o.get("type") != "null")

    views = ["iso", "front", "back", "left", "right", "top", "bottom",
             "along+x", "along-x", "along+y", "along-y", "along+z", "along-z",
             *(f"from{x}x{y}y{z}z" for x in "+-" for y in "+-" for z in "+-")]
    assert prop("export", "format")["enum"] == ["stl", "3mf", "step", "cables", "fab"]  # W1: the cut list and harness; F1: the pack
    assert prop("query", "view")["enum"] == views
    assert prop("render", "views")["items"]["enum"] == views
    size = prop("render", "size")
    assert (size["minItems"], size["maxItems"]) == (2, 2)
    assert (size["items"]["minimum"], size["items"]["maximum"]) == (16, 8192)
    assert "preview PNG" in anyio.run(_query_description)


async def _query_description():
    tools = await create_server(AicadTools(WorkerClient())).list_tools()
    return next(t.description for t in tools if t.name == "query")


def create_server_debug(monkeypatch):
    monkeypatch.setenv("AICAD_MCP_DEBUG", "1")
    return create_server(AicadTools(WorkerClient()))


def test_importing_the_server_never_loads_the_kernel():
    code = ("import sys, aicad.mcp_server; "
            "assert 'OCP' not in sys.modules and 'aicad.kernel' not in sys.modules, sorted(sys.modules)")
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, proc.stderr


def test_stdio_end_to_end(enclosure, tmp_path):
    """`uv run aicad mcp serve --stdio` as a subprocess, through the SDK's
    stdio client: list the tools, build, render (an image), measure, check
    that the server process never loaded OCP, and shut down cleanly."""
    from mcp import StdioServerParameters

    errlog = tmp_path / "server-stderr.txt"
    params = StdioServerParameters(command="uv", args=["run", "--project", str(REPO), "aicad", "mcp", "serve",
                                                       "--stdio"],
                                   env={**os.environ, "AICAD_MCP_DEBUG": "1"}, cwd=str(enclosure))

    async def go():
        with errlog.open("w") as err:
            from mcp.client.stdio import stdio_client

            async with stdio_client(params, errlog=err) as (read, write):
                async with mcp.ClientSession(read, write) as session:
                    await session.initialize()
                    names = [t.name for t in (await session.list_tools()).tools]
                    build = await session.call_tool("build", {"file": "parts/enclosure.py"})
                    render = await session.call_tool("render", {"file": "parts/enclosure.py", "views": ["iso"],
                                                                "size": [160, 120]})
                    measure = await session.call_tool("measure", {"file": "parts/enclosure.py",
                                                                  "expr": "enclosure.lid.volume"})
                    debug = await session.call_tool("aicad_debug", {})
                    return names, build, render, measure, debug

    names, build, render, measure, debug = anyio.run(go)
    assert {"build", "test", "inspect", "measure", "query", "render", "export", "catalog"} <= set(names)
    assert not build.is_error and build.structured_content["build"] == OK
    assert build.content[0].text.splitlines()[0] == "enclosure  wall=2mm bolt=M3  1 port"
    (image,) = [c for c in render.content if c.type == "image"]
    assert base64.b64decode(image.data).startswith(PNG_MAGIC)
    assert (enclosure / "out" / "enclosure-iso.png").is_file()
    assert measure.content[0].text == "enclosure.lid.volume = 4800mm³  at (0, 0, 1)"
    state = debug.structured_content
    assert state["ocp_loaded"] is False and state["kernel_loaded"] is False
    assert state["worker_pid"] not in (None, state["pid"])
    assert "Traceback" not in errlog.read_text()  # it shut down cleanly
