"""The M2b bookshelf (spec §3.8, §10 "M2b success criteria" 2): four
continuous posts, each an `Extrude` split at the knee (the bottom shelf's
underside, `foot` above the floor) whose +u and +v faces are drafted below
it, so each post narrows into its foot on its two inner faces. The
assembly turns each post so those faces face the middle; the tests check
the taper in world coordinates, per post, under its turn (the M2a lesson:
a frame computed from world axes would taper posts[1..3] on the wrong
faces). Every expected number is written here or computed from closed
forms (a post's volume less two wedges plus their shared corner pyramid).

The projects are copied to `tmp_path` before a CLI build, so no build cache
lands in the repo."""
import json
import math
import random
import shutil
from pathlib import Path

import pytest

from aicad import build, build_file, deg, mm
from aicad.cache import BuildCache
from aicad.cli import main
from aicad.determinism import check_determinism
from aicad.kernel.fingerprint import describe
from aicad.kernel.measure_expr import measure
from aicad.profile import find_profile
from aicad.project import load_part_class

BOOKSHELF = Path(__file__).parent / "fixtures" / "projects" / "examples_m2c" / "bookshelf"  # M2d Task 5: frozen
TARGET = "parts/bookshelf.py"
TOL = 1e-6
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"

SECTION, HEIGHT, FOOT, TAPER = 40.0, 1600.0, 150.0, 2.0
PINE, PLYWOOD = 0.55, 0.60  # g/cm³
# each post's outer corner, and the direction from it toward the middle
CORNERS = [((-400, -150), (1, 1)), ((400, -150), (-1, 1)), ((400, 150), (-1, -1)), ((-400, 150), (1, -1))]
# every reference of a post and its face count, under any foot and taper
COUNTS = {"stock.start": 1, "stock.end": 1, "stock.side[+u]": 2, "stock.side[+v]": 2, "stock.side[-u]": 1,
          "stock.side[-v]": 1, "split.below": 2, "split.above": 2, "draft.faces": 2}


def value(result, expr):
    out = measure(result, expr)
    assert "error" not in out, (expr, out)
    return out["value"]


def mm_of(quantity) -> float:
    assert quantity["unit"] == "mm", quantity
    return quantity["value"]


def post_volume(foot: float, taper_deg: float, section=SECTION, height=HEIGHT) -> float:
    """A square post less the two wedges its drafted faces cut off below the
    knee, plus the corner pyramid both wedges took: `s²h − (s·f²·t − f³·t²/3)`."""
    t = math.tan(math.radians(taper_deg))
    return section ** 2 * height - (section * foot ** 2 * t - foot ** 3 * t ** 2 / 3)


def footprint(i: int, foot: float, taper_deg: float) -> tuple[list[float], list[float]]:
    """The world x and y spans of posts[i]'s floor face: the square of side
    `section − foot·tan(taper)` in the post's own corner."""
    side = SECTION - foot * math.tan(math.radians(taper_deg))
    (cx, cy), (sx, sy) = CORNERS[i]
    xs, ys = sorted([cx, cx + sx * side]), sorted([cy, cy + sy * side])
    return xs, ys


def assert_footprint(result, prefix: str, i: int, foot: float, taper_deg: float):
    box = value(result, f"bbox({prefix}stock.start)")
    xs, ys = footprint(i, foot, taper_deg)
    assert [mm_of(box["min"][0]), mm_of(box["max"][0])] == pytest.approx(xs, abs=TOL), (prefix, box)
    assert [mm_of(box["min"][1]), mm_of(box["max"][1])] == pytest.approx(ys, abs=TOL), (prefix, box)
    assert [mm_of(box["min"][2]), mm_of(box["max"][2])] == pytest.approx([0, 0], abs=TOL), (prefix, box)


def assert_counts(result, prefix: str):
    for ref, count in COUNTS.items():
        assert value(result, f"{prefix}{ref}.count") == count, (prefix, ref)


@pytest.fixture(scope="module")
def bookshelf():
    result = build_file(TARGET, root=BOOKSHELF)
    assert result.ok, str(result)
    return result


@pytest.fixture(scope="module")
def post_class():
    return load_part_class(f"{TARGET}:Post", root=BOOKSHELF)


# --- the build ---------------------------------------------------------------------------------------------


def test_the_tapered_bookshelf_builds_clean_through_the_cli(capsys, tmp_path):
    root = Path(shutil.copytree(BOOKSHELF, tmp_path / "bookshelf", ignore=shutil.ignore_patterns("out", ".aicad")))
    code = main(["build", TARGET, "--root", str(root), "--json"])
    result = json.loads(capsys.readouterr().out)
    assert code == 0, result
    assert result["ok"] and result["diagnostics"] == []
    assert {c["name"]: c["status"] for c in result["checks"]} == {
        "a shelf gap takes a 300mm book": "pass", "no_interference(back, posts)": "pass"}


def test_each_post_is_an_extrude_split_and_drafted(bookshelf):
    for i in range(4):
        post = bookshelf.built.part.posts[i]
        assert (post.foot.value, post.taper.value) == (FOOT, TAPER)
        assert value(bookshelf, f"bookshelf.posts[{i}].split.below.count") == 2
        assert value(bookshelf, f"bookshelf.posts[{i}].draft.faces.count") == 2
        assert_counts(bookshelf, f"bookshelf.posts[{i}].")


# --- the taper faces the middle, under each post's turn -----------------------------------------------------


@pytest.mark.parametrize("i", range(4))
def test_each_foot_narrows_toward_the_middle_in_its_own_corner(bookshelf, i):
    """The floor face is the 34.76188mm square in the post's own corner of
    the bookshelf: its outer faces stay on the bookshelf's outline, its
    inner faces are 150·tan 2° = 5.23812mm in (the numbers written out)."""
    written = [
        ([-400, -365.23812], [-150, -115.23812]),
        ([365.23812, 400], [-150, -115.23812]),
        ([365.23812, 400], [115.23812, 150]),
        ([-400, -365.23812], [115.23812, 150]),
    ][i]
    xs, ys = footprint(i, FOOT, TAPER)
    assert xs + ys == pytest.approx(written[0] + written[1], abs=1e-5)  # the closed form agrees with the numbers
    box = value(bookshelf, f"bbox(bookshelf.posts[{i}].stock.start)")
    assert [mm_of(box["min"][0]), mm_of(box["max"][0])] == pytest.approx(written[0], abs=1e-5)
    assert [mm_of(box["min"][1]), mm_of(box["max"][1])] == pytest.approx(written[1], abs=1e-5)
    assert_footprint(bookshelf, f"bookshelf.posts[{i}].", i, FOOT, TAPER)  # and to 1e-6mm by the closed form


@pytest.mark.parametrize("i", range(4))
def test_each_post_keeps_its_40_by_40_by_1600_bounds_at_its_corner(bookshelf, i):
    box = value(bookshelf, f"bookshelf.posts[{i}].bbox")
    assert [mm_of(q) for q in box["size"]] == pytest.approx([40, 40, 1600], abs=TOL)
    (cx, cy), (sx, sy) = CORNERS[i]
    lo, hi = [mm_of(q) for q in box["min"]], [mm_of(q) for q in box["max"]]
    assert (lo[0] if sx > 0 else hi[0]) == pytest.approx(cx, abs=TOL)
    assert (lo[1] if sy > 0 else hi[1]) == pytest.approx(cy, abs=TOL)
    assert (lo[2], hi[2]) == pytest.approx((0, 1600), abs=TOL)


@pytest.mark.parametrize("i", range(4))
def test_the_knee_bends_each_inner_face_by_the_taper(bookshelf, i):
    for key in ("+u", "+v"):
        p = f"bookshelf.posts[{i}]"
        expr = f"angle({p}.split.below[{p}.stock.side[{key}]], {p}.split.above[{p}.stock.side[{key}]])"
        angle = value(bookshelf, expr)
        assert angle["unit"] == "deg" and angle["value"] == pytest.approx(TAPER, abs=1e-9), (i, key)


@pytest.mark.parametrize("i", range(4))
def test_each_posts_outer_faces_stay_plumb_on_the_outline(bookshelf, i):
    """The draft tilts only the inner faces: each post's two outer faces
    stand square to its top, full height, and in world terms lie flat on
    the bookshelf's outline, one at the corner's x and one at its y."""
    p = f"bookshelf.posts[{i}]"
    planes = set()
    for key in ("-u", "-v"):
        angle = value(bookshelf, f"angle({p}.stock.side[{key}], {p}.stock.end)")
        assert angle["unit"] == "deg" and angle["value"] == pytest.approx(90, abs=1e-9), (i, key)
        box = value(bookshelf, f"bbox({p}.stock.side[{key}])")
        lo, hi = [mm_of(q) for q in box["min"]], [mm_of(q) for q in box["max"]]
        assert (lo[2], hi[2]) == pytest.approx((0, 1600), abs=TOL), (i, key)
        [axis] = [a for a in (0, 1) if abs(hi[a] - lo[a]) < TOL]  # flat across x or y: plumb
        planes.add((axis, round(lo[axis], 6)))
    (cx, cy), _ = CORNERS[i]
    assert planes == {(0, cx), (1, cy)}


# --- sweep of foot and taper -------------------------------------------------------------------------------

rng = random.Random("m2b-bookshelf")
PAIRS = [(round(rng.uniform(80, 230), 3), round(rng.uniform(0.5, 4), 3)) for _ in range(20)]
WHOLE = {0, 7, 14}  # the pairs that also build the whole bookshelf


@pytest.mark.parametrize(("foot", "taper"), PAIRS, ids=[f"foot{f}-taper{a}" for f, a in PAIRS])
def test_a_post_keeps_every_reference_under_a_foot_and_taper(post_class, foot, taper):
    result = build(post_class(foot=foot * mm, taper=taper * deg), find_profile(BOOKSHELF))
    assert result.ok, str(result)
    root = result.tree["path"]
    assert_counts(result, f"{root}.")
    assert value(result, f"{root}.volume")["value"] == pytest.approx(post_volume(foot, taper), rel=1e-7)
    box = value(result, f"bbox({root}.stock.start)")  # a lone post is centred: its inner edges are +u, +v
    inset = foot * math.tan(math.radians(taper))
    assert [mm_of(box["max"][0]), mm_of(box["max"][1])] == pytest.approx([20 - inset, 20 - inset], abs=TOL)
    assert [mm_of(box["min"][0]), mm_of(box["min"][1])] == pytest.approx([-20, -20], abs=TOL)


@pytest.mark.parametrize("n", sorted(WHOLE))
def test_the_bookshelf_keeps_every_reference_under_a_foot_and_taper(n):
    foot, taper = PAIRS[n]
    result = build_file(TARGET, root=BOOKSHELF,
                        overrides={"bookshelf.foot": f"{foot}mm", "bookshelf.posts.taper": f"{taper}deg"})
    assert result.ok, str(result)
    assert all(c.passed for c in result.checks), [str(c) for c in result.checks]
    for i in range(4):
        prefix = f"bookshelf.posts[{i}]."
        assert_counts(result, prefix)
        assert value(result, f"bookshelf.posts[{i}].volume")["value"] == pytest.approx(
            post_volume(foot, taper), rel=1e-7)
        assert_footprint(result, prefix, i, foot, taper)


# --- checks and mass ---------------------------------------------------------------------------------------


def test_the_back_clears_the_tapered_posts_and_the_mass_counts_the_taper(bookshelf):
    [clear] = [c for c in bookshelf.checks if c.name == "no_interference(back, posts)"]
    assert clear.passed
    posts = 4 * post_volume(FOOT, TAPER)
    shelves = 5 * 720 * 300 * 18 - math.pi * 17.5 ** 2 * 18
    back = 800 * (HEIGHT - FOOT) * 6
    expected = (posts + shelves) / 1000 * PINE + back / 1000 * PLYWOOD
    mass = value(bookshelf, "mass(bookshelf)")
    assert mass["unit"] == "g" and mass["value"] == pytest.approx(expected, rel=1e-6)
    assert value(bookshelf, "bookshelf.posts[2].mass")["value"] == pytest.approx(
        post_volume(FOOT, TAPER) / 1000 * PINE, rel=1e-7)


# --- cache, determinism, renders ---------------------------------------------------------------------------


def test_the_cache_misses_once_per_distinct_part_then_hits():
    cache = BuildCache(None)
    first = build_file(TARGET, root=BOOKSHELF, cache=cache)
    assert first.ok
    assert first.cache["misses"] == ["bookshelf", "bookshelf.posts[0]", "bookshelf.bottom", "bookshelf.shelves[0]",
                                     "bookshelf.back"]
    second = build_file(TARGET, root=BOOKSHELF, cache=cache)
    assert second.ok and second.cache["misses"] == []
    assert sorted(second.cache["hits"]) == sorted(first.cache["misses"] + first.cache["hits"])
    assert describe(second.built) == describe(first.built)


def test_the_tapered_bookshelf_is_deterministic():
    assert check_determinism(TARGET, root=BOOKSHELF) == []


def test_the_bookshelf_and_a_drafted_foot_render(capsys, tmp_path):
    root = Path(shutil.copytree(BOOKSHELF, tmp_path / "bookshelf", ignore=shutil.ignore_patterns("out", ".aicad")))
    out = tmp_path / "renders"
    for extra in ([], ["--part", "bookshelf.posts[0]", "--highlight", "bookshelf.posts[0].draft.faces"]):
        code = main(["render", TARGET, "--root", str(root), "--views", "iso", "--out", str(out), *extra])
        printed = capsys.readouterr().out
        assert code == 0, printed
        png = Path(printed.splitlines()[0].split("  ")[-1])
        assert png.parent == out and png.read_bytes().startswith(PNG_MAGIC), printed
    assert len(list(out.glob("*.png"))) == 2
    assert not (BOOKSHELF / "out").exists()
