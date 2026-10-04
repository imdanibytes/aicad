"""`aicad review` (1e Task 8): the CLI command, its JSON, its exit codes, the
MCP `review` tool and the trace, on the `review` fixture project (a bracket
whose shelf port its gusset obstructs, with a passing `min_wall()`), with
the package's skills plus `tests/fixtures/review_skills/` (`reviewed`)."""
import json
import shutil
from pathlib import Path

import pytest

from aicad.cli import BUILDING, cmd_review, main, parser
from aicad.review import NO_FORM

PROJECT = (Path(__file__).parent / "fixtures" / "projects" / "review").resolve()
SKILLS = (Path(__file__).parent / "fixtures" / "review_skills").resolve()

BROKEN = '''"""A part that does not build."""
from aicad import Box, Part, mm


class Broken(Part):
    def build(self):
        self.body = Box(0 * mm, 10 * mm, 10 * mm)
'''


@pytest.fixture
def project(tmp_path, monkeypatch) -> Path:
    root = Path(shutil.copytree(PROJECT, tmp_path / "review"))
    (root / "parts" / "broken.py").write_text(BROKEN)
    monkeypatch.chdir(root)
    monkeypatch.setenv("AICAD_SKILL_DIRS", str(SKILLS))  # the package's skills, then the fixture's
    monkeypatch.delenv("AICAD_SKILL_DIRS_ONLY", raising=False)
    monkeypatch.delenv("AICAD_TRACE", raising=False)
    return root


def _run(capsys, *argv) -> tuple[int, str]:
    code = main(list(argv))
    return code, capsys.readouterr().out


# The bracket lists at least designing-an-object (every build), designing-for-fdm (process fdm),
# mounting-and-bracing (lint port-obstructed) and the fixture's reviewed (every build); the review covers every
# item of every skill its build lists, so the counts are read from the build (another skill may list too).
LISTED = ["designing-an-object", "designing-for-fdm", "mounting-and-bracing", "reviewed"]
# holds: reviewed's walls (no thin-wall, min_wall passes), reach (no opening-too-small) and heavy-enough
# (mass within 1g to 1000g), each deciding; fails: designing-an-object's checks-pass (the port-obstructed
# warning is unallowed) and mounting-and-bracing's arm-under-shelf (port-obstructed); the rest need judgement
# (a skill these forms do not cover adds items that need judgement only).
HOLDS, FAILS = 3, 2


def _listed(capsys) -> list[dict]:
    """The skills the bracket's build lists, each with its Check items, in the build's order."""
    code, out = _run(capsys, "build", "parts/bracket.py", "--json")
    skills = json.loads(out)["skills"]
    assert code == 0 and set(LISTED) <= {s["name"] for s in skills}, skills
    return skills


def _header(skills: list[dict]) -> str:
    items = sum(len(s["checks"]) for s in skills)
    return (f"review: {HOLDS} hold, {FAILS} fail, {items - HOLDS - FAILS} need judgement ({items} items from "
            f"{len(skills)} skills)")


def test_review_is_a_building_command_with_the_building_options():
    assert cmd_review in BUILDING
    args = parser().parse_args(["review", "parts/bracket.py", "-o", "wall=3mm", "--root", ".", "--debug",
                                "--timeout", "30", "--json"])
    assert (args.handler, args.target, args.override, args.json) == (cmd_review, "parts/bracket.py",
                                                                    [("wall", "3mm")], True)


def test_review_prints_every_item_and_exits_0_on_an_ok_build(project, capsys):
    skills = _listed(capsys)
    code, out = _run(capsys, "review", "parts/bracket.py")
    lines = out.rstrip("\n").split("\n")
    assert code == 0
    assert lines[0] == _header(skills)
    assert [line for line in lines if not line.startswith(" ")] == [_header(skills), *[f"{s['name']}:" for s in skills]]
    judged = ("  holds  ", "  fails  ", "  needs-judgement  ")
    assert sum(1 for line in lines if line.startswith(judged)) == sum(len(s["checks"]) for s in skills)
    fails = [line for line in lines if line.startswith("  fails  ")]
    assert len(fails) == FAILS
    assert any(line.startswith("  fails  arm-under-shelf: port-obstructed on bracket.shelf: ") for line in fails)
    assert "  holds  walls: no thin-wall; check min_wall (bracket) passes" in lines
    assert f"  needs-judgement  free: {NO_FORM}" in lines
    assert "FAILED" not in out and "ok —" not in out  # an ok build's own text is not printed


def test_review_json_has_the_items_counts_skipped_and_build_block(project, capsys):
    skills = _listed(capsys)
    items = sum(len(s["checks"]) for s in skills)
    code, out = _run(capsys, "review", "parts/bracket.py", "--json")
    reply = json.loads(out)
    assert code == 0
    assert set(reply) == {"schema", "items", "counts", "skipped", "build"}
    assert reply["counts"] == {"holds": HOLDS, "fails": FAILS, "needs-judgement": items - HOLDS - FAILS}
    assert reply["skipped"] == []
    assert reply["build"] == {"ok": True, "errors": 0, "warnings": 1, "failed_checks": 0}
    assert [i["id"] for i in reply["items"]] == [f"{s['name']}/{c['id']}" for s in skills for c in s["checks"]]
    first = reply["items"][0]
    assert set(first) == {"id", "skill", "item", "text", "status", "evidence", "look"}
    assert first["id"] == "designing-an-object/intake" and first["look"] == [NO_FORM]
    mass = next(i for i in reply["items"] if i["id"] == "reviewed/heavy-enough")
    assert mass["status"] == "holds" and mass["evidence"][0].startswith("mass(bracket) = ")


def test_overrides_reach_the_build(project, capsys):
    code, out = _run(capsys, "review", "parts/bracket.py", "-o", "wall=0.5mm", "--json")
    reply = json.loads(out)
    assert code == 1  # min_wall fails: the build is not ok
    walls = next(i for i in reply["items"] if i["id"] == "reviewed/walls")
    assert walls["status"] == "fails"
    assert any(e.startswith("thin-wall on bracket: ") for e in walls["evidence"])
    assert any(e.startswith("check min_wall (bracket) fails") for e in walls["evidence"])


def test_a_part_that_does_not_build_exits_1_with_the_builds_text_after_the_review(project, capsys):
    code, out = _run(capsys, "review", "parts/broken.py")
    lines = out.rstrip("\n").split("\n")
    assert code == 1
    assert lines[0].startswith("review: 0 hold, 0 fail, ")
    assert "  needs-judgement  checks-pass: the build has errors: review it once it builds" in lines
    status = next(i for i, line in enumerate(lines) if line.startswith("FAILED — "))
    assert status == len(lines) - 1
    assert any("invalid-size" in line for line in lines[:status]) and lines.index("reviewed:") < status


def test_the_mcp_tool_says_what_the_cli_says(project, capsys):
    pytest.importorskip("mcp")
    import anyio

    from aicad.client import WorkerClient
    from aicad.mcp_server import AicadTools

    client = WorkerClient(timeout=120)  # started after the fixture set AICAD_SKILL_DIRS
    try:
        tools = AicadTools(client)
        result = anyio.run(lambda: tools.review(file="parts/bracket.py"))
        _, text = _run(capsys, "review", "parts/bracket.py")
        _, data = _run(capsys, "review", "parts/bracket.py", "--json")
        assert result.is_error is False
        assert result.content[0].text == text.rstrip("\n")
        assert result.structured_content == json.loads(data)
    finally:
        client.close()


def test_a_traced_review_appends_one_record(project, capsys, tmp_path, monkeypatch):
    log = tmp_path / "trace.jsonl"
    monkeypatch.setenv("AICAD_TRACE", str(log))
    code, _ = _run(capsys, "review", "parts/bracket.py")
    [record] = [json.loads(line) for line in log.read_text().splitlines()]
    assert code == 0
    assert (record["surface"], record["command"], record["target"], record["ok"], record["exit"]) == (
        "cli", "review", "parts/bracket.py", True, 0)
    assert "mounting-and-bracing" in record["skills"]
