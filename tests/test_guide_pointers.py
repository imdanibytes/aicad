"""Guide pointers in build replies (M2c Task 3): `aicad.guides.matching`
reads the part tree; `BuildResult.to_dict()["guides"]`, the CLI's and MCP
`build`'s last line `guides: <uri>, ...`, and nothing in `test` or
`inspect`."""
import json
import shutil
from pathlib import Path

import pytest

from aicad import guides
from aicad.cli import main
from aicad.client import failure_diagnostic, synthetic_reply
from aicad.guides import matching
from aicad.replies import guides_line, skills_lines
from tests.skill_blocks import EVERY_BUILD, ends

FIXTURE = (Path(__file__).parent / "fixtures" / "guides").resolve()
PRACTICE = Path(__file__).parent / "fixtures" / "projects" / "m2b_practice"


@pytest.fixture(autouse=True)
def fixture_guides(monkeypatch):
    monkeypatch.setattr(guides, "GUIDE_DIRS", [FIXTURE])
    monkeypatch.setattr(guides, "REGISTERED", [])
    # the worker's guides (it inherits the environment): the fixtures only, not the package's or an add-on's
    monkeypatch.setenv("AICAD_GUIDE_DIRS", str(FIXTURE))
    monkeypatch.setenv("AICAD_GUIDE_DIRS_ONLY", "1")


# --- matching ---------------------------------------------------------------------------------------


def part(process: str, material: str | None, *children, kind: str = "part") -> dict:
    return {"path": "p", "kind": kind, "process": {"value": process}, "material": {"value": material},
            "children": list(children)}


@pytest.mark.parametrize("tree, expected", [
    (part("fdm", "pla"), ["alpha"]),
    (part("fdm", None), ["alpha"]),
    (part("none", "pine"), ["beta"]),
    (part("none", "fr4"), []),
    (part("fdm", "pla", part("none", "oak"), part("none", "oak"), kind="assembly"), ["beta"]),
    (part("cnc", "pine", kind="assembly"), []),  # assemblies never match
    (part("cnc", "aluminium_6061"), []),
    (part("fdm", None, part("fdm", "petg"), part("cnc", "oak"), kind="assembly"), ["alpha", "beta"]),
    (part("none", "oak", part("fdm", "pla")), ["alpha", "beta"]),  # a 1d Part with child parts reads part
    (None, []),
])
def test_matching(tree, expected):
    assert matching(tree) == [f"aicad://guides/{name}" for name in expected]


def test_a_topic_guide_never_matches():
    for process in ("fdm", "none", "cnc", "sls"):
        for material in (None, "pla", "oak", "pine"):
            assert "aicad://guides/topic" not in matching(part(process, material))


def test_guides_line():
    assert guides_line([]) is None
    assert guides_line(["aicad://guides/alpha"]) == "guides: aicad://guides/alpha"
    assert guides_line(["aicad://guides/alpha", "aicad://guides/beta"]) == (
        "guides: aicad://guides/alpha, aicad://guides/beta")


def test_a_synthetic_reply_has_no_guides():
    d = failure_diagnostic(progress=None, target="parts/x.py", cancelled=True)
    assert synthetic_reply(d, None)["result"]["guides"] == []


# --- the CLI ------------------------------------------------------------------------------------------


FR4 = """from aicad import Box, Part, mm


class Board(Part):
    process = "none"
    material = "fr4"

    def build(self):
        self.body = Box(20 * mm, 10 * mm, 1.6 * mm)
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


@pytest.fixture
def practice(tmp_path, monkeypatch) -> Path:
    root = Path(shutil.copytree(PRACTICE, tmp_path / "practice"))
    (root / "parts" / "board.py").write_text(FR4)
    (root / "parts" / "fails.py").write_text(FAILS)
    (root / "project.toml").write_text((root / "project.toml").read_text()
                                       + '\n[materials.fr4]\ndensity = "1.85g/cm3"\n')
    monkeypatch.chdir(root)
    return root


def _run(capsys, *argv) -> tuple[int, str]:
    code = main(list(argv))
    return code, capsys.readouterr().out


def _ends(lines: list[str], block: list[str]) -> list[str]:
    """M2d: the skills block replaced the guides line; `lines` end with
    `block`, and the lines before it are returned."""
    assert lines[len(lines) - len(block):] == block
    return lines[:len(lines) - len(block)]


# The skills each practice file's build lists, and why (M2d Task 5: written out, from Task 4's note).
SKILLS = {
    "parts/picture_frame.py": [*EVERY_BUILD, ("making-joints", "process none; material oak")],
    "parts/board.py": [*EVERY_BUILD, ("housing-electronics", "material fr4")],
    "parts/fails.py": [*EVERY_BUILD, ("making-joints", "process none; material oak")],
}


def test_a_cli_build_ends_with_the_skills_block_and_no_guides_line(practice, capsys):
    code, out = _run(capsys, "build", "parts/picture_frame.py")
    assert code == 0
    lines = ends(out.rstrip("\n").split("\n"), SKILLS["parts/picture_frame.py"])
    # the counts line, then (check levels) what heavy would still check: the frame's default build_order
    assert lines[-3].startswith("ok — ") and lines[-2].startswith("heavy: 1 ") and "(build_order" in lines[-2]
    assert lines[-1] == "  aicad build --level heavy"
    assert sum(line.startswith("guides:") for line in lines) == 0


def test_a_cli_build_json_has_the_guides(practice, capsys):
    code, out = _run(capsys, "build", "parts/picture_frame.py", "--json")
    assert code == 0
    assert json.loads(out)["guides"] == ["aicad://guides/beta"]


def test_a_build_matching_no_guide_prints_no_line(practice, capsys):
    code, out = _run(capsys, "build", "parts/board.py")
    assert code == 0 and "guides:" not in out
    assert ends(out.rstrip("\n").split("\n"), SKILLS["parts/board.py"])[-1].startswith("ok — ")
    code, out = _run(capsys, "build", "parts/board.py", "--json")
    assert json.loads(out)["guides"] == []


def test_a_failed_build_lists_the_guides_of_its_partial_tree(practice, capsys):
    code, out = _run(capsys, "build", "parts/fails.py")
    assert code == 1
    lines = ends(out.rstrip("\n").split("\n"), SKILLS["parts/fails.py"])
    [status] = [line for line in lines if line.startswith(("ok — ", "FAILED — "))]  # L1: the counts line is first
    assert status.startswith("FAILED — ")
    code, out = _run(capsys, "build", "parts/fails.py", "--json")
    reply = json.loads(out)
    assert reply["ok"] is False and reply["guides"] == ["aicad://guides/beta"]


def test_test_and_inspect_print_no_guides_line(practice, capsys):
    (practice / "parts" / "fails.py").unlink()  # `test` of the rest; the failed build's inspect is below
    code, out = _run(capsys, "test", str(practice))
    assert "guides:" not in out
    code, out = _run(capsys, "inspect", "parts/picture_frame.py")
    assert code == 0 and "guides:" not in out
    (practice / "parts" / "fails.py").write_text(FAILS)
    code, out = _run(capsys, "inspect", "parts/fails.py")
    assert code == 1 and "guides:" not in out


# --- MCP ----------------------------------------------------------------------------------------------


def test_the_mcp_build_ends_with_the_guides_line(practice, capsys):
    pytest.importorskip("mcp")
    import anyio

    from aicad.client import WorkerClient
    from aicad.mcp_server import AicadTools

    client = WorkerClient(timeout=120)  # started after the fixture set AICAD_GUIDE_DIRS
    try:
        tools = AicadTools(client)
        result = anyio.run(lambda: tools.build(file="parts/picture_frame.py"))
        text = result.content[0].text
        _ends(text.split("\n"), skills_lines(result.structured_content["skills"]))
        assert "guides:" not in text
        assert result.structured_content["guides"] == ["aicad://guides/beta"]
        _, cli_text = _run(capsys, "build", "parts/picture_frame.py")
        assert text == cli_text.rstrip("\n")

        result = anyio.run(lambda: tools.build(file="parts/board.py"))
        assert "guides:" not in result.content[0].text and result.structured_content["guides"] == []

        result = anyio.run(lambda: tools.build(file="parts/fails.py"))
        _ends(result.content[0].text.split("\n"), skills_lines(result.structured_content["skills"]))
        assert "guides:" not in result.content[0].text
    finally:
        client.close()


# --- a bad guide never breaks a reply (fix round 1) -------------------------------------------------------


GOOD = """+++
name = "good"
title = "Good guide"
summary = "One sentence."
processes = ["none"]
materials = ["oak"]
+++
# Good guide
"""


@pytest.fixture
def broken(tmp_path, monkeypatch) -> Path:
    """`AICAD_GUIDE_DIRS` adds a directory with a README without front
    matter, a Latin-1 file, a directory named `x.md` and a good guide, and a
    missing directory."""
    directory = tmp_path / "broken"
    directory.mkdir()
    (directory / "README.md").write_text("# Guides\n\nThese are guides.\n")
    (directory / "latin.md").write_bytes(GOOD.replace("good", "latin").replace("One", "Caf\xe9").encode("latin-1"))
    (directory / "x.md").mkdir()
    (directory / "good.md").write_text(GOOD)
    import os

    monkeypatch.setenv("AICAD_GUIDE_DIRS", os.pathsep.join([str(FIXTURE), str(directory), str(tmp_path / "gone")]))
    return directory


def _bad_guides(diagnostics: list[dict]) -> list[tuple[str, str, str]]:
    return [(d["level"], Path(d["path"]).name, d["message"].split(" (")[0]) for d in diagnostics
            if d["code"] == "bad-guide"]


BAD = [("warning", "README.md", "a guide starts with front matter: a first line +++, TOML, then a line +++"),
       ("warning", "latin.md", "is not UTF-8 text"),
       ("warning", "gone", "AICAD_GUIDE_DIRS names it, but it is not a directory")]


def test_a_cli_build_succeeds_with_a_warning_per_bad_guide(practice, broken, capsys):
    code, out = _run(capsys, "build", "parts/picture_frame.py", "--json")
    reply = json.loads(out)
    assert code == 0 and reply["ok"] is True
    assert sorted(_bad_guides(reply["diagnostics"])) == sorted(BAD)
    assert reply["guides"] == ["aicad://guides/beta", "aicad://guides/good"]

    code, out = _run(capsys, "build", "parts/picture_frame.py")
    lines = _ends(out.rstrip("\n").split("\n"), skills_lines(reply["skills"]))
    assert code == 0 and "guides:" not in out
    [status] = [line for line in lines if line.startswith(("ok — ", "FAILED — "))]  # L1: the counts line is first
    assert status.startswith("ok — ") and "3 warnings" in status
    assert sum("bad-guide" in line for line in lines) == 3
    assert any(f"{broken / 'README.md'}  warning  bad-guide" in line for line in lines)


def test_aicad_test_succeeds_with_bad_guides(practice, broken, capsys):
    (practice / "parts" / "fails.py").unlink()
    code, out = _run(capsys, "test", str(practice), "--json")
    reply = json.loads(out)
    assert code == 0 and reply["ok"] is True
    for entry in reply["parts"]:
        assert sorted(_bad_guides(entry["result"]["diagnostics"])) == sorted(BAD)


def test_the_worker_replies_with_bad_guides(practice, broken):
    pytest.importorskip("mcp")
    import anyio

    from aicad.client import WorkerClient
    from aicad.mcp_server import AicadTools

    client = WorkerClient(timeout=120)  # started after the fixture set AICAD_GUIDE_DIRS
    try:
        tools = AicadTools(client)
        result = anyio.run(lambda: tools.build(file="parts/picture_frame.py"))
        assert not result.is_error and result.structured_content["ok"] is True
        assert sorted(_bad_guides(result.structured_content["diagnostics"])) == sorted(BAD)
        _ends(result.content[0].text.split("\n"), skills_lines(result.structured_content["skills"]))
        assert "guides:" not in result.content[0].text
        for call in (lambda: tools.inspect(file="parts/picture_frame.py"),
                     lambda: tools.measure(file="parts/picture_frame.py", expr="volume(picture_frame)"),
                     lambda: tools.export(file="parts/picture_frame.py", format="step")):
            result = anyio.run(call)
            assert not result.is_error, result.content[0].text
            assert "error" not in result.structured_content, result.structured_content
    finally:
        client.close()


def test_matching_reads_a_value_of_any_type():
    assert matching(part(["fdm"], {"a": 1})) == []  # an unknown-process build's partial tree
