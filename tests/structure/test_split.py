"""fdm.split (E1 Task 9, spec §5, §9.2): a plate larger than the bed cut into pieces that each fit it, joined by a
half-lap (pins, dovetail keys) whose screws the kit sizes and checks; holds_ok() takes the seam as a joint and names its
couple; refusals name the fix; aicad help fdm."""
import re

import pytest

from aicad import (M3, M3_FLAT, M3_HEATSET, M4, M4_FLAT, Assembly, Box, Cylinder, Datum, Extrude, Holes, N, Part, Pose,
                   Sketch, build, deg, hole, mm, no_interference, xyz)
from aicad.core.graph import ModelError
from aicad.errors import AicadError, UnknownRoleError
from aicad.kits import fdm
from aicad.profile import Profile
from aicad.kits.structure import Load, Support, holds_ok

PETG = Profile(process="fdm", material="petg")


class BasePlate(Part):
    """A 400 x 200 x 10mm PETG plate: too long for a 220mm bed."""

    process = "fdm"
    material = "petg"

    def build(self):
        self.plate = Box(400 * mm, 200 * mm, 10 * mm)
        self.left_frame = Datum.frame(at=(-200 * mm, 0 * mm, 5 * mm), normal="-x")
        self.right_frame = Datum.frame(at=(200 * mm, 0 * mm, 5 * mm), normal="+x")
        self.port("left_end", self.left_frame)
        self.port("right_end", self.right_frame)


def _machine(seam="lap", screws=M3_FLAT, push=0.0, apart=False):
    class Machine(Assembly):
        def build(self):
            self.base = fdm.split(BasePlate(), at=[xyz(x=0 * mm)], seam=seam, screws=screws, pitch=30 * mm)

        def checks(self):
            if apart:
                yield no_interference(self.base[0], self.base[1])
            if push:
                yield holds_ok(self.base, loads=Load(self.base[1].right_end, (0 * N, 0 * N, -push * N), kind="short"),
                            supports=Support(self.base[0].left_end, "fixed"))

    return Machine()


@pytest.fixture(scope="module")
def lap():
    return build(_machine(), PETG)


def test_the_pieces_fit_the_bed_and_the_seam_screws_fit(lap):
    from aicad.kernel.faces import bounds

    assert lap.ok and not [d for d in lap.diagnostics if d.code == "exceeds-build-volume"]
    spans = {name: bounds(b.shape)[3] - bounds(b.shape)[0] for name, b in lap.built.children.items()}
    assert spans == {"base_0": pytest.approx(215.0), "base_1": pytest.approx(215.0)}  # 400/2 + 15 (3 x 10 / 2)
    [seam] = [c for c in lap.checks if c.name == "base seam 0: screw_fits"]
    assert seam.passed and "past the nut" in seam.message
    piece = lap.built.children["base_1"].part
    assert piece.print_direction == (0, 0, -1) and lap.built.children["base_0"].part.print_direction is None


class Strip(BasePlate):
    """A 400 x 40 x 10mm strip, a port on its top at its middle: two seam screws."""

    def build(self):
        self.plate = Box(400 * mm, 40 * mm, 10 * mm)
        self.left_frame = Datum.frame(at=(-200 * mm, 0 * mm, 5 * mm), normal="-x")
        self.right_frame = Datum.frame(at=(200 * mm, 0 * mm, 5 * mm), normal="+x")
        self.middle_frame = Datum.frame(at=(0 * mm, 0 * mm, 10 * mm), normal="+z")
        self.port("left_end", self.left_frame)
        self.port("right_end", self.right_frame)
        self.port("middle", self.middle_frame)


def _bridged(push):
    """The strip split at its middle, held fixed at both ends, pushed down on the seam: the seam's moment (about
    FL/8) is the couple across its plies."""

    class Bridge(Assembly):
        def build(self):
            self.strip = fdm.split(Strip(), at=[xyz(x=0 * mm)])

        def checks(self):
            yield holds_ok(self.strip, loads=Load(self.strip[1].middle, (0 * N, 0 * N, -push * N), kind="short"),
                        supports=[Support(self.strip[0].left_end, "fixed"), Support(self.strip[1].right_end, "fixed")])

    [c] = [c for c in build(Bridge(), PETG).checks if c.name.startswith("holds")]
    return c


def test_holds_takes_the_seam_as_a_joint_and_names_its_couple():
    light = _bridged(20.0)
    assert light.passed, light.message
    # the current frame model (Fix B: a lap's couple is its screws' in-plane force) rates the seam at x0.75 under
    # 120N, where the 5mm plies already fail; at 200N the seam fails too (x1.29, pull and shear)
    heavy = _bridged(200.0)
    # the heads' piece first: the upper ply's screws (strip_1) into the lower ply's nuts (strip_0)
    assert not heavy.passed and "the joint strip_1–strip_0 (2 M3), a lap: the couple across this seam" in heavy.message
    assert any("no seam test data" in i.source for i in heavy.inputs if i.name.startswith("strip_1–strip_0"))


def _names(result, piece):
    return {f.name for f in result.built.children[piece].part.features}


@pytest.fixture(scope="module")
def keyed():
    return build(_machine("dovetail", apart=True), PETG)


def test_pins_and_dovetail_keys(keyed):
    from aicad.kernel.faces import bounds

    pins = build(_machine("pins"), PETG)
    assert pins.ok and "seam_pins_0" in _names(pins, "base_0") and "seam_pins_0" in _names(pins, "base_1")
    assert keyed.ok, [d.message for d in keyed.diagnostics if d.level == "error"]
    assert any(name.startswith("seam_key_0_") for name in _names(keyed, "base_1"))
    # the keys stand 6mm (2 x d) past the upper ply's end at x -15, into base_0's sockets
    assert bounds(keyed.built.children["base_1"].shape)[0] == pytest.approx(-21.0)
    # so base_1 is 221mm long, over a 220mm bed: the help says to leave room for the keys (review T9 minor 1)
    [over] = [d for d in keyed.diagnostics if d.code == "exceeds-build-volume"]
    assert over.path.endswith("base_1")


def test_socket_heads_get_counterbores():
    built = build(_machine(screws=M3), PETG)
    assert built.built.children["base_1"].part.seam_screws_0.spec.seat == "counterbore"
    # base_1 prints upside down: each counterbore's floor is a ring printed over the bore, allowed on the seam's
    # screws alone, with its span
    overhangs = [d for d in built.diagnostics if d.code == "potential-overhang"]
    assert overhangs and all(d.suppressed_reason and "a 6mm bridge round its 3.4mm bore" in d.suppressed_reason for d in overhangs)
    # under the head from the counterbore's floor (3.2mm down): an M3x6 stays inside the 10mm plate (an M3x10 stood
    # 3.2mm out of its underside)
    [seam] = [c for c in built.checks if c.name == "base seam 0: screw_fits"]
    assert seam.passed and "M3x6 " in seam.message


def test_the_keys_sit_in_sockets_with_play(keyed, lap):
    """A key fills only its own piece: the other piece's socket is cut down from its top to the plies' joint, [fits]
    clearance wider than the key, so the pieces share no volume and fall short of the lap's by the play."""
    from aicad.kernel.faces import volume

    [apart] = [c for c in keyed.checks if c.name.startswith("no_interference")]
    assert apart.passed, apart.message

    def total(result):
        return sum(volume(b.shape) for b in result.built.children.values())

    assert 0 < total(lap) - total(keyed) < 500  # the sockets' play, about 140mm³ round six keys


def _tip(through, into, length, thick):
    """`(the screw's tip above the plate's underside, the most it may be there to pass its nut by a pitch, the wall
    over the nut, under the seat)`, mm, read from the holes' specs: the tip is `length` below where the screw's length
    is counted from (`bearing_depth`), the nut pulled to its pocket's end."""
    from aicad.hole.checks import bearing_depth

    screw = through.item
    pocket = into.segments[0].length.value
    tip = thick - bearing_depth(through) - length
    return tip, pocket - screw.nut_h.value - screw.pitch.value, thick / 2 - pocket, \
        thick / 2 - through.seat_length.value


def test_the_screws_stay_inside_the_plate(lap):
    """The default seam's M3_FLAT: the longest stock screw whose tip stays inside the 10mm plate (an M3x10 stood
    0.2mm out of it, its head 0.2mm down), its head sunk and its nut's pocket deepened to leave equal walls over the
    nut and under the countersink (1.72mm each)."""
    [seam] = [c for c in lap.checks if c.name == "base seam 0: screw_fits"]
    assert "M3x8 " in seam.message
    [seat] = [c for c in lap.checks if c.name == "seam_screws_0: under seat"]
    assert "under seat 1.72mm" in seat.message
    nuts = lap.built.children["base_0"].part.seam_nuts_0.spec
    assert nuts.segments[0].length.value == pytest.approx(3.28)  # 5mm ply less the 1.72mm wall over the nut
    # the built holes put the M3x8's tip 0.38mm above the underside, 0.38mm past the nut's pitch (review T9 minor 8)
    screws = lap.built.children["base_1"].part.seam_screws_0.spec
    tip, most, over, under = _tip(screws, nuts, 8.0, 10.0)
    assert 0 < tip <= most + 1e-9 and over == pytest.approx(1.72) and under == pytest.approx(1.72)


@pytest.mark.parametrize("screw", [M3_FLAT, M3, M4_FLAT, M4])
def test_the_kit_never_picks_a_screw_out_of_the_plate(screw):
    """Every plate thickness from 6 to 20mm: the length the kit picks keeps its tip inside the plate, past its nut by
    a pitch, and a [fdm] min_wall over the nut and under the seat, or it picks none (review T9-I1: on 6 to 10mm
    plates it fell back to a screw standing out of the underside)."""
    from aicad import hole

    picked = []
    for half_mm in range(12, 41):
        thick = half_mm / 2
        got = fdm._fastening(screw, thick, "nut_trap", None)
        if got is None:
            continue
        length, pocket, recess = got
        seat = "countersink" if screw.head == "flat" else "counterbore"
        through = hole.clearance(screw, seat=seat, recess=None if recess is None else recess * mm)
        tip, most, over, under = _tip(through, hole.nut_trap(screw, depth=pocket * mm), length, thick)
        assert 0 <= tip <= most + 1e-9 and min(over, under) >= 0.8 - 1e-9, (thick, length, tip, most, over, under)
        picked.append(thick)
    assert picked and picked == [t / 2 for t in range(int(2 * picked[0]), 41)]  # every plate from the thinnest up


@pytest.mark.parametrize("screw, thick, need", [(M3_FLAT, 7, 8.5), (M3, 7, 8.5), (M4, 9, 10.5)])
def test_a_plate_too_thin_for_its_screws_is_refused(screw, thick, need):
    """No stock length keeps its tip in and its walls: refused at the line, naming the plate it needs."""
    class Thin(BasePlate):
        def build(self):
            self.plate = Box(400 * mm, 200 * mm, thick * mm)

    class Machine(Assembly):
        def build(self):
            self.base = fdm.split(Thin(), at=[xyz(x=0 * mm)], screws=screw)

    refused = build(Machine(), PETG)
    assert any(d.code == "bad-feature-args" and f"a plate at least {need:g}mm thick" in d.message
               for d in refused.diagnostics), [d.message for d in refused.diagnostics]
    assert fdm._fastening(screw, need, "nut_trap", None) is not None
    assert fdm._fastening(screw, need - 0.5, "nut_trap", None) is None


class Thick(BasePlate):
    """A 400 x 100 x 20mm plate: a 10mm ply takes an M3 insert's 6.7mm hole."""

    def build(self):
        self.plate = Box(400 * mm, 100 * mm, 20 * mm)


def test_inserts_go_in_from_the_lapped_face():
    class Inserted(Assembly):
        def build(self):
            self.base = fdm.split(Thick(), at=[xyz(x=0 * mm)], fastener="insert")

    built = build(Inserted(), PETG)
    assert built.ok, [d.message for d in built.diagnostics if d.level == "error"]
    [seam] = [c for c in built.checks if c.name == "base seam 0: screw_fits"]
    assert seam.passed and "insert hole" in seam.message
    assert built.built.children["base_0"].part.seam_nuts_0.spec.purpose == "insert"

    class TooThin(Assembly):
        def build(self):
            self.base = fdm.split(BasePlate(), at=[xyz(x=0 * mm)], fastener="insert")

    refused = build(TooThin(), PETG)
    assert any("use fastener='nut_trap'" in d.message and "at least 15mm thick" in d.message
               and d.code == "bad-feature-args" for d in refused.diagnostics)


class Curved(Part):
    process = "fdm"

    def build(self):
        self.body = Extrude(Sketch.circle(150 * mm), 10 * mm)  # 8mm before Fix C2: too thin for an M3_FLAT seam


@pytest.mark.parametrize("kw, words", [
    ({"seam": "glue"}, "seam is 'lap', 'dovetail' or 'pins'"),
    ({"at": [xyz(z=5 * mm)]}, "planes as xyz(x=...) or xyz(y=...)"),
    ({"at": [xyz(x=300 * mm)]}, "each plane must cut the part"),
    ({"at": []}, "at takes one plane or more"),
    ({"extent": ((0, 0), (1, 1))}, "extent is ((x0, y0, z0), (x1, y1, z1))"),
    # review T9-I2: laps that would overlap, or run past the part's end
    ({"at": [xyz(x=-10 * mm), xyz(x=10 * mm)]}, "x=-10mm and x=10mm are 20mm apart, closer than their laps need "
                                                 "(30mm): cut at x=20mm or further"),
    ({"at": [xyz(x=190 * mm)]}, "the lap at x=190mm runs past the part's end at x=200mm: cut at x=185mm or "
                                "further in"),
    ({"at": [xyz(x=180 * mm)], "seam": "dovetail"}, "cut at x=179mm or further in"),
    # review T9 minor 3: too narrow for two screws
    ({"extent": ((-200, -8, 0), (200, 8, 10))}, "too short for two M3_FLAT"),
])
def test_refusals_name_the_fix(kw, words):
    args = {"at": [xyz(x=0 * mm)], **kw}

    class Bad(Assembly):
        def build(self):
            self.base = fdm.split(BasePlate(), **args)

    result = build(Bad(), PETG)
    assert not result.ok and any(words in d.message and d.code == "bad-feature-args" for d in result.diagnostics)


def test_a_piece_split_again_is_refused():
    """Review T9-I3: a piece of a split is not split again (its seams' holes and its print direction are its
    split's): both axes are cut in one call."""
    class Again(Assembly):
        def build(self):
            self.a = fdm.split(BasePlate(), at=[xyz(x=0 * mm)])
            self.b = fdm.split(self.a[0], at=[xyz(y=0 * mm)])

    refused = build(Again(), PETG)
    assert any(d.code == "bad-feature-args" and "a piece of another fdm.split (a_0)" in d.message
               and "at=[xyz(x=...), xyz(y=...)]" in d.message for d in refused.diagnostics), \
        [d.message for d in refused.diagnostics]


def test_a_template_assigned_or_split_already_is_refused():
    """Review T9 minor 2: a template already assigned stays a child overlapping its pieces; one split twice
    makes two sets of pieces."""
    class Assigned(Assembly):
        def build(self):
            self.t = BasePlate()
            self.base = fdm.split(self.t, at=[xyz(x=0 * mm)])

    class Twice(Assembly):
        def build(self):
            plate = BasePlate()
            self.a = fdm.split(plate, at=[xyz(x=0 * mm)])
            self.b = fdm.split(plate, at=[xyz(x=50 * mm)])

    for machine, words in ((Assigned(), "already assigned as t"), (Twice(), "already split")):
        refused = build(machine, PETG)
        assert any(d.code == "bad-feature-args" and words in d.message for d in refused.diagnostics), \
            [d.message for d in refused.diagnostics]


class Wide(BasePlate):
    """A 400 x 300 x 10mm plate: too long for a 220mm bed on both axes."""

    def build(self):
        self.plate = Box(400 * mm, 300 * mm, 10 * mm)


@pytest.fixture(scope="module")
def grid():
    class Machine(Assembly):
        def build(self):
            self.base = fdm.split(Wide(), at=[xyz(x=0 * mm), xyz(y=0 * mm)])

        def checks(self):
            pieces = self.base.pieces
            for k, a in enumerate(pieces):
                for b in pieces[k + 1:]:
                    yield no_interference(a, b)

    return build(Machine(), PETG)


def test_both_axes_in_one_call(grid):
    """Four pieces, x then y (base_<i>_<j>), each on the bed, sharing no volume and leaving no gap: where the seams
    cross, the lap across x runs on through the crossing for the pieces before the y cut (j 0), those after stop
    short of it. Each piece keeps one ply on every seam (the lower when i + j is even), so every tongue lies on the
    bed; each seam has its own screws, checked."""
    from aicad.kernel.faces import bounds
    from aicad.hole.kernel.hole_checks import Rays

    assert grid.ok, [d.message for d in grid.diagnostics if d.level in ("error", "warning")]
    assert not [d for d in grid.diagnostics if d.level == "warning"]
    children = grid.built.children
    assert sorted(children) == ["base_0_0", "base_0_1", "base_1_0", "base_1_1"]
    for name, unit in children.items():
        box = bounds(unit.shape)
        assert box[3] - box[0] <= 220 and box[4] - box[1] <= 220, name
    assert [children[n].part.print_direction for n in sorted(children)] == [None, (0, 0, -1), (0, 0, -1), None]
    apart = [c for c in grid.checks if c.name.startswith("no_interference")]
    assert len(apart) == 6 and all(c.passed for c in apart), [c.message for c in apart if not c.passed]
    seams = [c for c in grid.checks if c.name.startswith("base seam")]
    assert len(seams) == 4 and all(c.passed for c in seams), [c.message for c in seams if not c.passed]
    assert "base seam 0 (base_0_0–base_1_0): screw_fits" in [c.name for c in seams]
    # every point of the plate, off the screws' lines, in each ply, is in exactly one piece: the crossing too
    rays = {name: Rays(unit.shape) for name, unit in children.items()}
    for x in (-150, -12, -7, 7, 12, 150):
        for y in (-120, -12, -7, 7, 12, 120):
            for z in (2.5, 7.5):
                holders = [name for name, ray in rays.items() if ray.inside((x, y, z))]
                assert len(holders) == 1, ((x, y, z), holders)


def test_a_part_without_boxes_takes_extent():
    class NoBoxes(Assembly):
        def build(self):
            self.disc = fdm.split(Curved(), at=[xyz(x=0 * mm)])

    refused = build(NoBoxes(), PETG)
    assert any("give extent=" in d.message for d in refused.diagnostics)

    class Given(Assembly):
        def build(self):
            self.disc = fdm.split(Curved(), at=[xyz(x=0 * mm)], extent=((-150, -150, 0), (150, 150, 10)))

    assert build(Given(), PETG).ok


def test_help_fdm():
    from aicad.cli import main

    text = fdm.fdm_text()
    assert "fdm.split" in text and "across its layers" in text and "the couple across" in text
    # Fix C2: both axes in one call; the rigid bound pries. The final review's m6: the plies or the screws give first
    # (the probe's plies x1.03-1.55, its screws x3.21)
    assert "cut both axes in one call" in text and "a lap's plies or" in text and "holds names both" in text
    assert "in the rigid bound the lap grips its plies and the moment pries the screws" in text
    assert main(["help", "fdm"]) == 0

    import anyio

    from aicad.mcp_server import INSTRUCTIONS, create_server
    FDM_URI = "aicad://reference/fdm"  # a kit's topic (the core names no kit's URI)

    [served] = list(anyio.run(create_server().read_resource, FDM_URI))
    assert served.content == text and FDM_URI in INSTRUCTIONS


def test_the_tree_records_the_pieces():
    """The template is consumed (never assigned, not refused); the call's code names each piece, and a template
    placed by .at() places its pieces."""
    from aicad import Pose
    from aicad.kernel.faces import bounds
    from aicad.tree import part_tree

    class Placed(Assembly):
        def build(self):
            self.base = fdm.split(BasePlate().at(Pose(0 * mm, 50 * mm)), at=[xyz(x=0 * mm)])

    machine = _machine()
    machine.record()
    [call] = part_tree(machine, PETG)["kit_calls"]
    assert call["code"] == ["self.base_0 = BasePlatePiece0()", "self.base_1 = BasePlatePiece1()"]
    placed = Placed()
    built = build(placed, PETG)
    assert built.ok and bounds(built.built.children["base_1"].shape)[1] == pytest.approx(-50.0)
    [call] = part_tree(placed, PETG)["kit_calls"]
    assert call["code"][0].startswith("self.base_0 = BasePlatePiece0()  # placed as its template, by .at() at ")


def test_the_cache_keys_a_piece_by_its_seams():
    """Two splits of one template make pieces of one class name from the template's module: the build cache keys
    each by its seams (`fdm_split`, plain class state), so a changed seam= never replays the other's body."""
    from aicad.cache import part_key

    pieces = []
    for seam in ("lap", "dovetail"):
        machine = _machine(seam)
        machine.record()
        pieces.append(machine.children["base_1"])
    keys = [part_key(p, PETG) for p in pieces]
    assert None not in keys and keys[0] != keys[1]


class Inserts(Part):
    """A 360 x 400 x 10mm PETG plate, M3 heat-set inserts from its top each side of x=0 (`inserts`: two at -100mm,
    one at 100mm) and two at 120mm (`right`)."""

    process = "fdm"
    material = "petg"

    def build(self):
        self.plate = Box(360 * mm, 400 * mm, 10 * mm)
        self.top = Datum.frame(at=(0 * mm, 0 * mm, 10 * mm), normal="+z")
        self.inserts = Holes(hole.insert(M3_HEATSET), at=[xyz(x=-100 * mm, y=-50 * mm), xyz(x=100 * mm, y=0 * mm),
                                                          xyz(x=-100 * mm, y=50 * mm)]).through(self.top)
        self.right = Holes(hole.insert(M3_HEATSET), at=[xyz(x=120 * mm, y=y) for y in (-80 * mm, 80 * mm)]).through(
            self.top)
        self.allow("potential-overhang", on=self.right, reason="the odd piece prints upside down")


def test_each_piece_keeps_the_holes_on_it():
    """A piece keeps the template's holes that meet it (its slab and its lap), each check reading material: those
    on another piece are gone, a Holes with none on it with them, and naming one there says which piece holds it."""
    class Machine(Assembly):
        def build(self):
            self.base = fdm.split(Inserts(), at=[xyz(x=0 * mm)])

    machine = Machine()
    result = build(machine, PETG)
    assert result.ok, [c.message for c in result.checks if not c.passed] + [d.message for d in result.diagnostics]
    left, right = machine.base[0], machine.base[1]
    assert [(p.x, p.y) for p in left.inserts.at] == [(-100, -50), (-100, 50)]
    assert [(p.x, p.y) for p in right.inserts.at] == [(100, 0)] and len(right.right.at) == 2
    assert not hasattr(left, "right")
    with pytest.raises(UnknownRoleError, match=r"right's holes lie on base_1: self\.base\[1\]\.right"):
        left.right


def test_holding_names_the_piece_a_holes_lies_on():
    """`self.base.holding(name)`: the one piece holding the template's Holes `name`; refused, naming each piece's,
    when its holes lie on several, and naming the template's Holes when it has none of that name."""
    class Machine(Assembly):
        def build(self):
            self.base = fdm.split(Inserts(), at=[xyz(x=0 * mm)])

    machine = Machine()
    machine.record()
    assert machine.base.holding("right") is machine.base[1]
    for name, words in (("inserts", "the holes of inserts lie on base_0 and base_1: name each piece's, "
                                    "self.base[0].inserts, self.base[1].inserts"),
                        ("left", "Inserts has no Holes 'left' (its Holes: inserts, right)")):
        with pytest.raises(ModelError, match=re.escape(words)):
            machine.base.holding(name)


class Offsets(BasePlate):
    """BasePlate with a hole given as (u, v) on its top: fdm.split cannot tell which piece it lies on."""

    def build(self):
        super().build()
        self.top = Datum.frame(at=(0 * mm, 0 * mm, 10 * mm), normal="+z")
        self.bolt = Holes(hole.clearance(M3), at=[(50 * mm, 0 * mm)]).through(self.top)


def test_a_hole_given_as_u_v_is_refused():
    class Bad(Assembly):
        def build(self):
            self.base = fdm.split(Offsets(), at=[xyz(x=0 * mm)])

    result = build(Bad(), PETG)
    assert not result.ok and any(d.code == "bad-feature-args" and "Offsets.bolt" in d.message
                                 and "xyz(x=..., y=...)" in d.message for d in result.diagnostics), \
        [d.message for d in result.diagnostics]


# --- the plate's extent (the A1 after-probe 3's stuck point 9: standoffs on the template made the plate read 15mm
# thick, and a seam screw failed `bad-hole` naming no cause) ----------------------------------------------------------

class Standoffs(BasePlate):
    """BasePlate with two 5mm standoffs on its top, well away from the seam at x=0."""

    def build(self):
        super().build()
        self.posts = Cylinder(4 * mm, 5 * mm).at_each([Pose(100 * mm, 50 * mm, 10 * mm),
                                                       Pose(140 * mm, 50 * mm, 10 * mm)])


def _split(template, **kw):
    class Machine(Assembly):
        def build(self):
            self.base = fdm.split(template(), at=[xyz(x=0 * mm)], **kw)

    return build(Machine(), PETG)


def test_an_extent_raised_by_what_stands_on_the_plate_is_refused_naming_it():
    result = _split(Standoffs)
    [refused] = [d for d in result.diagnostics if d.code == "bad-feature-args"]
    for words in ("fdm.split took Standoffs as 15mm thick (z 0 to 15mm, from its Boxes and Cylinders: "
                  "Standoffs.posts reaches up to z 15mm)", "the seam at x=0mm has 10mm of it at its screws (z 0 to "
                  "10mm)", "extent=((-200, -100, 0), (200, 100, 10))"):
        assert words in refused.message, refused.message
    assert not [d for d in result.diagnostics if d.code == "bad-hole"]
    assert _split(Standoffs, extent=((-200, -100, 0), (200, 100, 10))).ok  # the extent it names builds


class Plus(Part):
    """Two crossing bars, 10mm thick: a cut across one bar runs on into the empty corners."""

    process = "fdm"
    material = "petg"

    def build(self):
        self.across = Box(400 * mm, 60 * mm, 10 * mm)
        self.along = Box(60 * mm, 300 * mm, 10 * mm)


def test_a_seam_screw_off_the_part_is_refused():
    class Machine(Assembly):
        def build(self):
            self.base = fdm.split(Plus(), at=[xyz(x=-120 * mm)])

    result = build(Machine(), PETG)
    [refused] = [d for d in result.diagnostics if d.code == "bad-feature-args"]
    assert "the seam at x=-120mm has a screw at (-120, -144)mm where Plus has no material" in refused.message, \
        refused.message
    assert "cuts each plane across the whole part" in refused.message


def test_a_seam_hole_too_deep_for_the_plate_names_the_extent_it_was_sized_for():
    """A given extent= thicker than the plate (the kit cannot read the plate then): the seam hole's bad-hole names
    the plate the seam was sized for and extent=."""
    result = _split(BasePlate, extent=((-200, -100, 0), (200, 100, 15)))
    bad = [d for d in result.diagnostics if d.code == "bad-hole"]
    assert bad and all("fdm.split sized seam 0 for a plate 15mm thick (z 0 to 15mm, its extent)" in d.message
                       and "extent=" in d.message for d in bad), [d.message for d in result.diagnostics]


class OwnPosts(BasePlate):
    """BasePlate whose posts stand on piece 1 alone (its `fdm_split` key): the part itself has none."""

    def build(self):
        super().build()
        piece = getattr(type(self), "fdm_split", None)
        if piece and piece[0] == "1":
            self.posts = Cylinder(4 * mm, 5 * mm).at_each([Pose(100 * mm, 50 * mm, 10 * mm)])


def test_a_post_built_on_its_own_piece_leaves_the_extent_alone():
    from aicad.kernel.faces import bounds

    result = _split(OwnPosts)
    assert result.ok, [d.message for d in result.diagnostics if d.level == "error"]
    heights = {name: bounds(b.shape)[5] for name, b in result.built.children.items()}
    assert heights == {"base_0": pytest.approx(10.0), "base_1": pytest.approx(15.0)}


def test_help_fdm_says_what_the_extent_reads_and_names_fdm_split():
    text = fdm.fdm_text()
    for words in ("everything on the plate counts (a standoff, a boss)", "type(self).fdm_split",
                  "the piece's key"):
        assert words in text, words


@pytest.mark.parametrize("sizes", [{"pitch": 0 * mm}, {"overlap": 0 * mm}, {"overlap": -5 * mm}])
def test_a_split_s_pitch_and_overlap_are_above_zero(sizes):
    """#136: a pitch of 0 divided by zero, and a negative overlap made screws in thin air."""
    class Long(Part):
        process = "fdm"

        def build(self):
            self.plate = Box(120 * mm, 60 * mm, 10 * mm)

    with pytest.raises(AicadError) as e:
        fdm.split(Long(), at=[xyz(x=0 * mm)], **sizes)
    assert e.value.code == "invalid-size"


def test_a_turned_cylinder_takes_its_own_width_on_the_plate():
    """#71: a disk turned 45deg read as its box's corners, 1.41 x its width."""
    class Disk(Part):
        def build(self):
            self.body = Cylinder(10 * mm, 3 * mm).at(0 * mm, 0 * mm, turn=45 * deg)

    lo, hi = fdm.plate_extent(Disk())
    assert (*lo[:2], *hi[:2]) == pytest.approx((-10, -10, 10, 10))
