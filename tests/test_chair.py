"""The folding camp chair example (`examples/chair`): it builds with every check passing and no warning; the fold
sweeps every pair of links clear over its whole range; the open chair stands under its three load cases, held by
the stop under the seat; the strut is synthesised, a stop and a clip hold each end of the fold, and it folds under
180mm; and it builds folded. Its pivots are catalogue hardware (hardware spec §2): each bolt's grip read from the
build passes, and the BOM lists the bolts, nylocs, washers and sleeves with their standard, size, length and
source."""
import shutil
from pathlib import Path

import pytest

from aicad import build_file

CHAIR = Path(__file__).parent.parent / "examples" / "chair"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")

pytestmark = pytest.mark.slow


@pytest.fixture(scope="module")
def root(tmp_path_factory):
    return Path(shutil.copytree(CHAIR, tmp_path_factory.mktemp("c") / "chair", ignore=IGNORE))


@pytest.fixture(scope="module")
def result(root):
    return build_file("parts/chair.py", root=root)


def test_it_builds_clean(result):
    assert result.built is not None
    bad = [c for c in result.checks if not c.passed]
    assert not bad, [c.message for c in bad]
    loud = [d for d in result.diagnostics if d.level in ("error", "warning") and d.suppressed_reason is None]
    assert not loud, [(d.code, d.message[:200]) for d in loud]


def test_the_fold_sweeps_clear(result):
    sweep = next(c for c in result.checks if c.name == "turns(fold)")
    assert "fold at 0deg to fold at 86.6226deg" in sweep.message, sweep.message
    closest = float(sweep.message.split("closest ")[1].split(", ")[1].split("mm")[0])
    assert closest >= 10, sweep.message


def test_the_stop_holds_it_open_under_each_load(result):
    stops = [c for c in result.checks if ": stop " in c.name]
    assert len(stops) == 3 and all(c.passed and "bears" in c.message for c in stops)
    held = [c for c in result.checks if c.name.endswith(": held")]
    assert [c.name.split(":")[0] for c in held] == ["seat 1300N", "seat 1300N and back 450N", "front edge 1300N"]


def test_each_pivot_bolt_fits_its_grip(result):
    grips = {c.name: c for c in result.checks if c.name.startswith("grip(")}
    assert len(grips) == 8 and all(c.passed for c in grips.values()), [c.message for c in grips.values()]
    a = grips["grip(bolt_a_l.bolt)"].message
    assert "ISO 4014 M8 x 80: grip 58.85mm (head face to nut face)" in a
    assert "front.leg_l 1.70 to 27.10; bolt_a_l.washer_1 27.80 to 29.40; rear.leg_l 30.10 to 55.50" in a  # the gap's
    # washer, read between the legs along the bolt
    assert "its plain shank (58mm) runs past the last layer that turns on it (to 55.5mm)" in a
    d = grips["grip(bolt_d_l.bolt)"].message
    assert "ISO 4014 M8 x 125" in d and "bolt_d_l.sleeve_1 25.62 to 82.02" in d


def test_the_bom_lists_the_pivot_hardware(result):
    from aicad.kernel.fab_bom import bom_rows

    rows, gaps = bom_rows(result, result.profile)
    bought = {r.designation: r for r in rows if r.kind == "bought"}
    for length in (80, 60, 65, 125):
        row = bought[f"ISO 4014 M8 x {length}, property class 8.8"]
        assert row.qty == 2 and "westfieldfasteners" in row.source
    assert bought["ISO 7040 M8 nyloc nut, property class 8"].qty == 8
    assert bought["ISO 7089 8 washer, 200 HV"].qty == 40  # a side: a 4, b 6, c 6, d 4
    for cut in (18.4, 9.8, 56.4):
        assert bought[f"spacer sleeve, steel tube 12 x 1.5 (EN 10305-1), cut {cut:g}mm"].qty == 2
    assert not any("PinRoom" in r.designation or "PivotBolt" in r.designation for r in rows)
    assert not any("no source" in g.what and "bolt_" in g.where for g in gaps)


def test_the_cut_list_cuts_the_sleeves_from_tube_and_buys_the_bolts_by_size(result):
    from aicad.kernel.fab_cuts import cut_rows

    rows, _, gaps = cut_rows(result, {}, result.profile)
    hardware = [g.what for g in gaps if "stock length it is cut from" in g.what and "Canvas" not in g.what]
    assert not hardware, hardware  # (the canvas seat and back's cloth is a gap of its own)
    assert not [r for r in rows if "ISO 4014" in r.designation], [r.designation for r in rows]
    sleeves = [r for r in rows if r.designation.startswith("spacer sleeve")]
    assert len(sleeves) == 3 and all(r.note == "x 2" and r.stock.startswith("cut from steel tube 12 x 1.5")
                                     for r in sleeves), sleeves


def test_it_builds_folded(root):
    folded = build_file("parts/chair.py", root=root, overrides={"fold": "86.6deg"}, skip=["turns"])
    assert folded.built is not None
    assert all(c.passed for c in folded.checks), [c.message for c in folded.checks if not c.passed]


def test_the_strut_is_synthesised_and_moves_well(result):
    import sys

    sys.path.insert(0, str(CHAIR / "parts"))
    import chair

    assert chair.C == chair.STRUT.best.a1 and chair.D == chair.STRUT.best.b1
    assert chair.STRUT.best.transmission > 30.5  # the hand script's, which this replaces
    angle = next(c for c in result.checks if c.name == "transmission(fold) at d")
    assert angle.passed and angle.measured.value == pytest.approx(chair.STRUT.best.transmission, abs=1.0)


def test_the_stop_and_the_clip_hold_each_end(result):
    held = {c.name: c for c in result.checks if c.name.startswith(("open stop", "fold clip"))}
    assert len(held) == 6 and all(c.passed for c in held.values()), [c.message for c in held.values()]
    assert "open stop (stop at fold 0deg): clear from 3 to 86.62deg" in held


def test_it_folds_under_180mm(result):
    fold = next(c for c in result.checks if c.name == "folds(fold)")
    assert fold.passed and float(fold.message.split(": ")[1].split(" thick")[0]) < 180, fold.message
