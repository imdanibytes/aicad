"""The M2a proof projects (spec §3.8, §10 "M2a success criteria"): the M2
enclosure and the M2 bookshelf, written in the M2 vocabulary, one test per
criterion. The projects are copied to `tmp_path` before a CLI build, so no
build cache lands in the repo. M2c promotes them to `examples/`.

The 1d enclosure's compatibility (criterion 3) is in `test_examples.py`,
next to its other tests; determinism (§8.9) in `test_determinism.py`."""
import importlib
import json
import math
import shutil
import sys
from pathlib import Path

import pytest
from hypothesis import settings

from aicad import build, build_file, joint
from aicad.cache import BuildCache
from aicad.cli import main
from aicad.core.graph import Feature
from aicad.kernel.measure_expr import measure
from aicad.profile import find_profile
from aicad.project import load_part_class
from aicad.tree import part_state

PROJECTS = Path(__file__).parent / "fixtures" / "projects"
EXAMPLES = Path(__file__).parent / "fixtures" / "projects" / "examples_m2c"  # M2d Task 5: the M2a-M2c examples, frozen
ENCLOSURE = EXAMPLES / "enclosure"
BOOKSHELF = EXAMPLES / "bookshelf"
TOL = 1e-6


def _copy(project: Path, tmp_path: Path) -> Path:
    return Path(shutil.copytree(project, tmp_path / project.name,
                                ignore=shutil.ignore_patterns("out", ".aicad", "__pycache__")))


def cli_build(capsys, root: Path, target: str, *overrides: str) -> tuple[int, dict]:
    argv = ["build", target, "--root", str(root), "--json"]
    for override in overrides:
        argv += ["-o", override]
    code = main(argv)
    return code, json.loads(capsys.readouterr().out)


def value(result, expr):
    out = measure(result, expr)
    assert "error" not in out, out
    return out["value"]


def mm_of(quantity) -> float:
    assert quantity["unit"] == "mm", quantity
    return quantity["value"]


def features_of(part) -> list[Feature]:
    features, _, _, _ = part_state(part)
    return list(features)


@pytest.fixture(scope="module")
def enclosure():
    result = build_file("parts/enclosure.py", root=ENCLOSURE)
    assert result.ok, str(result)
    return result


@pytest.fixture(scope="module")
def bookshelf():
    result = build_file("parts/bookshelf.py", root=BOOKSHELF)
    assert result.ok, str(result)
    return result


@pytest.fixture(scope="module")
def taller():
    result = build_file("parts/bookshelf.py", root=BOOKSHELF, overrides={"bookshelf.height": "1800mm"})
    assert result.ok, str(result)
    return result


# --- criterion 1: the enclosure, its board jointed by the hole pattern ------------------------------------


def test_the_enclosure_builds_clean_through_the_cli(capsys, tmp_path):
    code, result = cli_build(capsys, _copy(ENCLOSURE, tmp_path), "parts/enclosure.py")
    assert code == 0, result
    # no error, no warning, no `deprecated`; but `load-unstated`: the frozen M2a-M2c enclosure predates loads
    # (M2d), so its board states none where it sits on its standoffs
    assert result["ok"] and [d["code"] for d in result["diagnostics"]] == ["load-unstated"]
    assert {c["name"]: c["status"] for c in result["checks"]} == {
        "fits(pcb, case)": "pass", "no_interference(lid, case)": "pass", "no_interference(lid, pcb)": "pass",
        "min_wall": "pass",
    }


def test_the_enclosure_is_an_assembly_with_no_centre_post(enclosure):
    tree = enclosure.tree
    assert tree["kind"] == "assembly"
    assert [c["path"] for c in tree["children"]] == ["enclosure.pcb", "enclosure.case", "enclosure.lid"]
    part = enclosure.built.part
    paths = [f.path for child in (part.pcb, part.case, part.lid) for f in features_of(child)]
    assert paths and not any("center" in p or "centre" in p for p in paths), paths
    assert "enclosure.case.standoffs" in paths and "enclosure.case.inserts" in paths


def test_the_board_is_jointed_by_its_hole_pattern_at_turn_0(enclosure):
    [board] = [c for c in enclosure.tree["children"] if c["path"] == "enclosure.pcb"]
    assert board["placement"]["by"] == "joint"
    assert board["placement"]["anchor"] == "enclosure.case.board"
    assert board["placement"]["turn"] == {"value": 0.0, "unit": "deg"}
    ports = {p["name"]: p for c in enclosure.tree["children"] for p in c["ports"]}
    assert ports["board"]["kind"] == ports["mount"]["kind"] == "pattern"
    assert ports["board"]["count"] == ports["mount"]["count"] == 4


def test_the_fit_leaves_out_exactly_the_four_standoff_tops(enclosure):
    """The board rests on all four standoff tops (distance 0), and the fit
    with a 2mm margin still passes: each top is left out as a support. The
    nearest face it does count is the inner wall, 3mm from the board."""
    [fit] = [c for c in enclosure.checks if c.name == "fits(pcb, case)"]
    assert fit.passed and fit.measured.value == pytest.approx(3.0, abs=TOL)
    for i in range(4):
        expr = f"distance(enclosure.pcb.board.bottom, enclosure.case.standoffs[{i}].top)"
        assert value(enclosure, expr) == {"value": 0.0, "unit": "mm"}, i
    floor = "enclosure.case.cavity.inner[enclosure.case.body.bottom]"
    assert mm_of(value(enclosure, f"distance(enclosure.pcb.board.bottom, {floor})")) == pytest.approx(6, abs=TOL)
    # the insert bottoms, under the board, still count (and are farther than the wall)
    assert mm_of(value(enclosure, "distance(enclosure.pcb.board.bottom, enclosure.case.inserts[0].bottom)")) > 3


def test_without_turn_the_enclosure_is_an_ambiguous_joint():
    module = sys.modules[load_part_class("parts/enclosure.py", root=ENCLOSURE).__module__]

    class Unturned(module.Enclosure):
        """The project's `Enclosure.build()`, with `turn=` left out."""

        def build(self):
            self.pcb = module.Pcb()
            width = self.pcb.width + 2 * (self.gap + self.wall)
            depth = self.pcb.depth + 2 * (self.gap + self.wall)
            self.case = module.Case(
                width=width, depth=depth, height=self.wall + self.standoff + self.pcb.thickness + self.headroom,
                wall=self.wall, standoff=self.standoff, hole_dx=self.pcb.hole_dx, hole_dy=self.pcb.hole_dy,
            )
            self.lid = module.Lid(width=width, depth=depth, wall=self.wall)
            joint(self.case.board, self.pcb.mount)
            joint(self.case.rim, self.lid.seat)

    result = build(Unturned(), find_profile(ENCLOSURE))  # the project's fr4 material
    assert not result.ok
    [error] = [d for d in result.diagnostics if d.level == "error"]
    assert error.code == "ambiguous-joint"
    assert error.message.endswith("join at turn=0deg or turn=180deg; say which"), error.message


def test_a_case_hole_spacing_alone_is_a_port_mismatch(capsys, tmp_path):
    code, result = cli_build(capsys, _copy(ENCLOSURE, tmp_path), "parts/enclosure.py", "enclosure.case.hole_dx=45mm")
    assert code != 0 and not result["ok"]
    [error] = [d for d in result["diagnostics"] if d["level"] == "error"]
    assert error["code"] == "port-mismatch"
    assert "4 holes 45 x 23mm" in error["message"] and "4 holes 43 x 23mm" in error["message"]


# --- criterion 2: the bookshelf, an assembly of posts, shelves on levels and a plywood back ---------------


def test_the_bookshelf_builds_with_no_diagnostics(capsys, tmp_path):
    code, result = cli_build(capsys, _copy(BOOKSHELF, tmp_path), "parts/bookshelf.py")
    assert code == 0, result
    assert result["ok"] and result["diagnostics"] == []
    assert {c["name"]: c["status"] for c in result["checks"]} == {
        "a shelf gap takes a 300mm book": "pass", "no_interference(back, posts)": "pass"}


def test_the_bookshelf_is_an_assembly_of_posts_shelves_and_a_plywood_back(bookshelf):
    tree = bookshelf.tree
    assert tree["kind"] == "assembly"
    children = [c["path"].removeprefix("bookshelf.") for c in tree["children"]]
    assert children == [f"posts[{i}]" for i in range(4)] + ["bottom"] + [f"shelves[{i}]" for i in range(4)] + [
        "back"]
    part = bookshelf.built.part
    assert {type(p).__name__ for p in part.posts.instances} == {"Post"}
    assert [type(p).__name__ for p in [part.bottom, *part.shelves.instances]] == ["Shelf"] * 5
    assert part.back.material == "plywood" and part.posts[0].material == part.bottom.material == "pine"
    # continuous posts: one Extrude each, floor to top
    for i in range(4):
        box = value(bookshelf, f"bookshelf.posts[{i}].bbox")
        assert [mm_of(q) for q in box["size"]] == pytest.approx([40, 40, 1600], abs=TOL)
        assert mm_of(box["min"][2]) == pytest.approx(0, abs=TOL)


def test_the_shelves_sit_on_their_levels_and_the_back_on_its_offset(bookshelf):
    _shelves_on_levels(bookshelf, height=1600)


def _undersides(height: float, foot=150.0, board=18.0, n=5) -> list[float]:
    gap = (height - foot - n * board) / (n - 1)
    return [foot + i * (gap + board) for i in range(n)]


def _shelves_on_levels(result, height: float):
    levels = [mm_of(value(result, f"bookshelf.levels[{i}].center")[2]) for i in range(5)]
    assert levels == pytest.approx(_undersides(height), abs=TOL)
    shelves = ["bookshelf.bottom"] + [f"bookshelf.shelves[{i}]" for i in range(4)]
    for level, shelf in zip(levels, shelves):
        assert mm_of(value(result, f"{shelf}.bbox")["min"][2]) == pytest.approx(level, abs=TOL), shelf
    back = value(result, "bbox(bookshelf.back)")
    assert [mm_of(q) for q in back["min"]] == pytest.approx([-400, 150, 150], abs=TOL)  # behind the posts
    assert [mm_of(q) for q in back["max"]] == pytest.approx([400, 156, height], abs=TOL)  # up to the top
    for i in range(4):
        assert mm_of(value(result, f"bookshelf.posts[{i}].bbox")["max"][2]) == pytest.approx(height, abs=TOL)
    return levels


def test_height_alone_moves_every_level_and_the_back_panel(bookshelf, taller):
    """`bookshelf.height=1800mm` and no other edit: every level above the
    bottom one moves (the bottom one is `foot` above the floor, which does
    not change), every shelf stays on its level, and the back panel and the
    posts reach the new top."""
    before = _shelves_on_levels(bookshelf, height=1600)
    after = _shelves_on_levels(taller, height=1800)
    assert after[0] == before[0] == pytest.approx(150)
    assert all(a > b + 1 for a, b in zip(after[1:], before[1:]))


def test_mass_comes_from_pine_and_plywood(taller):
    """Four posts and five shelves (less the cord hole) of pine at
    0.55g/cm³, and the back of plywood at 0.60g/cm³."""
    height, foot = 1800, 150
    t = math.tan(math.radians(2))  # each post tapers 2deg over the foot on its two inner faces
    posts = 4 * (40 * 40 * height - (40 * foot ** 2 * t - foot ** 3 * t ** 2 / 3))
    shelves = 5 * 720 * 300 * 18 - math.pi * 17.5 ** 2 * 18
    back = 800 * (height - foot) * 6
    expected = (posts + shelves) / 1000 * 0.55 + back / 1000 * 0.60
    mass = value(taller, "mass(bookshelf)")
    assert mass["unit"] == "g" and mass["value"] == pytest.approx(expected, rel=1e-6)
    assert value(taller, "bookshelf.back.mass")["value"] == pytest.approx(back / 1000 * 0.60, rel=1e-6)


# --- the cache ---------------------------------------------------------------------------------------------


def test_the_enclosures_second_build_is_all_hits():
    cache = BuildCache(None)
    first = build_file("parts/enclosure.py", root=ENCLOSURE, cache=cache)
    assert first.ok and first.cache["misses"] and not first.cache["hits"], first.cache
    second = build_file("parts/enclosure.py", root=ENCLOSURE, cache=cache)
    assert second.ok and second.cache["misses"] == []
    assert sorted(second.cache["hits"]) == sorted(first.cache["misses"])


def test_the_bookshelfs_posts_after_the_first_are_hits_in_its_first_build():
    """One miss per distinct part: the assembly, the first post, the shelf
    with the cord hole, the first plain shelf and the back; the other posts
    and plain shelves share their key and hit in the same build."""
    result = build_file("parts/bookshelf.py", root=BOOKSHELF, cache=BuildCache(None))
    assert result.ok
    assert result.cache["misses"] == ["bookshelf", "bookshelf.posts[0]", "bookshelf.bottom", "bookshelf.shelves[0]",
                                      "bookshelf.back"]
    assert result.cache["hits"] == [f"bookshelf.posts[{i}]" for i in (1, 2, 3)] + [
        f"bookshelf.shelves[{i}]" for i in (1, 2, 3)]


# --- criterion 8: the fuzz pool includes the M2a kinds (§8.8) ----------------------------------------------


def test_the_fuzz_op_pool_includes_the_prism_and_the_pocket():
    from tests.kernel.test_fuzz_ops import op_choice

    assert {"prism", "pocket"} <= set(op_choice.elements)


@pytest.mark.parametrize("module", [
    "tests.kernel.test_fuzz_datums", "tests.kernel.test_fuzz_patterns", "tests.kernel.test_fuzz_joints",
    "tests.kernel.test_fuzz_pattern_joints", "tests.kernel.test_fuzz_ops", "tests.kernel.test_aliases",
    "tests.kernel.test_selectors",
])
def test_each_m2a_fuzz_module_runs_hypothesis_in_the_ci_profile(module):
    loaded = importlib.import_module(module)
    given = [name for name, f in vars(loaded).items()
             if name.startswith("test_") and getattr(f, "is_hypothesis_test", False)]
    assert given, f"{module} has no Hypothesis test"
    assert settings.get_profile("ci") == settings.default  # the suite's loaded profile
    assert settings.default.derandomize
