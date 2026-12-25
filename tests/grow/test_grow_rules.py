"""A process's rules for a grown body (grown bodies spec §5a, plan T4): `aicad.process.grow_rules_of` finds the part's
process and calls its `Process.grow` hook; each kit's hook reads its own settings and the part's material. A process
with no hook, or a material with no strength, is `grow-process`. Hankinson's formula between an orthotropic rule's
along and across figures (`GrowRules.at`), and the layout sizing each member at its own angle."""

import pytest

from aicad import Part
from aicad import kit as registry
from aicad.core.grow_types import GrowRules
from aicad.kits.grown.grown_types import Brief2D
from aicad.core.units import deg, mm
from aicad.kits.grown.kernel.layout import layout
from aicad.kit import Kit
from aicad.materials import DENSITY_UNIT, Material, Value
from aicad.process import Process, grow_plane, grow_rules_of, processes
from aicad.profile import Profile

UP, ACROSS = (0, 0, 1), (1, 0, 0)


def part_of(process, material, **attrs):
    body = {"process": process, "material": material, "build": lambda self: None, **attrs}
    return type("Grown", (Part,), body)()


def test_cast_reads_its_wall_fillet_and_draft_and_grey_irons_compression():
    profile = Profile(sections={"cast": {"min_wall": 5 * mm, "fillet": 4 * mm, "draft": 2 * deg}})
    rules = grow_rules_of(part_of("cast", "grey_iron"), profile, UP)
    assert (rules.min_member, rules.min_gap, rules.inside_r, rules.outside_r) == (5.0, 5.0, 4.0, 2.0)
    assert rules.taper_deg == 2.0 and rules.hollows == "free"  # the plane across the pull: drawn by the pattern
    assert (rules.tension, rules.modulus) == (165.0, 103000.0)  # EN-GJL-250's Rp0.1 and E (KIPP)
    assert rules.compression == pytest.approx(165.0 * 840.0 / 250.0)  # EN 1561's 840MPa over its 250MPa
    side = grow_rules_of(part_of("cast", "grey_iron"), profile, ACROSS)
    assert side.taper_deg == 0.0 and side.hollows == "cost" and side.hollow_cost > 0  # a core across the pull


def test_a_parts_own_pull_direction_decides_the_taper():
    rules = grow_rules_of(part_of("cast", "grey_iron", pull_direction=(1, 0, 0)), Profile(), ACROSS)
    assert rules.taper_deg == 1.0 and rules.hollows == "free"


def test_a_projects_own_compressive_strength_replaces_the_ratio():
    profile = Profile(material_props={"grey_iron": {"compressive_strength": 600.0}})
    assert grow_rules_of(part_of("cast", "grey_iron"), profile, UP).compression == 600.0


def test_mould_reads_its_own_section():
    profile = Profile(sections={"mould": {"min_wall": 2 * mm, "fillet": 1 * mm, "draft": 1.5 * deg}})
    rules = grow_rules_of(part_of("mould", "steel"), profile, UP)
    assert (rules.min_member, rules.inside_r, rules.outside_r, rules.taper_deg) == (2.0, 1.0, 0.5, 1.5)
    assert grow_rules_of(part_of("mould", "steel"), profile, ACROSS).hollows == "cost"


def test_fdm_holds_members_within_the_overhang_of_an_in_plane_print_direction():
    profile = Profile(sections={"fdm": {"nozzle": 0.6 * mm, "max_overhang": 30 * deg}})
    rules = grow_rules_of(part_of("fdm", "petg"), profile, ACROSS)  # z, the print direction, lies in the plane
    plane = grow_plane(ACROSS)
    up = plane.angle((0, 0, 1))
    assert rules.min_member == rules.min_gap == pytest.approx(1.2)  # two lines of the 0.6 nozzle
    assert rules.taper_deg == 0 and rules.hollows == "free" and rules.inside_r == 0
    assert len(rules.directions) == 61
    assert all(abs((d - up + 90) % 180 - 90) <= 30 + 1e-9 for d in rules.directions)
    # across the layers (along the print direction) weaker than along them
    along, across = rules.at(up + 90), rules.at(up)
    assert along[0] == rules.tension and across[0] < along[0]
    flat = grow_rules_of(part_of("fdm", "petg"), profile, UP)  # the plane is a layer
    assert flat.directions is None and flat.along is None


def test_cnc_reads_the_cutter_and_the_reach():
    profile = Profile(sections={"cnc": {"cutter": 8 * mm}})
    rules = grow_rules_of(part_of("cnc", "aluminium_6061"), profile, UP, thickness=40.0)
    assert rules.min_member == 0.8  # Hubs' metal wall
    assert rules.min_gap == 10.0  # 40mm deep: Hubs' 4 x its width
    assert rules.inside_r == pytest.approx(40 / 3)  # a third of the depth, over 1.25 x the 4mm radius
    assert rules.outside_r == 0 and rules.taper_deg == 0 and rules.hollows == "free"
    thin = grow_rules_of(part_of("cnc", "aluminium_6061"), profile, UP, thickness=6.0)
    assert (thin.min_gap, thin.inside_r) == (8.0, 5.0)  # the cutter; 1.25 x its radius


def test_sheet_and_cut_read_the_thickness_and_refuse_without_it():
    sheet = grow_rules_of(part_of("sheet", "steel"), Profile(), UP, thickness=1.5)
    assert (sheet.min_member, sheet.min_gap) == (3.0, 1.5)  # 2t web, 1t opening
    cut = grow_rules_of(part_of("cut", "steel"), Profile(sections={"cut": {"method": "plasma"}}), UP, thickness=10.0)
    assert cut.min_member == 10.0 and cut.min_gap == 15.0 and cut.inside_r == 0.75  # plasma: 1.5t, its 1.5mm kerf
    for kind in ("sheet", "cut"):
        with pytest.raises(Exception) as err:
            grow_rules_of(part_of(kind, "steel"), Profile(), UP)
        assert err.value.code == "bad-feature-args"


def test_a_weldment_is_refused_until_tube_sections_land():
    """A grown body's members are solid strips: a tube's OD read as a solid width would overrate it, so the tube
    process refuses a grown body, saying why."""
    for material in ("steel_s355", "steel_4130"):
        with pytest.raises(Exception) as err:
            grow_rules_of(part_of("tube", material), Profile(), UP)
        assert err.value.code == "grow-process"
        assert "solid strips; tube sections come later" in err.value.message


def test_wood_is_strong_along_its_grain_and_weak_across():
    oak = part_of("wood", "oak", grain="x")
    rules = grow_rules_of(oak, Profile(), UP)
    assert rules.along == 0.0 and rules.directions is None
    assert rules.at(0.0) == (18.0, 24.0, 11000.0)  # D30 along (EN 338)
    assert rules.at(90.0) == pytest.approx((0.6, 5.3, 730.0))  # and across
    end = grow_rules_of(oak, Profile(), ACROSS)  # end grain: every member across it
    assert (end.tension, end.compression, end.along) == (0.6, 5.3, None)
    assert grow_rules_of(part_of("wood", "pine", grain="y"), Profile(), UP).tension == 14.5  # C24


def test_wood_needs_its_grain_declared():
    with pytest.raises(Exception) as err:
        grow_rules_of(part_of("wood", "oak"), Profile(), UP)
    assert err.value.code == "grow-process" and "grain" in err.value.message


def test_a_process_with_no_hook_is_grow_process_naming_it():
    with pytest.raises(Exception) as err:
        grow_rules_of(part_of("turn", "steel"), Profile(), UP)
    assert err.value.code == "grow-process"
    assert "'turn'" in err.value.message and "cast" in err.value.message
    assert processes()["none"].grow is None


def test_a_material_with_no_strength_is_grow_process_naming_the_keys():
    with pytest.raises(Exception) as err:
        grow_rules_of(part_of("cast", None), Profile(), UP)
    assert err.value.code == "grow-process" and "yield_strength" in err.value.message
    own = Material("a356", "metal", values={"density": Value(2.68, DENSITY_UNIT)})
    profile = Profile(materials={"a356": own}, material_props={"a356": {"modulus": 72000.0, "yield_strength": 200.0}})
    rules = grow_rules_of(part_of("cast", "a356"), profile, UP)
    assert (rules.tension, rules.compression, rules.modulus) == (200.0, 200.0, 72000.0)


def test_a_projects_own_material_grows_on_its_own_modulus_and_yield():
    """A `[materials.<name>]` of the project's own (family `project`, extending no metal: the engine's
    aluminium_a356) given modulus and yield_strength, as the refusal asks, is laid out on them."""
    from aicad.materials import PROJECT

    own = Material("a356", PROJECT, values={"density": Value(2.68, DENSITY_UNIT),
                                            "modulus": Value(72000.0, "MPa"), "yield_strength": Value(190.0, "MPa")})
    rules = grow_rules_of(part_of("cast", "a356"), Profile(materials={"a356": own}), UP)
    assert (rules.tension, rules.compression, rules.modulus) == (190.0, 190.0, 72000.0)


def _kiln_rules(part, profile, plane):
    return GrowRules(min_member=3.0, min_gap=2.0, inside_r=1.0, outside_r=0.0, taper_deg=plane.thickness or 0.0)


def test_a_kits_own_process_brings_its_rules():
    kit = Kit(name="kiln_t4", module="tests.kiln_t4", processes=(
        Process("slipcast_t4", "x", None, grow="tests.grow.test_grow_rules:_kiln_rules"),))
    with registry.registered(kit):
        rules = grow_rules_of(part_of("slipcast_t4", "steel"), Profile(), UP, thickness=2.0)
    assert (rules.min_member, rules.taper_deg) == (3.0, 2.0)


def test_the_plane_follows_the_datum_frames_rule_or_its_own_u():
    plane = grow_plane((1, 0, 0))
    assert plane.v == pytest.approx((0, 0, 1)) and plane.u == pytest.approx((0, 1, 0))
    assert grow_plane(UP).u == pytest.approx((1, 0, 0))
    turned = grow_plane(UP, plane_u=(0, 1, 0.3))
    assert turned.u == pytest.approx((0, 1, 0)) and turned.angle((1, 0, 0)) == pytest.approx(90.0)
    assert plane.angle((1, 0, 0)) is None and plane.along_normal((-1, 0, 0))
    with pytest.raises(Exception) as err:
        grow_plane(UP, plane_u=(0, 0, 2))
    assert err.value.code == "bad-feature-args"


def test_hankinson_meets_both_ends_and_isotropic_rules_are_the_same_everywhere():
    rules = GrowRules(1, 1, 0, 0, tension=10.0, compression=20.0, modulus=1000.0, along=30.0, across=(1.0, 4.0, 50.0))
    assert rules.at(30.0) == pytest.approx((10.0, 20.0, 1000.0))
    assert rules.at(120.0) == pytest.approx((1.0, 4.0, 50.0))
    t45 = rules.at(75.0)[0]
    assert t45 == pytest.approx(10 * 1 / (10 * 0.5 + 1 * 0.5))
    plain = GrowRules(1, 1, 0, 0, tension=10.0, compression=20.0)
    assert plain.at(13.0) == plain.at(97.0) == (10.0, 20.0, plain.modulus)


def test_the_layout_sizes_a_tie_at_its_own_angle():
    # one tie from a support to a load, along u or along v, with the strong direction along u
    rules = GrowRules(min_member=0.1, min_gap=0.1, inside_r=0, outside_r=0, tension=20.0, compression=20.0,
                      along=0.0, across=(2.0, 2.0, 1000.0))

    def width(load, support):
        brief = Brief2D(space=(((-5, -5), (25, -5), (25, 25), (-5, 25)),), keep=(), avoid=(),
                        cases=(((load, (load[0] * 50.0, load[1] * 50.0)),),), supports=((support, "uv"),),
                        thickness=5.0, margin=1.0)
        [m] = layout(brief, rules, spacing=10.0).members
        return m.width

    along, across = width((20.0, 0.0), (0.0, 0.0)), width((0.0, 20.0), (0.0, 0.0))
    assert across == pytest.approx(10 * along)
    assert along == pytest.approx(1000.0 / 20.0 / 5.0)
