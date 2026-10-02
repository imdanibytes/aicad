"""M2d Task 2: the wood kit builds what a woodworker would cut (spec M2d
§2, criterion 3), and refuses what one would not (`bad-joinery`, at the
kit call's line, with the fix).

Oracles are closed forms written here; the symmetric difference of two
bodies is computed here with OCP's `BRepAlgoAPI_Cut` on the exported STEP
solids, never with aicad's helpers.

Boards: a `Plank` is modelled along x, its thickness along y, standing on
z = 0 (`Box(length, thickness, height)`, centred in x and y)."""
import json
import math
import shutil
from pathlib import Path

import pytest
from OCP.Bnd import Bnd_Box
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPControl import STEPControl_Reader
from OCP.TopAbs import TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer

from aicad import Assembly, Box, Length, Part, build, build_file, deg, mm
from aicad.cli import main
from aicad.kernel.export import export
from aicad.kernel.measure_expr import measure
from aicad.kits import wood

SCENE = Path(__file__).parent / "fixtures" / "projects" / "m2d_wood"
BOARDS = ("front", "back", "left", "right", "bottom")

# The box (kit_box.py): 120 x 80 x 60mm outside, 9mm walls, 7 fingers per corner (60mm / 9mm is 6.7: the
# nearest odd count), a 6mm bottom 108 x 68mm in a 3mm groove 6mm up.
H, T, N = 60.0, 9.0, 7
SLAB = H / N
GROOVE_Z = (6.0, 12.0)


def wall_volume(length: float, keeps_even: bool) -> float:
    """A wall's volume: its board, less the slabs it loses at both ends and
    its groove. In each 9 x 9mm corner block the groove (z 6..12) removes
    only what the fingers left: z 6..SLAB from a wall keeping slab 0, z
    SLAB..12 from one keeping slab 1."""
    lost = 3 if keeps_even else 4
    in_block = (SLAB - 6.0) if keeps_even else (12.0 - SLAB)
    groove = (length - 2 * T) * 3 * 6 + 2 * 3 * 3 * in_block
    return T * length * H - 2 * lost * T * T * SLAB - groove


VOLUMES = {"front": wall_volume(120, True), "back": wall_volume(120, True), "left": wall_volume(80, False),
           "right": wall_volume(80, False), "bottom": 108 * 68 * 6}


def _volume(shape) -> float:
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return props.Mass()


def _bounds(shape) -> list[float]:
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, box, False, False)
    lo, hi = box.CornerMin(), box.CornerMax()
    return [lo.X(), lo.Y(), lo.Z(), hi.X(), hi.Y(), hi.Z()]


def _solid(result, path: str, out_dir: Path):
    out = export(result, "step", part=path, out_dir=out_dir)
    assert "error" not in out, out
    reader = STEPControl_Reader()
    assert reader.ReadFile(out["files"][0]["path"]) == IFSelect_RetDone
    reader.TransferRoots()
    explorer, solids = TopExp_Explorer(reader.OneShape(), TopAbs_SOLID), []
    while explorer.More():
        solids.append(explorer.Current())
        explorer.Next()
    assert len(solids) == 1, (path, len(solids))
    return solids[0]


@pytest.fixture(scope="module")
def boxes():
    out = {}
    for name, cls in (("kit_box", "KitBox"), ("hand_box", "HandBox"), ("core_box", "CoreBox")):
        result = build_file(f"parts/{name}.py:{cls}", root=SCENE)
        assert result.ok, str(result)
        out[name] = result
    return out


def _same_geometry(a, a_root: str, b, b_root: str, tmp_path: Path) -> None:
    for board in BOARDS:
        x = _solid(a, f"{a_root}.{board}", tmp_path / a_root)
        y = _solid(b, f"{b_root}.{board}", tmp_path / b_root)
        assert _volume(BRepAlgoAPI_Cut(x, y).Shape()) < 1e-6, board
        assert _volume(BRepAlgoAPI_Cut(y, x).Shape()) < 1e-6, board
        assert _bounds(x) == pytest.approx(_bounds(y), abs=1e-6), board
        assert _volume(x) == pytest.approx(VOLUMES[board], rel=1e-9), board
        assert _volume(y) == pytest.approx(VOLUMES[board], rel=1e-9), board


def test_kit_box_and_hand_box_build_to_the_same_geometry(boxes, tmp_path):
    kit, hand = boxes["kit_box"], boxes["hand_box"]
    _same_geometry(kit, "kit_box", hand, "hand_box", tmp_path)
    for result in (kit, hand):
        assert len(result.checks) == 10  # no_interference, every pair of the five boards
        assert all(c.status == "pass" for c in result.checks), [str(c) for c in result.checks]
    kit_mass = measure(kit, "mass(kit_box)")["value"]
    hand_mass = measure(hand, "mass(hand_box)")["value"]
    assert kit_mass["value"] == pytest.approx(hand_mass["value"], rel=1e-9)
    assert kit_mass["value"] == pytest.approx(sum(VOLUMES.values()) / 1000 * 0.60, rel=1e-9)  # plywood 0.6 g/cm3


def test_the_kits_calls_written_out_build_the_same_and_inspect_prints_them(boxes, tmp_path, monkeypatch, capsys):
    _same_geometry(boxes["kit_box"], "kit_box", boxes["core_box"], "core_box", tmp_path)
    root = Path(shutil.copytree(SCENE, tmp_path / "scene"))
    monkeypatch.chdir(root)
    assert main(["inspect", "parts/kit_box.py:KitBox"]) == 0
    printed = [line.strip() for line in capsys.readouterr().out.splitlines()]
    written = [line.strip() for line in (SCENE / "parts" / "core_box.py").read_text().splitlines()
               if line.strip().startswith("self.") and ("= meeting(" in line or "= Cut(" in line)]
    assert len(written) == 20
    for line in written:
        assert line in printed, line
    assert any(line.startswith("fl  wood.finger_joint(front, left)  reason: the strongest easy corner in plywood")
               for line in printed), printed
    assert main(["inspect", "parts/kit_box.py:KitBox", "--json"]) == 0
    tree = json.loads(capsys.readouterr().out)["node"]
    calls = {c["name"]: c for c in tree["kit_calls"]}
    assert list(calls) == ["fl", "fr", "bl", "br", "gf", "gb", "gl", "gr"]
    assert calls["fl"]["code"][1] == ("self.fl_front = Cut(self.front, by=self.fl_meeting.slabs(7, "
                                      "along=\"edge\")[1::2])")
    assert {c["name"]: c["kit"] for c in tree["cuts"]}["gl_left"] == "gl"


# --- the refusals ------------------------------------------------------------------------------------


class Plank(Part):
    length: Length = 100 * mm
    thickness: Length = 9 * mm
    height: Length = 100 * mm

    def build(self):
        self.board = Box(self.length, self.thickness, self.height)


class Panel(Part):
    """A shelf, a bottom or a lid: lying flat, `thickness` along z."""

    width: Length = 100 * mm
    depth: Length = 80 * mm
    thickness: Length = 18 * mm

    def build(self):
        self.board = Box(self.width, self.depth, self.thickness)


def _line(marker: str) -> int:
    for number, text in enumerate(Path(__file__).read_text().splitlines(), start=1):
        if marker in text and "_line(" not in text:
            return number
    raise LookupError(marker)


def _refusal(asm):
    result = build(asm)
    errors = [d for d in result.diagnostics if d.level == "error"]
    assert len(errors) == 1, [str(e) for e in errors]
    return errors[0]


def _corner(make, *, t_a=9.0, t_b=9.0, height=100.0, shift=0.0):
    """`front` (100 x t_a, x -50..50) and `left` turned 90deg (its thickness
    t_b along x from front's -x end, plus `shift`; 50mm along y from front's
    outer face), joined by `make`: an L that overlaps by each other's
    thickness when `shift` is 0, and only touches when it is -t_b."""

    class Joined(Assembly):
        def build(self):
            self.front = Plank(thickness=t_a * mm, height=height * mm)
            x = -50 + t_b / 2 + shift
            self.left = Plank(length=50 * mm, thickness=t_b * mm, height=height * mm).at(
                x * mm, (25 - t_a / 2) * mm, 0 * mm, turn=90 * deg)
            self.j = make(self.front, self.left)

    return Joined()


def _check(asm, marker: str, message: str):
    err = _refusal(asm)
    assert err.code == "bad-joinery", str(err)
    assert err.path == "joined.j"
    assert err.message == message, err.message
    assert err.source.endswith(f"test_m2d_wood_kit.py:{_line(marker)}"), err.source


def test_a_finger_joint_of_boards_that_only_touch():
    _check(_corner(lambda a, b: wood.finger_joint(a, b), shift=-9.0),  # finger touch
           "# finger touch", "front and left only touch: a finger joint needs the boards to overlap at the corner by "
                             "each other's thickness; lengthen front by 9mm")


def _tee(make, name="shelf"):
    class Joined(Assembly):
        def build(self):
            self.front = Plank()
            setattr(self, name, Plank(length=50 * mm).at(0 * mm, 20.5 * mm, 0 * mm, turn=90 * deg))
            self.j = make(self.front, getattr(self, name))

    return Joined()


def test_a_finger_joint_in_a_tee():
    _check(_tee(lambda a, b: wood.finger_joint(a, b)),  # finger tee
           "# finger tee", "meeting(front, shelf) is not a corner: front and shelf meet in a tee; a finger joint joins "
                           "two boards at a corner: move shelf to front's end, or use wood.dado")


def test_a_finger_joint_with_fewer_than_three_fingers():
    _check(_corner(lambda a, b: wood.finger_joint(a, b), height=12.0),  # finger short
           "# finger short", "a 12mm-wide joint at 9mm fingers gives 1: use wood.rebate")
    _check(_corner(lambda a, b: wood.finger_joint(a, b, fingers=2)),  # finger two
           "# finger two", "fingers=2 is fewer than 3: a finger joint needs at least 3; use wood.rebate")


def _rebated(make, *, depth: float, x: float = -41.0):
    """`front` (18mm thick, y -9..9) and `left` (18mm thick, its centre at
    `x`) reaching `depth` into front from its inner face (y = 9)."""

    class Joined(Assembly):
        def build(self):
            self.front = Plank(thickness=18 * mm)
            self.left = Plank(length=50 * mm, thickness=18 * mm).at(x * mm, (34 - depth) * mm, 0 * mm,
                                                                    turn=90 * deg)
            self.j = make(self.front, self.left)

    return Joined()


def test_rebate_refusals():
    _check(_rebated(lambda a, b: wood.rebate(a, b), depth=0.0),  # rebate touch
           "# rebate touch", "front and left only touch: a rebate needs left to overlap front by the rebate's depth; "
                             "overlap them by wood.rebate_depth(18mm) = 9mm")
    _check(_rebated(lambda a, b: wood.rebate(a, b), depth=14.0),  # rebate deep
           "# rebate deep", "a rebate deeper than 2/3 of front's thickness weakens it (14mm in 18mm); typical is half, "
                            "9mm (wood.rebate_depth)")
    _check(_rebated(lambda a, b: wood.rebate(a, b), depth=18.0),  # rebate through
           "# rebate through", "left goes through front's 18mm thickness: a rebate leaves material behind it; overlap "
                               "by wood.rebate_depth(18mm) = 9mm, or use wood.finger_joint")
    _check(_rebated(lambda a, b: wood.rebate(a, b), depth=9.0, x=0.0),  # rebate housing
           "# rebate housing", "this is a housing in the face of front: use wood.dado")


def _housed(make, *, depth: float, a_thickness: float = 18.0, b_thickness: float = 18.0, name: str = "side"):
    """`side` (a_thickness, y -t/2..t/2, 200mm tall) and a panel 100 x 80mm
    reaching `depth` into it from its inner face, at z 100."""

    class Joined(Assembly):
        def build(self):
            setattr(self, name, Plank(thickness=a_thickness * mm, height=200 * mm))
            y = a_thickness / 2 - depth + 40
            self.shelf = Panel(thickness=b_thickness * mm).at(0 * mm, y * mm, 100 * mm)
            self.j = make(getattr(self, name), self.shelf)

    return Joined()


def test_dado_and_groove_refusals():
    _check(_housed(lambda a, b: wood.dado(a, b), depth=0.0),  # dado touch
           "# dado touch", "side and shelf only touch: a dado needs shelf to sit in side by the dado's depth; overlap "
                           "them by wood.dado_depth(18mm) = 6mm")
    _check(_housed(lambda a, b: wood.dado(a, b), depth=10.0),  # dado deep
           "# dado deep", "a dado deeper than half the side weakens it (10mm in 18mm); typical is a third, 6mm in 18mm")
    _check(_housed(lambda a, b: wood.groove(a, b), depth=5.0, a_thickness=9.0, b_thickness=6.0,  # groove deep
                   name="wall"),
           "# groove deep", "a groove deeper than half the wall weakens it (5mm in 9mm); typical is a third, 3mm in 9mm")
    _check(_housed(lambda a, b: wood.groove(a, b), depth=0.0, a_thickness=9.0, b_thickness=6.0,  # groove touch
                   name="wall"),
           "# groove touch", "wall and shelf only touch: a groove needs shelf to sit in wall by the groove's depth; "
                             "overlap them by wood.groove_depth(9mm) = 3mm")


def test_mitre_refusals():
    _check(_corner(lambda a, b: wood.mitre(a, b), shift=-9.0),  # mitre touch
           "# mitre touch", "front and left only touch: a mitre needs the boards to overlap at the corner by each "
                            "other's thickness; lengthen front by 9mm")
    _check(_tee(lambda a, b: wood.mitre(a, b)),  # mitre tee
           "# mitre tee", "meeting(front, shelf) is not a corner: front and shelf meet in a tee; a mitre joins two "
                          "boards at a corner: move shelf to front's end, or use wood.dado")
    _check(_corner(lambda a, b: wood.mitre(a, b), t_b=12.0),  # mitre unequal
           "# mitre unequal", "a mitre of front 9mm and left 12mm across the corner is not at 45deg: make both members "
                              "the same thickness, or use a different joint (wood.rebate)")


def test_a_butt_of_boards_that_overlap():
    _check(_corner(lambda a, b: wood.butt(a, b)),  # butt overlap
           "# butt overlap", "front and left overlap: a butt joint has them touch; shorten front by 9mm, or use "
                             "rebate or finger_joint")


def test_a_butt_of_boards_that_touch_builds_and_cuts_nothing():
    result = build(_corner(lambda a, b: wood.butt(a, b, reason="hidden, screwed"), shift=-9.0))
    assert result.ok, str(result)
    assert measure(result, "joined.front.volume")["value"]["value"] == pytest.approx(100 * 9 * 100, rel=1e-9)
    assert measure(result, "joined.j_meeting.area")["value"]["value"] == pytest.approx(9 * 100, rel=1e-9)


# --- what the joints cut ------------------------------------------------------------------------------


def _normal(result, path: str) -> list[float]:
    out = measure(result, f"{path}.normal")
    assert "value" in out, out
    return out["value"]


def test_a_mitre_of_two_18mm_boards_leaves_45deg_ends():
    result = build(_corner(lambda a, b: wood.mitre(a, b), t_a=18.0, t_b=18.0))
    assert result.ok, str(result)
    # The 18 x 18mm block: x -50..-32, y -9..9. The diagonal runs through the inner corner edge (-32, 9) and the
    # outer one (-50, -9); front keeps the half next to its rest (+x), left the half next to its own (+y).
    inner, outer = (-32.0, 9.0), (-50.0, -9.0)
    d = (inner[0] - outer[0], inner[1] - outer[1])
    across = (-d[1] / math.hypot(*d), d[0] / math.hypot(*d), 0.0)  # (-1, 1)/sqrt 2: toward left's side
    assert math.degrees(math.acos(abs(across[0]))) == pytest.approx(45.0)
    assert _normal(result, "joined.front.cut_by[j_meeting.half]") == pytest.approx(list(across), abs=1e-9)
    assert _normal(result, "joined.left.cut_by[j_meeting.half]") == pytest.approx([-c + 0.0 for c in across],
                                                                                   abs=1e-9)
    block = 18 * 18 * 100
    assert measure(result, "joined.front.volume")["value"]["value"] == pytest.approx(100 * 18 * 100 - block / 2,
                                                                                     rel=1e-9)
    assert measure(result, "joined.left.volume")["value"]["value"] == pytest.approx(50 * 18 * 100 - block / 2,
                                                                                    rel=1e-9)


def test_a_rebate_at_rebate_depth():
    depth = wood.rebate_depth(18 * mm).value
    assert depth == 9.0
    result = build(_rebated(lambda a, b: wood.rebate(a, b, reason="a plywood box corner"), depth=depth))
    assert result.ok, str(result)
    # left (x -50..-32) reaches 9mm into front: front loses x -50..-32, y 0..9 over its 100mm height.
    assert measure(result, "joined.front.volume")["value"]["value"] == pytest.approx(100 * 18 * 100 - 18 * 9 * 100,
                                                                                     rel=1e-9)
    assert measure(result, "joined.front.cut_by[j_meeting].area")["value"]["value"] == pytest.approx(
        9 * 100 + 18 * 100, rel=1e-9)
    assert measure(result, "joined.left.volume")["value"]["value"] == pytest.approx(50 * 18 * 100, rel=1e-9)


def test_a_dado_of_a_shelf_in_a_side():
    depth = wood.dado_depth(18 * mm).value
    result = build(_housed(lambda a, b: wood.dado(a, b, reason="a fixed shelf"), depth=depth))
    assert result.ok, str(result)
    # The shelf (100mm wide, 18mm thick) sits 6mm into the side across its whole 100mm width.
    assert measure(result, "joined.side.volume")["value"]["value"] == pytest.approx(
        100 * 18 * 200 - 100 * 6 * 18, rel=1e-9)
    floor = measure(result, "joined.j_side.removed")["value"]["value"]
    assert floor == pytest.approx(100 * 6 * 18, rel=1e-9)


def test_a_groove_with_clearance_is_wider_and_deeper_than_the_tongue():
    result = build(_housed(lambda a, b: wood.groove(a, b, clearance=0.15 * mm), depth=3.0, a_thickness=9.0,
                           b_thickness=3.0, name="wall"))
    assert result.ok, str(result)
    tongue = measure(result, "bbox(joined.j_meeting)")["value"]
    groove = measure(result, "bbox(joined.j_wall)")["value"]

    def size(box, i):
        return box["max"][i]["value"] - box["min"][i]["value"]

    assert size(tongue, 2) == pytest.approx(3.0, abs=1e-6) and size(tongue, 1) == pytest.approx(3.0, abs=1e-6)
    assert size(groove, 2) - size(tongue, 2) == pytest.approx(0.3, abs=1e-6)  # wider: 0.15mm each side
    assert size(groove, 1) - size(tongue, 1) == pytest.approx(0.15, abs=1e-6)  # deeper: 0.15mm past the tongue
    assert all(c.status == "pass" for c in result.checks)


# --- fix round 1: the right board, the right amount, the right axis --------------------------------------


def _end_on_face(make, *, t_a: float, t_b: float):
    """`left`'s end on `front`'s inner face (y = t_a/2), flush with front's
    -x end: left (t_b thick along x) runs from y = t_a/2 to t_a/2 + 50."""

    class Joined(Assembly):
        def build(self):
            self.front = Plank(thickness=t_a * mm)
            self.left = Plank(length=50 * mm, thickness=t_b * mm).at(
                (-50 + t_b / 2) * mm, (t_a / 2 + 25) * mm, 0 * mm, turn=90 * deg)
            self.j = make(self.front, self.left)

    return Joined()


def test_a_contact_fix_lengthens_the_board_whose_end_is_at_the_corner():
    # front's end on left's face (front 12mm, left 9mm): lengthen front by left's 9mm
    _check(_corner(lambda a, b: wood.finger_joint(a, b), t_a=12.0, shift=-9.0),  # finger front end
           "# finger front end", "front and left only touch: a finger joint needs the boards to overlap at the corner "
                                 "by each other's thickness; lengthen front by 9mm")
    # left's end on front's face: lengthen left by front's 12mm
    _check(_end_on_face(lambda a, b: wood.finger_joint(a, b), t_a=12.0, t_b=9.0),  # finger left end
           "# finger left end", "front and left only touch: a finger joint needs the boards to overlap at the corner "
                                "by each other's thickness; lengthen left by 12mm")
    _check(_end_on_face(lambda a, b: wood.mitre(a, b), t_a=9.0, t_b=12.0),  # mitre left end
           "# mitre left end", "front and left only touch: a mitre needs the boards to overlap at the corner by each "
                               "other's thickness; lengthen left by 9mm")


def test_a_contact_fix_lengthened_as_told_builds():
    """Following the fix (left's end lengthened by front's 12mm into the
    corner) gives a finger joint that builds."""

    class Joined(Assembly):
        def build(self):
            self.front = Plank(thickness=12 * mm)
            self.left = Plank(length=62 * mm, thickness=9 * mm).at(-45.5 * mm, 25 * mm, 0 * mm, turn=90 * deg)
            self.j = wood.finger_joint(self.front, self.left)

    result = build(Joined())
    assert result.ok, str(result)


def test_a_butt_overlapping_off_centre_shortens_the_board_whose_end_is_in_it():
    class Joined(Assembly):
        def build(self):
            self.front = Plank()
            # left's end reaches 5mm into the middle of front's face: y from -0.5 to 49.5
            self.left = Plank(length=50 * mm).at(0 * mm, 24.5 * mm, 0 * mm, turn=90 * deg)
            self.j = wood.butt(self.front, self.left)  # butt off centre

    _check(Joined(), "# butt off centre", "front and left overlap: a butt joint has them touch; shorten left by 5mm, "
                                          "or use rebate or finger_joint")


def _part_butt():
    class Joined(Assembly):
        def build(self):
            self.front = Plank()
            # left at x -59..-50 (on front's -x end), y 1.5..51.5: it covers y 1.5..4.5 of front's end
            self.left = Plank(length=50 * mm).at(-54.5 * mm, 26.5 * mm, 0 * mm, turn=90 * deg)
            self.j = wood.butt(self.front, self.left)  # butt share

    return Joined()


def test_a_butt_needs_the_end_to_bear_over_half_its_area():
    # left's face covers only 3mm of front's 9mm end: 300 of 900mm2
    _check(_part_butt(),
           "# butt share", "front and left touch over 300mm², 33% of front's end (900mm²): a butt joint needs the "
                           "end to bear on the other board over at least half its area (typical); move front so its "
                           "end sits on left")


class Member(Part):
    """A picture-frame member lying flat: `length` along x, `width` along y,
    `thickness` along z."""

    length: Length = 100 * mm
    width: Length = 40 * mm
    thickness: Length = 20 * mm

    def build(self):
        self.board = Box(self.length, self.width, self.thickness)


def _frame(make, *, rail_w: float, stile_w: float):
    """A flat frame corner: `rail` (x -50..50, y ±rail_w/2) and `stile`
    turned 90deg, stile_w wide along x from rail's -x end, running +y from
    rail's outer edge: they overlap in stile_w x rail_w x 20mm."""

    class Joined(Assembly):
        def build(self):
            self.rail = Member(width=rail_w * mm)
            self.stile = Member(width=stile_w * mm).at((-50 + stile_w / 2) * mm, (-rail_w / 2 + 50) * mm, 0 * mm,
                                                       turn=90 * deg)
            self.j = make(self.rail, self.stile)

    return Joined()


def test_a_flat_frame_mitre_of_equal_widths_is_at_45deg():
    result = build(_frame(lambda a, b: wood.mitre(a, b), rail_w=40.0, stile_w=40.0))
    assert result.ok, str(result)
    # The 40 x 40 x 20mm block: x -50..-10, y -20..20; the diagonal runs through the inner corner edge (-10, 20)
    # and the outer one (-50, -20), across the members' widths, along their 20mm thickness (z).
    inner, outer = (-10.0, 20.0), (-50.0, -20.0)
    d = (inner[0] - outer[0], inner[1] - outer[1])
    across = (-d[1] / math.hypot(*d), d[0] / math.hypot(*d), 0.0)
    assert _normal(result, "joined.rail.cut_by[j_meeting.half]") == pytest.approx(list(across), abs=1e-9)
    assert _normal(result, "joined.stile.cut_by[j_meeting.half]") == pytest.approx([-c + 0.0 for c in across],
                                                                                    abs=1e-9)
    block = 40 * 40 * 20
    for board in ("rail", "stile"):
        assert measure(result, f"joined.{board}.volume")["value"]["value"] == pytest.approx(
            100 * 40 * 20 - block / 2, rel=1e-9)


def test_a_flat_frame_mitre_of_unequal_widths_is_refused():
    _check(_frame(lambda a, b: wood.mitre(a, b), rail_w=40.0, stile_w=30.0),  # frame unequal
           "# frame unequal", "a mitre of rail 40mm and stile 30mm across the corner is not at 45deg: make both "
                              "members the same width, or use a different joint (wood.rebate)")


def test_a_flat_frame_butt_shortens_by_the_other_members_width():
    _check(_frame(lambda a, b: wood.butt(a, b), rail_w=30.0, stile_w=40.0),  # frame butt
           "# frame butt", "rail and stile overlap: a butt joint has them touch; shorten rail by 40mm, or use rebate "
                           "or finger_joint")


def test_fingers_run_along_the_corner_edge_9_and_40mm_boards():
    """9 and 40mm boards 30mm tall: the overlap is 40 x 9 x 30mm, longest
    across the corner; the fingers stack up the 30mm corner edge, 3 of them
    (30 / 9 = 3.3), 10mm each: front loses the middle one, left the two at
    the ends."""
    result = build(_corner(lambda a, b: wood.finger_joint(a, b), t_a=9.0, t_b=40.0, height=30.0))
    assert result.ok, str(result)
    assert measure(result, "joined.front.volume")["value"]["value"] == pytest.approx(
        100 * 9 * 30 - 40 * 9 * 10, rel=1e-9)
    assert measure(result, "joined.left.volume")["value"]["value"] == pytest.approx(
        50 * 40 * 30 - 2 * 40 * 9 * 10, rel=1e-9)
    box = measure(result, "bbox(joined.j_front)")["value"]
    assert [box["min"][2]["value"], box["max"][2]["value"]] == pytest.approx([10, 20], abs=1e-6)


def test_fingers_run_along_the_corner_edge_12_and_25mm_boards():
    """12 and 25mm boards 20mm tall: 20 / 12 is 1.7, the nearest odd count
    1, refused; fingers=3 gives three 6.67mm fingers up the 20mm edge."""
    _check(_corner(lambda a, b: wood.finger_joint(a, b), t_a=12.0, t_b=25.0, height=20.0),  # finger 12/25
           "# finger 12/25", "a 20mm-wide joint at 12mm fingers gives 1: use wood.rebate")
    result = build(_corner(lambda a, b: wood.finger_joint(a, b, fingers=3), t_a=12.0, t_b=25.0, height=20.0))
    assert result.ok, str(result)
    slab = 20 / 3
    assert measure(result, "joined.front.volume")["value"]["value"] == pytest.approx(
        100 * 12 * 20 - 25 * 12 * slab, rel=1e-9)
    assert measure(result, "joined.left.volume")["value"]["value"] == pytest.approx(
        50 * 25 * 20 - 2 * 25 * 12 * slab, rel=1e-9)


def _intervals(solid, x: float, y: float, top: float) -> list[tuple[float, float]]:
    """The z intervals of `solid` on the vertical line at (x, y): its common
    with a 0.02mm square probe, piece by piece."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
    from OCP.gp import gp_Pnt

    probe = BRepPrimAPI_MakeBox(gp_Pnt(x - 0.01, y - 0.01, -1.0), gp_Pnt(x + 0.01, y + 0.01, top + 1.0)).Shape()
    common = BRepAlgoAPI_Common(solid, probe).Shape()
    explorer, out = TopExp_Explorer(common, TopAbs_SOLID), []
    while explorer.More():
        b = _bounds(explorer.Current())
        out.append((b[2], b[5]))
        explorer.Next()
    return sorted(out)


def test_finger_clearance_is_the_gap_on_each_flank(tmp_path):
    """clearance=0.2mm on 5 fingers of 20mm: measured up the middle of the
    corner block (x -45.5, y 0), each finger of front and the next of left
    are 0.2mm apart."""
    result = build(_corner(lambda a, b: wood.finger_joint(a, b, fingers=5, clearance=0.2 * mm)))
    assert result.ok, str(result)
    front = _intervals(_solid(result, "joined.front", tmp_path / "f"), -45.5, 0.0, 100.0)
    left = _intervals(_solid(result, "joined.left", tmp_path / "l"), -45.5, 0.0, 100.0)
    assert front == pytest.approx([(0, 19.9), (40.1, 59.9), (80.1, 100)], abs=1e-6)
    assert left == pytest.approx([(20.1, 39.9), (60.1, 79.9)], abs=1e-6)
    flanks = sorted(front + left)
    gaps = [b[0] - a[1] for a, b in zip(flanks, flanks[1:])]
    assert gaps == pytest.approx([0.2] * 4, abs=1e-6)


def test_finger_joint_corner_refusals_carry_a_fix():
    class Joined(Assembly):
        def build(self):
            self.front = Plank()
            self.left = Plank(length=50 * mm, height=80 * mm).at(-45.5 * mm, 20.5 * mm, 0 * mm, turn=90 * deg)
            self.j = wood.finger_joint(self.front, self.left)  # finger heights

    _check(Joined(), "# finger heights", "meeting(front, left) is not a corner: front runs past the overlap at +x, +z "
                                         "and left at +y (in front's axes), so their heights or ends differ; a finger "
                                         "joint needs both boards to end level along the corner: make them the same "
                                         "height and line up their ends")

    class Joined(Assembly):
        def build(self):
            self.front = Plank()
            # left reaches y -0.5..49.5: it covers only 5mm of front's 9mm
            self.left = Plank(length=50 * mm).at(-45.5 * mm, 24.5 * mm, 0 * mm, turn=90 * deg)
            self.j = wood.finger_joint(self.front, self.left)  # finger partial

    _check(Joined(), "# finger partial", "meeting(front, left) is not a corner: left overlaps only 5mm of front's "
                                          "9mm across the corner (a partial overlap); a finger joint needs the boards "
                                          "to overlap by each other's full thickness: move left so it covers all 9mm "
                                          "of front")

    class Joined(Assembly):
        def build(self):
            self.front = Plank()
            self.left = Plank(length=50 * mm).at(-65 * mm, 0 * mm, 0 * mm)  # x -90..-40: in line, 10mm overlap
            self.j = wood.finger_joint(self.front, self.left)  # finger splice

    _check(Joined(), "# finger splice", "meeting(front, left) is not a corner: front and left lie in line (a splice); "
                                        "a finger joint joins two boards at a corner: turn left 90deg to front")


def test_boards_not_square_are_refused():
    class Joined(Assembly):
        def build(self):
            self.front = Plank()
            self.left = Plank(length=50 * mm).at(-40 * mm, 20 * mm, 0 * mm, turn=60 * deg)
            self.j = wood.finger_joint(self.front, self.left)  # finger 60deg

    _check(Joined(), "# finger 60deg", "front and left meet at 60deg; the wood kit's joints need a square corner: "
                                       "turn left to a multiple of 90deg to front, or write the joint out with "
                                       "meeting() and Cut")


def test_rebate_boundaries_and_one_edge():
    _check(_rebated(lambda a, b: wood.rebate(a, b), depth=12.1),  # rebate just over
           "# rebate just over", "a rebate deeper than 2/3 of front's thickness weakens it (12.1mm in 18mm); typical "
                                 "is half, 9mm (wood.rebate_depth)")
    result = build(_rebated(lambda a, b: wood.rebate(a, b), depth=12.0))  # exactly 2/3: allowed
    assert result.ok, str(result)

    class Joined(Assembly):
        def build(self):
            self.front = Plank(length=50 * mm, thickness=18 * mm)
            # left lies on front's whole inner face, 9mm into it: y 0..18
            self.left = Plank(length=50 * mm, thickness=18 * mm).at(0 * mm, 9 * mm, 0 * mm)
            self.j = wood.rebate(self.front, self.left)  # rebate faced

    _check(Joined(), "# rebate faced", "the overlap is not along one edge of front (it lies on its faces +x, -x, +y, "
                                      "+z, -z): a rebate is a step on one edge; move left so it overlaps one edge of "
                                      "front only")


def test_a_dado_at_the_end_of_the_side_is_a_rebate():
    class Joined(Assembly):
        def build(self):
            self.side = Plank(thickness=18 * mm, height=200 * mm)
            self.shelf = Panel().at(0 * mm, (9 - 6 + 40) * mm, 182 * mm)  # at the top: z 182..200, 6mm in
            self.j = wood.dado(self.side, self.shelf)  # dado at end

    _check(Joined(), "# dado at end", "shelf sits at the end of side (the overlap lies on its faces +y, +z), not in "
                                      "its face: a housing at the end is a rebate; use wood.rebate, or move shelf in "
                                      "from side's end")
