"""examples/router (R1 spec §5): one ball-screw Stage class placed three times, Z nested in X, built once for every
check of this file (a cold build: about 117s on theaiserver at the W3 close; 77s on the Mac at R2 fix G1). It builds clean and passes
each kind of check: the three axes' sweep with the cutter allowed into the spoilboard, the working area, the drives
at their stated cut and supply with Z held by its counterbalance, every bought part's screws, the feet."""
import ast
import math
import re
import shutil
from pathlib import Path

import pytest

from aicad import build_file
from tests.examples.golden import golden_test

ROUTER = Path(__file__).parents[2] / "examples" / "router"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")
STAGES = ("router.y", "router.x", "router.x.z")


@pytest.fixture(scope="module")
def router(tmp_path_factory):
    root = Path(shutil.copytree(ROUTER, tmp_path_factory.mktemp("r") / "router", ignore=IGNORE))
    return build_file("parts/router.py", root=root, level="heavy")  # the sweeps and reaches in full (check levels)


def _checks(result, start):
    return [c for c in result.checks if c.name.startswith(start)]


def _input(check, name):
    [i] = [i for i in check.inputs if i.name == name]
    return i


ALLOWED = ("chain-separator", "stiffness-straddles", "short-engagement", "hole-edge", "cable-apart",  # sheaths: mates
           "sheet-hole-bend",  # sheet metal round two: Z's bracket's upper motor nut beside its shelf's bend
           "backdrives")  # fab gaps 2026-11-07: Z's buyable strut is over its weight: it rises clear unpowered


def test_it_builds_clean(router):
    """W1 Task 9: its one warning, chain-separator, is allowed (series 08's separators are unpublished). W1 Task 9b
    (its review's minor 6): that one, no other suppressed warning. R2 Task 8: and the tip's straddles, with their reason
    (X's band straddles on the feet and the plates' band; the aluminium point's play is the nut's). R2 Task 10:
    and short-engagement, the plates' screws under 2·d in tapped 6061, allowed with its reason (the BK10's and
    BF10's M6 engage 2·d). R2 fix G1: the straddles' reason says what each rests on (wood X and Z, every aluminium axis
    and its play)."""
    assert router.ok and not [d for d in router.diagnostics if d.level in ("error", "warning")
                              and not (d.code in ALLOWED and d.suppressed_reason)], \
        [d.message for d in router.diagnostics if d.level != "info"]
    assert all(c.passed and c.warns in (None, *ALLOWED) for c in router.checks), \
        [c.message for c in router.checks if not c.passed or c.warns]
    supports = [c for c in router.checks if c.name.startswith("screw_fits(M6x40)")]
    assert len(supports) == 6 and all(c.passed and c.warns is None for c in supports), [c.message for c in supports]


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
    # fab gaps 2026-11-07: a buyable strut, Stabilus's least 6-15 (50N to 65N over its stroke), is over Z's weight: Z
    # rises to its top unpowered, its cutter clear of the work, allowed with that reason
    assert hold.warns == "backdrives" and hold.message.startswith(
        "plate rises when unpowered: the counterbalance's 65N (its 50N to 65N over the stroke"), hold.message
    for c in drives:
        if c.name.endswith(": thrust"):  # a stalled 1.26N·m motor stays under the BK10's 3.1kN and the coupler's 2N·m
            assert "pushes 1.8kN into" in c.message and "BK10 rated 3.1kN axial" in c.message, c.message


def test_the_y_rapid_passes_at_48v(router):
    [y] = [c for c in _checks(router, "drives(motor)") if c.path == "router.y" and c.name == "drives(motor)"]
    assert y.message.startswith("155mN·m needed (x2) at 1500rpm, 178mN·m available: x1.1"), y.message
    assert "at 45V (for a 48V supply)" in y.message, y.message


def test_every_bought_parts_screws_fit_and_are_reached(router):
    fits, reaches = _checks(router, "screw_fits"), _checks(router, "reach")
    # W1 Task 9b: 51 and 42, the chain's riser's two M4 and the cable mast's two into X's plate (49 and 40 before);
    # R2 Task 9: 54 reaches, each stage's four groups of carriage screws in their build state. W3 Task 11: 66 and 69,
    # fifteen more of each: the three drivers, the LRS-350's panel and its four M4, the LRS-50, the governor's two
    # straps, the three switches and the X block and Y post, and the two dogs. W3 fix batch 14: 68 and 71, the X and
    # Z switches' plates' two M3 through their slots into their hosts. Sheaths: 69 and 72, Z's cable bridge's two M4.
    # Crossings: 68 and 71, the bridge gone (Z's cable humped round the converter's feed, over=). W4: 69 and 72, the
    # mains box's four M5 into the LRS-350's panel. Sheet metal round two: 71 and 74, the bay cover's four M4 into its
    # posts and the posts' four up through the base
    assert (len(fits), len(reaches)) == (71, 74), (len(fits), len(reaches))
    assert {"reach(riser.screws)", "reach(mast.screws)"} <= {c.name for c in reaches if c.path == "router.x"}
    for stage in STAGES:  # the rails, the nut, the BK10, the BF10, the motor and the coupler's clamp screws
        names = {c.name.split(" at ")[0] for c in reaches if c.path == stage}
        assert {"reach(rails[0].holes)", "reach(rails[1].holes)", "reach(nut.holes)", "reach(bk.holes)",
                "reach(bf.holes)", "reach(motor.screw_holes)", "reach(coupler.set_a, coupler.set_b)"} <= names, names
        assert len([c for c in fits if c.path == stage]) >= 12
    # sheet metal round two: with the bay's cover and its fan off first
    assert "reach(board.mounting_holes) without cover, fan" in {c.name for c in reaches if c.path == "router"}


def test_every_carriage_screw_is_reached_in_its_build_state(router):
    """R2 spec §9: the 16 M3 under each moving plate, reached with what the plate carries taken off first, in order,
    each part's own screws reached and its straight way out verified: Y's under the spoilboard, X's under the Z stage,
    Z's under its caps and the spindle (the cutter coming off with it)."""
    reaches = _checks(router, "reach(plate.cscrews")
    states = {"router.y": "without spoil", "router.x": "without z", "router.x.z": "without cap_a, cap_b, spindle"}
    assert len(reaches) == 12 and all(c.passed for c in reaches), [c.message for c in reaches if not c.passed]
    for c in reaches:
        assert c.name.endswith(states[c.path]) and c.message.startswith("4 screws reachable"), (c.name, c.message)
    said = {c.path: c.message.split("; verified: ", 1)[1] for c in reaches}
    # R2 H2 (the after-probe's stuck point 7): the clamp grid's 36 M6 holes are left empty (reach(empty=)), never
    # the spoilboard's fastening screws: its four M5 are
    assert said["router.y"].startswith("spoil off first (its 4 M5 reached, 36 holes left empty (empty=); along +z "
                                       "17mm, clear)"), said
    assert said["router.x"].startswith("z off first (its 4 M5 reached; along +z 145mm, clear)"), said
    assert said["router.x.z"].startswith("cap_a off first (its 2 M5 reached; along +z 36mm, clear); then cap_b off ("
                                         "its 2 M5 reached; along +z 36mm, clear); then spindle off (no screw holds "
                                         "it; along +z 57mm, clear, cutter with it (joint() alone))"), said


def test_its_machined_parts_pass_the_cnc_lints(router):
    """R2 Task 11 (spec §9): every machined part linted, no CNC error or warning left (the base's 0.076mm wall between
    a foot's M6 tap and a bracket's M5 fixed by moving the foot; every drill relief leaves 2.5mm or more), and the
    infos the docstring names: X's motor plate's two 27.4deg knife edges, the beds' rail datums, the parts machined in
    three or four setups."""
    cnc = [d for d in router.diagnostics if d.code.startswith("cnc-") or d.code == "rail-datum"]
    assert not [d for d in cnc if d.level in ("error", "warning")], [d.message for d in cnc if d.level != "info"]
    [knife] = [d for d in cnc if d.code == "cnc-acute-edge"]
    assert knife.path == "router.x.mplate" and "a knife edge, 27.4deg of material (2 edges)" in knife.message, \
        knife.message
    datums = [d for d in cnc if d.code == "rail-datum"]
    assert sorted(d.path for d in datums) == ["router.x.bed", "router.x.z.bed", "router.y.bed"], datums
    assert all("rails[0] and rails[1] stand on one of its planes: skim it flat to 0.025mm per 200mm" in d.message
               for d in datums), [d.message for d in datums]
    # W3 Task 11: the base in three setups too, its underside's counterbores for the LRS-50-24's M3 and the panel's M5;
    # sheaths: the panel too, Y's cable's clip tapped into its inner face; W4: the mains box's case (its pocket from
    # +x, its back's screws, its front's and rear's holes, its floor's glands)
    assert {d.path for d in cnc if d.code == "cnc-setups"} == {"router.y.plate", "router.x.plate",
                                                                 "router.x.z.plate", "router.x.bed", "router.base",
                                                                 "router.panel", "router.mains.case"}


def test_every_screw_engages_2d_but_four_joints_each_allowed_on_its_own_taps(router):
    """R2 fix F (T10 I1): no blanket short-engagement allow. The lint's own fix, one stock length longer, wherever it
    fits: the spindle caps' M5x40 (in the tip's load path), the motors' M4x16, the motor plates' M5x20, the brackets'
    M5x16 across, the riser's M4x16, the tray's M4x10. Four joints in 12mm plates stay under 2·d, each allowed saying
    what it engages and why no longer screw fits. R2 fix F2 (I3): each allow sits in the build that drives its screws,
    on its own child (`allow("short-engagement", on=self.base)` in Router, `on=self.plate` in XStage and YStage),
    never in the plate's class (XPlate, Table, Base), which a variant reuses with other screws."""
    caps = [c for c in router.checks if c.path == "router.x.z" and c.name == "screw_fits(M5x40)"]
    assert len(caps) == 2 and all(c.passed and c.warns is None and c.message.startswith(
        "M5x40 engages 14.2mm in the 20mm thread of the 22.5mm tapped hole") for c in caps), [c.message for c in caps]
    short = [d for d in router.diagnostics if d.code == "short-engagement"]
    reasons = {(d.path, d.message.split(":")[0]): d.suppressed_reason for d in short}
    # W3 Task 11: and the LRS-350-48's four M4 into the 3mm thread Mean Well draws (the maker's, under 1·d). W3 fix
    # batch 14: and the LRS-50-24's two M3x10 into its 3.0mm (an M3's 3mm least engagement leaves its length
    # tolerance no room, so the maker's rule takes it: it failed bottoming out before)
    assert sorted(reasons) == [("router", "screw_fits(M3x10)"), ("router", "screw_fits(M4x10)"),
                               ("router", "screw_fits(M5x12)"),
                               ("router", "screw_fits(M5x16)"), ("router.x", "screw_fits(M5x16)"),
                               ("router.y", "screw_fits(M5x20)")], reasons
    own = {("router", "screw_fits(M3x10)"): "the LRS-50-24's two M3x10 engage 2.5mm of the 3mm",
           ("router", "screw_fits(M4x10)"): "the LRS-350-48's four M4x10 engage 2.5mm of the 3mm",
           ("router", "screw_fits(M5x12)"): "each foot bracket's two M5x12 engage 9.2mm (1.84·d)",
           ("router", "screw_fits(M5x16)"): "Y's bed's eight M5x16 engage 9.5mm (1.9·d)",
           ("router.x", "screw_fits(M5x16)"): "Z's bed's four M5x16 engage 9.5mm (1.9·d)",
           ("router.y", "screw_fits(M5x20)"): "the spoilboard's four M5x20 countersunk engage 8.2mm (1.64·d)"}
    assert all(text in reasons[key] for key, text in own.items()), reasons
    assert len(short) == 9  # the four brackets' pairs down into the base, each its own screw_fits
    root = router.built.part
    assert [(a.code, a.on) for a in root.scoped_allows if a.code == "short-engagement"] == [
        ("short-engagement", (root.base,)), ("short-engagement", (root.psu,)), ("short-engagement", (root.psu24,))]
    assert [a.on for a in root.x.scoped_allows if a.code == "short-engagement"] == [(root.x.plate,)]
    assert [a.on for a in root.y.scoped_allows if a.code == "short-engagement"] == [(root.y.plate,)]
    assert not [a for part in (root.base, root.x.plate, root.y.plate) for a in part.scoped_allows
                if a.code == "short-engagement"]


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
    # W1 Task 9: 49kg with its cables, the wider chain, the mast and the post (48.3 before). W1 Task 9b: 49.1kg with
    # X's and Y's cables, the riser for the post and the mast down the plate's back face. W2 Task 7: 49.5kg, the base
    # 10mm wider at the front and the mast's shelf higher and longer for its clip. W3 Task 11: 52.5kg with the bay
    # (the supplies, drivers, governor, converter, their mounts), the switches, the dogs and the new cables. W4:
    # 54.7kg with the mains box (its case, cover, inlet, buttons, contactor) and the cords' clips. Sheet metal round
    # two: 55.3kg with the bay's cover, its posts and fan (Z's sheet bracket lighter than its 12mm plate)
    assert c.message.startswith("55.3kg on 6 feet") and "within NEWPORT_M_SA2_FT_70's 8kg to 12kg per foot" in \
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
    """The docstring's second command, the axes at a corner of their travel: one more router build (about 117s
    cold)."""
    [line] = [line for line in DOC.splitlines() if "the axes moved" in line]
    overrides = dict(o.split("=") for o in re.findall(r"-o (\S+)", line))
    assert overrides == {"x_pos": "150mm", "y_pos": "-150mm", "z_pos": "-40mm"}, overrides
    root = Path(shutil.copytree(ROUTER, tmp_path_factory.mktemp("m") / "router", ignore=IGNORE))
    return build_file("parts/router.py", root=root, overrides=overrides, level="heavy")  # check levels: in full


def test_the_documented_moved_pose_builds_and_covers_its_area(moved):
    """R1 final review, M13: at the docstring's moved pose covers failed ("short 150mm on +y": the area's corners were
    fixed machine coordinates read at the built pose, so moving the table moved the area off it). The area goes with
    the table. feet_ok reads the pose built: W3 Task 11, every foot within its window there too (the back middle foot
    moved to x 160 for the bay's mass on the right: at x 0, feet[1] carried 13.4kg here, over its 12kg)."""
    [c] = _checks(moved, "covers")
    assert c.passed and "x.z.cutter.tip reaches all of" in c.message and "(300mm x 300mm)" in c.message, c.message
    assert "to spare 0mm on -x, 0mm on +x, 0mm on -y, 0mm on +y" in c.message, c.message
    others = [c for c in moved.checks if (not c.passed or c.warns) and c.warns not in ALLOWED]  # W1, R2: allowed
    assert others == [], [c.message for c in others]
    # R1 batch 9 to R2 fix F: feet[2] 7.83 to 7.97kg here, under its 8kg (a foot-load warning). W3 Task 11: the bay
    # (3kg, its drivers and LRS-350 on the right) and the back middle foot at x 160: 9.27 to 11.9kg, no warning
    [feet] = _checks(moved, "feet_ok")
    # W3 fix batch 14: 9.28kg, the two switch plates; hole-edge: 11.8kg, the boards' pcb_assembly density refit;
    # sheaths: 11.9kg, the bridge and Y's panel clip; crossings: 11.8kg, the bridge gone. W4: on five, feet[1] 13.2kg
    # here with the mains box (over its 12kg): six feet, 8.25 to 10.2kg
    assert feet.passed and not feet.warns and "8.44kg to 10.3kg per foot" in feet.message, feet.message
    assert "within its window at the moved pose too" in _flat(DOC)


MOVED_TRIPS = ("trips(x_switch)", "trips(y_switch)")


def test_the_moved_pose_passes_every_check(moved):
    """The whole moved build passes, X's and Y's trips with it: the cutter 1mm into the spoilboard (turns allows 2mm)
    is no hard stop (W3 fix batch 13: swept past its allowance, and a contact already there at the travel's end is
    carried, not run into)."""
    assert moved.ok, [c.message for c in moved.checks if not c.passed]
    for name in MOVED_TRIPS:
        [c] = _checks(moved, name)
        assert c.passed, c.message


# --- W1 Task 9: the cables ---------------------------------------------------------------------------------------


def _cable(result, name, rule):
    [c] = [c for c in result.checks if c.name == f"cables_ok({name}): {rule}"]
    return c


def test_its_cables_pass_cables_ok(router):
    """W1 spec §8: Z's stock lead to a junction behind X's chain, Z's chain cable and the spindle's through it, every
    rule passing; the chain's separator allowed, its bound 12mm."""
    rules = [c for c in router.checks if c.name.startswith("cables_ok(")]
    # W1 Task 9b (Step 7): X's and Y's motors' leads and extensions, 7 cables; W1 fix batch 3: twelve rules a cable
    # (seated and clear joined); W2 Task 7: five rules on each of its catalogue clips; W2 Task 8: fourteen a cable
    # (span and lead_in joined), and nine clips (span's two proposals taken); W2 fix E2: six on each clip (clear)
    # W3 Task 11: 20 cables (the feeds, step, limit, PWM and speed cables) and 17 clips (the bay's lanes); sheaths:
    # fifteen a cable (apart), 18 clips (Y's cable's on the supply's panel) and two on each of the 19 sheaths;
    # crossings: sixteen a cable (crossing); W4: 31 cables (the mains box's eight wires, the three cords) and 27 clips
    # (the cords' nine under the base); fab gaps 2026-11-07: 34, the fan's feed and the neutral's two wires
    assert len(rules) == 34 * 16 + 6 + 27 * 6 + 19 * 2 and all(c.passed for c in rules), \
        [c.message for c in rules if not c.passed]
    width = _cable(router, "x.chain", "width")
    # W3 Task 11: Z's limit cable in the chain between the two: 3.5mm left for each separator (12mm for one before)
    assert width.warns == "chain-separator" and "passes for a separator up to 3.5mm" in width.message, width.message
    assert "| CF10_4G15C | sep | CF9_3X014 | sep | CF10_4X05C |" in _cable(router, "x.chain", "stack").message


def test_the_spindle_span_rises_and_falls_with_z(router):
    """Decision 29: up from the spindle's top to the mast's clip over it, at k_moving (5 x 9mm + 4.5: W2 spec §6), its
    76.9mm of Z's travel the slack line's (W2 Task 7: an HT_MB4A under the shelf, 40mm off the spindle's axis)."""
    turn = _cable(router, "sp_cable", "turn")
    assert "R49.5 (k_moving: its ends move apart)" in turn.message, turn.message
    slack = _cable(router, "sp_cable", "slack")
    # W3 Task 11: 76.8mm (was 76.9): its slot in the chain moved 1mm for Z's limit cable; sheaths: 76.5mm, its lane
    # out of the spindle clip's bundle
    assert "its span 0 (x.z.spindle.lead to x.sp_clip.cable): 76.5mm at its shortest (-o z_pos=40mm)" \
        in slack.message, slack.message


def test_zs_lead_reaches_its_junction(router):
    """Decision 34: Z's motor turned half round on its shaft, its lead leaves toward the junction (W1 Task 9b: on the
    chain's riser, 60mm behind its moving bracket); its 500mm reaches (300mm, a reseller's, before 2026-10-27)."""
    reaches = _cable(router, "z_lead", "reaches")
    assert reaches.passed and "of LEAD_23HS22's 500mm" in reaches.message and "a coil to stow" in reaches.message, \
        reaches.message
    # W3: the current rule reads every link, and XH does not hold a 0.5mm² core: the junction is a JST_VH (7A), and
    # the conductor comes first, rated at 40°C with the chain's grouping (Z's and the spindle's cables loaded in it)
    current = _cable(router, "z_cable", "current").message
    # W3 Task 11: the circuit's current, from Z's driver's motor block, the winding's draw
    assert current.startswith("2.8A (the circuit from drv_z.motor: x.z.motor.lead draws 2.8A (its power=)): "
                              "CF10_4X05C rated 6.96A at 40°C (igus CF10") and \
        "JST_VH rated 7A (JST eVH" in current, current


def test_the_sweep_re_solves_its_cables(router):
    """The line along each slide names as re-solved only the cables that slide bends (W1 fix batch 3, the Task 9
    review's minor 5: it named every cable in a pair of its class, z_lead, which X carries whole, and the still X and
    Y cables, in pairs with the parts X moves, among them); the spindle's, which X and Z both move, is proved over
    their whole box, re-solved at each pose."""
    [c] = _checks(router, "turns(x.plate, y.plate, x.z.plate)")
    assert "(z_cable, z_limit, x.chain re-solved at every step)" in c.message, c.message  # W3: Z's limit cable too
    assert "x_lead" not in c.message and "y_cable" not in c.message, c.message
    assert "with a cable these slides bend proved apart over the whole box" in c.message, c.message
    assert "closest router.x.riser and router.sp_cable" in c.message, c.message


CABLES = {"router.z_lead", "router.z_cable", "router.sp_cable", "router.x_lead", "router.x_cable", "router.y_lead",
          "router.y_cable"} | {f"router.{a}_{k}" for a in "xyz" for k in ("feed", "step", "limit")} | {
          "router.board_feed", "router.conv_feed", "router.pwm", "router.speed"} | {  # W3 Task 11: the electrics' 13
          "router.c_psu", "router.c_psu24", "router.c_gov"} | {f"router.mains.{w}" for w in (
          "w_in", "w_stop", "w_l2", "w_start", "w_hold", "w_coil", "w_coil2", "e_in")} | {  # W4: the cords, the box's 8
          "router.fan_feed", "router.mains.w_n", "router.mains.w_a2"}  # fab gaps 2026-11-07: the fan, the neutral


def _harness_matches_cuts(out, folder, root: str, cables: set, power: bool = False, wiring: bool = False) -> dict:
    """W1 fix batch 4 (the final review's I3 (d): the tests read the cut list alone): the export writes the harness
    beside the cut list, a WireViz connector per end and a cable per `Cable`, each its cut (or the length it comes
    in) in metres, wired straight through its ends (every core both ends have a pin for: W1 fix batch 5), the
    metadata WireViz titles it with: `{cable: its cut mm}`. The plotter's test reads it too (fix batch 5)."""
    import json

    # W3 Task 12: a model with a supply also writes its power table (power=True)
    # W5 (spec §5): a model with pins to land on also writes its wiring.md (wiring=True)
    want = ({f"{root}.cuts.tsv", f"{root}.harness.yml"} | ({f"{root}.power.tsv"} if power else set())
            | ({f"{root}.wiring.md"} if wiring else set()))
    assert {Path(f["path"]).name for f in out["files"]} == want
    rows = (folder / f"{root}.cuts.tsv").read_text().split("\n\n")[0].splitlines()
    head = rows[2].split("\t")
    cuts = {r.split("\t")[0]: float(r.split("\t")[head.index("cut mm")].split()[0]) for r in rows[3:]}
    harness = json.loads((folder / f"{root}.harness.yml").read_text())  # YAML 1.2 written as JSON (Decision 27)
    # W5: a harness to the pin names its separator (`options.template_separator`)
    assert set(harness) == {"metadata", "connectors", "cables", "connections"} | ({"options"} if wiring else set())
    assert harness["metadata"]["title"] == root
    assert set(cuts) == set(harness["cables"]) == cables
    for path, cable in harness["cables"].items():
        assert cable["length"] == pytest.approx(cuts[path] / 1000), path
    if wiring:  # W5: each core on its pin, not straight through; read core for core against wiring.md in
        return cuts  # tests/test_wiring_outputs.py (the router's, and a bed machine's)
    assert len(harness["connections"]) == len(cables)
    on: dict = {}  # each connector's pin runs, cable by cable
    for a, wire, b in harness["connections"]:
        assert set(a) <= set(harness["connectors"]) and set(b) <= set(harness["connectors"])
        ends = [next(iter(end)) for end in (a, b)]
        pins = [harness["connectors"][e]["pincount"] for e in ends]
        n = len(list(wire.values())[0])
        landed = list(range(1, min(harness["cables"][next(iter(wire))]["wirecount"], *pins) + 1))
        # W3 Task 11: a supply's feed lands its DC pair (2 of its cores) at a DC port; elsewhere every core both
        # ends have a pin for
        # W4: a mains cord lands its line pair at an AC input, its green-yellow core on the earth stud (`pe=`, not
        # yet in the harness: a carry-over)
        assert n == len(landed) or (n == 2 and any(e.endswith((".dc_out", ".dc_in", ".ac_in")) for e in ends)), wire
        assert list(wire.values())[0] == list(range(1, n + 1)), wire
        for e, end, count in zip(ends, (a, b), pins):
            run = list(end.values())[0]
            # each cable on its own consecutive pins of the connector (W3: a Socket's, two feeds on a supply's
            # output, cable by cable), from pin 1 where it is the connector's only cable
            assert run == list(range(run[0], run[0] + n)) and run[-1] <= count, (wire, e, run)
            on.setdefault(e, []).append(run)
    for e, runs in on.items():  # a junction's two cables on the same pins, a socket's on pins of their own
        firsts = sorted(r[0] for r in runs)
        assert firsts[0] == 1, (e, runs)
        # W3 fix batch 14 (review minor): a socket (a terminal block: its notes count its poles) never shares a pin,
        # and names each cable on its own; only a junction (a housing, no poles) takes its two cables on one run
        socket = " poles, " in harness["connectors"][e].get("notes", "")
        if len(runs) > 1 and len({tuple(r) for r in runs}) == 1:
            assert not socket and len(runs) == 2, (e, runs, harness["connectors"][e])
        else:
            assert len({p for r in runs for p in r}) == sum(map(len, runs)), (e, runs)
        if socket and len(runs) > 1:
            notes = harness["connectors"][e]["notes"]
            assert all(f" on pins {r[0]}-{r[-1]}" in notes for r in runs), (e, runs, notes)
    return cuts


def test_its_cut_list_exports(router, tmp_path):
    from aicad.kernel.export import export

    out = export(router, "cables", out_dir=tmp_path)
    assert "error" not in out, out
    rows = (tmp_path / "cables" / "router.cuts.tsv").read_text().splitlines()
    assert {r.split("\t")[0] for r in rows[3:3 + len(CABLES)]} == CABLES
    assert "chain-separator at router (allowed:" in rows[1]
    cuts = _harness_matches_cuts(out, tmp_path / "cables", "router", CABLES, power=True,
                                 wiring=True)  # W3: it has supplies; W5: its pins
    # W1 fix batch 4 (final review m7): the docstring's cut list, metres to buy and leads are the export's and
    # reaches' ("used": what reaches needs, its path and its ends' allowances)
    text = (tmp_path / "cables" / "router.cuts.tsv").read_text()
    head = text.splitlines()[2].split("\t")
    band = {r.split("\t")[0]: r.split("\t")[head.index("band mm")] for r in text.split("\n\n")[0].splitlines()[3:]}
    buy = dict(line.split("\t")[:2] for line in text.split("# to buy\n")[1].split("\n\n")[0].splitlines()[1:]
               if line.count("\t") == 2)
    doc = _flat(DOC)
    # W3 Task 11: each band its own (each cable to its driver now: X's 180mm cut takes A-620's shortest band)
    said = (f"the spindle's CF10_4G15C cut {cuts['router.sp_cable']:g}mm (+{band['router.sp_cable']}), Z's CF10_4X05C "
            f"{cuts['router.z_cable']:g}mm (+{band['router.z_cable']}), X's CF9_4X05 {cuts['router.x_cable']:g}mm "
            f"(+{band['router.x_cable']}) and Y's {cuts['router.y_cable']:g}mm (+{band['router.y_cable']})")
    assert said in doc, said
    said = (f"to buy {buy['CF10_4G15C']}m of CF10_4G15C, {buy['CF10_4X05C']}m of CF10_4X05C and {buy['CF9_4X05']}m "
            f"of CF9_4X05")
    assert said in doc, said
    # W2 Task 7 (spec §9): the clips by row, their ties and their mounts' screws in the to-buy block; each cable's
    # clips from end a. W2 fix C (T7 m5): a screw is bought with its length, here M3x6 by rule C over the row's
    # typical base (tapped blind)
    # W3 Task 11: twelve HT_MB4A and five HT_MB3A (the bay's lanes, Z's lane clip on the upright, X's limit clip);
    # sheaths: eleven and seven, zc on Z's cable bridge and x_cable_c1 on its tab adhesive HT_MB3A (screwed HT_MB4A
    # before), and Y's HT_MB4A on the supply's panel; crossings: twelve and six, zc a screwed HT_MB4A on the base
    # again (the bridge gone: Z's cable humped round the converter's feed, over=); W4: twenty-one and six, the
    # cords' nine HT_MB4A under the base
    screws = "M3x6"  # hardware-fits spec §6: HT_MB4A's typical base at its hole gives rule C's stock length
    assert (buy["HT_MB4A"], buy["HT_MB3A"], buy["HT_T50R"], buy["HT_T18R"], buy[screws]) == ("21", "6", "21", "6",
                                                                                                "21"), buy
    assert "21 M3 screws for the mounts (W4: nine more, the cords' clips under the base), M3x6 (each HT_MB4A's " \
           "typical 1.5mm base at its hole + 4.5mm of a tap 6mm blind, right for any base 0 to 3mm" in doc
    marks = {r.split("\t")[0]: r.split("\t")[head.index("clips from end a")]
             for r in text.split("\n\n")[0].splitlines()[3:]}
    # W2 fix D (T7 I3): each clip once, in order from end a, its mark rising and inside the cable's cut
    for path, said in marks.items():
        if not said:
            continue
        got = [m.rpartition(" ") for m in said.split("; ")]
        at = [float(mm.removesuffix("mm")) for _, _, mm in got]
        assert len({name for name, _, _ in got}) == len(got) and at == sorted(at) and 0 < at[0] and \
            at[-1] < cuts[path], (path, said, cuts[path])
    assert [m.rpartition(" ")[0] for m in marks["router.sp_cable"].split("; ")] == \
        ["x.sp_clip", "x.beam_clip", "drop", "foot"], marks
    needs = [re.search(r"([\d.]+)mm needed", c.message)[1] for n in ("z_lead", "x_lead", "y_lead")
             for c in _checks(router, f"cables_ok({n}): reaches")]
    said = f"come ({cuts['router.z_lead']:g}mm; {needs[0]}, {needs[1]} and {needs[2]}mm used"
    assert said in doc and f"each lead reaches ({needs[0]}, {needs[1]} and {needs[2]}mm of its 500mm)" in doc, said


# --- W1 Task 9b: nothing floating --------------------------------------------------------------------------------


def _leaves(built):
    out = [built] if built.body is not None else []
    for child in built.children.values():
        out += _leaves(child)
    return out


def test_the_chains_moving_end_stands_on_its_riser(router):
    """W1 Task 9b (Decision 30 overridden): X's chain's moving bracket on a riser screwed to X's plate's back face,
    jointed to the bracket: the chain's mount, proved clear of its whole sweep once in each turns that sweeps them,
    never read between the steps (the riser 0.01mm from the chain's end made the sweep rebuild the chain at every
    bisection: 223s cold). Its two M4 fit and are reached, as the mast's are."""
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape

    x = router.built.children["x"]
    chain, riser, plate = (x.children[n] for n in ("chain", "riser", "plate"))
    assert [(end, part.path) for end, part in chain.part.mounts] == [("moving", "router.x.riser")]
    assert BRepExtrema_DistShapeShape(riser.shape, chain.shape).Value() == pytest.approx(0.01, abs=1e-6)  # END_GAP
    assert BRepExtrema_DistShapeShape(riser.shape, plate.shape).Value() < 1e-6
    [box] = _checks(router, "turns(x.plate, y.plate, x.z.plate)")
    [own] = [c for c in router.checks if c.path == "router.x" and c.name.startswith("turns")]
    assert "x.riser holds x.chain's moving bracket, clear of the chain's whole sweep past it (measured once)" in \
        box.message, box.message
    assert "riser holds chain's moving bracket" in own.message, own.message
    fits = [c.message for c in _checks(router, "screw_fits") if c.path == "router.x"]
    # R2 Task 10: each tap drilled 0.5·D past its thread (cnc-tap-depth); R2 fix F: the riser's M4x16 into a tap run
    # through the plate engages 2·d (its M4x12 warned short-engagement at 6.0mm)
    assert "M4x16 engages 10.0mm in the tapped hole (needs 4mm), coaxial within 0.00mm" in fits, fits  # the riser
    assert "M4x20 engages 8.0mm in the 10mm thread of the 12mm tapped hole (needs 4mm), coaxial within 0.00mm" in \
        fits, fits  # the mast


def test_every_cable_starts_and_ends_on_material(router):
    """W1 Task 9b (the user's "wires starting from nothing"): every end, clip and junction of every cable is on a
    part: within the cable's radius, or a junction's housing (5.15mm), of its own part's body; the board's terminals,
    ports of its tray (Decision 18), 2mm off the board's edge."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.gp import gp_Pnt

    from aicad.core.part import port_origin
    from aicad.cables.kernel.solve import stop_way

    top = router.built
    bodies = {b.part.path: b for b in _leaves(top)}
    cables = [v for part in (top.part, top.part.mains) for v in vars(part).values() if type(v).__name__ == "Cable"]
    assert len(cables) == 34, cables  # W3 Task 11: the electrics' 13 more; W4: the three cords and the box's eight
    # (fab gaps 2026-11-07: three more, the fan's feed and the neutral's two)
    from aicad.cables.clips import clip_bundle, is_clip

    for cable in cables:
        for stop in cable.stops:
            point = BRepBuilderAPI_MakeVertex(gp_Pnt(*stop_way(top, stop).point)).Vertex()
            owner = port_origin(stop).owner
            on = "router.board" if owner.path == "router.tray" else owner.path
            gap = BRepExtrema_DistShapeShape(bodies[on].shape, point).Value()
            if is_clip(owner):  # W2 Task 7: a catalogue clip, the cable resting on it at its axis, the clip on its host
                assert gap == pytest.approx(clip_bundle(owner) / 2, abs=1e-6), (cable.path, str(stop), gap)
                host = BRepExtrema_DistShapeShape(bodies[on].shape, bodies[owner.host.path].shape).Value()
                assert host < 1e-6, (owner.path, owner.host.path, host)
                continue
            assert gap <= 5.15 + 1e-6, (cable.path, str(stop), on, gap)


def test_the_still_cables_pass_through_nothing(router):
    """W1 Task 9b: turns sweeps each cable against the parts that move past it; a cable against a still part (the
    extensions along the base past the beds, the leads past the motor plates) is read here, as built: every cable's
    body clear of every part it does not sit on, and into none it does (its chain's fit is cables_ok's slot)."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape

    from aicad.kernel.faces import volume

    top = router.built
    parts = [b for b in _leaves(top) if type(b.part).__name__ not in ("Cable", "DragChain", "Sheath")]  # sheaths:
    # a bundle's body, read by cables_ok's sheath clear
    cables = [b for b in _leaves(top) if type(b.part).__name__ == "Cable"]
    assert len(cables) == 34  # W3 Task 11: the electrics' 13 more; W4: the three cords and the mains box's eight;
    # fab gaps 2026-11-07: the fan's feed and the neutral's two
    for cable in cables:
        holders = {id(h) for h in cable.part.holders}
        for part in parts:
            gap = BRepExtrema_DistShapeShape(cable.shape, part.shape).Value()
            if id(part.part) in holders:
                if gap < 1e-6:
                    common = volume(BRepAlgoAPI_Common(cable.shape, part.shape).Shape())
                    assert common < 1e-3, (cable.part.path, part.part.path, common)
            else:
                assert gap > 0.5, (cable.part.path, part.part.path, gap)


def test_x_and_y_motors_leads_reach_their_junctions(router):
    """W1 Step 7: X's motor turned a quarter round on its shaft (its lead toward the front, to a junction on the right
    upright's front face), Y's half round (toward -x, to one on the base behind its motor plate): each stock lead
    reaches, a CF9_4X05 extension on to the board; the motor's 2.8A through each junction's JST_VH (W3: XH does not
    hold a 0.5mm² core) and the CF9_4X05's own 8.7A at 40°C. The spindle's
    cable carries its stated 10.4A (500W in at 48V), its ferrules unrated (the W1 Task 9 review's minor 4)."""
    for lead, cable in (("x_lead", "x_cable"), ("y_lead", "y_cable")):
        reaches = _cable(router, lead, "reaches")
        assert reaches.passed and "of LEAD_23HS22's 500mm" in reaches.message and "a coil to stow" in \
            reaches.message, reaches.message
        current = _cable(router, cable, "current").message
        assert current.startswith("2.8A (") and "CF9_4X05 rated 8.7A at 40°C (igus CF9" in current and \
            "JST_VH rated 7A" in current, current  # W3: every link, the junction on JST_VH
        assert "R30.25 (k_fixed)" in _cable(router, cable, "turn").message  # W2 spec §6: k·d + d/2
    # W3 Task 11 (Decision 12): no current= now: the governor's circuit, 500W at 100V
    assert _cable(router, "sp_cable", "current").message.startswith(
        "5A (the circuit from governor.spindle: x.z.spindle.lead draws 500W / 100V = 5A)")


# --- R2 Task 8: the tip -----------------------------------------------------------------------------------------------


def _tip(router, name):
    [c] = [c for c in router.checks if c.name == name]
    return c


def test_the_tip_straddles_along_x_and_y_and_passes_along_z(router):
    """R2 spec §9, re-measured in R2 fix G1 with the router's cutter and feed (the Onsrud at 0.04mm a tooth, read at
    its cut's 30.5N peak resultant, x1.02, on the DC52's listed runout): the loop at the 30N design point against
    0.1mm. R3 Task 4: the five flat plates are Ritz superelements, their band only how their screws grip. Fab gaps
    2026-11-08: the spindle's nose read from its shaft and bearings (typical, 30.4 to 301µm), the first term: X
    straddles (75.7 to 420µm) and Y (59 to 390µm), the nose and the cutter settling each together; Z (36.3 to 71.8µm)
    passes even at its soft end (the nose radial: it does not move the tip along the tool); the collet's break-even
    shown. (Was `test_the_tip_straddles_along_x_and_passes_along_y_and_z`, the nose left out: X 44.6 to 119µm, the
    cutter alone; Y 28.6 to 89.1µm a pass. Before that `test_the_tip_straddles_along_x_and_z_and_passes_along_y`,
    `test_the_tip_straddles_on_every_axis_the_cutter_settling_y_and_the_base_z`, `..._along_x_and_y_on_the_cutter_and_
    passes_along_z` and `..._on_every_axis_at_the_onsruds_peak`.)"""
    c = _tip(router, "tip_ok wood")
    assert c.passed and c.warns == "stiffness-straddles", c.message
    assert c.message.startswith("tip_ok straddles: along x at "), c.message
    assert "straddles: along y at " in c.message
    assert "passes even at the soft end: along z at " in c.message
    x = c.message[:c.message.index("straddles: along y at ")]
    y = c.message[c.message.index("straddles: along y at "):c.message.index("passes even at the soft end: along z at ")]
    rest = c.message[c.message.index("passes even at the soft end: along z at "):]
    for axis in (x, y):
        assert "  decides: x.z.spindle's nose and x.z.cutter together (at their stiff ends they settle the straddle" \
            in axis, axis
        assert "  1. its nose from its shaft: Ø8, its last 40mm a Ø16 chuck on 2 x 608" in axis, axis
    assert "  decides:" not in rest, rest
    assert "x.z.cutter: carbide rod 32.8mm out of its nut" in c.message
    assert "x.z.spindle's collet (the stiff end holds only if it is over " in c.message
    for plate in ("left", "x.mplate"):  # fab gaps 2026-11-08: x.plate's term now under the five printed
        assert f"{plate}: aluminium_6061, a plate (Ritz, its patches rigid at their screw centres to mean) (derived)" in x


def test_the_tip_holds_the_loop_at_its_design_point_and_the_cutter_at_its_cuts_peak(router):
    """R2 fix B2: the frame responds to the cut's mean (its modes under tooth passing), the cutter to its peak (its
    own far above). R2 fix G1: the router's feed is a setting, `Router.fz`, 0.04mm a tooth, and its cuts pass the
    DC52's listed runout, 0.05mm (the R1 research's one effective tooth under twice it). There the Onsrud's one flute
    means 8.69N and peaks at 27.3N, 30.5N with its radial share: the wood tip_ok holds the loop at 30N and reads the
    cutter x1.02; the aluminium point (fab gaps 2026-11-08: half the research's 0.5mm, the spindle's nose its limit),
    a 6061 slot 0.25mm deep, means 2.79N and peaks at 7.83N, 8.75N: under the 9N, so the cutter is read at the load
    (was 0.5mm deep at 15N: 5.58N, 15.7N, 17.5N, the cutter x1.17). The #201 at the same 0.04mm a tooth cuts on one effective tooth on the DC52 (81.9N), on
    every flute under 20µm of runout (27.3N); so does the Onsrud at 0.12mm a tooth peak at 81.9N (26.1N mean). (Was
    the Onsrud at 0.12mm a tooth, `FEED`: wood x3.05, aluminium x2.66, on the research's assumed 30µm.)"""
    from aicad import mm
    from aicad.kits.cnc import C3D_201, ONSRUD_63_620
    from aicad.kits.cnc import cutting_force
    from aicad.kits.cnc.tool_data import DC52_500W

    for cutter, fz in ((ONSRUD_63_620, 0.12), (C3D_201, 0.04)):
        cut = cutting_force("hardwood", cutter, fz=fz * mm, ap=2.5 * mm, ae=6.35 * mm, spindle=DC52_500W)
        assert cut.peak.value == pytest.approx(81.9, abs=0.05) and cut.ft.value == pytest.approx(26.1, abs=0.05)
        assert cut.teeth == 1 and cut.runout == pytest.approx(0.05)
    for runout, teeth in ((0.019, 3), (0.021, 1)):  # the tie's edge: fz 0.04mm against twice the runout
        cut = cutting_force("hardwood", C3D_201, fz=0.04 * mm, ap=2.5 * mm, ae=6.35 * mm, runout=runout * mm)
        assert cut.teeth == teeth, (runout, cut.teeth)
    every = cutting_force("hardwood", C3D_201, fz=0.04 * mm, ap=2.5 * mm, ae=6.35 * mm, runout=0.015 * mm)
    assert every.peak.value == pytest.approx(27.3, abs=0.05)
    wood, aluminium = _tip(router, "tip_ok wood"), _tip(router, "tip_ok aluminium")
    # R2 fix H1 (the after-probe's stuck point #2): the head names the cutter's peak, and the load line leads with it
    assert " at 30N, the cutter at its cut's 30.5N peak, centre " in wood.message.split("\n")[0], wood.message
    assert "; the loop at the 30N stated (the cut's mean 8.69N" in wood.message
    assert "  load: the cutter across the tool at the cut's peak, 30.5N with its radial share (1.12x the tangential " \
           "27.3N: " \
           "Krc/Ktc 0.5, the slot's mean forces, 6061's ratio applied to this cut: in wood the radial force can turn " \
           "negative for a sharp tool), x1.02 (1 flute;" in wood.message, wood.message
    assert " at 9N, centre " in aluminium.message.split("\n")[0], aluminium.message
    assert "; the loop at the 9N stated (the cut's mean 2.79N" in aluminium.message
    assert "  load: the cutter across the tool at the load too (the cut's peak, 8.75N with its radial share (1.12x " \
           "the tangential 7.83N" in aluminium.message, aluminium.message
    assert "6061's ratio applied" not in aluminium.message  # fix-D-rereview m5: the ratio is aluminium's own there
    for c in (wood, aluminium):  # the DC52's listed runout, not the research's assumed 30µm
        assert _input(c, "the cut's teeth").value.startswith("one flute (runout 0.05mm)"), _input(c, "the cut's teeth")


def test_at_the_lighter_aluminium_point_x_and_y_straddle_and_the_play_is_the_nuts(router):
    """R2 fix G1 (T8 I3): the straddles' allow names what each rests on, from the checks' own deciding lines, and the
    remedy for the play that works where the cut reverses its force on the nut: a preloaded nut, not firmware backlash
    compensation (it acts on commanded reversals only). The play is 56µm (the nut's 50, the guides' 3 + 3). Fab gaps
    2026-11-08: with the spindle's nose read from its shaft the research's point (0.5mm deep, 15N) failed X and Y even
    at the stiff end, so the router's is the lighter cut, 0.25mm deep at 9N: X straddles, no three terms settling it,
    Y straddles on the nose and the cutter, Z passes. (Was `test_at_the_aluminium_point_every_axis_straddles_and_the_
    play_is_the_nuts`; "a dial at the beam" and "the firmware's backlash compensation takes it out", "the nut's
    50µm".)"""
    c = _tip(router, "tip_ok aluminium")
    assert c.passed and c.warns == "stiffness-straddles", c.message
    for axis in "xyz":
        assert f"along {axis} play alone, 56µm, is over the 25µm allowed" in c.message
    x = c.message[:c.message.index("straddles: along y at ")]
    y = c.message[c.message.index("straddles: along y at "):c.message.index("passes even at the soft end: along z at ")]
    assert "  decides: no set of up to three settles it (" in x, x
    assert "  decides: x.z.spindle's nose and x.z.cutter together (" in y, y
    reason = {d.code: d.suppressed_reason for d in router.diagnostics if d.suppressed_reason}["stiffness-straddles"]
    assert "straddles: along z at " not in _tip(router, "tip_ok wood").message
    assert "wood: X and Y straddle until the spindle's nose (read from its shaft, typical) and the cutter (its one " \
           "flute's 0.6·D soft end, assumed) are at their stiff ends" in reason, reason
    assert "the 56µm of play (the nut's 50, the guides' 3 + 3) is over the 25µm" in reason, reason
    assert "a preloaded (double-nut) SFU1204 does" in reason and "acting on commanded reversals only" in reason
    assert "aluminium, the lighter cut (0.25mm deep at 9N) the DC52's nose can hold: no three terms settle X, the " \
           "nose and the cutter settle Y" in reason, reason


def _heads(c) -> dict:
    """Each direction's head of a tip_ok report: its verdict, its stiff and soft ends (µm, or "a mechanism at ...")
    and its first mode as the report words them (R3 Task 7: the lumped mode, `dunkerley` and `rayleigh` its bounds), and the soft end its deciding set leaves (None: none settles it, or
    no straddle)."""
    out = {}
    verdicts = "fails even at the stiff end|straddles|passes even at the soft end"
    for block in re.split(rf"\n(?=(?:{verdicts}): along )", c.message.removeprefix("tip_ok ")):
        # R2 fix H1 (the after-probe's stuck point #2): the head names the cutter's peak where it is read above the load
        m = re.match(rf"({verdicts}): along (\w) at .*?\((\S+)µm–(.+?)(?:µm)? at [\d.]+N(?:, the cutter at its cut's "
                     rf"[\d.]+N peak)?, centre ", block)
        if m is None:
            continue
        mode = re.search(r"first mode (\S+)Hz \(lumped; Dunkerley (\S+) ≤ f ≤ Rayleigh (\S+)\)", block)
        then = re.search(r"the soft end then (\S+)µm", block)
        still = re.search(r"the soft end is still (\S+)µm", block)
        out[m[2]] = dict(verdict=m[1], stiff=m[3], soft=m[4], mode=mode[1], dunkerley=mode[2], rayleigh=mode[3],
                         then=then[1] if then else None,
                         still=still[1] if still else None)
    return out


def test_the_docstrings_tip_numbers_are_the_builds(router):
    """R2 fix G1 (T8 m2): every number "The tip (R2)" and "The cut" quote from the router's own tip_ok checks, read
    from the build (the cutter comparison's other builds: tests/examples/test_weak_router.py). Fab gaps 2026-11-08: the
    spindle's nose read from its shaft, wood Y straddles, and the aluminium point is the lighter cut."""
    doc = _flat(DOC)
    wood, aluminium = _tip(router, "tip_ok wood"), _tip(router, "tip_ok aluminium")
    w, a = _heads(wood), _heads(aluminium)
    assert [w[k]["verdict"] for k in "xyz"] == ["straddles", "straddles", "passes even at the soft end"], w
    assert [a[k]["verdict"] for k in "xyz"] == ["straddles", "straddles", "passes even at the soft end"], a
    # R3 Task 7: each first mode the lumped model's, between its bounds
    said = [f"X straddles, {w['x']['stiff']} to {w['x']['soft']}µm (its first mode {w['x']['mode']}Hz)",
            f"Y straddles, {w['y']['stiff']} to {w['y']['soft']}µm, the same two settling",
            f"Z passes even at its soft end, {w['z']['stiff']} to {w['z']['soft']}µm ({w['z']['mode']}Hz, "
            f"{w['z']['dunkerley']} to {w['z']['rayleigh']})",
            f"X straddles {a['x']['stiff']} to {a['x']['soft']}µm (no three terms settle it",
            f"still {a['x']['still']}µm against 25)",
            f"Y {a['y']['stiff']} to {a['y']['soft']}µm (the nose and the cutter settle it)",
            f"Z passes even at its soft end, {a['z']['stiff']} to {a['z']['soft']}µm; and",
            f"The Onsrud 63-620 at 0.04mm a tooth reads X {w['x']['stiff']} to {w['x']['soft']}, Y {w['y']['stiff']} "
            f"to {w['y']['soft']}, Z {w['z']['stiff']} to {w['z']['soft']} (fab gaps"]
    missing = [text for text in said if text not in doc]
    assert not missing, missing
    collet = re.search(r"x\.z\.spindle's collet \(the stiff end holds only if it is over (\S+) N/µm", aluminium.message)[1]
    assert f"aluminium X's stiff end holds while it is over {collet} N/µm" in doc, collet
    for c, words in ((wood, "means 8.69N and peaks at 27.3N (30.5N with its radial share: its term x1.02 at the 30N)"),
                     (aluminium, "2.79N and 7.83N (8.75N: under the 9N)")):
        load = _input(c, "load").value
        assert words in doc, words
        numbers = re.findall(r"(\d+(?:\.\d+)?)N", words) + re.findall(r"x(\d\.\d+)", words)
        assert all(n in load for n in numbers), (numbers, load)
    play = re.search(r"play alone, (\d+)µm", aluminium.message)[1]
    assert f"play alone, {play}µm along each (the nut's 50, the guides' Z0 3 + 3)" in doc


def test_the_cutters_fix_is_read_from_the_cutter_it_carries(router):
    """R2 fix H1 (the final review's I3): the decides: lines (wood X, aluminium Y) offered "a shorter catalogue cutter
    (the shortest 1/4in one, ONSRUD_63_620 ...)", which the router carries, and a higher feed and a lower-runout
    collet, which raise or leave its one flute's peak. Now: the catalogue has no shorter 1/4in cutter, a larger
    diameter, and on one flute neither feed nor collet."""
    fix = ("x.z.cutter: a shorter stickout: no catalogue cutter of its Ø6.35 stands out less than the ONSRUD_63_620 "
           "(32.8mm), so a stub of your own (EndMillSpec(..., oal=)), or a larger diameter (one flute: a higher feed "
           "only raises its peak, and the runout leaves it); test: a dial at the tip")
    for name, label in (("tip_ok wood", "x"), ("tip_ok aluminium", "x"), ("tip_ok aluminium", "y")):
        blocks = re.split(r"\n(?=(?:straddles|passes even at the soft end|fails even at the stiff end): along )",
                          _tip(router, name).message)
        [block] = [b for b in blocks if f": along {label} at " in b.split("\n")[0]]
        [decides] = [line for line in block.split("\n") if line.startswith("  decides: ")]
        assert fix in decides or fix.replace("x.z.cutter: ", "", 1) in decides, (name, label, decides)
        assert "a feed a tooth of at least" not in decides and "ONSRUD_63_620, stands" not in decides


def test_the_examples_guide_counts_its_allowed_warnings(router):
    """Final review m5 (R2 fix H2): the examples guide said eight warnings allowed, five short-engagement; the build
    allows ten (one chain-separator, two stiffness-straddles, seven short-engagement), `--brief` merging them into
    eight rows. The guide's count is the build's."""
    allowed = [d for d in router.diagnostics if d.level == "warning" and d.suppressed_reason]
    counts = {code: sum(1 for d in allowed if d.code == code) for code in ALLOWED}
    # W3 Task 11: eleven, the LRS-350-48's M4 into its maker's 3mm thread the eighth short-engagement. W3 fix batch
    # 14: twelve, the LRS-50-24's M3 the ninth
    # the hole-edge lint: nine holes open through an edge by design (the clamp's half-bores in the cradle and its two
    # caps; in each motor plate the coupler's key channel and the pilot it comes down into). Sheaths: fifteen
    # cable-apart (the bundle mates). W4: twenty-one, the mains box's wires and two cords converging on the
    # contactor's shared terminals. Sheet metal round two: eight hole-edge (Z's sheet bracket has no key channel or
    # pilot through an edge; Z's bed's pockets for its clinch nuts' heads break into its trench), and one
    # sheet-hole-bend (the bracket's upper motor nut beside its shelf's bend, across its relief). Fab gaps
    # 2026-11-07: twenty-three cable-apart, the fan's feed and the neutral's wires on shared terminals
    assert counts == {"chain-separator": 1, "stiffness-straddles": 2, "short-engagement": 9, "hole-edge": 8,
                      "cable-apart": 23, "sheet-hole-bend": 1, "backdrives": 1}, counts
    guide = " ".join((ROUTER.parent.parent / "docs" / "guide" / "examples.md").read_text(encoding="utf-8").split())
    # check levels: the guide counts a plain build's checks, which leaves the build orders (heavy alone) above it;
    # this module's build is at heavy, so its build_order rows are not counted
    plain = [c for c in router.checks if not c.name.startswith("build_order")]
    assert (f"Its {len(plain)} checks pass, its forty-five warnings allowed" in guide and len(allowed) == 45
            and "nine short-engagement on six joints" in guide), (len(plain), len(allowed))


def test_the_x_beds_open_u_takes_vlasovs_warping_at_its_stiff_end(router):
    """R3 Task 6 (spec §2): the X bed's U (C_w/(J·d²) 0.21, open thin-walled) is held at both ends by four M5 face to
    face into the uprights (spread), the carriages' torque entering at mid-span at the middle pose: its twist x0.344
    at its stiff end (the study's 0.372 at 500mm; it is 465mm long), St Venant's at its soft end. Its shear centre,
    30mm off its centroid, is named, not modelled. The Y bed is open too, but screwed down through its floor in one
    group at its middle: no warping credit, its shear centre named."""
    wood = _tip(router, "tip_ok wood")
    x_bed = _input(wood, "along x: x.bed")
    assert "open thin-walled (C_w 1.77e+09mm⁶ on J 5.98e+05mm⁴): its twist x0.344 at the stiff end (Vlasov's, both " \
           "ends' warping held by their spread joints, the torque entering at mid-span" in x_bed.value, x_bed.value
    assert "St Venant's alone at the soft end; its shear centre 29.8mm off its centroid: a transverse load's twist is " \
           "not modelled" in x_bed.value
    assert "x.bed: aluminium_6061, warping x0.344 to x1 (derived)" in wood.message
    y_bed = _input(wood, "along z: y.bed")
    assert "Vlasov" not in y_bed.value and "its shear centre 25mm off its centroid" in y_bed.value, y_bed.value


# the example's golden (tests/examples/golden.py)
test_unchanged = golden_test("router/parts/router.py")
