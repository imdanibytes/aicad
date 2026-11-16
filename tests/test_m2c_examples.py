"""The examples, the README and its topic guides (docs/guide/) in M2 spellings
(M2c Task 6): `examples/` holds
the wall bracket, the enclosure, the bookshelf, the revolved knob and (G1
Task 7) the planetary gearbox, and
none of them, nor any building block of the README, of docs/guide/ or of a guide, reports a
`deprecated` diagnostic (M2c success criterion 2). Every project is copied to
`tmp_path` first, so no build cache lands in the repo. The 1d examples are
frozen under `tests/fixtures/projects/examples_1d/` (`test_examples.py`)."""
import contextlib
import io
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from aicad import build_file, guides
from aicad.cli import main
from aicad.determinism import check_determinism
from aicad.guides import code_blocks, project_blocks
from aicad.kernel.measure_expr import measure
from aicad.replies import skills_lines

REPO = Path(__file__).parent.parent
EXAMPLES = REPO / "examples"
README = REPO / "README.md"
GUIDE = REPO / "docs" / "guide"  # the README's topics, a file each
DOCS = [README, *sorted(GUIDE.glob("*.md"))]
QUIET = REPO / "tools" / "quiet.py"
PROJECTS = ["enclosure", "bookshelf", "knob", "gearbox", "slide", "stage",  # D1 Task 9: the stage
            "plotter_axis",  # G2b Task 11: the plotter axis
            "plotter",  # A1 Task 10: the plotter
            "router"]  # R1 Task 11: the router
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")


@pytest.fixture(autouse=True)
def package_guides(monkeypatch):
    """The package's own guides only, whatever the environment or an add-on
    adds: `AICAD_GUIDE_DIRS_ONLY=1` with `AICAD_GUIDE_DIRS` naming the package
    directory (the environment reaches the script runs' subprocesses too)."""
    monkeypatch.setenv(guides.ENV, str(guides.PACKAGE_DIR))
    monkeypatch.setenv(guides.ENV_ONLY, "1")


def _cli(*argv) -> tuple[int, str]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = main([str(a) for a in argv])
    return code, out.getvalue()


def _copy(name: str, tmp: Path) -> Path:
    return Path(shutil.copytree(EXAMPLES / name, tmp / name, ignore=IGNORE))


def _bracket(tmp: Path) -> Path:
    shutil.copy(EXAMPLES / "wall_bracket.py", tmp / "wall_bracket.py")
    return tmp / "wall_bracket.py"


def _clean(reply: dict, where: str) -> None:
    assert reply["ok"] is True, (where, reply["diagnostics"])
    assert not [d for d in reply["diagnostics"] if d["level"] == "error"], where
    assert not [d for d in reply["diagnostics"] if d["code"] == "deprecated"], where
    assert all(c["status"] == "pass" for c in reply["checks"]), (where, reply["checks"])


def _readme() -> str:
    return README.read_text(encoding="utf-8")


def _guide(name: str) -> str:
    return (GUIDE / name).read_text(encoding="utf-8")


def _where(path: Path) -> str:
    return str(path.relative_to(REPO))


# --- what examples/ holds ---------------------------------------------------------------------------


def test_the_examples_are_exactly_these():
    tracked = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard", "examples"], cwd=REPO,
                             capture_output=True, text=True, check=True)  # what a commit would hold
    tops = {Path(p).parts[1] for p in tracked.stdout.split()}
    assert tops == {"wall_bracket.py", "monitor_stand.py",  # step-by-step spec §2 E: written as steps
                    "enclosure", "bookshelf", "knob", "gearbox",  # G1 Task 7: the gearbox
                    "slide",  # G2a Task 10: the slide
                    "stage",  # D1 Task 9: the stage
                    "plotter_axis",  # G2b Task 11: the plotter axis
                    "plotter",  # A1 Task 10: the plotter
                    "router",  # R1 Task 11: the router
                    "htmcnc",  # R3 Task 9: tip_ok's validation (built and checked by tests/test_r3_htmcnc.py)
                    "machine_scale",  # M6c Task 1: the scale fixture (tests/test_m6c_fixture.py, tests/budgets)
                    "vise",  # the cast-iron vise: the casting process (tests/test_vise.py)
                    "tire",  # the car tire: the moulding process and layups (tests/test_tire.py)
                    "mouse",  # the freeform mouse: spline-loft shells and smooth() (tests/test_mouse.py)
                    "bike",  # the welded bicycle: the weld kit and tube stock (tests/test_bike.py)
                    "drill",  # the drill housing: G2 rims, until=, lettering (tests/test_drill.py)
                    "pc_case",  # the PC case: sheet metal, flanges, flat patterns, louvres (tests/test_pc_case.py)
                    "lego",  # the LEGO house: hundreds of small bought parts (tests/test_lego.py)
                    "reducer",  # the helical reducer: gear rating, bearing lives and keys (tests/test_reducer.py)
                    "gripper",  # the flexure gripper: the flex kit, a compliant mechanism (tests/test_gripper.py)
                    "shed",  # the garden shed: timber stock and the framing kit (tests/test_shed.py)
                    "table",  # the dining table: solid wood, grain, movement, mortise and tenons (tests/test_table.py)
                    "chair",  # the folding chair: planar linkages, their statics, animation (tests/test_chair.py)
                    "valve",  # the hose regulator: sealed passages, O-ring glands, springs (tests/test_valve.py)
                    "copv",  # the breathing-air cylinder: the composite kit, wound plies (tests/test_copv.py)
                    "junction_box",  # the junction box: mould tooling, its mould cut (tests/test_junction_box.py)
                    "organic",  # the vase, propeller and controller: skins, formulas, blobs (tests/test_organic.py)
                    "bridge",  # the truss footbridge: scale, hundreds of welded tubes and nailed boards (tests/test_bridge.py)
                    "capsule",  # the crew capsule: shells, seals, COPVs, flight sums from the model (tests/test_capsule.py)
                    "radar",  # the radar head: the rf kit's antennas, beams and detuning (tests/rf/test_rf_radar.py)
                    "cabinet",  # the cabinet kit's worked example: doors, entries, vents (tests/cabinet/test_example.py)
                    "chain"}  # the design chain probe: a script over other examples, not a project (tests/test_supply.py)
    for name in [*PROJECTS, "htmcnc", "machine_scale", "vise", "tire", "mouse", "bike", "drill", "pc_case", "lego",
                 "reducer", "gripper", "shed", "table", "chair", "valve", "copv",
                 "organic", "junction_box", "bridge", "capsule", "radar", "cabinet"]:
        assert (EXAMPLES / name / "project.toml").is_file() and (EXAMPLES / name / ".gitignore").is_file()
        assert (EXAMPLES / name / ".gitignore").read_text() == "out/\n.aicad/\n"
    files = [Path(p) for p in tracked.stdout.split()]
    # R3: HTMCNC's assumptions (frozen before its first result) and its sensitivity record are its own Markdown
    assert all(p.suffix in {".py", ".toml"} or p.name == ".gitignore"
               or p.parts[:2] == ("examples", "htmcnc") and p.name in {"ASSUMPTIONS.md", "SENSITIVITY.md"}
               or p.parts[:2] == ("examples", "chain") and p.name == "supply.lock.json"  # the chain's recorded offers
               for p in files), files


# --- no deprecated warning anywhere (criterion 2) ---------------------------------------------------------


@pytest.mark.parametrize("name", PROJECTS)
def test_each_project_tests_clean(tmp_path, name):
    root = _copy(name, tmp_path)
    code, out = _cli("test", root, "--json")
    reply = json.loads(out)
    assert code == 0 and reply["ok"] is True, out
    assert reply["parts"]
    for part in reply["parts"]:
        _clean(part["result"], f"{name}: {part['target']}")


def test_the_wall_bracket_builds_clean(tmp_path):
    code, out = _cli("build", _bracket(tmp_path), "--json")
    reply = json.loads(out)
    assert code == 0, out
    _clean(reply, "wall_bracket.py")
    assert [c["name"] for c in reply["checks"]] == [  # M2d Task 5 (sanctioned edit 8): the bracket on its side
        "min_wall", "the arm is 2/3 to 3/4 of the shelf's depth (typical)",
        "the brace meets the arm at half its length or more from the wall (typical)",
        "the top wall screw is within 15mm of the arm's top (typical)", "the screw heads clear the gusset web"]


def _build_blocks(markdown: str, where: str, tmp: Path) -> list[dict]:
    replies = []
    for i, (block, project) in enumerate(project_blocks(markdown, path=where)):
        root = tmp / f"block_{i}"
        (root / "parts").mkdir(parents=True)
        if project is not None:
            (root / "project.toml").write_text(project)
        (root / "parts" / "block.py").write_text(block.code)
        code, out = _cli("build", "parts/block.py", "--root", root, "--json")
        reply = json.loads(out)
        _clean(reply, f"{where} block at line {block.line}")
        assert code == 0, (where, block.line)
        replies.append(reply)
    return replies


# the kinds of block a doc must hold: the README's part and assembly (the kit), and the guides' own
KINDS = {"README.md": {"part", "assembly"}, "parts.md": {"part"}, "assemblies.md": {"assembly"},
         "materials.md": {"assembly"}}


@pytest.mark.parametrize("path", DOCS, ids=_where)
def test_every_doc_block_builds_clean(tmp_path, path):
    replies = _build_blocks(path.read_text(encoding="utf-8"), _where(path), tmp_path)
    assert KINDS.get(path.name, set()) <= {r["tree"]["kind"] for r in replies}, path.name


def test_the_readmes_examples_are_the_guides():
    """The README's part and assembly are the parts and materials guides' own, block for block (with the
    project.toml before each), so the guide that explains one shows it as the README does."""
    for marker, guide in (("class Bracket(Part)", "parts.md"), ("class Kit(Assembly)", "materials.md")):
        [shown] = [(b.code, p) for b, p in project_blocks(_readme()) if marker in b.code]
        [explained] = [(b.code, p) for b, p in project_blocks(_guide(guide)) if marker in b.code]
        assert shown == explained, guide


def test_the_readme_foot_is_a_rounded_ruled_loft(tmp_path):
    """The modelling guide's stepped foot: a keyed ruled loft of rounded `Sketch.path`
    sections, its bottom the area it states (a 35.6mm square, 0.8mm corners)."""
    text = _guide("modelling.md")
    [(block, project)] = [(b, p) for b, p in project_blocks(text) if "class Foot(Part)" in b.code]
    (tmp_path / "parts").mkdir()
    (tmp_path / "project.toml").write_text(project)
    (tmp_path / "parts" / "foot.py").write_text(block.code)
    result = build_file("parts/foot.py", root=tmp_path)
    assert result.ok, str(result)
    _clean(result.to_dict(), "modelling guide foot")
    area = _value(result, "foot.foot.start")["value"]["area"]
    assert area["value"] == pytest.approx(35.6 ** 2 - (4 - math.pi) * 0.8 ** 2, abs=0.01)
    assert "1266.81mm²" in text
    assert _value(result, "foot.foot.side[fillet[0]]")["value"]["count"] == 3  # keyed: one face per ruled step
    lo, hi = _box(result, "bbox(foot)")
    assert hi[0] - lo[0] == pytest.approx(41.5, abs=1e-6) and hi[2] == pytest.approx(6.75, abs=1e-6)


def test_every_doc_fragment_compiles():
    for path in DOCS:
        for block in code_blocks(path.read_text(encoding="utf-8"), path=_where(path)):
            if block.lang == "python" and block.info == "fragment":
                compile(block.code, f"{_where(path)}:{block.line}", "exec")


@pytest.mark.parametrize("name", ["fdm-enclosures", "woodwork-casework"])
def test_every_guide_block_builds_clean(tmp_path, name):
    path = guides.PACKAGE_DIR / f"{name}.md"
    assert _build_blocks(path.read_text(encoding="utf-8"), name, tmp_path)


# --- the wall bracket -------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def bracket(tmp_path_factory):
    path = _bracket(tmp_path_factory.mktemp("bracket"))
    result = build_file(f"{path.name}", root=path.parent)
    assert result.ok, str(result)
    return result


def test_the_wall_bracket_text_points_to_the_fdm_guide(tmp_path):
    code, out = _cli("build", _bracket(tmp_path))
    assert code == 0, out
    lines = out.splitlines()
    block = skills_lines(json.loads(_cli("build", _bracket(tmp_path), "--json")[1])["skills"])  # M2d: the guides line
    assert lines[-1 - len(block):] == ["ok — 5 checks passed", *block]  # M2d Task 5 (sanctioned edit 8)


def _vector(out: dict) -> list[float]:
    assert "error" not in out, out
    return out["value"]


# M2d Task 5 (sanctioned edit 8): the bracket is modelled as it prints, lying on its side: its L in x-y (+y up
# in use), its width along z, the gusset a web on the bed face below the arm.
def test_the_gusset_is_drawn_on_the_bed_plane(bracket):
    assert _vector(measure(bracket, "wall_bracket.gusset.end.normal")) == pytest.approx([0, 0, 1], abs=1e-9)
    assert _vector(measure(bracket, "wall_bracket.gusset.start.normal")) == pytest.approx([0, 0, -1], abs=1e-9)


def test_the_gusset_is_below_the_arm_on_the_bed_face(bracket):
    v = _vector(measure(bracket, "bbox(wall_bracket.gusset)"))
    lo, hi = [q["value"] for q in v["min"]], [q["value"] for q in v["max"]]
    width, height, leg, thick, rib, run, rise = 30, 70, 5, 6, 6, 60, 50
    under = height - thick  # the arm's underside
    assert lo == pytest.approx([leg, under - rise, 0], abs=1e-6)
    assert hi == pytest.approx([leg + run, under, rib], abs=1e-6)
    assert (rib + width) / 2 - 7 / 2 > rib  # the screws (M4 heads 7mm across) sit beside it


SHELF = '''"""A 120mm-deep plank screwed down to the wall bracket's shelf port."""
from aicad import Assembly, Extrude, Part, Sketch, joint, mm, no_interference
from wall_bracket import WallBracket


class Plank(Part):
    process = "none"
    material = "pine"

    def build(self):
        self.body = Extrude(Sketch.rect(120 * mm, 200 * mm), 18 * mm)
        self.port("underside", self.body.start)


class Shelf(Assembly):
    def build(self):
        self.bracket = WallBracket()
        self.plank = Plank()
        # slid 15mm along the arm's u (-x, toward the wall): the plank's back edge is flush with the wall face
        joint(self.bracket.shelf, self.plank.underside, offset=(-15 * mm, 0 * mm, 0 * mm))

    def checks(self):
        yield no_interference(self.plank, self.bracket)


__main_part__ = Shelf
'''


def test_a_shelf_on_the_bracket_clears_its_gusset(tmp_path):
    """The shelf port is the arm's top face, the gusset below the arm: a
    plank jointed there does not run into the gusset (M2d Task 5, sanctioned
    edit 8: the bracket lies on its side, +y up in use)."""
    _bracket(tmp_path)
    (tmp_path / "shelf.py").write_text(SHELF)
    result = build_file("shelf.py", root=tmp_path)
    assert result.ok, str(result)
    reply = result.to_dict()
    _clean(reply, "shelf.py")
    [check] = [c for c in reply["checks"] if c["name"] == "no_interference(plank, bracket)"]
    assert check["status"] == "pass", check
    lo, hi = _box(result, "bbox(shelf.plank)")
    assert lo[1] == pytest.approx(70, abs=1e-6) and hi[1] == pytest.approx(88, abs=1e-6)  # on the arm's top
    assert lo[0] == pytest.approx(0, abs=1e-6)  # the plank's back edge is flush with the wall face


def test_the_wall_bracket_runs_as_a_script(tmp_path):
    path = _bracket(tmp_path)
    run = subprocess.run([sys.executable, str(QUIET), path.name], cwd=tmp_path, capture_output=True, text=True,
                         timeout=300)
    assert run.returncode == 0, run.stderr
    *notes, last = run.stdout.strip().splitlines()
    assert last == "ok — 5 checks passed"  # M2d Task 5 (sanctioned edit 8)
    assert notes == []  # nothing allowed: on its side, every hole is a small round one in an upright wall


def test_the_wall_bracket_is_deterministic(tmp_path):
    path = _bracket(tmp_path)
    assert check_determinism(path.name, root=tmp_path) == []


# --- the knob ---------------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def knob_root(tmp_path_factory):
    return _copy("knob", tmp_path_factory.mktemp("knob"))


@pytest.fixture(scope="module")
def knob(knob_root):
    result = build_file("parts/knob.py", root=knob_root)
    assert result.ok, str(result)
    return result


def _value(result, expr) -> dict:
    out = measure(result, expr)
    assert "error" not in out, out
    return out


def _box(result, expr) -> tuple[list[float], list[float]]:
    v = _value(result, expr)["value"]
    return [q["value"] for q in v["min"]], [q["value"] for q in v["max"]]


def test_the_knob_builds_ok(tmp_path):
    root = _copy("knob", tmp_path)
    code, out = _cli("build", "parts/knob.py", "--root", root, "--json")
    reply = json.loads(out)
    assert code == 0, out
    _clean(reply, "knob")
    assert reply["guides"] == ["aicad://guides/fdm-enclosures"]
    assert {c["name"] for c in reply["checks"]} == {"min_wall", "the bore stays blind"}


def test_the_knob_is_drawn_on_an_axial_datum(knob_root):
    code, out = _cli("inspect", "parts/knob.py", "knob.axial", "--root", knob_root)
    assert code == 0, out
    assert "datum knob.axial  frame  origin (0, 0, 0)mm  n -y  u +x  v +z" in [s.strip() for s in out.splitlines()]
    source = (knob_root / "parts" / "knob.py").read_text()
    assert 'Datum.axial("+z")' in source and "center=" in source and 'fit(self.shaft, "press")' in source


def test_the_round_is_one_face(knob):
    assert _value(knob, "knob.body.side[round]")["value"]["count"] == 1


def test_the_knob_is_its_radius_and_height(knob):
    radius, height, rib = 15, 16, 1  # each rib stands 1mm proud of the barrel
    lo, hi = _box(knob, "bbox(knob)")
    assert hi[0] - lo[0] == pytest.approx(2 * (radius + rib), abs=1e-6)  # ribs stand at 0 and 180deg
    assert (lo[2], hi[2]) == pytest.approx((0, height), abs=1e-6)
    lo, hi = _box(knob, "bbox(knob.body)")  # the barrel alone
    assert hi[0] - lo[0] == pytest.approx(2 * radius, abs=1e-6)


def test_the_ribs_stop_below_the_round(knob):
    height, top_round = 16, 2
    lo, hi = _box(knob, "bbox(knob.ribs[0])")
    assert (lo[2], hi[2]) == pytest.approx((0, height - top_round), abs=1e-6)


def test_the_bore_is_a_press_fit_d(knob, knob_root):
    import tomllib

    press = tomllib.loads((knob_root / "project.toml").read_text())["fits"]["press"]
    want = 6 + float(press.removesuffix("mm"))  # fit(6mm, "press") under the project's [fits]
    assert want == pytest.approx(5.9)
    d = _value(knob, "knob.bore.side[arc].diameter")["value"]
    assert d["unit"] == "mm" and d["value"] == pytest.approx(want, abs=1e-6)
    flat = _value(knob, "knob.bore.side[flat]")["value"]
    assert flat["count"] == 1 and "normal" in flat  # planar


def test_the_knob_is_deterministic(knob_root):
    assert check_determinism("parts/knob.py", root=knob_root) == []


# --- the enclosure and the bookshelf point to their guides (criterion 1) -----------------------------------


@pytest.mark.parametrize(("name", "uri"), [("bookshelf", "aicad://guides/woodwork-casework"),
                                          ("enclosure", "aicad://guides/fdm-enclosures")])
def test_each_project_points_to_its_guide(tmp_path, name, uri):
    root = _copy(name, tmp_path)
    code, out = _cli("build", f"parts/{name}.py", "--root", root)
    assert code == 0, out
    lines = out.splitlines()
    code, out = _cli("build", f"parts/{name}.py", "--root", root, "--json")
    assert json.loads(out)["guides"] == [uri]
    block = skills_lines(json.loads(out)["skills"])  # M2d: the skills block replaces the guides line
    assert lines[len(lines) - len(block):] == block and lines[-1 - len(block)].startswith("ok — ")


def test_the_projects_docstrings_point_to_their_guides():
    assert "woodwork-casework" in (EXAMPLES / "bookshelf" / "parts" / "bookshelf.py").read_text()
    for name in ("enclosure", "pcb"):
        assert "fdm-enclosures" in (EXAMPLES / "enclosure" / "parts" / f"{name}.py").read_text()
    assert "fdm-enclosures" in (EXAMPLES / "knob" / "parts" / "knob.py").read_text()
    assert "aicad help frames" in (EXAMPLES / "knob" / "parts" / "knob.py").read_text()


# --- the README and its guides ----------------------------------------------------------------------------


def test_the_readme_and_its_guides_speak_m2():
    texts = [path.read_text(encoding="utf-8") for path in DOCS]
    text = "\n".join(texts)
    for needle in ("class Kit(Assembly)", "joint(", "gap(", "fit(", "Datum.axial", "aicad guide", "aicad help frames",
                   "aicad://guides", "aicad://guides/<name>", "aicad://reference/features",
                   "aicad://reference/frames", "review-structure", "aicad guide woodwork-casework"):
        assert needle in text, needle
    for banned in ("mate(", "mated", "class Kit(Part)"):  # whole words (G2a Task 10: threads_mate( is not mate()
        for path, one in zip(DOCS, texts):
            assert re.search(r"(?<!\w)" + re.escape(banned), one) is None, (banned, path.name)


def test_the_readme_lists_the_four_examples_and_their_renders():
    """The README's gallery links each example; the examples guide describes each with its M2c render (its links
    relative to docs/guide/)."""
    text, guide = _readme(), _guide("examples.md")
    for path in ("examples/wall_bracket.py", "examples/enclosure/", "examples/bookshelf/", "examples/knob/"):
        assert f"]({path})" in text, path
        assert f"](../../{path})" in guide, path
    for image in ("wall-bracket-iso.png", "enclosure-iso.png", "bookshelf-iso.png", "knob-iso.png"):
        assert f"](../images/m2c/{image})" in guide, image
        assert (REPO / "docs" / "images" / "m2c" / image).is_file(), image


def _shown_after(text: str, marker: str, starts: str):
    """The first unlabelled block after the block holding `marker` whose text starts with `starts`."""
    blocks = code_blocks(text)
    k = next(i for i, b in enumerate(blocks) if marker in b.code)
    return next(b for b in blocks[k + 1:] if b.lang == "" and b.code.startswith(starts))


def _shown(text: str, marker: str) -> list[tuple[str, list[str]]]:
    """Each `$ aicad ...` command of the console block after `marker`'s, with the lines it shows."""
    out = []
    for line in _shown_after(text, marker, "$ aicad ").code.splitlines():
        if line.startswith("$ "):
            out.append((line[2:], []))
        else:
            out[-1][1].append(line)
    return out


def test_the_kit_output_is_what_the_cli_prints(tmp_path):
    text = _guide("materials.md")
    blocks = project_blocks(text)
    [(block, project)] = [(b, p) for b, p in blocks if "class Kit(Assembly)" in b.code]
    root = tmp_path / "kit"
    (root / "parts").mkdir(parents=True)
    (root / "project.toml").write_text(project)
    (root / "parts" / "kit.py").write_text(block.code)
    shown = _shown(text, "class Kit(Assembly)")
    assert [cmd.split()[1] for cmd, _ in shown] == ["build", "inspect", "measure"]
    for cmd, lines in shown:
        argv = re.findall(r'"[^"]*"|\S+', cmd)[1:]
        code, out = _cli(*[a.strip('"') for a in argv], "--root", root)
        assert out.splitlines() == lines, cmd


@pytest.mark.parametrize("path", [README, GUIDE / "parts.md"], ids=_where)
def test_the_part_output_is_what_the_script_prints(tmp_path, path):
    text = path.read_text(encoding="utf-8")
    [(block, project)] = [(b, p) for b, p in project_blocks(text) if "class Bracket(Part)" in b.code]
    assert project is None  # no project: the part says its own process
    (tmp_path / "bracket.py").write_text(block.code)
    run = subprocess.run([sys.executable, str(QUIET), "bracket.py"], cwd=tmp_path, capture_output=True, text=True,
                         timeout=300)
    assert run.returncode == 0, run.stderr
    shown = _shown_after(text, "class Bracket(Part)", "ok — ")
    assert run.stdout.splitlines() == shown.code.splitlines()
