"""examples/router (R1 spec §5): one ball-screw Stage class placed three times, Z nested in X, built once for every
check of this file (a cold build is about a minute). It builds clean and passes each kind of check: the three axes'
sweep with the cutter allowed into the spoilboard, the working area, the drives at their stated cut and supply with
Z held by its counterbalance, every bought part's screws, the feet."""
import ast
import math
import re
import shutil
from pathlib import Path

import pytest

from aicad import build_file

ROUTER = Path(__file__).parent.parent / "examples" / "router"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")
STAGES = ("router.y", "router.x", "router.x.z")


@pytest.fixture(scope="module")
def router(tmp_path_factory):
    root = Path(shutil.copytree(ROUTER, tmp_path_factory.mktemp("r") / "router", ignore=IGNORE))
    return build_file("parts/router.py", root=root)


def _checks(result, start):
    return [c for c in result.checks if c.name.startswith(start)]


def _input(check, name):
    [i] = [i for i in check.inputs if i.name == name]
    return i


def test_it_builds_clean(router):
    """W1 Task 9: its one warning, chain-separator, is allowed (series 08's separators are unpublished)."""
    assert router.ok and not [d for d in router.diagnostics if d.level in ("error", "warning")
                              and d.suppressed_reason is None], [d.message for d in router.diagnostics
                                                                 if d.level != "info"]
    assert all(c.passed and c.warns in (None, "chain-separator") for c in router.checks), \
        [c.message for c in router.checks if not c.passed or c.warns]


def test_its_axes_are_one_class_placed_three_times(router):
    root = router.built.part
    stage = next(c for c in type(root.y).__mro__ if c.__name__ == "Stage")  # the project's own class
    assert all(isinstance(a, stage) for a in (root.y, root.x, root.x.z))
    assert len({type(a) for a in (root.y, root.x, root.x.z)}) == 3
    assert root.x.ports["ztravel"].kind == root.x.ports["travel"].kind == root.y.ports["travel"].kind == "motion"


def test_three_axes_sweep_with_the_cutter_allowed_into_the_spoilboard(router):
    [c] = [c for c in router.checks if c.path == "router" and c.name.startswith("turns(")]
    assert c.name == "turns(x.plate, y.plate, x.z.plate)", c.name
    assert "over x.plate, y.plate and x.z.plate: each pair along each of its slides in turn" in c.message, c.message
    assert "x.z.cutter may enter y.spoil up to 2mm (allow=)" in c.message, c.message
    # the cutter 1mm into the board at Z's low end, said so (batch 7, T11 (a): it read "closest ..., 1mm", its margin
    # to the 2mm allowed, as if clearance)
    assert "closest router.y.spoil and router.x.z.cutter: x.z.cutter enters y.spoil 1mm of its 2mm allowed, at" in \
        c.message, c.message
    assert {c.path for c in _checks(router, "turns(plate)")} == set(STAGES)  # each axis alone, in its own frame


def test_the_tip_covers_the_working_area(router):
    [c] = _checks(router, "covers")
    assert "x.z.cutter.tip reaches all of" in c.message and "(300mm x 300mm)" in c.message, c.message
    assert "to spare 0mm on -x, 0mm on +x, 0mm on -y, 0mm on +y" in c.message, c.message  # the travel is the area


def test_each_axis_is_driven_at_its_stated_cut_and_z_is_held(router):
    drives = _checks(router, "drives(")
    assert len(drives) == 12 and {c.path for c in drives} == set(STAGES)  # three axes, four results each
    for c in drives:
        if c.name == "drives(motor)":  # the torque: the stated cut, all of it along the slide, at 48V
            assert "and 30N of external force along it" in c.message, c.message
            assert _input(c, "force").value.value == pytest.approx(30)
            assert _input(c, "supply").value == pytest.approx(48)
    [hold] = [c for c in drives if c.path == "router.x.z" and c.name.endswith(": holding")]
    assert hold.warns is None and hold.message.startswith(
        "held when unpowered: the counterbalance's 35N is within the guides' 2.4N friction of plate's 34.9N weight"), \
        hold.message
    for c in drives:
        if c.name.endswith(": thrust"):  # a stalled 1.2N·m motor stays under the BK10's 3.1kN and the coupler's 2N·m
            assert "pushes 1.72kN into" in c.message and "BK10 rated 3.1kN axial" in c.message, c.message


def test_the_y_rapid_passes_at_48v(router):
    [y] = [c for c in _checks(router, "drives(motor)") if c.path == "router.y" and c.name == "drives(motor)"]
    assert y.message.startswith("155mN·m needed (x2) at 1500rpm, 169mN·m available: x1.1"), y.message
    assert "at 45V (for a 48V supply)" in y.message, y.message


def test_every_bought_parts_screws_fit_and_are_reached(router):
    fits, reaches = _checks(router, "screw_fits"), _checks(router, "reach")
    assert (len(fits), len(reaches)) == (49, 40), (len(fits), len(reaches))
    for stage in STAGES:  # the rails, the nut, the BK10, the BF10, the motor and the coupler's clamp screws
        names = {c.name.split(" at ")[0] for c in reaches if c.path == stage}
        assert {"reach(rails[0].holes)", "reach(rails[1].holes)", "reach(nut.holes)", "reach(bk.holes)",
                "reach(bf.holes)", "reach(motor.screw_holes)", "reach(coupler.set_a, coupler.set_b)"} <= names, names
        assert len([c for c in fits if c.path == stage]) >= 12
    assert "reach(board.mounting_holes)" in {c.name for c in reaches if c.path == "router"}


def test_the_motor_plates_follow_the_nema_23_card(router):
    card = [c for c in router.checks if c.name.startswith("nema_motor NEMA 23")]
    assert len(card) == 6 and {c.path.rsplit(".", 1)[0] for c in card} == set(STAGES), [c.path for c in card]


def test_xs_drag_chain_lies_on_the_beam_whole(router):
    """Batch 7: the chain drawn whole, its lower run on the beam's top (its tray, no lift), re-solved at every step of
    the three axes' sweep and of X's own."""
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape

    from aicad.kernel.faces import bounds

    x = router.built.children["x"]
    chain, bed = x.children["chain"], x.children["bed"]
    box = bounds(chain.shape)
    # W1 Task 9: IGUS_08_30_R48 (the spindle cable's 5 x 9mm), not R38: 2·R + its section 115.3mm
    assert any(box[i + 3] - box[i] == pytest.approx(115.3, abs=1e-6) for i in range(3)), box
    assert chain.part.tray is bed.part and BRepExtrema_DistShapeShape(chain.shape, bed.shape).Value() < 1e-6
    [box] = _checks(router, "turns(x.plate, y.plate, x.z.plate)")
    [own] = [c for c in router.checks if c.path == "router.x" and c.name.startswith("turns")]
    for c in (box, own):
        assert c.passed and "chain re-solved at every step" in c.message, c.message
    assert "x.chain rests on its tray x.bed" in box.message and "chain rests on its tray bed" in own.message, \
        (box.message, own.message)


def test_the_feet_carry_the_machine(router):
    [c] = _checks(router, "feet_ok")
    assert c.passed and c.warns is None, c.message
    # W1 Task 9: 49kg with its cables, the wider chain, the mast and the post (48.3 before)
    assert c.message.startswith("49kg on 5 feet") and "within NEWPORT_M_SA2_FT_70's 8kg to 12kg per foot" in \
        c.message, c.message


SOURCE = (ROUTER / "parts" / "router.py").read_text(encoding="utf-8")
DOC = ast.get_docstring(ast.parse(SOURCE))


def _flat(text: str) -> str:
    return " ".join(text.split())


def _inward(value: float, up: bool) -> str:
    """`value` to three significant figures, rounded toward the band's inside (R1 final review, carry-over 5)."""
    step = 10 ** (math.floor(math.log10(value)) - 2)
    n = value / step
    return f"{(math.ceil(n - 1e-9) if up else math.floor(n + 1e-9)) * step:.3g}"


def test_the_docstrings_numbers_are_the_builds(router):
    """R1 final review, carry-overs 5 and 15: the docstring's critical speeds were stale (the 9.7 root gives 9,556 to
    56,157rpm) and its holding band rounded outward (a 37.3N strut lifts Z; 37.2N holds it). Both are the build's."""
    speeds = [_input(c, "critical").value.value for c in _checks(router, "drives(") if c.name.endswith(": speed")]
    assert f"critical speeds {min(speeds):,.0f} to {max(speeds):,.0f}rpm" in _flat(DOC), (min(speeds), max(speeds))
    [hold] = [c for c in _checks(router, "drives(") if c.path == "router.x.z" and c.name.endswith(": holding")]
    weight, guides = _input(hold, "weight").value.value, _input(hold, "guides").value.value
    band = f"{_inward(weight - guides, True)} to {_inward(weight + guides, False)}N holds it"
    assert band == "32.5 to 37.2N holds it", band
    assert _flat(SOURCE).count(band) == 2, band  # the module's docstring and ZStage's


@pytest.fixture(scope="module")
def moved(tmp_path_factory):
    """The docstring's second command, the axes at a corner of their travel: one more router build (about a minute)."""
    [line] = [line for line in DOC.splitlines() if "the axes moved" in line]
    overrides = dict(o.split("=") for o in re.findall(r"-o (\S+)", line))
    assert overrides == {"x_pos": "150mm", "y_pos": "-150mm", "z_pos": "-40mm"}, overrides
    root = Path(shutil.copytree(ROUTER, tmp_path_factory.mktemp("m") / "router", ignore=IGNORE))
    return build_file("parts/router.py", root=root, overrides=overrides)


def test_the_documented_moved_pose_builds_and_covers_its_area(moved):
    """R1 final review, M13: at the docstring's moved pose covers failed ("short 150mm on +y": the area's corners were
    fixed machine coordinates read at the built pose, so moving the table moved the area off it). The area goes with
    the table; feet_ok reads the built pose and warns of the one foot under its window, as the docstring says."""
    assert moved.ok, [d.message for d in moved.diagnostics if d.level == "error"]
    [c] = _checks(moved, "covers")
    assert c.passed and "x.z.cutter.tip reaches all of" in c.message and "(300mm x 300mm)" in c.message, c.message
    assert "to spare 0mm on -x, 0mm on +x, 0mm on -y, 0mm on +y" in c.message, c.message
    others = [c for c in moved.checks if (not c.passed or c.warns) and c.warns != "chain-separator"]  # W1: allowed
    assert [(c.name, c.passed, c.warns) for c in others] == [("feet_ok", True, "foot-load")], \
        [c.message for c in others]
    # R1 batch 9: was 7.83kg; the beds' floor counterbores are deeper (7.5mm, so a stock M5x12 takes a T-nut). W1
    # Task 4: 7.83kg again: the open-channel chain weighs what the envelope did, its web on the bend's inside. W1
    # Task 9: 7.95kg with the cables, the wider chain, the mast and the post
    assert "feet[2] 7.95kg under NEWPORT_M_SA2_FT_70's 8kg to 12kg per foot" in others[0].message, others[0].message
    assert "feet[2] carries 7.95kg" in _flat(DOC)


# --- W1 Task 9: the cables ---------------------------------------------------------------------------------------


def _cable(result, name, rule):
    [c] = [c for c in result.checks if c.name == f"cables_ok({name}): {rule}"]
    return c


def test_its_cables_pass_cables_ok(router):
    """W1 spec §8: Z's stock lead to a junction behind X's chain, Z's chain cable and the spindle's through it, every
    rule passing; the chain's separator allowed, its bound 12mm."""
    rules = [c for c in router.checks if c.name.startswith("cables_ok(")]
    assert len(rules) == 3 * 10 + 6 and all(c.passed for c in rules), [c.message for c in rules if not c.passed]
    width = _cable(router, "x.chain", "width")
    assert width.warns == "chain-separator" and "passes for a separator up to 12mm" in width.message, width.message
    assert "| CF10_4G15C | sep | CF10_4X05C |" in _cable(router, "x.chain", "stack").message


def test_the_spindle_span_rises_and_falls_with_z(router):
    """Decision 29: straight up from the spindle's top to the mast's clip over it, at k_moving (5 x 9mm), its 80mm of
    Z's travel the slack line's."""
    turn = _cable(router, "sp_cable", "turn")
    assert "R45 (k_moving: its ends move apart)" in turn.message, turn.message
    slack = _cable(router, "sp_cable", "slack")
    assert "its span 0 (x.z.spindle.lead to x.mast.clip): 80mm at its shortest (-o z_pos=40mm)" in slack.message, \
        slack.message


def test_zs_lead_reaches_its_junction(router):
    """Decision 34: Z's motor turned half round on its shaft, its lead leaves toward the post; 300mm reaches."""
    reaches = _cable(router, "z_lead", "reaches")
    assert reaches.passed and "of LEAD_23HS22's 300mm" in reaches.message and "a coil to stow" in reaches.message, \
        reaches.message
    assert "2.8A (x.z.motor's winding): JST_XH rated 3A" in _cable(router, "z_cable", "current").message


def test_the_sweep_re_solves_its_cables(router):
    """Along X alone the cables X bends (Z's lead and chain cable) are re-solved; the spindle's, which Z bends too, is
    swept over X and Z together (the grid's lines), re-solved at every point of them."""
    [c] = _checks(router, "turns(x.plate, y.plate, x.z.plate)")
    assert "(z_lead, z_cable, x.chain re-solved at every step)" in c.message, c.message


def test_its_cut_list_exports(router, tmp_path):
    from aicad.kernel.export import export

    out = export(router, "cables", out_dir=tmp_path)
    assert "error" not in out, out
    rows = (tmp_path / "cables" / "router.cuts.tsv").read_text().splitlines()
    assert {r.split("\t")[0] for r in rows[3:6]} == {"router.z_lead", "router.z_cable", "router.sp_cable"}
    assert "chain-separator at router (allowed:" in rows[1]
