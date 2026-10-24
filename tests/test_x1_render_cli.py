"""X1 Task 5 (spec §4): `aicad render --explode [FACTOR] --explode-depth N --steps --show-flexible` writes
`<part>-explode-<view>.png`, prints the not-exploded lines once after the paths (the JSON carries them), and runs the
deferred build orders itself when the build ran none; the MCP `render` tool takes the same fields; `aicad help render`
says what exploding reads and moves."""
import json
import shutil
from pathlib import Path

import pytest

from aicad.cli import main
from aicad.help_pages import topic_text

KIT = Path(__file__).parent / "fixtures" / "f1_kit"  # a small machine: plate, rail, carriage, bracket, cap; build_order
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
LEGEND = ["  2  rail  off along +z, 13mm", "  3  car  off along +x, 127.7mm", "  4  bracket  off along +z, 11mm",
          "  5  cap  off along +z, 10mm"]


@pytest.fixture
def kit(tmp_path, monkeypatch) -> Path:
    root = Path(shutil.copytree(KIT, tmp_path / "kit"))
    monkeypatch.chdir(root)
    return root


def _run(capsys, *argv) -> tuple[int, str]:
    code = main(list(argv))
    return code, capsys.readouterr().out


def test_explode_steps_writes_its_file_and_prints_the_legend(kit, capsys):
    """A plain read's build runs no build order: the render runs the deferred one (named parts from the root)."""
    code, out = _run(capsys, "render", "parts/kit.py", "--views", "iso", "--explode", "--steps")
    assert code == 0, out
    path = kit / "out" / "kit-explode-iso.png"
    assert out.splitlines() == [f"iso  800x600  {path}", *LEGEND]
    assert path.read_bytes().startswith(PNG_MAGIC)
    assert not (kit / "out" / "kit-iso.png").exists()  # the plain view is never overwritten


def test_the_json_carries_not_exploded_once_and_no_checks_explodes_nothing(kit, capsys):
    code, out = _run(capsys, "render", "parts/kit.py", "--views", "iso,top", "--explode", "2", "--no-checks",
                     "--json")
    reply = json.loads(out)
    assert code == 0, reply
    rows = reply["not_exploded"]
    assert {r["why"] for r in rows} == {"no build order"} and "kit.car" in {r["path"] for r in rows}
    assert [v["path"] for v in reply["views"]] == [str(kit / "out" / f"kit-explode-{v}.png") for v in ("iso", "top")]
    code, out = _run(capsys, "render", "parts/kit.py", "--views", "iso,top", "--explode", "--no-checks")
    lines = out.splitlines()
    nots = [x for x in lines if x.startswith("not exploded: ")]
    assert nots == [f"not exploded: {r['path']} (no build order)" for r in rows]  # once, not per view
    assert lines[-len(nots):] == nots  # after the paths


def test_checks_runs_every_check_and_the_build_orders(kit, capsys):
    code, out = _run(capsys, "render", "parts/kit.py", "--views", "iso", "--explode", "--steps", "--checks",
                     "--json")
    reply = json.loads(out)
    assert code == 0 and reply["not_exploded"] == [], reply
    assert "checked" not in reply["build"]  # the key is there only when false
    assert [line for line in reply["views"][0]["legend"]] == [x.strip() for x in LEGEND]


@pytest.mark.parametrize("argv", [["--steps"], ["--explode-depth", "1"], ["--show-flexible"],
                                  ["--explode", "--section", "xy"], ["--explode", "--steps", "--labels"],
                                  ["--explode", "-1"], ["--explode", "--highlight", "kit.cap"]])
def test_bad_combinations_exit_1(kit, capsys, argv):
    code, out = _run(capsys, "render", "parts/kit.py", "--views", "iso", *argv, "--json")
    assert code == 1
    assert json.loads(out)["error"]["code"] == "bad-render-args"


def test_help_render_says_what_exploding_reads_and_moves():
    text = topic_text("render")
    for words in ("--explode [FACTOR]", "build_order", "check cache", "--explode-depth", "--steps",
                  "--show-flexible", "not exploded: <path> (<why>)", "explode-iso.png"):
        assert words in text, words


mcp = pytest.importorskip("mcp")


def test_the_mcp_render_tool_takes_the_explode_fields(kit):
    import anyio

    from aicad.client import WorkerClient
    from aicad.mcp_server import AicadTools, create_server

    client = WorkerClient(timeout=120)
    try:
        tools = AicadTools(client)
        [tool] = [t for t in anyio.run(create_server(tools).list_tools) if t.name == "render"]
        props = tool.input_schema["properties"]
        for name in ("explode", "explode_depth", "steps", "show_flexible"):
            assert props[name].get("description"), name
        result = anyio.run(lambda: tools.render(file="parts/kit.py", views=["iso"], size=[400, 300], explode=1.0,
                                                steps=True))
        assert not result.is_error, result.content[0].text
        [view] = result.structured_content["views"]
        assert view["path"] == str(kit / "out" / "kit-explode-iso.png")
        assert view["legend"] == [x.strip() for x in LEGEND]
        assert [m["number"] for m in view["markers"]] == ["2", "3", "4", "5"]  # a step's number is a string
        assert result.structured_content["not_exploded"] == []
    finally:
        client.close()
