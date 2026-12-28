"""The resin lints (`aicad.kits.resin`), each on the smallest part that shows it, and the limits a part is held to: its
resin's own in `[materials.<name>]`, else the printer's `[sla]`."""
import math

import pytest

from aicad import M3, Assembly, Box, Chamfer, Extrude, Holes, Part, Sketch, build, deg, hole, max_overhang, min_wall, mm
from aicad.core.units import Quantity, mm2
from aicad.kernel.fab_export import export_fab
from aicad.kernel.faces import centroid, faces_of, is_planar, volume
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
    assert _codes(build(narrow(), PRINTER)) == {"sla-way-under"}  # 784mm² on the plate and no notch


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


def test_first_layers_wants_a_bevel_past_every_layer_that_gets_extra_exposure():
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
    (low,) = read(0.5 * mm)  # 5 bottom layers and 8 that fade, 0.65mm: a real groove bevelled 0.5mm jammed
    assert "0.65mm" in low.message and "0.7mm or more" in low.message and not read(0.7 * mm)
    assert not read(0.5 * mm, Profile(process="sla", sections={"sla": SlaSettings(transition_layers=0)}))
    assert not read(None, print_direction=(0, 0.5, 0.866))  # no flat face on the plate
    assert read(0.5 * mm, Profile(process="sla", sections={"sla": SlaSettings(bottom_layers=12, transition_layers=0)}))  # 0.6mm of them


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
    assert row.endswith("| screwdriver, 0 notches (wants 1) |")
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


# --- a way under for a screwdriver ---------------------------------------------------------------------------------------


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


def test_a_low_flat_print_wants_a_notch_for_each_share_of_what_lies_on_the_plate():
    (d,) = _stuck()
    assert "0 of the 1 places" in d.message and "PryNotch" in d.message and "provisional" in d.message
    assert d.measured.value == pytest.approx(2400 * 20 / 8)
    small = Profile(process="sla", sections={"sla": SlaSettings(max_stuck_area=1000 * mm2)})
    assert "1 of the 3" in _stuck(small, notch={"count": 1})[0].message and "2 of the 3" in _stuck(small, notch={})[0].message
    assert not _stuck(small, notch={"count": 3})
    assert not _stuck(print_direction=(0, 0.5, 0.866))  # on supports


@pytest.mark.parametrize(("base", "tall", "notched", "came_off"), [
    ((31.4, 8.95), 38, False, True), ((31, 7), 8, False, False), ((132, 53.6), 3, True, True)])
def test_the_rule_says_of_the_first_real_prints_what_happened_to_them(base, tall, notched, came_off):
    """Tech Blu on a Saturn 2, 35s first layers, 2026-12-27: a mount 38mm tall came off by hand; an 8mm slice of a groove with
    only 101mm² on the plate stuck; a 3mm card came off with a screwdriver twisted in its one notch."""
    class Print(Part):
        def build(self):
            self.block = Box(base[0] * mm, base[1] * mm, tall * mm)
            if tall == 8:  # two legs, 101mm² in all
                self.gap = Extrude(Sketch.rect(16.6 * mm, 20 * mm).on(self.block.bottom), 6 * mm, cut=True)
            if notched:
                self.pry = resin.PryNotch(self.block.bottom, self.block.left, count=1)

    assert bool(_of(build(Print(), PRINTER), "sla-way-under")) is not came_off


def test_a_notch_or_a_high_bevel_is_a_way_under_and_a_small_bevel_is_not():
    assert not _stuck(notch={}) and not _stuck(notch={}, bevel=0.7 * mm)
    assert not _stuck(notch={}, down="top", print_direction=(0, 0, -1))
    assert _stuck(notch={}, print_direction=(0, 0, -1))  # the notch is on top
    assert _stuck(bevel=0.7 * mm) and not _stuck(bevel=6 * mm)


@pytest.mark.parametrize("size", [(12, 3.9, 2.8), (13.8, 3, 2.8), (13.8, 3.9, 2)])
def test_a_notch_too_small_once_the_first_layers_swell_and_its_roof_fills_in_is_no_way_under(size):
    assert _stuck(notch={"size": tuple(s * mm for s in size)}) and not _stuck(notch={"size": (13.8 * mm, 3.9 * mm, 2.8 * mm)})


def test_a_low_notch_under_a_tall_part_closes_as_the_printed_coupon_s_did():
    """Tech Blu on a Saturn 2, 2026-12-27: 1mm high under 9mm of part, it filled in to about 0.05mm."""
    class Coupon(Part):
        size = None

        def build(self):
            self.block = Box(50 * mm, 22 * mm, 10 * mm)
            self.pry = resin.PryNotch(self.block.bottom, self.block.left, size=self.size)

    low = type("Low", (Coupon,), {"size": (13.8 * mm, 3.9 * mm, 1 * mm)})
    (d,) = _of(build(low(), PRINTER), "sla-way-under")
    assert "0 of the 1 places" in d.message and "fills in" in d.message
    assert not _of(build(Coupon(), PRINTER), "sla-way-under")
    clean = Profile(process="sla", sections={"sla": SlaSettings(roof_fill=0 * mm)})
    assert not _of(build(low(), clean), "sla-way-under")


@pytest.mark.parametrize(("tall", "high"), [(3, 1.8), (8, 2.8), (30, 3.5)])
def test_a_notch_is_drawn_higher_under_a_taller_part(tall, high):
    class Card(Part):
        def build(self):
            self.block = Box(60 * mm, 40 * mm, tall * mm)
            self.pry = resin.PryNotch(self.block.bottom, self.block.front, count=1)

    built = build(Card(), PRINTER)
    assert volume(built.built.local_body.shape) == pytest.approx(60 * 40 * tall - 13.8 * 3.9 * high)
    assert not _of(built, "sla-way-under")


def test_only_what_is_over_the_notch_fills_it_in():
    """A tower elsewhere on a 3mm card changes nothing at the card's edge."""
    class Towered(Part):
        def build(self):
            self.card = Box(60 * mm, 60 * mm, 3 * mm)
            self.tower = Box(10 * mm, 10 * mm, 12 * mm).on(self.card.top)
            self.pry = resin.PryNotch(self.card.bottom, self.card.front, count=1)

    built = build(Towered(), PRINTER)
    assert volume(built.built.local_body.shape) == pytest.approx(60 * 60 * 3 + 1200 - 13.8 * 3.9 * 1.8)
    assert not _of(built, "sla-way-under")


def test_a_way_under_opens_to_the_outside():
    class Pocketed(Stuck):
        def build(self):
            super().build()
            self.pocket = Extrude(Sketch.rect(20 * mm, 20 * mm).on(self.block.bottom), 2 * mm, cut=True)

    assert _of(build(Pocketed(), PRINTER), "sla-way-under")


def _notched(**notch):
    result = build(type("S", (Stuck,), {"notch": {"size": (10 * mm, 3 * mm, 2 * mm), **notch}})(), PRINTER)
    errors = [d for d in result.diagnostics if d.level == "error"]
    if errors:
        return errors[0]
    faces = [f for f in faces_of(result.built.local_body.shape) if is_planar(f) and abs(centroid(f)[2] - 2) < 1e-6]
    return volume(result.built.local_body.shape), sorted(round(centroid(f)[0], 6) for f in faces)


def test_the_notches_sit_by_the_sides_corners_in_the_size_said():
    left, roofs = _notched()
    assert left == pytest.approx(60 * 40 * 8 - 2 * 10 * 3 * 2) and roofs == [-21, 21]  # 4mm of edge left by each corner
    assert _notched(count=3)[1] == [-21, 0, 21]
    assert _notched(count=1)[1] == [0] and [abs(x) for x in _notched(count=1, shift=15 * mm)[1]] == [15]
    assert _notched(size=(30 * mm, 3 * mm, 2 * mm))[1] == [0]  # no room for two


def test_notches_that_run_together_are_refused():
    assert _notched(count=6).code == "bad-feature-args" and "run into each other" in _notched(count=6).message
    assert _notched(count=0).code == "bad-feature-args"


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


class Marked(Part):
    """A block with one mark in or on its top."""

    def build(self):
        self.block = Box(30 * mm, 30 * mm, 12 * mm)
        self.mark(self.block.top)


def _hard_to_wash(mark, profile=PRINTER) -> list:
    built = build(type("M", (Marked,), {"mark": mark})(), profile)
    assert not [d for d in built.diagnostics if d.level == "error"]
    return _of(built, "sla-hard-to-wash")


def _cut(sketch, deep: float, at=(0 * mm, 0 * mm)):
    def mark(self, top):
        self.pocket = Extrude(sketch.on(top, offset=at), deep * mm, cut=True)
    return mark


def _ring(across: float):
    def mark(self, top):
        self.ring = Extrude(Sketch.circle((across / 2 + 1) * mm).on(top), 0.6 * mm)
        self.middle = Extrude(Sketch.circle(across / 2 * mm).on(self.ring.end), 0.6 * mm, cut=True)
    return mark


@pytest.mark.parametrize("raised", [True, False])
def test_a_letter_holds_resin_sunk_or_in_the_loop_of_a_raised_one(raised):
    def mark(self, top):
        self.letter = Extrude(Sketch.text("D", 5 * mm).on(top), 0.6 * mm, cut=not raised)
    (d,) = _hard_to_wash(mark)
    assert "letter" in d.message and "[sla] brush_gap, aicad's provisional default" in d.message
    assert 0.5 < d.measured.value < 2


@pytest.mark.parametrize("mark, held", [
    (_ring(1.5), True), (_ring(2.5), False),  # the space inside a raised ring
    (_cut(Sketch.rect(1.5 * mm, 8 * mm), 3), True), (_cut(Sketch.rect(2.5 * mm, 8 * mm), 3), False),
    (_cut(Sketch.rect(1.5 * mm, 8 * mm), 0.3), False),  # shallow
    (_cut(Sketch.rect(1.5 * mm, 8 * mm), 3, (0 * mm, 13 * mm)), True),  # closed at one end
    (_cut(Sketch.rect(1.5 * mm, 40 * mm), 3), True), (_cut(Sketch.rect(1.5 * mm, 40 * mm), 1), False),  # a groove, deep and not
    (_cut(Sketch.circle(0.75 * mm), 12), True), (_cut(Sketch.circle(1.25 * mm), 12), False),  # right through
    (_cut(Sketch.rect(20 * mm, 40 * mm), 3), False),  # an open step's inside corners
    (_cut(Sketch.rect(20 * mm, 20 * mm), 3), False),  # a wide pocket's
])
def test_a_place_walled_in_and_narrower_than_a_brush_is_hard_to_wash(mark, held):
    assert bool(_hard_to_wash(mark)) is held


def test_a_wide_pocket_is_hard_to_wash_only_where_it_narrows():
    def mark(self, top):
        self.pocket = Extrude(Sketch.rect(12 * mm, 12 * mm).on(top), 3 * mm, cut=True)
        self.arm = Extrude(Sketch.rect(8 * mm, 1 * mm).on(top, offset=(8 * mm, 0 * mm)), 3 * mm, cut=True)
    (d,) = _hard_to_wash(mark)
    assert d.measured.value == pytest.approx(1, abs=0.05) and "arm" in d.message


def test_the_space_a_brush_needs_is_the_projects_and_zero_reads_none(tmp_path):
    slot = _cut(Sketch.rect(2.5 * mm, 8 * mm), 3)
    assert _hard_to_wash(slot, _profile(tmp_path, '[sla]\nbrush_gap = "3mm"\n'))
    assert not _hard_to_wash(_cut(Sketch.rect(1 * mm, 8 * mm), 3), _profile(tmp_path, '[sla]\nbrush_gap = "0mm"\n'))


def test_hard_to_wash_is_allowed_on_the_mark_that_keeps_its_resin():
    def mark(self, top):
        self.pocket = Extrude(Sketch.rect(1 * mm, 8 * mm).on(top), 3 * mm, cut=True)
        self.allow("sla-hard-to-wash", on=self.pocket, reason="nothing goes in it")
    assert all(d.suppressed_reason for d in _hard_to_wash(mark))
