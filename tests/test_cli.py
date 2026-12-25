"""The `aicad` CLI (plan 1d Task 7, spec §6): a thin in-process front end
over `aicad.actions`. Text output is concise and deterministic; `--json`
prints the action's structured reply; images and exported files go to
`<root>/out/` (or `--out DIR`) and their absolute paths are printed. Exit
codes: 0 ok, 1 errors or failed checks (or an action error), 2 usage."""
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from aicad import M3
from aicad.cli import main
from tests.skill_blocks import EVERY_BUILD, FDM, ends

FIXTURES = Path(__file__).parent / "fixtures" / "projects"
REPO = Path(__file__).parent.parent
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


@pytest.fixture
def enclosure(tmp_path, monkeypatch) -> Path:
    root = Path(shutil.copytree(FIXTURES / "enclosure", tmp_path / "enclosure"))
    monkeypatch.chdir(root)
    return root


def _write(root: Path, files: dict[str, str]) -> Path:
    for rel, text in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text)
    return root


GOOD = """from aicad import Box, Length, Part, mm


class Good(Part):
    size: Length = 10 * mm

    def build(self):
        self.body = Box(self.size, self.size, self.size)
"""

BAD = """from aicad import Box, Part, mm


class Bad(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)
        self.port("top", self.body.top)
        1 / 0
"""

HELPER = """WIDTH = 3


def double(x):
    return 2 * x
"""


@pytest.fixture
def mixed(tmp_path, monkeypatch) -> Path:
    """A project with one good part, one that fails and a helper module."""
    root = _write(tmp_path / "mixed", {"project.toml": "", "parts/good.py": GOOD, "parts/bad.py": BAD,
                                       "parts/helper.py": HELPER})
    monkeypatch.chdir(root)
    return root


def _run(capsys, *argv) -> tuple[int, str, str]:
    code = main(list(argv))
    out, err = capsys.readouterr()
    return code, out, err


def _json(capsys, *argv) -> tuple[int, dict]:
    code, out, _ = _run(capsys, *argv, "--json")
    return code, json.loads(out)


# --- the console script and usage ---------------------------------------------------------------------


def test_the_console_script_is_installed():
    proc = subprocess.run(["uv", "run", "aicad", "--help"], cwd=REPO, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr
    for command in ("build", "test", "inspect", "measure", "query", "render", "export", "catalog", "mcp"):
        assert command in proc.stdout


def test_importing_the_cli_never_loads_the_kernel():
    code = "import sys, aicad.cli; assert 'OCP' not in sys.modules and 'aicad.kernel' not in sys.modules"
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, proc.stderr


@pytest.mark.parametrize("argv", [
    [],
    ["frobnicate"],
    ["build"],
    ["build", "parts/enclosure.py", "--colour", "red"],
    ["build", "parts/enclosure.py", "--override", "wall"],
    ["build", "parts/enclosure.py", "--override", "=3mm"],
    ["render", "parts/enclosure.py", "--size", "big"],
    ["export", "parts/enclosure.py", "--format", "obj"],
    ["mcp", "serve"],
    ["render", "parts/enclosure.py", "--section", "xy:deep"],
])
def test_bad_usage_exits_2(enclosure, capsys, argv):
    with pytest.raises(SystemExit) as exc:
        main(argv)
    assert exc.value.code == 2
    assert capsys.readouterr().err


# --- build --------------------------------------------------------------------------------------------


def test_build_text_starts_with_a_short_part_tree(enclosure, capsys):
    code, out, _ = _run(capsys, "build", "parts/enclosure.py")
    assert code == 0
    lines = out.splitlines()
    assert lines[:3] == [
        "enclosure  wall=2mm bolt=M3  1 port",
        "  enclosure.lid  thickness=2mm  1 port",
        "  enclosure.pcb  thickness=1.6mm  1 port",
    ]
    # L1: the counts line comes before the (deprecated) rows
    [status] = [line for line in ends(lines, [*EVERY_BUILD, FDM]) if line.startswith(("ok — ", "FAILED — "))]
    assert status.startswith("ok — ")


def test_build_brief_is_the_counts_line_and_the_findings(enclosure, capsys):
    """Probe FINDINGS quick fix 10: 44 of 149 builds filtered the part tree out with grep, and `cut -c1-300` cut off
    fixes. `--brief` prints the counts line and the warnings in full, no part tree, info rows or skills blocks."""
    code, out, _ = _run(capsys, "build", "parts/enclosure.py", "--brief")
    assert code == 0
    lines = out.splitlines()
    assert lines[0] == "ok — 0 checks passed at edit, 2 warnings, 1 info"
    assert [line.split()[2] for line in lines[1:]] == ["warning", "warning"], out
    assert "move the body into its own Part and make enclosure an Assembly (a Part with child parts is an error from M3)" in out
    assert "unused-port" not in out and "skills:" not in out and "check designing" not in out
    assert "enclosure.lid  thickness" not in out


def test_build_brief_keeps_the_failures_and_the_exit_code(mixed, capsys):
    code, out, _ = _run(capsys, "build", "parts/bad.py", "--brief")
    assert code == 1
    lines = out.splitlines()
    assert lines[0].startswith("FAILED — ") and "[incomplete]" not in out
    assert any("user-code-error" in line and "parts/bad.py:8" in line for line in lines), out


def test_build_brief_counts_an_allowed_warning_and_leaves_its_row_out(tmp_path, monkeypatch, capsys):
    """#341: it was printed among the warnings still to settle, its reason at the end of a long row."""
    (tmp_path / "project.toml").touch()
    (tmp_path / "shim.py").write_text("""\
from aicad import Box, Part, mm


class Shim(Part):
    process = "fdm"

    def build(self):
        self.leaf = Box(20 * mm, 20 * mm, 0.5 * mm)
        self.allow("thin-wall", on=self.leaf, reason="it is a shim")
""")
    monkeypatch.chdir(tmp_path)
    _, out, _ = _run(capsys, "build", "shim.py", "--brief")
    assert "1 allowed" in out.splitlines()[0] and "thin-wall" not in out, out
    _, out, _ = _run(capsys, "build", "shim.py")
    assert "[allowed: it is a shim]" in out and "1 allowed" not in out, out


def test_build_brief_json_is_unchanged(enclosure, capsys):
    _, brief = _json(capsys, "build", "parts/enclosure.py", "--brief")
    _, full = _json(capsys, "build", "parts/enclosure.py")
    assert {**brief, "cache": None} == {**full, "cache": None}  # the second build is a cache hit


def test_build_json_is_the_build_result(enclosure, capsys):
    code, reply = _json(capsys, "build", "parts/enclosure.py")
    assert code == 0
    assert set(reply) == {"schema", "ok", "diagnostics", "checks", "cache", "tree", "profile", "skills",
                          "cards", "level", "above"}
    assert reply["profile"] == {"process": "fdm", "material": None}  # an [fdm] section: fdm
    assert reply["schema"] == 1 and reply["ok"] is True
    assert reply["tree"]["path"] == "enclosure"


def test_overrides_are_repeatable(enclosure, capsys):
    code, out, _ = _run(capsys, "build", "parts/enclosure.py", "--override", "wall=3mm",
                        "-o", "enclosure.lid.thickness=4mm", "--override", "bolt=M4")
    assert code == 0
    assert out.splitlines()[:2] == ["enclosure  wall=3mm bolt=M4  1 port", "  enclosure.lid  thickness=4mm  1 port"]


def test_an_override_value_may_hold_an_equals_sign(enclosure, capsys):
    from aicad.cli import parse_override

    assert parse_override(" wall = 3mm ") == ("wall", "3mm")
    assert parse_override("a=b=c") == ("a", "b=c")


@pytest.mark.parametrize("word", ["-o wall=3mm -o bolt=M4", "-o wall=3mm --override bolt=M4",
                                  "-o wall=3mm -obolt=M4", "-o wall=3mm --override=bolt=M4", "-o wall=3mm bolt=M4",
                                  "--override=wall=3mm bolt=M4"])
def test_several_overrides_in_one_argument_are_bad_usage(enclosure, capsys, word):
    """Router probe stuck point 10: in zsh, `for o in "-o work_h=50mm -o z_pos=40mm"; do aicad build ... $o; done`
    passes `$o` as one word (zsh does not split an unquoted variable), argparse gave `-o` the rest of it, and the
    build failed as `bad-override` (`'50mm -o z_pos=40mm'`), a row a grep dropped: it read as a flaky build. The
    word is refused as bad usage, naming the fix."""
    with pytest.raises(SystemExit) as exc:
        main(["build", "parts/enclosure.py", word])
    assert exc.value.code == 2
    err = capsys.readouterr().err
    assert "several overrides in one argument" in err
    assert "-o KEY=VALUE -o KEY=VALUE" in err and "${=" in err


def test_one_override_in_one_argument_still_builds(enclosure, capsys):
    """`-o wall=3mm` as one word (a quoted `"$o"`, or zsh's unquoted `$o`) is `-o` with ` wall=3mm`: one override."""
    code, out, _ = _run(capsys, "build", "parts/enclosure.py", "-o wall=3mm")
    assert code == 0
    assert out.splitlines()[0] == "enclosure  wall=3mm bolt=M3  1 port"


def test_an_unknown_override_is_a_build_error(enclosure, capsys):
    code, out, _ = _run(capsys, "build", "parts/enclosure.py", "--override", "wal=3mm")
    assert code == 1
    assert "did you mean enclosure.wall" in out
    lines = out.splitlines()
    # M2d: the skills block; L1: the counts line comes before the rows
    [status] = [line for line in ends(lines, [*EVERY_BUILD, FDM]) if line.startswith(("ok — ", "FAILED — "))]
    assert status.startswith("FAILED — 1 error (unknown-param), 0 checks passed")


def test_a_failed_build_still_shows_the_partial_tree(mixed, capsys):
    code, out, _ = _run(capsys, "build", "parts/bad.py")
    assert code == 1
    lines = out.splitlines()
    assert lines[0] == "bad  1 port  [incomplete]"
    assert "user-code-error" in out and "parts/bad.py:8" in out  # sources relative to the project root
    assert str(mixed) not in out
    assert "Traceback" not in out


def test_debug_shows_the_detail(mixed, capsys):
    code, out, _ = _run(capsys, "build", "parts/bad.py", "--debug")
    assert code == 1
    assert "ZeroDivisionError" in out
    detail = [line for line in out.splitlines() if line.startswith("    ")]
    assert detail, out


def test_a_missing_file_is_a_build_error(enclosure, capsys):
    code, out, _ = _run(capsys, "build", "parts/nope.py")
    assert code == 1
    assert "bad-target" in out


def test_root_makes_the_target_relative_to_it(enclosure, tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    code, out, _ = _run(capsys, "build", "parts/enclosure.py", "--root", str(enclosure))
    assert code == 0 and out.startswith("enclosure  ")


def test_a_target_is_relative_to_the_working_directory_below_the_root(enclosure, capsys, monkeypatch):
    monkeypatch.chdir(enclosure / "parts")
    code, out, _ = _run(capsys, "build", "enclosure.py")
    assert code == 0, out
    assert out.startswith("enclosure  ")


def test_build_uses_the_projects_disk_cache(enclosure, capsys):
    _run(capsys, "build", "parts/enclosure.py")
    assert (enclosure / ".aicad" / "cache").is_dir()
    _, reply = _json(capsys, "build", "parts/enclosure.py")
    assert reply["cache"]["misses"] == [] and reply["cache"]["hits"]


# --- inspect ------------------------------------------------------------------------------------------


def test_inspect_shows_the_part_tree(enclosure, capsys):
    code, out, _ = _run(capsys, "inspect", "parts/enclosure.py")
    assert code == 0
    lines = out.splitlines()
    assert lines[0] == "part enclosure (Enclosure)  parts/enclosure.py:16"
    assert "  params  wall=2mm bolt=M3" in lines
    assert "  port enclosure.top -> enclosure.floor.top  parts/enclosure.py:23" in lines
    assert "  feature enclosure.floor (Box)  parts/enclosure.py:21" in lines
    assert "  part enclosure.lid (Lid)  parts/enclosure.py:8" in lines
    assert "    feature enclosure.lid.plate (Box)  parts/enclosure.py:12" in lines


def test_inspect_a_path(enclosure, capsys):
    code, out, _ = _run(capsys, "inspect", "parts/enclosure.py", "lid")
    assert code == 0
    assert out.splitlines()[0] == "part enclosure.lid (Lid)  parts/enclosure.py:8"
    code, out, _ = _run(capsys, "inspect", "parts/enclosure.py", "floor")
    assert out.splitlines() == ["feature enclosure.floor (Box)  parts/enclosure.py:21",
                                "  roles  top, bottom, front, back, left, right; also start, end, side[±u], side[±v]",
                                "  face enclosure.floor.top (end)  n +z",
                                "  face enclosure.floor.bottom (start)  n -z",
                                "  face enclosure.floor.front (side[-v])  n -y",
                                "  face enclosure.floor.back (side[+v])  n +y",
                                "  face enclosure.floor.left (side[-u])  n -x",
                                "  face enclosure.floor.right (side[+u])  n +x"]
    code, out, _ = _run(capsys, "inspect", "parts/enclosure.py", "enclosure.top")
    assert out.splitlines() == ["port enclosure.top -> enclosure.floor.top  parts/enclosure.py:23"]
    code, out, _ = _run(capsys, "inspect", "parts/enclosure.py", "floor.top")
    assert out.splitlines() == ["ref enclosure.floor.top  (role top of enclosure.floor)",
                                "  frame  origin (0, 0, 2)mm  n +z  u +x  v +y"]


def test_inspect_json(enclosure, capsys):
    code, reply = _json(capsys, "inspect", "parts/enclosure.py", "lid")
    assert code == 0
    assert reply["schema"] == 1 and reply["path"] == "enclosure.lid" and reply["kind"] == "part"
    assert reply["node"]["class"] == "Lid"


def test_inspect_an_unknown_path_exits_1(enclosure, capsys):
    code, out, _ = _run(capsys, "inspect", "parts/enclosure.py", "lidd")
    assert code == 1
    assert out.startswith("error: unknown-path: ")


def test_inspect_works_on_a_failed_build(mixed, capsys):
    code, out, _ = _run(capsys, "inspect", "parts/bad.py")
    assert code == 1  # the build has errors
    assert "part bad (Bad)  parts/bad.py:4  [incomplete]" in out
    assert "  port bad.top -> bad.body.top  parts/bad.py:7" in out


def test_json_of_a_non_build_command_carries_the_build_block(mixed, capsys):
    """A successful action on a failed build must not read as success: its
    JSON carries the build's status and counts next to the output."""
    code, reply = _json(capsys, "inspect", "parts/bad.py")
    assert code == 1
    assert reply["kind"] == "part" and "error" not in reply
    assert reply["build"] == {"ok": False, "errors": 1, "warnings": 0, "failed_checks": 0, "checked": False}
    code, reply = _json(capsys, "export", "parts/bad.py", "--format", "stl")
    assert reply["error"]["code"] == "export-blocked" and reply["build"]["ok"] is False
    code, reply = _json(capsys, "catalog", "m3")
    assert "build" not in reply  # catalog does not build


# --- measure and query --------------------------------------------------------------------------------


def test_measure(enclosure, capsys):
    code, out, _ = _run(capsys, "measure", "parts/enclosure.py", "enclosure.lid.volume")
    assert code == 0
    assert out == "enclosure.lid.volume = 4800mm³  at (0, 0, 1)\n"
    code, out, _ = _run(capsys, "measure", "parts/enclosure.py", "bbox(enclosure)")
    assert out.startswith("bbox(enclosure) = min (-30mm, -20mm, 0mm)  max (30mm, 20mm, 3.6mm)  size (60mm, 40mm, 3.6mm)")


def test_measure_json(enclosure, capsys):
    code, reply = _json(capsys, "measure", "parts/enclosure.py", "enclosure.lid.volume")
    assert code == 0
    assert reply == {"schema": 1, "expr": "enclosure.lid.volume", "value": {"value": 4800.0, "unit": "mm3"},
                     "location": [0.0, 0.0, 1.0],  # warnings: the fixture's Part-with-children and mate() `deprecated` (M2a)
                     "build": {"ok": True, "errors": 0, "warnings": 2, "failed_checks": 0, "checked": False}}


def test_a_bad_measure_expression_exits_1_and_points_at_the_column(enclosure, capsys):
    code, out, _ = _run(capsys, "measure", "parts/enclosure.py", "enclosure.lid.")
    assert code == 1
    assert out.splitlines() == [
        "error: bad-expression: expected a name at column 15, got the end",
        "  enclosure.lid.",
        "                ^ bad-expression: expected a name at column 15, got the end",
    ]
    code, reply = _json(capsys, "measure", "parts/enclosure.py", "enclosure.lid.")
    assert code == 1 and reply["error"]["code"] == "bad-expression"


def test_a_bad_measure_path_says_what_was_not_understood_on_the_caret_line(enclosure, capsys):
    # M2d round 1: an agent reading the last lines saw the caret alone, with no message
    code, out, _ = _run(capsys, "measure", "parts/enclosure.py", "distance(enclosure.lid.nope, enclosure.lid)")
    assert code == 1
    *_, text, caret = out.splitlines()
    assert text == "  distance(enclosure.lid.nope, enclosure.lid)"
    assert caret == "           ^ unknown-path: enclosure.lid.nope"


def test_query(enclosure, capsys):
    code, out, _ = _run(capsys, "query", "parts/enclosure.py", "faces(enclosure.lid, normal=+z)")
    assert code == 0
    assert out.splitlines() == [
        "faces(enclosure.lid, normal=+z): 1 face",
        "  enclosure.lid #5  plane  area 2400mm²  center (0mm, 0mm, 2mm)  normal (0, 0, 1)  "
        "tags enclosure.lid.plate.top",
    ]
    assert not (enclosure / "out").exists()


def test_query_render_writes_a_png(enclosure, capsys):
    code, out, _ = _run(capsys, "query", "parts/enclosure.py", "faces(enclosure.lid, normal=+z)", "--render")
    assert code == 0
    png = enclosure / "out" / "enclosure-query-iso.png"
    assert out.splitlines()[-1] == f"wrote {png}"
    assert png.read_bytes().startswith(PNG_MAGIC)
    code, reply = _json(capsys, "query", "parts/enclosure.py", "faces(enclosure.lid, normal=+z)", "--render")
    assert "png" not in reply and reply["path"] == str(png)


def test_a_bad_query_exits_1(enclosure, capsys):
    code, out, _ = _run(capsys, "query", "parts/enclosure.py", "faces(enclosure.lid, colour=red)")
    assert code == 1 and out.startswith("error: bad-query: ")


# --- render and export --------------------------------------------------------------------------------


def test_render_writes_pngs_to_out_and_prints_their_paths(enclosure, capsys):
    code, out, _ = _run(capsys, "render", "parts/enclosure.py", "--views", "iso,top", "--size", "320x240")
    assert code == 0
    iso, top = enclosure / "out" / "enclosure-iso.png", enclosure / "out" / "enclosure-top.png"
    assert out.splitlines() == [f"iso  320x240  {iso}", f"top  320x240  {top}"]
    for png in (iso, top):
        assert png.read_bytes().startswith(PNG_MAGIC)


def test_render_out_dir_labels_and_part(enclosure, tmp_path, capsys):
    out_dir = tmp_path / "renders"
    code, out, _ = _run(capsys, "render", "parts/enclosure.py", "--views", "iso", "--part", "lid", "--labels",
                        "--out", str(out_dir))
    assert code == 0
    lines = out.splitlines()
    assert lines[0] == f"iso  800x600  {out_dir / 'enclosure.lid-iso.png'}"
    assert lines[1:] == ["  1  enclosure.lid.plate.top", "  (+2 labelled faces in view, no room for a label)",
                         "  (+3 labelled faces not visible in this view)"]


def test_render_json_carries_paths_not_pngs(enclosure, capsys):
    code, reply = _json(capsys, "render", "parts/enclosure.py", "--views", "front", "--size", "200x100")
    assert code == 0
    (view,) = reply["views"]
    assert "png" not in view
    assert view["path"] == str(enclosure / "out" / "enclosure-front.png")
    assert (view["view"], view["width"], view["height"]) == ("front", 200, 100)


def test_a_bad_render_view_exits_1(enclosure, capsys):
    code, out, _ = _run(capsys, "render", "parts/enclosure.py", "--views", "sideways")
    assert code == 1 and out.startswith("error: ")


def test_render_highlight_diagnostics(enclosure, capsys):
    """`--highlight diagnostics` (a list of one, from `action="append"`)
    means the build's own findings, not a literal path named 'diagnostics'
    (which would be an `unknown-path`). Comparing against a plain render of
    the same thin-wall build shows the diagnostic's location got marked."""
    args = ("render", "parts/enclosure.py", "--views", "iso", "-o", "wall=0.5mm", "--size", "300x300")
    code, out, _ = _run(capsys, *args)
    assert code == 0, out
    plain = (enclosure / "out" / "enclosure-iso.png").read_bytes()
    code, out, _ = _run(capsys, *args, "--highlight", "diagnostics")
    assert code == 0, out
    highlighted = (enclosure / "out" / "enclosure-iso.png").read_bytes()
    assert highlighted != plain


def test_render_highlight_diagnostics_mixed_with_a_path_is_an_error(enclosure, capsys):
    code, out, _ = _run(capsys, "render", "parts/enclosure.py", "--views", "iso",
                        "--highlight", "diagnostics", "--highlight", "enclosure.lid")
    assert code == 1 and "bad-render-args" in out


def test_render_section(enclosure, capsys):
    code, out, _ = _run(capsys, "render", "parts/enclosure.py", "--views", "front", "--section", "xz:1.5mm", "--flip")
    assert code == 0, out
    from aicad.cli import parse_section

    assert parse_section("xy") == {"plane": "xy", "offset": 0.0}
    assert parse_section("yz:-2") == {"plane": "yz", "offset": -2.0}


def test_export(enclosure, capsys):
    code, out, _ = _run(capsys, "export", "parts/enclosure.py", "--format", "stl")
    assert code == 0
    stl = enclosure / "out" / "enclosure.stl"
    assert out.splitlines()[0].startswith(f"wrote {stl}  ")
    assert stl.is_file()
    code, reply = _json(capsys, "export", "parts/enclosure.py", "--format", "step", "--part", "lid")
    assert code == 0
    assert reply["files"][0]["path"] == str(enclosure / "out" / "enclosure.lid.step")


def test_export_to_out_dir(enclosure, tmp_path, capsys):
    code, out, _ = _run(capsys, "export", "parts/enclosure.py", "--format", "3mf", "--out", str(tmp_path / "x"))
    assert code == 0
    assert (tmp_path / "x" / "enclosure.3mf").is_file()


def test_export_fail_fast_exits_0_when_nothing_fails(enclosure, capsys):
    """#18: a filtered build is still a passed one when every check it was asked for ran and passed."""
    code, out, _ = _run(capsys, "export", "parts/enclosure.py", "--format", "stl", "--fail-fast")
    assert code == 0, out
    assert (enclosure / "out" / "enclosure.stl").is_file()


def test_export_of_a_failed_build_exits_1(mixed, capsys):
    code, out, _ = _run(capsys, "export", "parts/bad.py", "--format", "stl")
    assert code == 1
    assert "error: export-blocked: " in out
    assert not (mixed / "out").exists()


# --- catalog ------------------------------------------------------------------------------------------


# how to declare hardware the catalog lacks (M2d round 1: both enclosure agents introspected the constructors)
CUSTOM = [
    'your own: Bolt(name="M8", d=8*mm, head_d=13*mm, head_h=8*mm, nut_af=13*mm, nut_h=6.8*mm, '
    'clearances={"close": 8.4*mm, "normal": 9*mm, "loose": 10*mm})',
    '  (clearances optional for a catalog size: clearance() then uses the catalog bolt of the same d)',
    'your own: Insert(name="M5_HEATSET", bolt=M5, hole_d=6.4*mm, depth=9.5*mm)',
]


def test_catalog(enclosure, capsys):
    code, out, _ = _run(capsys, "catalog", "m3")
    assert code == 0
    rows = [
        "bolt M3  d=3mm head_d=5.5mm head_h=3mm nut_af=5.5mm nut_h=2.4mm standard=ISO 4762 designation=ISO 4762 M3 "
        f"drive=hex lengths=5, 6, 8, 10, 12, 16, 20, 25, 30mm source={M3.source}  hole.clearance close/fine/H12=3.2mm "
        "normal/medium/free/H13=3.4mm loose/coarse/H14=3.6mm (ISO 273, as drilled; on an FDM part hole.clearance adds "
        "[fits] hole 0.2mm)  clearance() close=3.5mm normal=3.7mm loose=3.9mm",
        "insert M3_HEATSET  bolt=M3 hole_d=4mm depth=5.7mm",
        *CUSTOM,
    ]
    lines = out.splitlines()
    assert lines[:len(rows)] == rows
    # then the parts catalog (aicad.library): the part classes whose words hold "m3", each with its use line
    assert lines[len(rows)] == "parts catalog: 2 entries (aicad catalog --show NAME for one's params)"
    assert lines[len(rows) + 1].startswith("  part ClinchNut (builtin: aicad.parts)")
    code, reply = _json(capsys, "catalog", "m3")
    assert reply["schema"] == 1 and [i["name"] for i in reply["items"]] == ["M3", "M3_HEATSET"]
    assert [p["name"] for p in reply["parts"]] == ["ClinchNut", "Standoff"]


def test_catalog_with_no_match(enclosure, capsys):
    """Quick fix 8: a miss near nothing lists the kinds, not the bolt template; a size near the bolts keeps it."""
    code, out, _ = _run(capsys, "catalog", "zzz")
    assert code == 0 and out.splitlines()[0] == "no catalog item matches 'zzz'"
    assert out.splitlines()[1].startswith("nothing in the catalogue is near it; aicad catalog alone lists its ")
    assert CUSTOM[0] not in out
    code, out, _ = _run(capsys, "catalog", "M7")
    assert code == 0 and out.splitlines()[0] == "no catalog item matches 'M7'"
    assert "\n".join(CUSTOM) in out


# --- test ---------------------------------------------------------------------------------------------


def test_test_summarises_each_file_and_totals(mixed, capsys):
    code, out, _ = _run(capsys, "test")
    assert code == 1
    lines = out.splitlines()
    assert lines[0] == "parts/bad.py  FAILED — 1 error (user-code-error), 0 checks passed"
    assert any("user-code-error" in line and line.startswith("  ") for line in lines)
    assert "parts/good.py  ok — 0 checks passed at fast" in lines
    assert "parts/helper.py  skipped (no part)" in lines
    assert lines[-1] == "FAILED — 1 of 2 parts failed, 1 skipped"


def test_test_passes_when_every_part_does(mixed, capsys):
    (mixed / "parts" / "bad.py").unlink()
    code, out, _ = _run(capsys, "test", str(mixed))
    assert code == 0
    assert out.splitlines()[-1] == "ok — 1 part passed at fast, 1 skipped"


def test_test_json(mixed, capsys):
    code, reply = _json(capsys, "test")
    assert code == 1
    assert reply["schema"] == 1 and reply["ok"] is False
    assert [p["target"] for p in reply["parts"]] == ["parts/bad.py", "parts/good.py"]
    assert reply["skipped"] == ["parts/helper.py"]


def test_test_reports_an_ambiguous_file(mixed, capsys):
    (mixed / "parts" / "two.py").write_text(GOOD + BAD.replace("from aicad import Box, Part, mm\n", ""))
    code, out, _ = _run(capsys, "test")
    assert code == 1
    assert any(line.startswith("parts/two.py  FAILED") for line in out.splitlines())
    assert "ambiguous-part" in out


def test_test_skips_a_helper_module_marked_none(mixed, capsys):
    (mixed / "parts" / "bad.py").unlink()
    (mixed / "parts" / "two.py").write_text(GOOD + BAD.replace("from aicad import Box, Part, mm\n", "")
                                            + "\n__main_part__ = None\n")
    code, out, _ = _run(capsys, "test")
    assert code == 0 and "parts/two.py  skipped (no part)" in out.splitlines(), out


def test_test_determinism(mixed, capsys):
    (mixed / "parts" / "bad.py").unlink()
    code, reply = _json(capsys, "test", "--determinism")
    assert code == 0
    assert reply["parts"][0]["determinism"] == []
    code, out, _ = _run(capsys, "test", "--determinism")
    assert "parts/good.py  ok — 0 checks passed at fast, deterministic" in out.splitlines()


def test_test_without_parts_exits_1(tmp_path, capsys):
    code, out, _ = _run(capsys, "test", str(tmp_path))
    assert code == 1 and out.startswith("error: bad-target: ")


def test_test_nonexistent_dir_names_it_not_the_enclosing_project(enclosure, capsys):
    """A typo'd DIR must not silently fall back to the enclosing project
    (`find_root` walking up from a nonexistent path)."""
    missing = enclosure / "nope"
    code, out, _ = _run(capsys, "test", str(missing))
    assert code == 1
    assert out.startswith("error: bad-target: ") and str(missing) in out


def test_test_dir_that_is_a_file_names_it(enclosure, capsys):
    a_file = enclosure / "project.toml"
    code, out, _ = _run(capsys, "test", str(a_file))
    assert code == 1
    assert out.startswith("error: bad-target: ") and str(a_file) in out


# --- mcp ----------------------------------------------------------------------------------------------


def test_mcp_serve_without_the_extra_says_how_to_install_it(capsys, monkeypatch):
    monkeypatch.setitem(sys.modules, "mcp", None)  # `import mcp` raises ImportError
    code, out, err = _run(capsys, "mcp", "serve", "--stdio")
    assert code == 2
    assert out == ""
    assert "uv add 'aicad[mcp]'" in err


def test_mcp_serve_runs_the_server(capsys, monkeypatch):
    import types

    called = []
    monkeypatch.setitem(sys.modules, "mcp", types.ModuleType("mcp"))
    server = types.ModuleType("aicad.mcp_server")
    server.serve_stdio = lambda: called.append(True)
    monkeypatch.setitem(sys.modules, "aicad.mcp_server", server)
    code, _, _ = _run(capsys, "mcp", "serve", "--stdio")
    assert code == 0 and called == [True]


def test_a_target_above_the_root_and_a_missing_one(enclosure, capsys, monkeypatch):
    monkeypatch.chdir(enclosure.parent)
    code, out, _ = _run(capsys, "build", "enclosure/parts/enclosure.py")
    assert code == 0, out
    monkeypatch.chdir(enclosure / "parts")
    code, out, _ = _run(capsys, "build", "nope.py")
    assert code == 1 and "  parts/nope.py  error  bad-target" in out


def test_a_string_prints_as_one_line(capsys):
    from aicad.cli import _print

    _print("serving at http://127.0.0.1:8765/")
    _print(["one", "two"])
    assert capsys.readouterr().out == "serving at http://127.0.0.1:8765/\none\ntwo\n"


def test_a_section_reads_with_a_colon_or_an_equals_sign():
    from aicad.cli import parse_section

    assert parse_section("yz=0") == parse_section("yz:0") == {"plane": "yz", "offset": 0.0}
    assert parse_section("xz=1.5mm") == {"plane": "xz", "offset": 1.5}
    with pytest.raises(argparse.ArgumentTypeError, match=r"the plane xy, yz or xz \(e.g. xz or xz:5mm\), got 'zz:1'"):
        parse_section("zz:1")


@pytest.mark.parametrize("given", [["--part", "lid"], ["--part=lid"]])
def test_build_says_what_does_the_work_of_part(capsys, given):
    assert main(["build", "parts/enclosure.py", *given]) == 2
    err = capsys.readouterr().err
    assert "parts/file.py:ClassName" in err and "--on PATH" in err
