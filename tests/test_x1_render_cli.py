"""X1 Task 5 (spec §4): `aicad render --explode [FACTOR] --explode-depth N --steps --show-flexible` writes
`<part>-explode-<view>.png`, prints the not-exploded lines once after the paths (the JSON carries them), and runs the
build orders itself (heavy) when the build ran none; the MCP `render` tool takes the same fields; `aicad help render`
says what exploding reads and moves."""
import json
import shutil
from pathlib import Path

import pytest

from aicad.cli import main
from aicad.help_pages import topic_text

KIT = Path(__file__).parent / "fixtures" / "f1_kit"  # a small machine: plate, rail, carriage, bracket, cap; build_order
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
LEGEND = ["  1  plate  stays (base)", "  2  rail  off along +z, 13mm", "  3  car  off along +x, 127.7mm",
          "  4  bracket  off along +z, 11mm", "  5  cap  off along +z, 10mm"]


@pytest.fixture
def kit(tmp_path, monkeypatch) -> Path:
    root = Path(shutil.copytree(KIT, tmp_path / "kit"))
    monkeypatch.chdir(root)
    return root


def _run(capsys, *argv) -> tuple[int, str]:
    code = main(list(argv))
    return code, capsys.readouterr().out


def test_explode_steps_writes_its_file_and_prints_the_legend(kit, capsys):
    """A plain read's build runs no build order: the render runs it, at heavy (named parts from the root)."""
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
    assert rows == [{"path": "kit", "why": "build orders not run: checks off"}], rows  # one line, not one per child
    assert [v["path"] for v in reply["views"]] == [str(kit / "out" / f"kit-explode-{v}.png") for v in ("iso", "top")]
    code, out = _run(capsys, "render", "parts/kit.py", "--views", "iso,top", "--explode", "--no-checks")
    lines = out.splitlines()
    nots = [x for x in lines if x.startswith("not exploded: ")]
    assert nots == ["not exploded: kit (build orders not run: checks off)"]  # once, for every view
    assert lines[-len(nots):] == nots  # after the paths


def _counted(monkeypatch) -> list:
    """`_with_build_orders` spied on: each call's result appended to the list returned."""
    import aicad.actions as A

    real, calls = A._with_build_orders, []

    def spy(result):
        calls.append(result.level)
        return real(result)

    monkeypatch.setattr(A, "_with_build_orders", spy)
    return calls


def test_checks_runs_every_check_at_the_level_asked_then_the_build_orders_at_heavy(kit, capsys, monkeypatch):
    """Check levels: the build behind `--explode --checks` runs at the request's level (fast by default); the build
    orders, heavy alone, then run by themselves at heavy, and are no longer listed above the level."""
    calls = _counted(monkeypatch)
    code, out = _run(capsys, "render", "parts/kit.py", "--views", "iso", "--explode", "--steps", "--checks",
                     "--json")
    reply = json.loads(out)
    assert code == 0 and reply["not_exploded"] == [], reply
    assert "checked" not in reply["build"]  # the key is there only when false
    assert reply["build"]["level"] == "fast" and calls == ["fast"]
    assert "build_order" not in json.dumps(reply["build"].get("above", {}))
    assert [line for line in reply["views"][0]["legend"]] == [x.strip() for x in LEGEND]
    calls.clear()
    code, out = _run(capsys, "render", "parts/kit.py", "--views", "iso", "--explode", "--checks", "--level", "medium",
                     "--json")
    assert code == 0 and json.loads(out)["build"]["level"] == "medium" and calls == ["medium"]


def _never(result):
    raise AssertionError("the build orders ran")


@pytest.mark.parametrize("argv", [["--steps"], ["--explode-depth", "1"], ["--show-flexible"],
                                  ["--explode", "--section", "xy"], ["--explode", "--steps", "--labels"],
                                  ["--explode", "-1"], ["--explode", "nan"], ["--explode", "inf"],
                                  ["--explode", "--explode-depth", "0"], ["--explode", "--highlight", "kit.cap"],
                                  ["--explode", "--views", "sideways"]])
def test_bad_combinations_exit_1_before_any_build_order_runs(kit, capsys, monkeypatch, argv):
    monkeypatch.setattr("aicad.actions._with_build_orders", _never)
    code, out = _run(capsys, "render", "parts/kit.py", "--views", "iso", *argv, "--json")
    assert code == 1
    assert json.loads(out)["error"]["code"] == "bad-render-args"


def test_at_zero_nothing_is_listed_and_no_order_runs(kit, capsys, monkeypatch):
    monkeypatch.setattr("aicad.actions._with_build_orders", _never)
    code, out = _run(capsys, "render", "parts/kit.py", "--views", "iso", "--explode", "0", "--json")
    reply = json.loads(out)
    assert code == 0 and reply["not_exploded"] == [], reply


STUCK = """from tests.test_f1_build_order import Locked


class Stuck(Locked):
    pass
"""


def test_a_failed_build_order_is_reported_and_never_run_twice(kit, capsys, monkeypatch):
    """No order frees the pin and the plate: the render lists the failure (with --checks too, where the build at
    fast leaves it above its level and the render runs it once, at heavy)."""
    (kit / "parts" / "stuck.py").write_text(STUCK)
    code, out = _run(capsys, "render", "parts/stuck.py", "--views", "iso", "--explode", "--json")
    reply = json.loads(out)
    [failed] = reply["build_orders_failed"]
    assert failed["path"] == "stuck" and "no order frees" in failed["message"], failed
    assert {r["why"] for r in reply["not_exploded"]} == {"build order did not pass"}
    code, out = _run(capsys, "render", "parts/stuck.py", "--views", "iso", "--explode")
    assert "build order failed: stuck: build_order: no order frees" in out, out
    calls = _counted(monkeypatch)  # with --checks the build runs at fast, the orders once after it at heavy
    code, out = _run(capsys, "render", "parts/stuck.py", "--views", "iso", "--explode", "--checks", "--json")
    reply = json.loads(out)
    assert [f["path"] for f in reply["build_orders_failed"]] == ["stuck"], reply
    assert calls == ["fast"]


def test_overlaps_are_printed_once_after_the_paths_and_carried_in_the_json(kit, capsys, monkeypatch):
    """The kit draws nothing through anything; a stand-in finds a pair, as the router's levels can."""
    import aicad.kernel.exploded as X

    code, out = _run(capsys, "render", "parts/kit.py", "--views", "iso", "--explode")
    assert code == 0 and "overlaps in the exploded view" not in out, out
    monkeypatch.setattr(X, "new_overlaps", lambda drawn, unchecked=None: (("kit.bracket", "kit.cap"),))
    code, out = _run(capsys, "render", "parts/kit.py", "--views", "iso,top", "--explode")
    assert code == 0, out
    assert [x for x in out.splitlines() if x.startswith("overlaps")] == [
        "overlaps in the exploded view: kit.bracket / kit.cap"]  # once, for every view
    assert out.splitlines()[-1] == "overlaps in the exploded view: kit.bracket / kit.cap"
    code, out = _run(capsys, "render", "parts/kit.py", "--views", "iso", "--explode", "--json")
    assert json.loads(out)["overlaps"] == [{"a": "kit.bracket", "b": "kit.cap"}]


def test_a_pair_occt_cannot_check_is_said_not_checked(kit, capsys, monkeypatch):
    import aicad.kernel.exploded as X

    monkeypatch.setattr(X, "_meet", lambda a, b: True)  # every pair's boxes meet: each is tested
    monkeypatch.setattr(X, "_meeting", lambda boxes: [(i, j) for i in range(len(boxes))  # M6c: the sweep too
                                                      for j in range(i + 1, len(boxes))])
    monkeypatch.setattr(X, "_common", lambda a, b: None)  # and OCCT's boolean fails on it
    code, out = _run(capsys, "render", "parts/kit.py", "--views", "iso", "--explode", "--json")
    reply = json.loads(out)
    assert code == 0 and "overlaps" not in reply, reply  # not taken as an overlap, nor as none
    assert {"a": "kit.bracket", "b": "kit.plate"} in reply["overlaps_unchecked"], reply
    code, out = _run(capsys, "render", "parts/kit.py", "--views", "iso", "--explode")
    assert "overlap not checked: kit.bracket / kit.plate" in out.splitlines(), out


def test_help_render_says_what_exploding_reads_and_moves():
    text = topic_text("render")
    for words in ("--explode [FACTOR]", "build_order", "check cache", "--explode-depth", "--steps",
                  "--show-flexible", "not exploded: <path> (<why>)", "explode-iso.png",
                  "with --highlight unless", "put the target", "build orders not run: checks off"):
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
