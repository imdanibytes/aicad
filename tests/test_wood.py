"""Solid wood (the table): `aicad.kits.wood.wood_rules` (the year's moisture contents by the Wood Handbook's sorption model, a
board's movement across its grain, the stock a thickness is dressed from), the `[wood]` profile section, the `wood`
process's lints, `wood.mortise_tenon` (built, and refused as a woodworker would) and `wood.checks` (a tenon's grain,
a glue line across the grain). Oracles are closed forms written here."""
import pytest

from aicad import Assembly, Box, Length, Part, build, mm
from aicad.kits.wood import wood_rules as rules
from aicad.errors import AicadError
from aicad.kits import wood
from aicad.profile import Profile, load_profile
from aicad.settings import ProfileError

OAK = Profile(process="wood", material="white_oak")


def test_emc_by_the_sorption_model():
    # the Wood Handbook's table 4-2 at 70°F (21.1°C): 30% -> 6.2, 50% -> 9.2, 65% -> 12.0 (rounded)
    assert rules.emc(30, 21) == pytest.approx(6.17, abs=0.01)
    assert rules.emc(50, 21) == pytest.approx(9.25, abs=0.01)
    assert rules.emc(65, 21) == pytest.approx(11.96, abs=0.01)
    assert rules.emc(0, 21) == 0
    with pytest.raises(AicadError, match="relative humidity"):
        rules.emc(100)


def test_coefficients_by_how_the_board_is_sawn():
    oak = rules.species("white_oak")
    assert rules.coefficient(oak, "flat", "width") == oak.tangential
    assert rules.coefficient(oak, "flat", "thickness") == oak.radial
    assert rules.coefficient(oak, "quarter", "width") == oak.radial
    assert rules.coefficient(oak, "quarter", "thickness") == oak.tangential
    assert rules.coefficient(oak, "rift", "width") == pytest.approx((oak.radial + oak.tangential) / 2)
    assert rules.species("plywood").stable and not oak.stable
    assert rules.species("steel") is None


def test_a_quartersawn_top_moves_across_its_width():
    s = rules.season(OAK)
    shrink, swell = s.strains(rules.species("white_oak").radial)
    # 900mm of quartersawn white oak, made at 8%, over 6.17% to 11.96%
    assert 900 * shrink == pytest.approx(900 * 0.00194 * (8 - rules.emc(30)), rel=1e-9)
    assert 900 * (shrink + swell) == pytest.approx(900 * 0.00194 * (rules.emc(65) - rules.emc(30)), rel=1e-9)
    assert rules.movement(900, 0.00180, 8, 12) == pytest.approx(6.48)
    # made wetter than the dampest season: it only shrinks
    assert rules.Season(6, 12, 14).strains(0.002) == pytest.approx((0.016, 0.0))


def test_the_stock_a_thickness_is_dressed_from():
    assert rules.quarter_for(19)[0] == "4/4"  # 13/16in = 20.6mm
    assert rules.quarter_for(22)[0] == "5/4"
    assert rules.quarter_for(68)[0] == "12/4"  # 2-3/4in = 69.85mm
    assert rules.quarter_for(70)[0] == "16/4"
    assert rules.quarter_for(100) is None
    assert rules.board_feet(1, 12 * 25.4, 12 * 25.4) == pytest.approx(1)


def test_the_wood_section_is_read_and_checked(tmp_path):
    toml = tmp_path / "project.toml"
    toml.write_text('[project]\nprocess = "wood"\nmaterial = "white_oak"\n[wood]\nrh = ["35%", "70%"]\n'
                    'temperature = 18\nmade = "7%"\n')
    p = load_profile(toml)
    assert p.settings("wood").rh == (35, 70) and p.settings("wood").temperature == 18 and p.settings("wood").made == 7
    assert rules.season(p).driest == pytest.approx(rules.emc(35, 18))
    for bad, key in (('rh = ["70%", "30%"]', "rh"), ('rh = "50%"', "rh"), ("temperature = 80", "temperature"),
                     ('made = "30%"', "made"), ('dry = "5%"', "unknown key")):
        toml.write_text(f"[wood]\n{bad}\n")
        with pytest.raises(ProfileError, match=key):
            load_profile(toml)


def test_seasonal_reads_the_project_year():
    from aicad.profile import _active

    token = _active.set(OAK)
    try:
        m = wood.seasonal("white_oak", 400 * mm, sawn="flat")
    finally:
        _active.reset(token)
    t = rules.species("white_oak").tangential
    assert m.shrink.value == pytest.approx(400 * t * (8 - rules.emc(30)))
    assert m.total.value == pytest.approx(400 * t * (rules.emc(65) - rules.emc(30)))


# --- the mortise and tenon ----------------------------------------------------------------------------------------


class Post(Part):
    """A 68mm leg, its grain up."""

    grain = "z"

    def build(self):
        self.stock = Box(68 * mm, 68 * mm, 300 * mm)


class Rail(Part):
    """A rail along +x from x = 0 (its shoulder), 22 thick (y), `width` tall (z); a tenon on its -x end."""

    grain = "x"
    length: Length = 200 * mm
    width: Length = 100 * mm
    tenon_t: Length = 8 * mm
    tenon_w: Length = 75 * mm
    tenon_l: Length = 40 * mm

    def build(self):
        self.board = Box(self.length, 22 * mm, self.width).at(self.length / 2, 0 * mm, 0 * mm)
        self.tenon = Box(self.tenon_l, self.tenon_t, self.tenon_w).at(-self.tenon_l / 2, 0 * mm,
                                                                       (self.width - self.tenon_w) / 2)


def _joined(grain="x", through=False, shoulder=34.0, **sizes):
    class Rail2(Rail):
        pass

    Rail2.grain = grain

    class Joined(Assembly):
        def build(self):
            self.leg = Post()
            self.rail = Rail2(**{k: v * mm for k, v in sizes.items()}).at(shoulder * mm, 0 * mm, 100 * mm)
            self.j = wood.mortise_tenon(self.leg, self.rail, through=through)

        def checks(self):
            yield from wood.checks(self)

    return Joined()


def _volume(result, name: str) -> float:
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps

    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(result.built.children[name].local_body.shape, props)
    return props.Mass()


def _error(asm):
    result = build(asm, OAK)
    errors = [d for d in result.diagnostics if d.level == "error"]
    assert len(errors) == 1, [str(e) for e in errors]
    assert errors[0].code == "bad-joinery"
    return errors[0].message


def test_a_mortise_and_tenon_cuts_the_mortise_to_the_tenon_2mm_deeper():
    result = build(_joined(), OAK)
    assert [c.passed for c in result.checks] == [True], [c.message for c in result.checks]
    # the mortise is the tenon's section, 2mm deeper than its 40mm (wood_rules.MORTISE_EXTRA, for the glue)
    assert _volume(result, "leg") == pytest.approx(68 * 68 * 300 - (40 + 2) * 8 * 75, rel=1e-6)
    assert "its mortise 2mm deeper (42mm)" in result.checks[0].message
    # the flatsawn rail's 75mm tenon moves 1.6mm across its glue line over the year: over GLUE_MOVE (1mm)
    assert [d.code for d in result.diagnostics if d.level in ("error", "warning")] == ["wood-tenon-width"]


def test_mortise_and_tenon_refusals():
    assert "only touches" in _error(_joined(shoulder=74))  # the tenon's 40mm end at the leg's face
    assert "no shoulders" in _error(_joined(tenon_t=22, tenon_w=100))
    assert "a quarter to a half" in _error(_joined(tenon_t=14))
    assert "through=True" in _error(_joined(tenon_l=68))
    assert "stops" in _error(_joined(through=True))
    assert "under 6mm" in _error(_joined(tenon_l=64))


def test_a_short_tenon_warns():
    result = build(_joined(tenon_l=30), OAK)
    assert all(c.passed for c in result.checks)
    assert "wood-tenon" in {d.code for d in result.diagnostics if d.level == "warning"}


def test_a_tenon_across_its_grain_fails():
    result = build(_joined(grain="y"), OAK)
    [c] = result.checks
    assert not c.passed and "short-grain tenon snaps" in c.message, c.message


def test_a_wide_tenon_glued_across_the_legs_grain_fails():
    result = build(_joined(width=160, tenon_w=130), OAK)
    [c] = result.checks
    assert not c.passed and "across" in c.message and "130" in c.message, c.message


# --- the lints ------------------------------------------------------------------------------------------------------


class Slab(Part):
    grain = "x"
    thickness: Length = 22 * mm
    width: Length = 150 * mm

    def build(self):
        self.board = Box(600 * mm, self.width, self.thickness)


def _codes(part):
    return {d.code: d for d in build(part, OAK).diagnostics if d.code.startswith("wood-")}


def test_the_wood_lints():
    plain = _codes(Slab())
    assert set(plain) == {"wood-stock"} and "5/4" in plain["wood-stock"].message
    assert "wood-blank" in _codes(Slab(thickness=120 * mm))
    assert "wood-blank" in _codes(Slab(width=400 * mm))  # wider than one board, boards not declared

    class Short(Slab):
        grain = "y"

    assert "wood-grain" in _codes(Short())
