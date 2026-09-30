"""The M2b practice parts (Task 8): the practice designs whose conventional
form needed a taper, a revolve, a mitre or a chamfer, redone with M2b's
vocabulary (the success criterion "the remaining practice-report gaps are
expressible as their conventional design"). Each builds with no error and
no `deprecated` row and passes its own `checks()`; key dimensions are
asserted with `measure`, against oracles computed here."""
import math
import shutil
from pathlib import Path

import pytest

from aicad import build_file
from aicad.cli import main
from aicad.kernel.measure_expr import measure

ROOT = Path(__file__).parent / "fixtures" / "projects" / "m2b_practice"
PARTS = ["gridfinity_bin", "control_knob", "pipe_flange", "picture_frame"]

_results: dict = {}


def result_of(name: str):
    if name not in _results:
        _results[name] = build_file(f"parts/{name}.py", root=ROOT)
    return _results[name]


def value(name: str, expr: str):
    out = measure(result_of(name), expr)
    assert "error" not in out, out
    return out["value"]


def error(name: str, expr: str) -> dict:
    out = measure(result_of(name), expr)
    assert "value" not in out, out
    return out["error"]


def vec(name: str, expr: str) -> list:
    return [c for c in value(name, expr)]


def approx_vec(v, abs=1e-6):
    return [pytest.approx(c, abs=abs) for c in v]


def bbox(name: str, expr: str) -> dict:
    return value(name, f"bbox({expr})")


def size(box: dict) -> list[float]:
    return [c["value"] for c in box["size"]]


def lo(box: dict) -> list[float]:
    return [c["value"] for c in box["min"]]


def hi(box: dict) -> list[float]:
    return [c["value"] for c in box["max"]]


@pytest.mark.parametrize("name", PARTS)
def test_every_practice_part_builds_and_passes_its_checks(name):
    result = result_of(name)
    errors = [d for d in result.diagnostics if d.level == "error"]
    assert errors == [], str(result)
    assert not any(d.code == "deprecated" for d in result.diagnostics)
    assert result.checks and all(c.passed for c in result.checks), str(result)
    assert result.ok


# --- gridfinity bin ---------------------------------------------------------------------------------------------


def test_the_gridfinity_bin_is_41_5mm_square_and_21mm_tall():
    assert size(bbox("gridfinity_bin", "gridfinity_bin")) == approx_vec([35.6 + 1.6 + 2 * 2.15, 41.5, 21.0])


def test_the_gridfinity_foot_is_35_6mm_square_on_the_bed():
    box = bbox("gridfinity_bin", "gridfinity_bin.step0.start")
    assert size(box) == approx_vec([35.6, 35.6, 0.0])
    assert lo(box)[2] == pytest.approx(0.0, abs=1e-9)


def test_the_gridfinity_chamfers_widen_upward_at_45deg():
    s = math.sqrt(0.5)
    assert vec("gridfinity_bin", "gridfinity_bin.step0.side[+u].normal") == approx_vec([s, 0.0, -s])
    assert vec("gridfinity_bin", "gridfinity_bin.step2.side[-v].normal") == approx_vec([0.0, -s, -s])
    assert vec("gridfinity_bin", "gridfinity_bin.step1.side[+u].normal") == approx_vec([1.0, 0.0, 0.0])
    # the steps stack: 0.8mm, 1.8mm, 2.15mm
    assert hi(bbox("gridfinity_bin", "gridfinity_bin.step2.side"))[2] == pytest.approx(4.75, abs=1e-6)


def test_the_gridfinity_foot_and_floor_are_solid_below_a_pocket():
    """The pocket stops 2mm above the foot: the foot is solid and the floor
    is 2mm thick. The volume is the three steps (square frustums), the
    body, less the pocket."""
    floor = bbox("gridfinity_bin", "gridfinity_bin.pocket.end")
    assert lo(floor)[2] == pytest.approx(4.75 + 2.0, abs=1e-6)
    assert size(floor)[:2] == approx_vec([41.5 - 2 * 1.2, 41.5 - 2 * 1.2])

    def frustum(a, b, h):  # a square frustum from side a to side b
        return h / 3 * (a * a + b * b + a * b)

    w0, w1, w2 = 35.6, 37.2, 41.5
    foot = frustum(w0, w1, 0.8) + w1 * w1 * 1.8 + frustum(w1, w2, 2.15)
    body = w2 * w2 * (21 - 4.75)
    pocket = (w2 - 2.4) ** 2 * (21 - 4.75 - 2)
    assert value("gridfinity_bin", "gridfinity_bin.volume")["value"] == pytest.approx(foot + body - pocket, rel=1e-6)


def test_the_gridfinity_chamfers_raise_no_overhang():
    """45deg is the default limit, and the steps leave no face pointing
    straight down: the M1 practice part's three warnings are gone."""
    assert not any(d.code == "potential-overhang" for d in result_of("gridfinity_bin").diagnostics)


# --- control knob -----------------------------------------------------------------------------------------------


def test_the_knob_is_30mm_across_the_barrel_and_16mm_tall():
    box = bbox("control_knob", "control_knob")
    assert size(box)[2] == pytest.approx(16.0, abs=1e-6)
    assert value("control_knob", "control_knob.body.side[1].diameter")["value"] == pytest.approx(30.0, abs=1e-6)


def test_the_ribs_are_one_pattern_of_18():
    err = error("control_knob", "control_knob.ribs.count")
    assert err["code"] == "not-measurable"
    assert "a pattern of 18 instances" in err["message"]


def test_inspect_lists_the_ribs_as_one_pattern(tmp_path, monkeypatch, capsys):
    root = Path(shutil.copytree(ROOT, tmp_path / "practice", ignore=shutil.ignore_patterns(".aicad", "out")))
    monkeypatch.chdir(root)
    code = main(["inspect", "parts/control_knob.py"])
    out = capsys.readouterr().out
    assert code == 0, out
    assert any("control_knob.ribs (Extrude x18)" in line for line in out.splitlines()), out


def test_each_rib_faces_out_from_the_axis():
    assert vec("control_knob", "control_knob.ribs[0].side[+u].normal") == approx_vec([1.0, 0.0, 0.0])
    a = math.radians(80)  # instance 4 of 18: 4 x 20deg round
    assert vec("control_knob", "control_knob.ribs[4].side[+u].normal") == approx_vec([math.cos(a), math.sin(a), 0.0])


def test_the_ribs_run_the_barrel_below_the_chamfer():
    box = bbox("control_knob", "control_knob.ribs[0].side")
    assert lo(box)[2] == pytest.approx(0.0, abs=1e-6)
    assert hi(box)[2] == pytest.approx(15.0, abs=1e-6)
    assert hi(box)[0] == pytest.approx(16.0, abs=1e-6)  # 1mm proud of the 15mm barrel


def test_the_pointer_is_a_groove_across_the_top():
    groove = bbox("control_knob", "control_knob.pointer.end")
    assert lo(groove) == approx_vec([5.0, -0.6, 16.0 - 0.6])
    assert hi(groove) == approx_vec([12.0, 0.6, 16.0 - 0.6])  # along +x, over rib 0
    assert vec("control_knob", "control_knob.pointer.end.normal") == approx_vec([0.0, 0.0, 1.0])


def test_the_bore_roof_overhang_is_allowed_with_its_reason():
    [row] = [d for d in result_of("control_knob").diagnostics if d.code == "potential-overhang"]
    assert "control_knob.bore.end" in row.message
    assert row.suppressed_reason == "the blind bore's 6mm roof prints as a short bridge"


def test_the_knob_bore_has_its_flat():
    assert vec("control_knob", "control_knob.bore.side[flat].normal") == approx_vec([0.0, -1.0, 0.0])
    assert value("control_knob", "control_knob.bore.side[arc].diameter")["value"] == pytest.approx(6.0, abs=1e-9)
    assert bbox("control_knob", "control_knob.bore.end")["min"][2]["value"] == pytest.approx(12.0, abs=1e-6)


# --- pipe flange ------------------------------------------------------------------------------------------------


def test_the_flange_hub_tapers_8deg():
    want = 2 * (24 - 20 * math.tan(math.radians(8)))  # 42.378mm
    assert size(bbox("pipe_flange", "pipe_flange.hub.end"))[:2] == approx_vec([want, want])
    assert hi(bbox("pipe_flange", "pipe_flange.hub.end"))[2] == pytest.approx(36.0, abs=1e-6)


def test_the_flange_bore_is_34mm():
    assert value("pipe_flange", "pipe_flange.bore.wall.diameter")["value"] == pytest.approx(34.0, abs=1e-6)


def test_the_flange_volume_is_the_closed_form():
    pi, t8 = math.pi, math.tan(math.radians(8))
    plate = pi * 57.5**2 * 16
    raised = pi * 34**2 * 2
    r1, r2, h = 24, 24 - 20 * t8, 20
    hub = pi * h / 3 * (r1**2 + r1 * r2 + r2**2)  # a cone frustum
    bore = pi * 17**2 * (2 + 16 + 20)
    bolts = 4 * pi * 7**2 * 16
    lead_in = 2 * pi * (17 + 1 / 3) * 0.5  # Pappus: a 1 x 1mm triangle round the bore's edge
    want = plate + raised + hub - bore - bolts - lead_in
    assert value("pipe_flange", "pipe_flange.volume")["value"] == pytest.approx(want, rel=1e-5)


def test_the_flange_bore_has_a_1mm_lead_in_at_the_hub_end():
    assert value("pipe_flange", "pipe_flange.lead_in.faces.count") == 1
    lo_, hi_, size_ = (f(bbox("pipe_flange", "pipe_flange.lead_in.faces")) for f in (lo, hi, size))
    assert (lo_[2], hi_[2]) == (pytest.approx(35.0, abs=1e-6), pytest.approx(36.0, abs=1e-6))
    assert size_[:2] == approx_vec([36.0, 36.0])  # from the 34mm bore out to 36mm at the hub's end


def test_the_flange_bolt_holes_are_on_the_85mm_circle():
    assert value("pipe_flange", "pipe_flange.bolts.wall.diameter")["value"] == pytest.approx(14.0, abs=1e-6)
    assert size(bbox("pipe_flange", "pipe_flange.bolts.wall"))[:2] == approx_vec([85 + 14, 85 + 14])


# --- picture frame ----------------------------------------------------------------------------------------------


def test_the_frame_is_an_assembly_of_four_rails():
    result = result_of("picture_frame")
    assert result.built.part.kind == "assembly"
    assert sorted(result.built.children) == ["long[0]", "long[1]", "short[0]", "short[1]"]
    assert sorted(child.part.path for child in result.built.children.values()) == ["picture_frame.long[0]", "picture_frame.long[1]", "picture_frame.short[0]",
                     "picture_frame.short[1]"]


def test_the_rails_do_not_interfere():
    [check] = [c for c in result_of("picture_frame").checks if c.name.startswith("no_interference")]
    assert check.passed


def test_the_mitres_meet_at_each_corner():
    s = math.sqrt(0.5)
    assert vec("picture_frame", "picture_frame.long[0].body.side[1].normal") == approx_vec([s, s, 0.0])
    assert vec("picture_frame", "picture_frame.short[0].body.side[3].normal") == approx_vec([-s, -s, 0.0])
    d = value("picture_frame", "distance(picture_frame.long[0].body.side[1], picture_frame.short[0].body.side[3])")
    assert d["value"] == pytest.approx(0.0, abs=1e-6)
    d = value("picture_frame", "distance(picture_frame.long[1].body.side[1], picture_frame.short[1].body.side[3])")
    assert d["value"] == pytest.approx(0.0, abs=1e-6)


def test_the_frame_holds_a_5x7_print():
    margin = 2 * (20 - 8)  # each rail's width outside the rebate
    length, width = 7 * 25.4 + 1 + margin, 5 * 25.4 + 1 + margin
    assert size(bbox("picture_frame", "picture_frame")) == approx_vec([length, width, 15.0])
    # the rebate floor, 6mm up from the back, and its wall 12mm in from the outer edge
    floor = bbox("picture_frame", "picture_frame.long[0].rebate.end")
    assert lo(floor)[2] == pytest.approx(6.0, abs=1e-6)
    wall = value("picture_frame", "distance(picture_frame.long[0].body.side[0], picture_frame.long[0].rebate.side[-v])")
    assert wall["value"] == pytest.approx(12.0, abs=1e-6)
