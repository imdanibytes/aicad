"""M9 fix batch 4 (Task 6 and Task 7 reviews): sections and `along=` read in the part's own axes and turned into the
shop frame (the command line's `--section` too), a view that foreshortens a dimension refused naming one that shows it
true, refs under the part before the root's, a `Dim`'s refusals at its own line, the fab pack drawing a part whose
drawing is refused without what failed (a GAPS line, notes in the reply and README), `aicad drawing` refusing it,
stale formats removed, decimal scales, the stricter `--section` form and "drawing" among the traced commands."""
import json
import shutil
from pathlib import Path

import numpy as np
import pytest

from aicad import M6, Assembly, Box, Dim, Holes, Part, Section, build, hole, mm, xyz
from aicad.actions import ACTIONS, run, validate
from aicad.cli import main
from aicad.drawing.decl import detail_of, parse_detail, parse_section, section_of
from aicad.errors import AicadError
from aicad.drawing.kernel.drawing import part_drawing
from aicad.drawing.kernel.drawing_dims import _view_of, resolve_dims, run_drawing
from aicad.drawing.kernel.drawing_export import write_drawings
from aicad.drawing.kernel.drawing_section import own_text, to_shop
from aicad.kernel.shop_frame import shop_frame
from aicad.project import build_file

KIT = Path(__file__).parents[1] / "fixtures" / "f1_kit"


class Turned(Part):
    """60 x 100 x 20, its long side on its own y, so the shop frame's X is the part's +y and its Y the part's -x."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(60 * mm, 100 * mm, 20 * mm)
        self.cb = Holes(hole.clearance(M6), at=[xyz(x=-10 * mm, y=-30 * mm), xyz(x=15 * mm, y=-30 * mm),
                                                xyz(x=15 * mm, y=20 * mm)]).through(self.body.top)
        self.bore = Holes(8 * mm, at=[xyz(x=0 * mm, y=0 * mm)]).through(self.body.top)

    def drawing(self):
        yield Section("A", plane="y", at=20 * mm, view="FRONT")


class Other(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(30 * mm, 20 * mm, 5 * mm)


class Rig(Assembly):
    def build(self):
        self.p = Turned()
        self.bore = Other().at(0 * mm, 200 * mm, 0 * mm)  # a root-level `bore`: the part's own one comes first


@pytest.fixture(scope="module")
def rig():
    r = build(Rig(), checks=False)
    node = r.built.children["p"]
    return r, node, shop_frame(node, r.profile)


def test_the_fixture_frame_is_turned(rig):
    _, _, frame = rig
    assert frame.long == "+y" and frame.up == "+z" and frame.size == pytest.approx((100, 60, 20))


def test_a_section_reads_the_parts_own_axes(rig, tmp_path):
    r, node, frame = rig
    (sec,) = run_drawing(node)
    assert (sec.plane, sec.view) == ("x", "front") and sec.at == pytest.approx(70)  # part y 20 is shop x 20 + 50
    assert sec.own[:2] == ("y", 20.0) and own_text(sec) == "part y = 20mm (shop x = 70mm)"
    assert to_shop(sec, frame) is sec  # turned once only
    across = to_shop(Section("B", plane="x", at=15 * mm, view="top"), frame)
    assert across.plane == "y" and across.at == pytest.approx(30 - 15)  # part x is shop -y, shifted by 30
    sh, _ = part_drawing(r, "rig.p", r.profile)
    assert "A" in {v.key for v in sh.views}
    with pytest.raises(AicadError) as e:
        write_drawings(r, r.profile, tmp_path, part="p", sections=[Section("B", "y", 80, "front")], formats=["svg"])
    assert e.value.code == "bad-drawing-args"
    assert "plane part y = 80mm (shop x = 130mm) misses the body, which spans part y -50 to 50mm (shop x 0 to 100mm)" \
        in str(e.value)
    with pytest.raises(AicadError) as e:  # a plane the view sees face on names both too
        write_drawings(r, r.profile, tmp_path, part="p", sections=[Section("C", "x", 0, "front")], formats=["svg"])
    assert "section C on plane part x = 0mm (shop y = 30mm)" in str(e.value)


def test_along_reads_the_parts_own_axes(rig):
    r, node, frame = rig
    got, = resolve_dims(r, node, frame, [Dim.distance("cb[0]", "cb[1]", along="x")], ["front", "top"])
    assert got["value"] == pytest.approx(25) and abs(got["direction"][1]) == pytest.approx(1)  # part x: shop y
    with pytest.raises(AicadError) as e:
        resolve_dims(r, node, frame, [Dim.distance("cb[1]", "cb[2]", along="x")], ["front", "top"])
    assert e.value.code == "bad-drawing-args" and "0 apart along part x (shop -y)" in str(e.value)
    with pytest.raises(AicadError) as e:
        resolve_dims(r, node, frame, [Dim.distance("cb[1]", "cb[2]", along="z")], ["front", "top"])
    assert "along part z (shop z)" in str(e.value) and "no distance along it" in str(e.value)


def test_a_ref_string_is_the_parts_own_before_the_roots(rig):
    r, node, frame = rig
    got, = resolve_dims(r, node, frame, [Dim.diameter("bore")], ["front", "top"])
    assert got["expr"] == "rig.p.bore.diameter" and got["value"] == pytest.approx(8)
    with pytest.raises(AicadError) as e:
        resolve_dims(r, node, frame, [Dim.diameter("nothing_here")], ["top"])
    assert e.value.code == "unknown-path" and "rig.p.nothing_here" in str(e.value)


def test_a_view_that_foreshortens_is_refused_naming_one_that_shows_it_true(rig):
    r, node, frame = rig
    diagonal = Dim.distance("cb[0]", "cb[2]")  # across the plate's top at a slant: only top and bottom show it true
    got, = resolve_dims(r, node, frame, [diagonal], ["front", "top"])
    assert got["view"] == "top"
    with pytest.raises(AicadError) as e:
        resolve_dims(r, node, frame, [Dim.distance("cb[0]", "cb[2]", view="front")], ["front", "top"])
    assert e.value.code == "bad-drawing-args" and "at a slant (foreshortened)" in str(e.value)
    assert "put it in top or bottom, which shows it true" in str(e.value)
    with pytest.raises(AicadError) as e:
        resolve_dims(r, node, frame, [diagonal], ["front", "right"])
    assert "no drawn view shows it (front, right); top or bottom shows it true: add it with views=" in str(e.value)


def test_a_line_or_angle_no_view_shows_true_is_refused():
    slant = tuple(np.ones(3) / np.sqrt(3))
    for kind, view in (("distance", None), ("distance", "front"), ("angle", None), ("angle", "top")):
        rec = {"kind": kind, "direction": slant, "expr": "e"}
        with pytest.raises(AicadError) as e:
            _view_of(rec, Dim(kind, "a", "b", view=view), ["front", "top", "right"], "p")
        assert "no standard view shows it true" in str(e.value), (kind, view)
    rec = {"kind": "angle", "direction": (0.0, 1.0, 0.0), "expr": "e"}  # turning about y: front shows it true
    assert _view_of(rec, Dim("angle", "a", "b"), ["top", "front"], "p") == "front"
    tilted = {"kind": "angle", "direction": tuple(np.array([0, 1, 1]) / np.sqrt(2)), "expr": "e"}
    with pytest.raises(AicadError) as e:
        _view_of(tilted, Dim("angle", "a", "b", view="front"), ["front"], "p")
    assert "its plane at a slant (foreshortened)" in str(e.value)
    sphere = {"kind": "diameter", "direction": None, "expr": "e"}  # no axis: the first drawn view
    assert _view_of(sphere, Dim("diameter", "a"), ["top", "front"], "p") == "top"


def test_a_dims_refusal_is_at_its_own_line(rig):
    r, node, frame = rig
    d = Dim.distance("body.top", "body.bottom", view="top")  # marker: dim-line
    with pytest.raises(AicadError) as e:
        resolve_dims(r, node, frame, [d], ["front", "top"])
    assert e.value.source.endswith(f"test_fix_batch4.py:{_line('marker: dim-line')}")
    with pytest.raises(AicadError) as e:
        Dim.distance("a", "b", tol=("x", 1))
    assert e.value.code == "bad-drawing-args" and "tol=" in str(e.value)
    with pytest.raises(AicadError) as e:
        Dim.distance("a", "b", tol=float("nan"))
    assert e.value.code == "bad-drawing-args"


def _line(marker: str) -> int:
    with open(__file__) as f:
        return next(i for i, line in enumerate(f, 1) if marker in line and "_line(" not in line)


def test_the_section_form_is_stricter():
    for bad in ("A:x=10:", "A:x=nan", "A:x=inf", "A:x=-inf:top"):
        assert parse_section(bad) is None, bad
    assert parse_section("A:x=10:TOP")["view"] == "top"
    assert parse_detail("B:1,2:3:5:") is None and parse_detail("B:nan,2:3:5") is None
    assert parse_detail("B:1,2:3:5:Front")["view"] == "front"
    with pytest.raises(AicadError):
        section_of({"label": "A", "plane": "x", "at": float("inf")})
    assert section_of({"label": "A", "plane": "x", "at": 3, "view": "Top"}).view == "top"
    assert detail_of({"label": "B", "around": [1, 2], "radius": 3, "scale": "5"}).scale == 5.0


def test_no_made_parts_is_refused(tmp_path):
    from aicad.kits.mech import Rail

    class Bought(Assembly):
        def build(self):
            self.rail = Rail("MGN12", 100 * mm)

    r = build(Bought(), checks=False)
    with pytest.raises(AicadError) as e:
        write_drawings(r, r.profile, tmp_path)
    assert e.value.code == "bad-drawing-args" and "no made parts to draw" in str(e.value)


def test_drawing_is_traced_as_a_building_command():
    from aicad import trace
    from evals import probe_runs

    assert "drawing" in trace.TRACED and "drawing" in trace.BUILDING and "drawing" in probe_runs._BUILDING


# --- the command line and the fab pack -----------------------------------------------------------------------------


@pytest.fixture
def kit(tmp_path, monkeypatch):
    root = Path(shutil.copytree(KIT, tmp_path / "kit"))
    monkeypatch.chdir(root)
    return root


def test_the_cli_section_offset_is_in_the_parts_own_coordinates(kit, capsys):
    # the plate spans its own x -60 to 60 (shop x 0 to 120): x=70 misses it, though shop x 70 would not
    assert main(["drawing", "parts/kit.py", "--part", "plate", "--section", "A:x=70:top", "--json"]) != 0
    reply = json.loads(capsys.readouterr().out)
    assert reply["error"]["code"] == "bad-drawing-args"
    assert "part x = 70mm (shop x = 130mm)" in reply["error"]["message"]
    assert main(["drawing", "parts/kit.py", "--part", "plate", "--section", "A:x=-30:TOP", "--json"]) == 0


def test_stale_formats_are_removed_and_a_decimal_scale_is_taken(kit, capsys):
    folder = kit / "out" / "drawings"
    assert main(["drawing", "parts/kit.py", "--part", "cap"]) == 0
    assert sorted(p.name for p in folder.iterdir()) == ["P03-cap.pdf", "P03-cap.png", "P03-cap.svg"]
    assert main(["drawing", "parts/kit.py", "--part", "cap", "--format", "pdf", "--scale", "1", "--json"]) == 0
    capsys.readouterr()
    assert sorted(p.name for p in folder.iterdir()) == ["P03-cap.pdf"]  # no stale SVG or PNG, no temporary file
    result = build_file("parts/kit.py", root=kit, checks=False)
    request = validate("drawing", ACTIONS["drawing"], {"target": "parts/kit.py", "part": "cap", "scale": "0.5",
                                                        "formats": ["svg"], "out_dir": str(kit / "o")})
    out = run(ACTIONS["drawing"], result, request)
    assert "error" not in out, out
    assert out["drawings"][0]["scale"] == "1:2"


BROKEN = '''

class _DrawnPlate(Plate):
    def drawing(self):
        yield Dim.distance(self.body.top, self.body.bottom, view="top")  # refused: top sees it end on
        yield Note("Deburr all edges")


class _DrawnCap(Cap):
    def drawing(self):
        raise RuntimeError("drawing-marker")
'''


def _broken_kit(root: Path) -> None:
    src = root / "parts" / "kit.py"
    text = src.read_text().replace("from aicad import (", "from aicad import (Dim, Note, ")
    text = text.replace("__main_part__ = Kit", BROKEN + "\n__main_part__ = Kit")
    text = text.replace("self.plate = Plate()", "self.plate = _DrawnPlate()").replace(
        "self.cap = Cap()", "self.cap = _DrawnCap()")
    src.write_text(text)


def test_the_fab_pack_draws_a_refused_part_short_and_lists_the_gap(kit, capsys):
    _broken_kit(kit)
    assert main(["drawing", "parts/kit.py", "--part", "plate", "--json"]) != 0  # aicad drawing still refuses
    assert json.loads(capsys.readouterr().out)["error"]["code"] == "bad-drawing-args"
    assert main(["drawing", "parts/kit.py", "--part", "cap", "--json"]) != 0
    assert json.loads(capsys.readouterr().out)["error"]["code"] == "user-code-error"
    assert main(["export", "parts/kit.py", "--format", "fab", "--json"]) == 0
    reply = json.loads(capsys.readouterr().out)
    fab = kit / "out" / "fab"
    assert reply["counts"]["drawings"] == 3
    for stem in ("P01-plate", "P02-bracket", "P03-cap"):
        assert (fab / "drawings" / f"{stem}.svg").is_file(), stem
    gaps = {g["where"]: g for g in reply["gaps"] if "drawing" in g["what"]}
    assert set(gaps) == {"plate", "cap"}
    assert "P01 drawing: drawing refused (bad-drawing-args)" in gaps["plate"]["what"]
    assert "drawn without its declared dimensions" in gaps["plate"]["what"]
    assert "(at parts/kit.py:" in gaps["plate"]["what"]  # the Dim's own line, relative to the project
    assert "user-code-error" in gaps["cap"]["what"] and "drawing-marker" in gaps["cap"]["what"]
    assert "drawn without its drawing() declarations" in gaps["cap"]["what"]
    assert "aicad drawing --part plate" in gaps["plate"]["fill"]
    text = (fab / "GAPS.md").read_text()
    assert "P01 drawing" in text and "P03 drawing" in text
    svg = (fab / "drawings" / "P01-plate.svg").read_text()
    assert "Drawn without its declared dimensions: see GAPS.md" in svg and "Deburr all edges" in svg  # notes kept
    notes = {d["id"]: d["notes"] for d in reply["drawing_notes"]}
    assert any("drawn without its declared dimensions" in n for n in notes["P01"])
    readme = (fab / "README.md").read_text()
    assert "The drawings' notes" in readme and "- P01 `kit.plate`: drawing refused" in readme
