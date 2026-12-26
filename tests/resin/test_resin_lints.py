"""The resin lints (`aicad.kits.resin`), each on the smallest part that shows it, and the limits a part is held to: its
resin's own in `[materials.<name>]`, else the printer's `[sla]`."""
import math

import pytest

from aicad import M3, Assembly, Box, Chamfer, Extrude, Holes, Part, Sketch, build, deg, hole, max_overhang, min_wall, mm
from aicad.core.units import Quantity, mm2
from aicad.kernel.fab_export import export_fab
from aicad.kernel.faces import volume, volume_props
from aicad.kits import resin
from aicad.kits.resin.kernel.resin_layers import read
from aicad.kits.resin.resin_settings import SlaSettings, for_part
from aicad.materials import properties
from aicad.process import print_setting, processes
from aicad.profile import Profile, load_profile
from aicad.settings import ProfileError

SLA = '[project]\nprocess = "sla"\nmaterial = "resin_tough"\n'


def _profile(tmp_path, text: str = "") -> Profile:
    (tmp_path / "project.toml").write_text(SLA + text)
    return load_profile(tmp_path / "project.toml")


def _codes(result) -> set:
    return {d.code for d in result.diagnostics if d.code.startswith("sla-") and d.suppressed_reason is None}


def _of(result, code: str) -> list:
    return [d for d in result.diagnostics if d.code == code]


PRINTER = Profile(process="sla")


class Tunnel(Part):
    """A 30mm block with a square tunnel through it along y, `wide` across, its ceiling level."""

    wide = 24 * mm
    allowed = False

    def build(self):
        self.block = Box(30 * mm, 30 * mm, 30 * mm)
        self.lead = Chamfer(1 * mm, edges_of=self.block.bottom)
        self.tunnel = Extrude(Sketch.rect(self.wide, self.wide).on(self.block.front), cut=True)
        if self.allowed:
            self.allow("sla-supports-inside", on=self.tunnel, reason="a pick reaches the supports from both ends")


def test_a_level_ceiling_in_a_hole_wants_supports_inside_it_and_a_narrow_one_does_not():
    (d,) = _of(build(Tunnel(), PRINTER), "sla-supports-inside")
    assert "tunnel" in d.message and "[sla] max_bridge" in d.message
    assert d.measured.value == pytest.approx(24, abs=0.3)  # the ceiling's span
    narrow = type("Narrow", (Tunnel,), {"wide": 16 * mm})
    assert _codes(build(narrow(), PRINTER)) == set()


def test_supports_inside_is_allowed_on_the_hole_that_wants_them():
    allowed = type("Allowed", (Tunnel,), {"allowed": True})
    (d,) = _of(build(allowed(), PRINTER), "sla-supports-inside")
    assert d.suppressed_reason == "a pick reaches the supports from both ends"


def test_orientation_names_a_way_up_with_fewer_warnings():
    (d,) = _of(build(Tunnel(), PRINTER), "sla-orientation")
    assert d.level == "info" and d.message.startswith("print_direction = (")
    way = tuple(float(c) for c in d.message.split("(")[1].split(")")[0].split(","))
    turned = type("Turned", (Tunnel,), {"print_direction": way})
    assert "sla-supports-inside" not in _codes(build(turned(), PRINTER))


class Cup(Part):
    """A 30mm block bored Ø20 from the top, 26mm deep; `vent` opens a Ø4 hole into its floor's edge."""

    vent = False

    def build(self):
        self.block = Box(30 * mm, 30 * mm, 30 * mm)
        self.lead = Chamfer(1 * mm, edges_of=self.block.bottom)
        self.bore = Extrude(Sketch.circle(10 * mm).on(self.block.top), 26 * mm, cut=True)
        if self.vent:
            self.drain = Extrude(Sketch.circle(2 * mm).on(self.block.front, offset=(0 * mm, -9 * mm)), 10 * mm, cut=True)


def test_a_blind_bore_open_to_the_film_is_a_suction_cup_until_it_is_vented_at_its_floor():
    (d,) = _of(build(Cup(), PRINTER), "sla-suction-cup")
    assert "bore" in d.message and d.measured.value == pytest.approx(314, rel=0.03)
    vented = type("Vented", (Cup,), {"vent": True})
    assert "sla-suction-cup" not in _codes(build(vented(), PRINTER))


def test_a_hole_through_a_part_flat_on_the_plate_is_sealed_by_the_plate_and_a_tilt_opens_it():
    class Ring(Part):
        def build(self):
            self.block = Box(30 * mm, 30 * mm, 10 * mm)
            self.bore = Extrude(Sketch.circle(10 * mm).on(self.block.top), cut=True)

    assert "sla-suction-cup" in _codes(build(Ring(), PRINTER))
    tilted = type("Tilted", (Ring,), {"print_direction": (0, 0.5, 0.866)})
    assert "sla-suction-cup" not in _codes(build(tilted(), PRINTER))


def test_a_hollow_closed_all_round_traps_resin_at_any_size():
    class Sealed(Part):
        def build(self):
            self.block = Box(20 * mm, 20 * mm, 20 * mm)
            self.void = Extrude(Sketch.rect(5 * mm, 5 * mm).on(self.block.bottom, lift=-5 * mm), 5 * mm, cut=True)

    (d,) = _of(build(Sealed(), PRINTER), "sla-suction-cup")
    assert "closed all round" in d.message


def test_first_layers_wants_a_bevel_at_least_as_high_as_the_limit_and_the_bottom_layers():
    class Block(Part):
        bevel = None

        def build(self):
            self.block = Box(20 * mm, 20 * mm, 10 * mm)
            if self.bevel is not None:
                self.lead = Chamfer(self.bevel, edges_of=self.block.bottom)

    def read(bevel, profile=PRINTER, **more):
        return _of(build(type("B", (Block,), {"bevel": bevel, **more})(), profile), "sla-first-layers")

    (d,) = read(None)
    assert "4 faces" in d.message
    assert read(0.2 * mm) and not read(0.5 * mm)
    assert not read(None, print_direction=(0, 0.5, 0.866))  # no flat face on the plate
    assert read(0.5 * mm, Profile(process="sla", sections={"sla": SlaSettings(bottom_layers=12)}))  # 0.6mm of them


def test_build_volume_takes_the_footprint_either_way_round():
    class Bar(Part):
        size = (150 * mm, 90 * mm)

        def build(self):
            self.bar = Box(*self.size, 5 * mm)

    small = Profile(process="sla", sections={"sla": SlaSettings(build_volume=(100 * mm, 160 * mm, 100 * mm))})
    assert "sla-build-volume" not in _codes(build(Bar(), small))
    (d,) = _of(build(type("Long", (Bar,), {"size": (170 * mm, 20 * mm)})(), small), "sla-build-volume")
    assert "footprint" in d.message


# --- the printer's limits and each resin's own ----------------------------------------------------------------------


class Plate(Part):
    """40 x 40mm flat on the plate: a 1600mm² layer, 1.2mm thick."""

    def build(self):
        self.plate = Box(40 * mm, 40 * mm, 1.2 * mm)


class Strong(Plate):
    material = "strong"


RESINS = """
[sla]
max_layer_area = "1000mm2"
[materials.strong]
extends = "resin_tough"
max_layer_area = "2000mm2"
min_wall = "1.5mm"
[materials.stronger]
extends = "strong"
min_wall = 1
"""


def test_each_part_is_held_to_its_own_resins_limits_else_the_printers(tmp_path):
    class Pair(Assembly):
        def build(self):
            self.a = Plate()
            self.b = Strong().at(60 * mm, 0 * mm, 0 * mm)

    result = build(Pair(), _profile(tmp_path, RESINS))
    (large,) = _of(result, "sla-large-layer")
    assert large.path == "pair.a" and "[sla] max_layer_area)" in large.message  # the project's own: not provisional
    (thin,) = _of(result, "thin-wall")
    assert thin.path == "pair.b" and thin.expected.value == 1.5 * mm


def test_a_resins_limits_follow_extends_and_say_where_they_were_given(tmp_path):
    profile = _profile(tmp_path, RESINS)
    part = type("Stronger", (Plate,), {"material": "stronger"})()
    limits, said = for_part(part, profile)
    assert limits.min_wall == 1 * mm and said["min_wall"] == "[materials.stronger] min_wall"
    assert limits.max_layer_area == 2000 * mm2 and said["max_layer_area"] == "[materials.strong] max_layer_area"
    assert said["max_cup_area"] == "[sla] max_cup_area, aicad's provisional default"
    assert for_part(Plate(), profile)[1]["max_layer_area"] == "[sla] max_layer_area"
    assert print_setting(part, Profile(process="fdm"), "min_wall") == Profile().settings("fdm").min_wall


def test_every_limit_a_resin_may_give_is_a_setting_of_the_printer_in_its_unit():
    for key in processes()["sla"].material_limits:
        default = getattr(SlaSettings(), key)
        unit = {"length": "mm", "angle": "deg", "area": "mm2"}[default.dim] if isinstance(default, Quantity) else "1"
        assert properties()[key].owner == "resin" and properties()[key].unit == unit


@pytest.mark.parametrize(("line", "said"), [
    ('min_wall = "0mm"', "more than 0mm"), ("max_layer_area = -5", "an area more than 0mm2"),
    ('max_overhang = "95deg"', "under 90deg"), ("bottom_layers = 5.5", "a whole number"), ('max_ledge = "3kg"', "mm")])
def test_a_resins_bad_limit_is_refused_at_its_key(tmp_path, line, said):
    with pytest.raises(ProfileError, match=said) as err:
        _profile(tmp_path, f'[materials.mine]\nextends = "resin_tough"\n{line}\n')
    assert f"materials.mine.{line.split()[0]}" in str(err.value)


def test_the_overhang_and_wall_checks_with_no_argument_read_the_resins(tmp_path):
    class Checked(Strong):
        def checks(self):
            return [min_wall(), max_overhang()]

    (tmp_path / "project.toml").write_text(SLA + RESINS)
    result = build(Checked(), load_profile(tmp_path / "project.toml"))
    wall, overhang = result.checks
    assert wall.expected.value == 1.5 * mm and wall.status == "fail"
    assert overhang.expected.value == 71 * deg


def test_the_fab_packs_page_says_how_each_part_stands(tmp_path):
    export_fab(build(Tunnel(), PRINTER), tmp_path)
    (page,) = tmp_path.rglob("resin.md")
    row = next(line for line in page.read_text().splitlines() if "tunnel" in line)
    assert "flat on the plate" in row and "| 600 |" in row  # 30mm in 0.05mm layers
    assert "resin.md" in (page.parent / "README.md").read_text()


# --- what opens, what bridges, and the walls the holes' checks read --------------------------------------------------


def test_a_blind_hole_onto_the_plate_is_not_closed_and_is_held_to_the_cup_area():
    class Piloted(Part):
        r = 1.5 * mm

        def build(self):
            self.block = Box(40 * mm, 40 * mm, 12 * mm)
            self.pilot = Extrude(Sketch.circle(self.r).on(self.block.bottom), 6 * mm, cut=True)

    assert "sla-suction-cup" not in _codes(build(Piloted(), PRINTER))
    wide = type("Wide", (Piloted,), {"r": 8 * mm})  # 201mm²
    (d,) = _of(build(wide(), PRINTER), "sla-suction-cup")
    assert "closed all round" not in d.message and "[sla] max_cup_area" in d.message
    assert d.measured.value == pytest.approx(201, rel=0.05)


@pytest.mark.parametrize("floor", [4, 44])
def test_a_vented_cups_depth_is_what_was_sealed_however_far_up_the_part_it_starts(floor):
    class Drained(Part):
        """A Ø20 bore over a `floor`, a Ø3.5 drain into it 2mm above that floor."""

        def build(self):
            tall = (floor + 16) * mm
            self.block = Box(30 * mm, 30 * mm, tall)
            self.bore = Extrude(Sketch.circle(10 * mm).on(self.block.top), 16 * mm, cut=True)
            self.drain = Extrude(Sketch.circle(1.75 * mm).on(
                self.block.front, offset=(0 * mm, (floor + 2 + 1.75) * mm - tall / 2)), 10 * mm, cut=True)

    shape = build(Drained(), PRINTER).built.local_body.shape
    (cup,) = read(shape, (0, 0, 1), max_overhang=71, max_ledge=3, max_bridge=21).cups
    assert cup.depth == pytest.approx(2, abs=0.25) and not cup.closed  # a cell is at most 0.19mm


def _ledges(shape, **limits) -> tuple:
    return read(shape, (0, 0, 1), **{"max_overhang": 71, "max_ledge": 3, "max_bridge": 21, **limits}).ledges


def test_a_ceiling_held_on_both_sides_is_held_to_the_bridge_and_one_held_on_one_to_the_ledge():
    class Slotted(Part):
        """A 40mm block with a level-topped slot along y, `wide` across, open on the right where `free`."""

        wide, free, turned = 16 * mm, False, 0 * deg

        def build(self):
            self.block = Box(40 * mm, 40 * mm, 30 * mm)
            if self.free:
                self.slot = Extrude(Sketch.rect(12 * mm, 10 * mm).on(self.block.front, offset=(14 * mm, 0 * mm)), cut=True)
            else:
                self.slot = Extrude(Sketch.rect(self.wide, 10 * mm).on(self.block.front), cut=True)

    def ledges(**attrs):
        return _ledges(build(type("S", (Slotted,), attrs)(), PRINTER).built.local_body.shape)

    assert not ledges() and not ledges(wide=20 * mm)
    (long,) = ledges(wide=26 * mm)
    assert long.span == pytest.approx(26, abs=0.4)
    (arm,) = ledges(free=True)
    assert math.isinf(arm.span) and arm.reach == pytest.approx(12, abs=0.3)


class Roofed(Part):
    """A tunnel `wide` across along y through a 40mm block, `gap` (u, v) cut through its roof, `round` or square."""

    wide, gap, round = 12 * mm, None, True

    def build(self):
        self.block = Box(40 * mm, 40 * mm, 30 * mm)
        self.tunnel = Extrude(Sketch.rect(self.wide, 12 * mm).on(self.block.front), cut=True)
        if self.gap is not None:
            shape = Sketch.circle(self.gap[0] / 2) if self.round else Sketch.rect(*self.gap)
            self.through = Extrude(shape.on(self.block.top), 12 * mm, cut=True)


@pytest.mark.parametrize(("wide", "hole"), [(12, 3.4), (20, 3.4), (20, 5)])
def test_a_hole_through_a_ceiling_that_spans_is_held_by_the_ceiling_round_it(wide, hole):
    holed = type("Holed", (Roofed,), {"wide": wide * mm, "gap": (hole * mm, hole * mm)})
    assert "sla-supports-inside" not in _codes(build(holed(), PRINTER))


def test_a_slot_along_a_ceiling_leaves_two_ledges_and_a_hole_does_not_hide_too_wide_a_span():
    slotted = type("SlottedRoof", (Roofed,), {"wide": 20 * mm, "gap": (3 * mm, 34 * mm), "round": False})
    (d,) = _of(build(slotted(), PRINTER), "sla-supports-inside")
    assert d.measured.value == pytest.approx(8.5, abs=0.3) and "[sla] max_ledge" in d.message
    wide = type("WideRoof", (Roofed,), {"wide": 26 * mm, "gap": (3.4 * mm, 3.4 * mm)})
    (d,) = _of(build(wide(), PRINTER), "sla-supports-inside")
    assert d.measured.value == pytest.approx(26, abs=0.4) and "[sla] max_bridge" in d.message


def test_a_slope_past_19deg_from_level_needs_no_support():
    class Leaning(Part):
        """A bar leaning `up` from level, on a block."""

        slope = 25 * deg

        def build(self):
            x, z = 30, 30 * math.tan(math.radians(self.slope.value))
            points = [(0, 0), (10, 0), (10, 10), (10 + x, 10 + z), (10 + x, 16 + z), (0, 16)]
            self.body = Extrude(Sketch.polygon(points=[(a * mm, b * mm) for a, b in points]).on(self.origin), 10 * mm)

    def ledges(slope):
        shape = build(type("L", (Leaning,), {"slope": slope})(), PRINTER).built.local_body.shape
        return read(shape, (0, 1, 0), max_overhang=71, max_ledge=3, max_bridge=21).ledges

    assert not ledges(25 * deg) and ledges(12 * deg)


class Counterbored(Part):
    """A 4.4mm plate with M3 screws' heads sunk 3.2mm: 1.2mm is left under each seat."""

    def build(self):
        self.plate = Box(20 * mm, 20 * mm, 4.4 * mm)
        self.screws = Holes(hole.clearance(M3, seat="counterbore"), at=[(0 * mm, 0 * mm)]).through(self.plate.top)


def test_the_wall_under_a_screws_head_is_held_to_the_resin(tmp_path):
    def seat(text):
        return next(c for c in build(Counterbored(), _profile(tmp_path, text)).checks if "under seat" in c.name)

    assert seat('[sla]\nmin_wall = "0.5mm"\n').status == "pass"
    failed = seat('[sla]\nmin_wall = "3mm"\n')
    assert failed.status == "fail" and "[sla] min_wall)" in failed.message
    own = seat('[materials.resin_tough]\nmin_wall = "3mm"\n')
    assert own.status == "fail" and "[materials.resin_tough] min_wall)" in own.message


def test_a_ring_gears_rim_is_held_to_the_printers_wall(tmp_path):
    from aicad.kits import mech

    class Ringed(Assembly):
        def build(self):
            ring = mech.GearSpec(42, 1 * mm, internal=True)
            self.ring = mech.RingGear(ring, 3 * mm, rim_d=ring.root_d + 4 * mm)

    def rim(text):
        return next(c for c in build(Ringed(), _profile(tmp_path, text)).checks if c.name.endswith("rim wall"))

    assert rim("").passed and not rim('[sla]\nmin_wall = "3mm"\n').passed
    assert not rim('[materials.resin_tough]\nmin_wall = "3mm"\n').passed


# --- a way under for a scraper ---------------------------------------------------------------------------------------


class Stuck(Part):
    """60 x 40mm flat on the plate, `down` that way; `notch` the arguments of its PryNotch, `bevel` its edge's."""

    down, notch, bevel = "bottom", None, None

    def build(self):
        self.block = Box(60 * mm, 40 * mm, 8 * mm)
        plate = getattr(self.block, self.down)
        if self.notch is not None:
            self.pry = resin.PryNotch(plate, self.block.front, **self.notch)
        if self.bevel is not None:
            self.edge = Chamfer(self.bevel, edges_of=plate)


def _stuck(profile=PRINTER, **attrs) -> list:
    return _of(build(type("S", (Stuck,), attrs)(), profile), "sla-way-under")


def test_a_large_flat_print_wants_somewhere_to_get_a_scraper_under_it():
    (d,) = _stuck()
    assert d.measured.value == pytest.approx(2400) and "PryNotch" in d.message and "provisional" in d.message
    assert not _stuck(Profile(process="sla", sections={"sla": SlaSettings(max_stuck_area=2500 * mm2)}))
    assert not _stuck(print_direction=(0, 0.5, 0.866))  # on supports


def test_a_notch_or_a_high_bevel_is_a_way_under_and_a_small_bevel_is_not():
    assert not _stuck(notch={}) and not _stuck(notch={}, bevel=0.5 * mm)
    assert not _stuck(notch={}, down="top", print_direction=(0, 0, -1))
    assert _stuck(notch={}, print_direction=(0, 0, -1))  # the notch is on top
    assert _stuck(bevel=0.5 * mm) and not _stuck(bevel=3.5 * mm)


@pytest.mark.parametrize("size", [(12, 2.9, 1), (13.8, 2, 1), (13.8, 2.9, 0.7)])
def test_a_notch_too_small_once_the_first_layers_swell_is_no_way_under(size):
    assert _stuck(notch={"size": tuple(s * mm for s in size)})


def test_a_way_under_opens_to_the_outside():
    class Pocketed(Stuck):
        def build(self):
            super().build()
            self.pocket = Extrude(Sketch.rect(20 * mm, 20 * mm).on(self.block.bottom), 2 * mm, cut=True)

    assert _of(build(Pocketed(), PRINTER), "sla-way-under")


def test_the_notch_is_cut_at_the_sides_middle_or_shifted_in_the_size_said():
    def block(**notch):
        body = build(type("S", (Stuck,), {"notch": notch})(), PRINTER).built.local_body.shape
        return volume(body), volume_props(body).CentreOfMass().X()

    size = (10 * mm, 3 * mm, 2 * mm)
    left, middle = block(size=size)
    assert left == pytest.approx(60 * 40 * 8 - 10 * 3 * 2) and middle == pytest.approx(0, abs=1e-6)
    _, moved = block(size=size, shift=15 * mm)
    assert abs(moved) == pytest.approx(15 * 60 / left)  # what 60mm³ gone from 15mm off the middle moves it


def test_a_notch_whose_side_leans_or_whose_size_is_short_is_refused():
    (d,) = [d for d in build(type("S", (Stuck,), {"notch": {"size": (1 * mm, 2 * mm)}})(), PRINTER).diagnostics
            if d.level == "error"]
    assert d.code == "bad-feature-args" and "(wide, deep, high)" in d.message

    class Same(Part):
        def build(self):
            self.block = Box(60 * mm, 40 * mm, 8 * mm)
            self.pry = resin.PryNotch(self.block.bottom, self.block.top)

    (d,) = [d for d in build(Same(), PRINTER).diagnostics if d.level == "error"]
    assert d.code == "bad-feature-args" and "square" in d.message
