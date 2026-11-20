"""M2d Task 6, round 2 revisions: the lint `load-unsupported` (a stated load
on a face that bears on nothing), and `load-across-layers` tuned (its column
grid confined to the face itself, so a ring rim pressed toward the bed
qualifies; a datum port read by the faces it lies on).

Oracles are the closed-form positions written in each docstring here."""
from pathlib import Path

import pytest

from aicad import Assembly, Box, Datum, Extrude, Part, Shell, Sketch, build, build_file, deg, mm
from aicad.lints import lints

T = 12 * mm


def of(result, code):
    return [d for d in result.diagnostics if d.code == code]


# --- load-unsupported -----------------------------------------------------------------------------------


class Wall(Part):
    """A 300 x 12 x 200mm wall standing on z = 0; its bottom edge is `foot`, loaded "up" (the floor holds the box
    up through it)."""

    process = "none"
    material = "plywood"

    def build(self):
        self.board = Box(300 * mm, T, 200 * mm)
        self.port("foot", self.board.bottom, load="up")


class Panel(Part):
    """A 276 x 276 x 12mm bottom panel: `floor` (its top, the toys stand on it, "down") and `feet` (its underside,
    "up")."""

    process = "none"
    material = "plywood"
    feet = True

    def build(self):
        self.board = Box(276 * mm, 276 * mm, T)
        self.port("floor", self.board.top, load="down")
        if self.feet:
            self.port("feet", self.board.bottom, load="up")


class Tub(Assembly):
    """Four walls (x and y -150..150, z 0..200) round a bottom panel at z = `raised` (10mm: storage_box-1's
    panel, 10mm above the floor; 0: on it), held 0.2mm clear of the walls (as in a groove with clearance)."""

    raised = 10.0
    feet = True

    def build(self):
        self.front = Wall().at(0 * mm, -144 * mm, 0 * mm)
        self.back = Wall().at(0 * mm, 144 * mm, 0 * mm, turn=180 * deg)
        self.left = Wall().at(-144 * mm, 0 * mm, 0 * mm, turn=-90 * deg)
        self.right = Wall().at(144 * mm, 0 * mm, 0 * mm, turn=90 * deg)
        self.bottom = type("Panel", (Panel,), {"feet": self.feet})().at(0 * mm, 0 * mm, self.raised * mm)


def _tub(**attrs):
    return type("Tub", (Tub,), attrs)()


def test_a_support_load_on_a_raised_bottom_fires_with_how_far_up_it_is():
    # storage_box-1: `bottom.feet` on a panel 10mm above the floor; the walls' bottom edges are on it (z = 0)
    [d] = of(build(_tub()), "load-unsupported")
    assert d.level == lints()["load-unsupported"].level == "warning"
    assert d.path == "tub.bottom.feet"
    assert d.message.startswith("nothing bears on tub.bottom.feet: no part of tub touches its face, and it lies 10mm "
                                "inside tub's outer face along -z (where a floor or wall would be)")
    assert "state the load where the parts touch" in d.message
    assert d.measured.value == pytest.approx(10.0, abs=1e-6)


def test_the_walls_feet_on_the_floor_and_the_floor_carrying_toys_do_not():
    assert of(build(_tub(feet=False)), "load-unsupported") == []  # walls' feet at z = 0; bottom.floor a payload
    assert of(build(_tub(raised=0.0)), "load-unsupported") == []  # the bottom down on the floor too


class Strip(Part):
    """A 300 x 18 x 40mm strip (x, y, z), its wall-side face at -y: `wall` loaded `load`."""

    process = "none"
    material = "plywood"
    load = "up"

    def build(self):
        self.board = Box(300 * mm, 18 * mm, 40 * mm)
        self.port("wall", self.board.front, load=self.load)


class Rack(Assembly):
    """A 300 x 100 x 400mm cabinet (y 0..100) and a strip on its back (y -18..0, z 300..340): the strip's
    wall-side face (y = -18) is the assembly's back, against the wall."""

    load = "up"

    def build(self):
        self.cabinet = Cabinet().at(0 * mm, 50 * mm, 0 * mm)
        self.strip = type("Strip", (Strip,), {"load": self.load})().at(0 * mm, -9 * mm, 300 * mm)


class Cabinet(Part):
    process = "none"
    material = "plywood"

    def build(self):
        self.body = Box(300 * mm, 100 * mm, 400 * mm)


def test_a_wall_face_loaded_up_does_not_fire_and_loaded_down_does():
    # round 1's spice_rack-1: the cleat's wall-side face, loaded "down": a wall holds a part up, never down
    assert of(build(type("Rack", (Rack,), {"load": "up"})()), "load-unsupported") == []
    [d] = of(build(type("Rack", (Rack,), {"load": "down"})()), "load-unsupported")
    assert d.path == "rack.strip.wall"
    assert d.message.startswith("nothing bears on rack.strip.wall: no part of rack touches its face, and its load "
                                "(-z) points down on a face at rack's outside (normal -y)")


class Seated(Assembly):
    """A shelf board (300 x 200 x 18mm) resting on a bearer (300 x 20 x 20mm): the shelf's underside touches it."""

    def build(self):
        self.bearer = Bearer().at(0 * mm, 0 * mm, 100 * mm)
        self.shelf = Shelf().at(0 * mm, 0 * mm, 120 * mm)


class Bearer(Part):
    process = "none"

    def build(self):
        self.body = Box(300 * mm, 20 * mm, 20 * mm)


class Shelf(Part):
    process = "none"

    def build(self):
        self.board = Box(300 * mm, 200 * mm, 18 * mm)
        self.port("underside", self.board.bottom, load="up")


def test_a_face_that_touches_another_part_does_not_fire():
    assert of(build(Seated()), "load-unsupported") == []


class AllowedPanel(Panel):
    def build(self):
        super().build()
        self.allow("load-unsupported", on=self.ports["feet"], reason="a test: the panel's feet")


def test_a_single_part_is_never_checked_and_it_can_be_allowed_on_the_port():
    assert of(build(Panel()), "load-unsupported") == []  # one part: every load is the world's
    assert lints()["load-unsupported"].processes is None

    class Allowed(Tub):
        def build(self):
            self.front = Wall().at(0 * mm, -144 * mm, 0 * mm)
            self.back = Wall().at(0 * mm, 144 * mm, 0 * mm, turn=180 * deg)
            self.bottom = AllowedPanel().at(0 * mm, 0 * mm, 10 * mm)

    [d] = of(build(Allowed()), "load-unsupported")
    assert d.suppressed_reason == "a test: the panel's feet"


# --- load-across-layers, tuned ----------------------------------------------------------------------------


class Tray(Part):
    """A 70 x 40 x 20mm tub (Box, then Shell open at the top, 2mm walls), printed open side up; its rim loaded
    `load`."""

    process = "fdm"
    load = "down"

    def build(self):
        self.body = Box(70 * mm, 40 * mm, 20 * mm)
        self.cavity = Shell(self.body.top, 2 * mm)
        self.port("rim", self.cavity.rim, load=self.load)


def test_a_ring_rim_pressed_toward_the_bed_is_a_column():
    # every point of the 2mm rim has the wall under it, down to the floor's underside (the bed)
    assert of(build(Tray()), "load-across-layers") == []


def test_a_peeling_load_on_the_rim_still_fires():
    [d] = of(build(type("Tray", (Tray,), {"load": "up"})()), "load-across-layers")
    assert d.path == "tray.rim"


class Cap(Part):
    """A 2mm plate (70 x 40mm, z 0..2) with a lip ring on top (66 x 36 x 3mm, 1.6mm walls), printed plate down;
    its seat a datum on the plate's top (z = 2), loaded down: the rim of a case presses there."""

    process = "fdm"

    def build(self):
        self.plate = Box(70 * mm, 40 * mm, 2 * mm)
        self.lip = Box(66 * mm, 36 * mm, 3 * mm).on(self.plate.top)
        self.pocket = Extrude(Sketch.rect(62.8 * mm, 32.8 * mm).on(self.lip.top), 3 * mm, cut=True)
        self.top_plane = Datum.offset(self.origin, 2 * mm)
        self.port("seat", self.top_plane, load="down")


def test_a_datum_seat_is_read_by_the_faces_it_lies_on():
    # the plate's top round the lip lies in the datum's plane, the plate under it down to the bed
    assert of(build(Cap()), "load-across-layers") == []


# --- the practice attempts it was written for --------------------------------------------------------------

PRACTICE = Path(__file__).parents[2] / "docs" / "superpowers" / "practice" / "m2d"


@pytest.mark.parametrize("attempt, fires", [
    ("round-2/storage_box-1", ["toy_box.bottom.feet"]),  # the support load on a panel 10mm above the floor
    ("round-1/spice_rack-1", ["spice_rack.cleat.hook"]),  # the cleat's wall-side face loaded "down"
    ("round-2/storage_box-2", []),  # a "yes": the walls' bottom edges carry the box
    ("round-2/spice_rack-2", []),  # a "yes": the cleat's wall face "up", the cabinet strip's face "down"
])
def test_the_practice_attempts(attempt, fires):
    root = PRACTICE / attempt
    [part] = sorted((root / "parts").glob("*.py"))
    result = build_file(f"parts/{part.name}", root=root)
    assert result.built is not None, str(result)
    assert [d.path for d in of(result, "load-unsupported")] == fires
