"""fdm.split (E1 Task 9, spec §5, §9.2): a plate larger than the bed cut into pieces that each fit it, joined by a
half-lap (pins, dovetail keys) whose screws the kit sizes and checks; holds() takes the seam as a joint and names its
couple; refusals name the fix; aicad help fdm."""
import pytest

from aicad import M3, M3_FLAT, Assembly, Box, Datum, Extrude, N, Part, Sketch, build, mm, no_interference, xyz
from aicad.kits import fdm
from aicad.profile import Profile
from aicad.structure import Load, Support, holds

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
                yield holds(self.base, loads=Load(self.base[1].right_end, (0 * N, 0 * N, -push * N), kind="short"),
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
            yield holds(self.strip, loads=Load(self.strip[1].middle, (0 * N, 0 * N, -push * N), kind="short"),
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


def test_socket_heads_get_counterbores():
    built = build(_machine(screws=M3), PETG)
    assert built.built.children["base_1"].part.seam_screws_0.spec.seat == "counterbore"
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
        self.body = Extrude(Sketch.circle(150 * mm), 8 * mm)


@pytest.mark.parametrize("kw, words", [
    ({"seam": "glue"}, "seam is 'lap', 'dovetail' or 'pins'"),
    ({"at": [xyz(z=5 * mm)]}, "planes as xyz(x=...) or xyz(y=...)"),
    ({"at": [xyz(x=0 * mm), xyz(y=0 * mm)]}, "one axis per call"),
    ({"at": [xyz(x=300 * mm)]}, "each plane must cut the part"),
    ({"extent": ((0, 0), (1, 1))}, "extent is ((x0, y0, z0), (x1, y1, z1))"),
])
def test_refusals_name_the_fix(kw, words):
    args = {"at": [xyz(x=0 * mm)], **kw}

    class Bad(Assembly):
        def build(self):
            self.base = fdm.split(BasePlate(), **args)

    result = build(Bad(), PETG)
    assert not result.ok and any(words in d.message and d.code == "bad-feature-args" for d in result.diagnostics)


def test_a_part_without_boxes_takes_extent():
    class NoBoxes(Assembly):
        def build(self):
            self.disc = fdm.split(Curved(), at=[xyz(x=0 * mm)])

    refused = build(NoBoxes(), PETG)
    assert any("give extent=" in d.message for d in refused.diagnostics)

    class Given(Assembly):
        def build(self):
            self.disc = fdm.split(Curved(), at=[xyz(x=0 * mm)], extent=((-150, -150, 0), (150, 150, 8)))

    assert build(Given(), PETG).ok


def test_help_fdm():
    from aicad.cli import main

    text = fdm.fdm_text()
    assert "fdm.split" in text and "across its layers" in text and "the couple across" in text
    assert main(["help", "fdm"]) == 0

    import anyio

    from aicad.mcp_server import FDM_URI, INSTRUCTIONS, create_server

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
