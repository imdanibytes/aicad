"""M9b's exit (spec §10, §17; Task 10) on the router: every made row's drawing has no `undimensioned-feature`; every
dimension record, automatic and declared, re-derived from `measure` alone (its expression and basis) equals its value
within 1e-6mm, the few with no `measure` path (a clip's mount) counted; and a sweep of
`Upright.height` (two overrides) keeps every dimension attached (the same records, by what they measure), their
values following the model. One router build per height per module (minutes cold), so `slow`. The M9b exit PNGs
are written by a script, not here. An oracle of the drawings over the router's parts, not a unit test: on the test
map's function records it reaches one function of `drawing/` the drawing tests' small views do not (place_marks'
table-on-cross test), so it runs with the examples."""
import re
import shutil
from pathlib import Path

import numpy as np
import pytest

from aicad.kits.sheet.kernel.drawing_flat import KEY as FLAT  # sheet metal round two: a flat pattern's view
from aicad.project import build_file

pytestmark = pytest.mark.slow

ROUTER = Path(__file__).parents[2] / "examples" / "router"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")
TOL = 1e-6
HEIGHTS = ("330mm", "360mm")  # the upright is 342.5 tall
MEASURED = ("size", "ordinate", "distance", "diameter", "angle")  # callouts (holes, edges) print text
UNMEASURED = 33  # ordinates no measure path re-derives: the 12 screwed clip mounts' (an edge each way), less 4 shared
# (n1 and n2 on the base, drop and zv on the left upright); the sheaths change moved zc onto the cable bridge with
# adhesive, made x_cable_c1 adhesive, and added y_c3 on the panel (P21); crossings put zc back on the base, screwed


def _vec(q) -> np.ndarray:
    return np.array([float(v["value"]) if isinstance(v, dict) else float(v) for v in q])


def _measure(result, expr: str) -> dict:
    from aicad.kernel.measure_expr import measure

    got = measure(result, expr)
    assert "error" not in got, (expr, got)
    return got


def _shop_box(result, shop, expr: str):
    got = _measure(result, expr)
    lo, hi = _vec(got["value"]["min"]), _vec(got["value"]["max"])
    corners = np.array([shop.point((x, y, z)) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
    return corners.min(axis=0), corners.max(axis=0)


def _centre(result, path: str) -> np.ndarray:
    """A point on the hole's axis (world): `.axis`'s, or for a slot, whose round ends are on two axes (`.axis` is
    ambiguous), the centre of its faces' `bbox`, which lies on its middle axis."""
    from aicad.kernel.measure_expr import measure

    got = measure(result, f"{path}.axis")
    if "error" not in got:
        return _vec(got["value"]["point"])
    assert got["error"]["code"] == "ambiguous-measure", got
    return _vec(_measure(result, f"bbox({path})")["location"])


def _declared(result, rec: dict) -> float:
    """A declared record's value from `measure` alone: its expression's reply, and for spec §7's square cases, the
    `.normal` and `.axis` replies of its basis (rigid motions keep the projections, so in world coordinates)."""
    got = _measure(result, rec["expr"])
    value = float(got["value"]["value"])
    if rec["kind"] != "distance" or rec["case"] == "nearest":
        return value
    replies = {e: _measure(result, e) for e in rec["basis"] if e != rec["expr"]}
    normals = [_vec(r["value"]) for e, r in replies.items() if e.endswith(".normal")]
    axes = [(_vec(r["value"]["point"]), _vec(r["value"]["direction"])) for e, r in replies.items()
            if e.endswith(".axis")]
    p, q = (_vec(x) for x in got["location"])
    if rec["case"] == "planes":
        return abs(float(np.dot(q - p, normals[0])))
    if rec["case"] == "plane-axis":
        plane_pt = _vec(replies[next(e for e in replies if e.endswith(".normal"))]["location"])
        on = min((p, q), key=lambda x: abs(float(np.dot(x - plane_pt, normals[0]))))
        return abs(float(np.dot(axes[0][0] - on, normals[0])))
    (pa, ua), (pb, _) = axes
    w = pb - pa
    perp = w - float(np.dot(w, ua)) * ua
    assert rec["along"] is None, rec  # the router declares none along=
    return float(np.linalg.norm(perp))


def rederive(result, node, frame, rec: dict) -> float | None:
    """The value of the drawing record `rec` (a dimension, not a callout: `MEASURED`) from `measure` alone; None when no
    `measure` path names what it measures (a clip's mount)."""
    from aicad.drawing.kernel.drawing_dims import _Shop

    if rec.get("view") == FLAT:  # sheet metal round two: a sheet part's flat pattern, read off its unfold, not measure
        return None
    shop = _Shop(node, frame)
    if not rec.get("auto"):
        return _declared(result, rec)
    k = "xyz".index(rec["axis"]) if rec.get("axis") else None
    if rec["kind"] == "size" and rec["what"] == "depth":
        return _depth(result, node, shop, rec["expr"][:-len(".end.normal")], k)
    if rec["kind"] == "size":
        lo, hi = _shop_box(result, shop, rec["expr"])
        return float(hi[k] - lo[k])
    if rec["kind"] == "ordinate":
        if rec["origin"]:
            return 0.0
        measured = [h for h in rec["holes"] if h["path"]]
        if measured:
            values = {round(float(shop.point(_centre(result, h["path"]))[k]), 6) for h in measured}
            assert len(values) == 1, rec  # holes in line share one ordinate
            return values.pop()
        pockets = [f for f in rec["located"] if not any(h["feature"] == f for h in rec["holes"])]
        if not pockets:
            return None
        if any(key.startswith("corner ") and key.endswith(" centre") for key in rec["covers"]):  # a slot's round ends
            centres = [c for item in pockets for c, _ in _round_ends(result, shop, item, k)]
            return min(centres, key=lambda v: abs(v - rec["value"]))
        walls = _walls(result, shop, pockets[0], k)
        for item in pockets:  # a step ordinate locates each solid whose face lies there (one's face may be consumed)
            walls += _ends(result, shop, item, k) + (_walls(result, shop, item, k) if item != pockets[0] else [])
        if len(walls) < 2:  # one side runs out of the part (a step at its edge): that end is the blank's face
            walls += [0.0, float(frame.size[k])]
        return min(walls, key=lambda v: abs(v - rec["value"]))
    return None


def _ends(result, shop, item: str, k: int) -> list:
    """A solid's (the automatic step dimensions, 2026-10-27) start and end faces along shop axis `k`, from their own
    `.normal` replies, and a round one's axis: what its step ordinates locate besides its sides."""
    from aicad.kernel.measure_expr import measure

    out = []
    for role in ("start", "end"):
        got = measure(result, f"{item}.{role}.normal")
        if "error" not in got and abs(abs(float(shop.direction(got["value"])[k])) - 1) < 1e-9:
            out.append(float(shop.point(got["location"])[k]))
    got = measure(result, f"{item}.side.axis")
    if "error" not in got and abs(float(shop.direction(got["value"]["direction"])[k])) < 1e-9:
        out.append(float(shop.point(_vec(got["value"]["point"]))[k]))
    return out


def _round_ends(result, shop, item: str, k: int) -> list:
    """`(position along shop axis k, radius)` of each round side of a pocket instance about an axis square to `k`."""
    from aicad.kernel.measure_expr import measure

    out = []
    for key in ("+u", "-u", "+v", "-v"):
        got = measure(result, f"{item}.side[{key}].diameter")
        if "error" not in got:
            axis = _measure(result, f"{item}.side[{key}].axis")["value"]
            if abs(float(shop.direction(axis["direction"])[k])) < 1e-9:
                out.append((float(shop.point(_vec(axis["point"]))[k]), float(got["value"]["value"]) / 2))
    return out


def _walls(result, shop, item: str, k: int) -> list:
    """A pocket instance's walls along shop axis `k`, from its side faces' own replies, not its floor's `bbox` (the
    drawing's path): each planar side square to `k` at its `.normal` reply's point (a side the part's edge cut away
    has none), or a round one's axis ± radius."""
    from aicad.kernel.measure_expr import measure

    out, planar = [], False
    for key in ("+u", "-u", "+v", "-v"):
        got = measure(result, f"{item}.side[{key}].normal")
        planar = planar or "error" not in got
        if "error" not in got and abs(abs(float(shop.direction(got["value"])[k])) - 1) < 1e-9:
            out.append(float(shop.point(got["location"])[k]))
    if planar and len(out) < 2:  # W4: a slot's round ends along k (the base's cord ways): each end's axis ± radius
        out += [c + side * r for c, r in _round_ends(result, shop, item, k) for side in (-1, 1)]
    if not planar:  # W4: a path sketch's pocket (the mains case's rounded one): its sides by number, the fillets apart
        i = 0
        while "error" not in (got := measure(result, f"{item}.side[{i}].normal")):
            if abs(abs(float(shop.direction(got["value"])[k])) - 1) < 1e-9:
                out.append(float(shop.point(got["location"])[k]))
            i += 1
        if i:
            return out
        c = float(shop.point(_vec(_measure(result, f"{item}.side.axis")["value"]["point"]))[k])
        r = float(_measure(result, f"{item}.side.diameter")["value"]["value"]) / 2
        out = [c - r, c + r]
    return out


def _depth(result, node, shop, item: str, k: int) -> float:
    """A pocket instance's depth from `measure` of its floor against the face or datum its sketch is on (planes: their
    separation along the floor's normal), not the feature's own depth the drawing reads."""
    feature = next(f for f in node.part.features if item == f.path or item.startswith(f.path + "["))
    got = _measure(result, f"distance({item}.end, {feature.sketch.placement.ref})")
    n = _vec(_measure(result, f"{item}.end.normal")["value"])
    p, q = (_vec(x) for x in got["location"])
    return abs(float(np.dot(q - p, n)))


def _drawings(result):
    from aicad.drawing.kernel.drawing import find_made, part_drawing
    from aicad.kernel.fab_bom import bom_build
    from aicad.kernel.shop_frame import shop_frame

    bom = bom_build(result, result.profile)
    out = {}
    for row in bom.rows:
        if row.kind != "made":
            continue
        path = bom.members[row.id][0]
        node = find_made(result, path, bom)[0]
        sheet, _ = part_drawing(result, path, result.profile, bom=bom)
        out[row.id] = (path, node, shop_frame(node, result.profile), sheet)
    return out


@pytest.fixture(scope="module")
def root(tmp_path_factory):
    return Path(shutil.copytree(ROUTER, tmp_path_factory.mktemp("r") / "router", ignore=IGNORE))


@pytest.fixture(scope="module")
def drawn(root):
    result = build_file("parts/router.py", root=root, level="heavy", checks=False)
    assert result.built is not None, result.diagnostics
    return result, _drawings(result)


@pytest.fixture(scope="module")
def swept(root):
    out = {}
    for h in HEIGHTS:
        result = build_file("parts/router.py", root=root, level="heavy", checks=False,
                            overrides={"router.left.height": h})
        assert result.built is not None, result.diagnostics
        out[h] = (result, _drawings(result))
    return out


# joined solids whose steps are not dimensioned: before the automatic step dimensions (2026-10-27) P01, P02, P04, P07,
# P09, P10, P12, P15, P16, P19, P20, P22 and P25; now none
BODIES: set = set()
# sheet metal round two: a sheet part's sheet (the bay cover, Z's motor bracket) is not re-derived here: its flat's
# dimensions are its unfold's, and its folded views' name faces its flanges consumed (`router.cover.top.side`), which
# `measure` cannot read (a carry-over in the spec's Outcome)


def test_every_made_rows_drawing_has_no_undimensioned_feature(drawn):
    _, sheets = drawn
    # the sheaths change added the cable bridge (26); crossings removed it; W4: the mains case and its cover (27);
    # sheet metal round two: the bay cover and its posts (29; Z's motor plate a sheet bracket, still drawn)
    assert len(sheets) == 29
    found = {i: [d.message for d in s.findings if d.code != "undimensioned-body"] for i, (_, _, _, s) in sheets.items()}
    assert {i: f for i, f in found.items() if f} == {}
    # fix batch 8: a body joined from solids whose steps nothing dimensions says so
    body = {i for i, (_, _, _, s) in sheets.items() if any(d.code == "undimensioned-body" for d in s.findings)}
    assert body == BODIES


def test_no_two_texts_meet_on_any_router_sheet(drawn):
    """Fix batch 8 (the after-probe): the base's and the Y bed's hole ids ran together at A3 1:5; crowding now counts
    in the search, so no two texts on any sheet overlap and those two are drawn larger with no id crowded."""
    from aicad.drawing.model import Text
    from aicad.drawing.place import _text_clashes

    _, sheets = drawn
    for i, (_, _, _, sheet) in sheets.items():
        texts = [p for v in sheet.views for p in v.prims if isinstance(p, Text)] + \
            [p for p in sheet.frame if isinstance(p, Text)]
        assert _text_clashes(texts) == [], i
        assert not [n for n in sheet.notes if n.startswith("texts overlap")], i
    for i in ("P01", "P02"):
        sheet = sheets[i][3]
        assert (sheet.size, sheet.scale) == ("A2", "1:2"), (i, sheet.size, sheet.scale)
        assert not [n for n in sheet.notes if n.startswith("crowded: the id of")], (i, sheet.notes)
    # P14's half bore: its id by the arc, above the part's bottom edge (the view's lowest visible line)
    cap = sheets["P14"][3]
    front = next(v for v in cap.views if v.key == "front")
    (a1,) = [p for p in front.prims if isinstance(p, Text) and p.text == "A1"]
    bottom = min(min(p.a[1], p.b[1]) for p in front.prims if getattr(p, "kind", None) == "visible" and hasattr(p, "a"))
    assert a1.at[1] > bottom, (a1, bottom)


def test_every_dimension_equals_measure(drawn):
    result, sheets = drawn
    checked, unmeasured = 0, []
    for i, (path, node, frame, sheet) in sheets.items():
        if node.part.process == "sheet":  # sheet metal round two: SHEET_UNMEASURED
            continue
        for rec in (*sheet.auto, *sheet.dims):
            if rec["kind"] not in MEASURED or rec.get("view") == FLAT:  # a flat pattern's: its unfold's, not measure's
                continue
            got = rederive(result, node, frame, rec)
            if got is None:
                unmeasured.append((i, rec["kind"], rec.get("located")))
                continue
            assert got == pytest.approx(rec["value"], abs=TOL), (i, rec)
            checked += 1
    # only a clip's mount has no measure path (fab_holes: "" where no path names it alone)
    assert all(f.endswith(" mount") for _, _, located in unmeasured for f in located), unmeasured
    assert checked > 500 and len(unmeasured) == UNMEASURED, (checked, unmeasured)
    # the upright's declared dimension and section (examples/router: Upright.drawing())
    left = sheets["P18"][3]
    (dim,) = left.dims
    assert dim["expr"] == "distance(router.left.body.bottom, router.left.bed_screws[0])" and dim["placed"] == "drawn"
    assert dim["value"] == pytest.approx(226.5, abs=TOL)
    assert left.view("A").label == "A–A"


def _numbers(text: str) -> list:
    return sorted(float(x) for x in re.findall(r"\d+(?:\.\d+)?", text))


def _cells(row) -> str:
    """A hole table row's cells a callout prints (`holes.md`'s size, depth and seat), less the fit's words (`normal
    fit for M5`, which a callout leaves to the table)."""
    size = ", ".join(c for c in row.size.split(", ") if " fit" not in c and not c.startswith("for "))
    return re.sub(r"\([^)]*\)", "", f"{size} {row.depth} {row.seat}")  # a slot's `(3 free)`, the table's alone


def test_every_callout_reads_as_its_hole_table_rows(drawn):
    """Each hole callout's numbers are its holes' table cells' (the same values, read apart from the drawing's own
    path), its count the holes it names, `THRU` exactly where the table says `thru`, and its holes one row's kind."""
    from aicad.hole.kernel.fab_holes import hole_rows

    result, sheets = drawn
    n = 0
    for i, (path, node, frame, sheet) in sheets.items():
        parent = next(p for p in _parents(result.built) if node.part.path in {c.part.path for c in p.children.values()})
        rows = {r.hole: r for r in hole_rows(node, frame, result.profile, {}, assembly=parent)[0]}
        for rec in sheet.auto:
            if rec["kind"] != "callout" or not rec.get("holes"):  # a cut-out's (a slot's, its corners') has no row
                continue
            mine = [rows[h] for h in rec["holes"]]
            text = re.sub(r" [A-Za-z]{1,2}\d{1,2} \([^)]*\)", "", rec["text"].split(", from ")[0])  # a fit's class
            count = re.match(r"^(\d+)× ", text)
            assert (int(count.group(1)) if count else 1) == len(mine), (i, rec["text"])
            body = text[count.end():] if count else text
            assert len({(r.kind, r.size, r.depth, r.seat) for r in mine}) == 1, (i, rec["text"])
            assert _numbers(body) == _numbers(_cells(mine[0])), (i, rec["text"], _cells(mine[0]))
            assert ("THRU" in body) == ("thru" in mine[0].depth), (i, rec["text"], mine[0].depth)
            n += 1
    assert n > 100, n


def _parents(node):
    yield node
    for c in node.children.values():
        yield from _parents(c)


def _key(rec: dict) -> tuple:
    """What a record measures, apart from its value: its kind, expression, view and edge, the features and holes."""
    return (rec["kind"], rec.get("expr"), rec["view"], rec.get("edge"), rec.get("what"), tuple(rec.get("located", ())),
            tuple(rec.get("sized", ())), tuple(h["hole"] if isinstance(h, dict) else h for h in rec.get("holes", ())))


def test_a_sweep_of_the_upright_height_keeps_every_dimension_attached(drawn, swept):
    result0, sheets0 = drawn
    heights = {}
    for h, (result, sheets) in swept.items():
        assert set(sheets) == set(sheets0)
        for i, (path, node, frame, sheet) in sheets.items():
            base = sheets0[i][3]
            assert sorted(map(_key, (*sheet.auto, *sheet.dims))) == sorted(map(_key, (*base.auto, *base.dims))), i
            assert not [d for d in sheet.findings if d.code != "undimensioned-body"], (h, i, sheet.findings)
            for rec in (*sheet.auto, *sheet.dims):
                if rec["kind"] not in MEASURED or node.part.process == "sheet":  # SHEET_UNMEASURED
                    continue
                got = rederive(result, node, frame, rec)
                if got is not None:
                    assert got == pytest.approx(rec["value"], abs=TOL), (h, i, rec)
        left = sheets["P18"][3]
        heights[h] = max(r["value"] for r in left.auto if r["kind"] == "size" and r["what"] == "size")
    assert heights == pytest.approx({h: float(h[:-2]) for h in HEIGHTS}, abs=TOL)  # the length follows the height
