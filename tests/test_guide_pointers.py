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
from aicad.replies import guides_line

FIXTURE = (Path(__file__).parent / "fixtures" / "guides").resolve()
PRACTICE = Path(__file__).parent / "fixtures" / "projects" / "m2b_practice"


@pytest.fixture(autouse=True)
def fixture_guides(monkeypatch):
    monkeypatch.setattr(guides, "GUIDE_DIRS", [FIXTURE])
    monkeypatch.setenv("AICAD_GUIDE_DIRS", str(FIXTURE))  # the worker's own guides (it inherits the environment)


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


def test_a_cli_build_ends_with_the_guides_line(practice, capsys):
    code, out = _run(capsys, "build", "parts/picture_frame.py")
    assert code == 0
    lines = out.rstrip("\n").split("\n")
    assert lines[-1] == "guides: aicad://guides/beta"
    assert lines[-2].startswith("ok — ")
    assert sum(line.startswith("guides:") for line in lines) == 1


def test_a_cli_build_json_has_the_guides(practice, capsys):
    code, out = _run(capsys, "build", "parts/picture_frame.py", "--json")
    assert code == 0
    assert json.loads(out)["guides"] == ["aicad://guides/beta"]


def test_a_build_matching_no_guide_prints_no_line(practice, capsys):
    code, out = _run(capsys, "build", "parts/board.py")
    assert code == 0 and "guides:" not in out
    assert out.rstrip("\n").split("\n")[-1].startswith("ok — ")
    code, out = _run(capsys, "build", "parts/board.py", "--json")
    assert json.loads(out)["guides"] == []


def test_a_failed_build_lists_the_guides_of_its_partial_tree(practice, capsys):
    code, out = _run(capsys, "build", "parts/fails.py")
    assert code == 1
    assert out.rstrip("\n").split("\n")[-1] == "guides: aicad://guides/beta"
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
        assert text.split("\n")[-1] == "guides: aicad://guides/beta"
        assert result.structured_content["guides"] == ["aicad://guides/beta"]
        _, cli_text = _run(capsys, "build", "parts/picture_frame.py")
        assert text == cli_text.rstrip("\n")

        result = anyio.run(lambda: tools.build(file="parts/board.py"))
        assert "guides:" not in result.content[0].text and result.structured_content["guides"] == []

        result = anyio.run(lambda: tools.build(file="parts/fails.py"))
        assert result.content[0].text.split("\n")[-1] == "guides: aicad://guides/beta"
    finally:
        client.close()
