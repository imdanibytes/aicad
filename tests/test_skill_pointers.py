"""Skills in build replies (M2d Task 4): `aicad.skills.matching` reads the
part tree and the build's diagnostic codes; `BuildResult.to_dict()
["skills"]`; the skills block that ends the text of `aicad build` and of
the MCP `build` tool (and nothing else); `bad-skill` warnings."""
import json
import os
from pathlib import Path

import pytest

from aicad import skills
from aicad.cli import main
from aicad.client import failure_diagnostic, synthetic_reply
from aicad.replies import skills_lines
from aicad.skills import matching

FIXTURE = (Path(__file__).parent / "fixtures" / "skills").resolve()


@pytest.fixture(autouse=True)
def fixture_skills(monkeypatch):
    monkeypatch.setattr(skills, "SKILL_DIRS", [FIXTURE])
    monkeypatch.setattr(skills, "REGISTERED", [])
    # the worker's skills (it inherits the environment): the fixtures only
    monkeypatch.setenv("AICAD_SKILL_DIRS", str(FIXTURE))
    monkeypatch.setenv("AICAD_SKILL_DIRS_ONLY", "1")


DELTA_MD = """---
name: delta
description: Use when a part holds a connector or a tool cuts it.
---

# Delta

## Check

- [ ] reach: The plug reaches its socket.
"""

BOTH_MD = DELTA_MD.replace("delta", "both").replace("a part holds a connector or a tool cuts it", "oak is cut by CNC")


@pytest.fixture
def more(tmp_path, monkeypatch) -> Path:
    """Two more skills: `delta` (hardware connector, tools) and `both`
    (process cnc with material oak)."""
    for name, md, toml in (("delta", DELTA_MD, '[match]\nhardware = ["connector"]\ntools = true\n'),
                           ("both", BOTH_MD, '[match]\nprocesses = ["cnc"]\nmaterials = ["oak"]\n')):
        (tmp_path / name).mkdir()
        (tmp_path / name / "SKILL.md").write_text(md)
        (tmp_path / name / "aicad.toml").write_text(toml)
    monkeypatch.setenv("AICAD_SKILL_DIRS", os.pathsep.join([str(FIXTURE), str(tmp_path)]))
    return tmp_path


# --- matching ---------------------------------------------------------------------------------------


def part(path: str, process, material, *children, kind: str = "part", ports=(), **extra) -> dict:
    return {"path": path, "kind": kind, "process": {"value": process}, "material": {"value": material},
            "ports": list(ports), "children": list(children), **extra}


def port(path: str, hardware=None, load=None) -> dict:
    out = {"name": path.rsplit(".", 1)[1], "path": path, "kind": "face", "load": load}
    if hardware is not None:
        out["hardware"] = hardware
    return out


def found(tree, codes=()) -> dict[str, tuple[str, ...]]:
    return {m.skill.name: m.why for m in matching(tree, list(codes))}


def test_always_matches_every_build():
    assert found(None) == {"always": ("every build",)}
    assert found(part("p", "none", "fr4")) == {"always": ("every build",)}


def test_a_process():
    assert found(part("p", "fdm", "pla")) == {"alpha": ("process fdm",), "always": ("every build",)}


def test_a_material():
    assert found(part("p", "none", "oak"))["beta"] == ("material oak",)
    assert "beta" not in found(part("p", "none", "fr4"))


def test_process_and_material_both_given_must_both_hold(more):
    assert "both" not in found(part("p", "cnc", "pine"))
    assert "both" not in found(part("p", "none", "oak"))
    assert found(part("p", "cnc", "oak"))["both"] == ("process cnc", "material oak")
    two = part("a", "none", None, part("a.x", "cnc", "pine"), part("a.y", "none", "oak"), kind="assembly")
    assert "both" not in found(two)  # each part on its own


def test_an_assemblys_own_process_never_matches():
    assert "alpha" not in found(part("a", "fdm", "pla", kind="assembly"))
    assert "beta" not in found(part("a", "fdm", "oak", kind="assembly"))
    nested = part("a", "none", None, part("a.b", "fdm", None), kind="assembly")
    assert found(nested)["alpha"] == ("process fdm",)


def test_reasons_are_listed_once_each():
    tree = part("a", None, None, part("a.x", "fdm", "pla"), part("a.y", "fdm", "petg"), kind="assembly")
    assert found(tree)["alpha"] == ("process fdm",)
    tree = part("a", None, None, part("a.x", "none", "oak"), part("a.y", "none", "pine"), kind="assembly")
    assert found(tree)["beta"] == ("material oak", "material pine")


def test_a_kit():
    tree = part("box", "none", "plywood", kind="assembly",
                kit_calls=[{"name": "fl", "call": "wood.finger_joint"}, {"name": "b", "call": "wood.butt"}])
    assert found(tree)["beta"] == ("kit wood",)
    assert "beta" not in found(part("box", "none", "plywood", kind="assembly", kit_calls=[]))


def test_hardware_by_its_catalog_kind(more):
    tree = part("pcb", "none", "fr4", ports=[port("pcb.usb", hardware="USB_C"), port("pcb.hole", hardware="M3")])
    assert found(tree)["delta"] == ("hardware connector on pcb.usb",)
    assert "delta" not in found(part("pcb", "none", "fr4", ports=[port("pcb.hole", hardware="M3")]))


def test_hardware_by_its_recorded_kind(more):
    # round 2 revisions: a custom Bolt(...) or Connector(...) is not in the catalog by name; the tree records its
    # kind (`hardware_kind`), so it matches as a catalog item of that kind does
    custom = port("pcb.jack", hardware="MY_JACK")
    assert "delta" not in found(part("pcb", "none", "fr4", ports=[custom]))
    custom["hardware_kind"] = "connector"
    assert found(part("pcb", "none", "fr4", ports=[custom]))["delta"] == ("hardware connector on pcb.jack",)


def test_a_tool(more):
    tool = {"path": "enclosure.plug", "kind": "tool", "ports": [], "children": [], "approach": [0, -1, 0]}
    tree = part("enclosure", None, None, part("enclosure.case", "fdm", "petg"), tool, kind="assembly")
    assert found(tree)["delta"] == ("tool enclosure.plug",)


def test_a_load():
    tree = part("shelf_bracket", "fdm", "petg", ports=[port("shelf_bracket.seat", load=[0, 0, -1]),
                                                       port("shelf_bracket.wall")])
    assert found(tree)["gamma"] == ("load on shelf_bracket.seat",)
    assert "gamma" not in found(part("p", "fdm", "petg", ports=[port("p.wall")]))


def test_a_lint():
    assert found(None, ["port-obstructed"])["gamma"] == ("lint port-obstructed",)
    assert found(part("p", "none", "fr4"), ["thin-wall", "port-obstructed", "port-obstructed"])["gamma"] == (
        "lint port-obstructed",)
    tree = part("p", "fdm", "petg", ports=[port("p.seat", load=[0, 0, -1])])
    assert found(tree, ["port-obstructed"])["gamma"] == ("load on p.seat", "lint port-obstructed")


def test_matching_reads_a_value_of_any_type():
    assert found(part("p", ["fdm"], {"a": 1})) == {"always": ("every build",)}  # an unknown-process tree
    assert found({"kind": "part", "children": [], "ports": [{"load": None}]}) == {"always": ("every build",)}


def test_matches_are_sorted_by_name_and_carry_their_checks():
    tree = part("p", "fdm", "oak", ports=[port("p.seat", load=[0, 0, -1])])
    result = matching(tree, ["port-obstructed"])
    assert [m.skill.name for m in result] == ["alpha", "always", "beta", "gamma"]
    assert result[0].to_dict() == {
        "name": "alpha", "uri": "aicad://skills/alpha", "why": ["process fdm"],
        "checks": [{"id": "wall", "text": "Every printed wall is at least 1.2mm thick."},
                   {"id": "bed-face", "text": "The largest flat face lies on the bed."}]}


# --- the text block -----------------------------------------------------------------------------------


def test_skills_lines():
    assert skills_lines([]) == []
    entries = [m.to_dict() for m in matching(part("p", "fdm", None), [])]
    assert skills_lines(entries) == [
        "skills: alpha, always (aicad skill NAME, aicad://skills/NAME)",
        "check alpha (process fdm):",
        "  [ ] wall: Every printed wall is at least 1.2mm thick.",
        "  [ ] bed-face: The largest flat face lies on the bed.",
        "check always (every build):",
        "  [ ] intake: The part file's docstring records the purpose."]


def test_a_synthetic_reply_has_no_skills():
    d = failure_diagnostic(progress=None, target="parts/x.py", cancelled=True)
    assert synthetic_reply(d, None)["result"]["skills"] == []


# --- builds -------------------------------------------------------------------------------------------


REST = """from aicad import Box, Part, mm


class Rest(Part):
    def build(self):
        self.pad = Box(20 * mm, 10 * mm, 4 * mm)
        self.port("seat", self.pad.top, load="down")
"""

FAILS = """from aicad import Assembly, Box, Part, mm


class Board(Part):
    process = "none"
    material = "oak"

    def build(self):
        self.body = Box(20 * mm, 10 * mm, 5 * mm)


class Shelf(Assembly):
    def build(self):
        self.board = Board()
        raise ValueError("not yet")


__main_part__ = Shelf
"""

BLOCK = """skills: alpha, always, gamma (aicad skill NAME, aicad://skills/NAME)
check alpha (process fdm):
  [ ] wall: Every printed wall is at least 1.2mm thick.
  [ ] bed-face: The largest flat face lies on the bed.
check always (every build):
  [ ] intake: The part file's docstring records the purpose.
check gamma (load on rest.seat):
  [ ] load-path: Each load runs to a fixing.
  [ ] clear-face: Nothing stands on a mating face."""


@pytest.fixture
def project(tmp_path, monkeypatch) -> Path:
    root = tmp_path / "project"
    (root / "parts").mkdir(parents=True)
    (root / "project.toml").write_text('[project]\nprocess = "fdm"\nmaterial = "pla"\n')
    (root / "parts" / "rest.py").write_text(REST)
    monkeypatch.chdir(root)
    return root


def _run(capsys, *argv) -> tuple[int, str]:
    code = main(list(argv))
    return code, capsys.readouterr().out


def test_a_cli_build_ends_with_the_skills_block(project, capsys):
    code, out = _run(capsys, "build", "parts/rest.py")
    assert code == 0
    assert out == "rest  1 port\nok — 0 checks passed at fast\n" + BLOCK + "\n"
    assert "guides:" not in out


def test_a_cli_build_json_has_the_skills(project, capsys):
    code, out = _run(capsys, "build", "parts/rest.py", "--json")
    reply = json.loads(out)
    assert [s["name"] for s in reply["skills"]] == ["alpha", "always", "gamma"]
    assert reply["skills"][2] == {"name": "gamma", "uri": "aicad://skills/gamma", "why": ["load on rest.seat"],
                                  "checks": [{"id": "load-path", "text": "Each load runs to a fixing."},
                                             {"id": "clear-face", "text": "Nothing stands on a mating face."}]}
    assert "guides" in reply  # deprecated, kept


def test_a_failed_build_lists_the_skills_of_its_partial_tree(project, capsys):
    (project / "parts" / "fails.py").write_text(FAILS)
    code, out = _run(capsys, "build", "parts/fails.py")
    assert code == 1
    assert out.rstrip("\n").endswith("check beta (material oak):\n  [ ] grain: The grain runs along each board's "
                                     "longest side.")
    code, out = _run(capsys, "build", "parts/fails.py", "--json")
    reply = json.loads(out)
    assert reply["ok"] is False and [s["name"] for s in reply["skills"]] == ["always", "beta"]


def test_test_and_inspect_print_no_block_but_test_json_carries_skills(project, capsys):
    code, out = _run(capsys, "test", str(project))
    assert code == 0 and "skills:" not in out and "[ ]" not in out
    code, out = _run(capsys, "inspect", "parts/rest.py")
    assert code == 0 and "skills:" not in out and "[ ]" not in out
    code, out = _run(capsys, "test", str(project), "--json")
    [entry] = json.loads(out)["parts"]
    assert [s["name"] for s in entry["result"]["skills"]] == ["alpha", "always", "gamma"]


def test_the_mcp_build_ends_with_the_same_block(project, capsys):
    pytest.importorskip("mcp")
    import anyio

    from aicad.client import WorkerClient
    from aicad.mcp_server import AicadTools

    client = WorkerClient(timeout=120)  # started after the fixture set AICAD_SKILL_DIRS
    try:
        tools = AicadTools(client)
        result = anyio.run(lambda: tools.build(file="parts/rest.py"))
        text = result.content[0].text
        assert text.endswith("\n" + BLOCK)
        assert [s["name"] for s in result.structured_content["skills"]] == ["alpha", "always", "gamma"]
        _, cli_text = _run(capsys, "build", "parts/rest.py")
        assert text == cli_text.rstrip("\n")
    finally:
        client.close()


def test_no_skills_leaves_the_block_out_of_the_cli_text_and_keeps_the_json(project, capsys):
    """L1 final fixes (after-probe point 15): `--no-skills` on `aicad build` and `aicad test`; the default is
    unchanged, and the JSON keeps `"skills"`."""
    code, out = _run(capsys, "build", "parts/rest.py", "--no-skills")
    assert code == 0 and out == "rest  1 port\nok — 0 checks passed at fast\n"
    code, out = _run(capsys, "build", "parts/rest.py", "--no-skills", "--json")
    assert [s["name"] for s in json.loads(out)["skills"]] == ["alpha", "always", "gamma"]
    code, plain = _run(capsys, "test", str(project))
    code, out = _run(capsys, "test", str(project), "--no-skills")
    assert code == 0 and out == plain and "skills:" not in out
    code, out = _run(capsys, "build", "parts/rest.py")
    assert out.rstrip("\n").endswith(BLOCK)


def test_the_mcp_build_and_test_take_skills_false(project, capsys):
    pytest.importorskip("mcp")
    import anyio

    from aicad.client import WorkerClient
    from aicad.mcp_server import AicadTools

    client = WorkerClient(timeout=120)
    try:
        tools = AicadTools(client)
        result = anyio.run(lambda: tools.build(file="parts/rest.py", skills=False))
        text = result.content[0].text
        assert "skills:" not in text and "[ ]" not in text
        assert [s["name"] for s in result.structured_content["skills"]] == ["alpha", "always", "gamma"]
        _, cli_text = _run(capsys, "build", "parts/rest.py", "--no-skills")
        assert text == cli_text.rstrip("\n")
        assert anyio.run(lambda: tools.build(file="parts/rest.py")).content[0].text.endswith("\n" + BLOCK)
        tested = anyio.run(lambda: tools.test(dir=str(project), skills=False))
        assert tested.content[0].text == anyio.run(lambda: tools.test(dir=str(project))).content[0].text
    finally:
        client.close()


def test_a_skill_that_fails_to_load_is_a_bad_skill_warning(project, tmp_path, monkeypatch, capsys):
    broken = tmp_path / "broken"
    (broken / "worse").mkdir(parents=True)
    (broken / "worse" / "SKILL.md").write_text("no front matter\n")
    (broken / "worse" / "aicad.toml").write_text("[match]\n")
    monkeypatch.setenv("AICAD_SKILL_DIRS", os.pathsep.join([str(FIXTURE), str(broken)]))
    code, out = _run(capsys, "build", "parts/rest.py", "--json")
    reply = json.loads(out)
    assert code == 0 and reply["ok"] is True
    bad = [d for d in reply["diagnostics"] if d["code"] == "bad-skill"]
    assert [(d["level"], d["path"]) for d in bad] == [("warning", str(broken / "worse"))]
    assert "a SKILL.md starts with front matter" in bad[0]["message"]
    assert [s["name"] for s in reply["skills"]] == ["alpha", "always", "gamma"]
    code, out = _run(capsys, "build", "parts/rest.py")
    assert code == 0 and out.rstrip("\n").endswith(BLOCK) and "bad-skill" in out
