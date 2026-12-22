"""The resin lints (`aicad.kits.resin`), each on the smallest part that shows it, and the limits a part is held to: its
resin's own in `[materials.<name>]`, else the printer's `[sla]`."""
import pytest

from aicad import Assembly, Box, Chamfer, Extrude, Part, Sketch, build, deg, max_overhang, min_wall, mm
from aicad.core.units import Quantity, mm2
from aicad.kernel.fab_export import export_fab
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

    wide = 16 * mm
    allowed = False

    def build(self):
        self.block = Box(30 * mm, 30 * mm, 30 * mm)
        self.lead = Chamfer(1 * mm, edges_of=self.block.bottom)
        self.tunnel = Extrude(Sketch.rect(self.wide, self.wide).on(self.block.front), cut=True)
        if self.allowed:
            self.allow("sla-supports-inside", on=self.tunnel, reason="a pick reaches the supports from both ends")


def test_a_level_ceiling_in_a_hole_wants_supports_inside_it_and_a_narrow_one_does_not():
    (d,) = _of(build(Tunnel(), PRINTER), "sla-supports-inside")
    assert "tunnel" in d.message and "[sla] max_ledge" in d.message
    assert d.measured.value == pytest.approx(8, abs=0.3)  # half the ceiling's span
    narrow = type("Narrow", (Tunnel,), {"wide": 5 * mm})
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
    assert overhang.expected.value == 45 * deg


def test_the_fab_packs_page_says_how_each_part_stands(tmp_path):
    export_fab(build(Tunnel(), PRINTER), tmp_path)
    (page,) = tmp_path.rglob("resin.md")
    row = next(line for line in page.read_text().splitlines() if "tunnel" in line)
    assert "flat on the plate" in row and "| 600 |" in row  # 30mm in 0.05mm layers
    assert "resin.md" in (page.parent / "README.md").read_text()
