"""Fuzz every process's grow rules (grown bodies spec §5a, plan T4): over random settings, materials, planes (their
normals and u axes), print directions, pull directions, grains and thicknesses, each kit's `Process.grow` gives valid
`GrowRules`: positive least member and gap, radii of 0 or more, a taper of 0 to 30deg, directions and `along` in
[0, 180), allowables and moduli positive at every angle (Hankinson's between along and across lying between them).
`ci` profile in the suite; `--hypothesis-profile=fuzz` for the long run."""
import math

from hypothesis import given
from hypothesis import strategies as st

from aicad import Part
from aicad.core.units import deg, mm
from aicad.kit import every_kit
from aicad.process import grow_rules_of, processes
from aicad.profile import Profile

AXES = ("x", "y", "z")
METALS = ("grey_iron", "steel", "aluminium_6061", "stainless_316", "steel_s355", "steel_4130", "brass")
PRINTS = ("pla", "petg", "abs", "asa")
WOODS = ("oak", "pine", "walnut", "maple", "douglas_fir", "c24", "c16")
MATERIALS = {"cast": METALS, "mould": METALS, "cnc": METALS, "sheet": METALS, "cut": METALS,
             "fdm": PRINTS, "wood": WOODS}

direction = st.tuples(*[st.integers(-2, 2)] * 3).filter(any)


@st.composite
def setups(draw):
    kind = draw(st.sampled_from(sorted(MATERIALS)))
    attrs = {"process": kind, "material": draw(st.sampled_from(MATERIALS[kind])), "build": lambda self: None}
    sections = {}
    if kind == "cast":
        sections["cast"] = {"min_wall": draw(st.floats(0.5, 20)) * mm, "fillet": draw(st.floats(0, 20)) * mm,
                            "draft": draw(st.floats(0, 30)) * deg}
        if draw(st.booleans()):
            attrs["pull_direction"] = draw(direction)
    elif kind == "mould":
        sections["mould"] = {"min_wall": draw(st.floats(0.2, 10)) * mm, "fillet": draw(st.floats(0, 5)) * mm,
                             "draft": draw(st.floats(0, 30)) * deg, "pull_direction": draw(direction)}
    elif kind == "fdm":
        sections["fdm"] = {"nozzle": draw(st.floats(0.2, 1.2)) * mm, "max_overhang": draw(st.floats(0, 89)) * deg,
                           "min_wall": draw(st.floats(0.2, 3)) * mm}
        attrs["print_direction"] = draw(direction)
    elif kind == "cnc":
        if draw(st.booleans()):
            sections["cnc"] = {"cutter": draw(st.floats(0.5, 25)) * mm}
    elif kind == "cut":
        sections["cut"] = {"method": draw(st.sampled_from(("laser", "waterjet", "plasma")))}
    elif kind == "wood":
        attrs["grain"] = draw(st.sampled_from(AXES))
    normal = draw(direction)
    u = draw(st.one_of(st.none(), direction))
    if u is not None and abs(sum(a * b for a, b in zip(u, normal))) / (
            math.sqrt(sum(a * a for a in u)) * math.sqrt(sum(a * a for a in normal))) > 0.99:
        u = None
    thickness = draw(st.floats(0.5, 60))
    return type("Grown", (Part,), attrs)(), Profile(sections=sections), normal, u, thickness


@given(setups(), st.floats(0, 360))
def test_every_hook_gives_valid_rules(setup, angle):
    part, profile, normal, u, thickness = setup
    rules = grow_rules_of(part, profile, normal, plane_u=u, thickness=thickness)
    assert rules.min_member > 0 and rules.min_gap > 0
    assert rules.inside_r >= 0 and rules.outside_r >= 0
    assert 0 <= rules.taper_deg <= 30
    assert rules.hollows in ("free", "cost", "refused") and rules.hollow_cost >= 0
    assert rules.directions is None or (rules.directions and all(0 <= d < 180 for d in rules.directions))
    assert rules.sizes is None or all(s > 0 for s in rules.sizes)
    assert rules.along is None or 0 <= rules.along < 180
    t, c, e = rules.at(angle)
    assert t > 0 and c > 0 and e > 0
    if rules.across is not None:
        for got, a, b in zip((t, c, e), (rules.tension, rules.compression, rules.modulus), rules.across):
            assert min(a, b) * (1 - 1e-9) <= got <= max(a, b) * (1 + 1e-9)


def test_the_hooks_fuzzed_are_every_registered_kits():
    """Every kit's hook but the tube's, which refuses (`test_grow_rules`: tube sections come later)."""
    every_kit()
    assert {k for k, p in processes().items() if p.grow is not None} == set(MATERIALS) | {"tube"}
