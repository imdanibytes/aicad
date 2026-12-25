"""Joints that carry load (E1 Task 6, spec §4, §9.1): a screw group's shares (even pull, prying about its patch's
edge, a lap's couple, twist), each screw rated against what a printed part holds (pull-out, head bearing, slip or the
shank's bearing), the M3 insert's 1.17kN in PETG, preload T/(K·d), a tab's bending, and screw_fits(load=)."""
import math

import pytest

from aicad import M2, M2_HEATSET, M3, M3_FLAT, M3_HEATSET, Assembly, Box, Holes, N, Part, build, hole, mm, screw_fits
from aicad.core.graph import ModelError
from aicad.core.units import Quantity, UnitError, force_text
from aicad.profile import Profile
from aicad.strength import data as d
from aicad.strength import joints as jt

PETG = Profile(process="fdm", material="petg")
PETG_D = d.material("petg")


def test_the_m3_insert_holds_1_17kn_in_petg_and_preload_is_t_over_kd():
    cap = d.capacity("insert", "M3", "petg")
    assert cap.pull == pytest.approx(1170) and cap.source.kind == "typical" and "CNC Kitchen" in cap.source.title
    assert cap.cap == 1.5 and "assumed" in cap.cap_source.note
    assert d.preload(1.0, 3.0) == pytest.approx(1111.1, rel=1e-4)  # 1N·m / (0.3 x 3mm)
    assert d.preload(1.0, 3.0, k=0.2) == pytest.approx(1666.7, rel=1e-4)
    assert d.capacity("insert", "M2", "petg").pull is None  # no data: capacity unknown


def test_shares_pull_evenly_pry_about_the_patch_edge_and_twist():
    square = [(-10.0, -10.0), (10.0, -10.0), (-10.0, 10.0), (10.0, 10.0)]
    even = jt.shares(square, (-400.0, 0.0, 0.0), (0.0, 0.0, 0.0))
    assert [s.tension for s in even] == pytest.approx([100.0] * 4)
    # a moment about u (lever: each screw's v) turns the joint about the patch's edge at v = -20: the far row works
    pried = jt.shares(square, (0.0, 0.0, 0.0), (0.0, 1000.0, 0.0), edge=(-20.0, 20.0, -20.0, 20.0))
    far = 1000.0 * 30 / (2 * 10 ** 2 + 2 * 30 ** 2)
    assert max(s.tension for s in pried) == pytest.approx(far)
    twist = jt.shares(square, (0.0, 0.0, 0.0), (800.0, 0.0, 0.0))  # Mn·r/Σr²
    assert twist[0].shear == pytest.approx(800.0 * 14.142 / (4 * 200), rel=1e-4)
    lap = jt.shares([(-10.0, 0.0), (10.0, 0.0)], (0.0, 0.0, 0.0), (0.0, 1000.0, 0.0), lap=True)
    assert all(s.tension == 0 for s in lap)  # a lap's moment about its row is the couple across its plies, not a pull


def test_a_screw_is_rated_by_what_governs():
    screw = M3_FLAT
    short = jt.rate(jt.Share(300.0, 0.0), kind="insert", screw=screw, into=PETG_D, through=PETG_D, case_kind="short",
                    profile=PETG, t_through=3.0, t_into=5.2)
    assert short.use == pytest.approx(300 / (1170 / 2.5)) and short.governs == "pull-out"
    sustained = jt.rate(jt.Share(300.0, 0.0), kind="insert", screw=screw, into=PETG_D, through=PETG_D,
                        case_kind="sustained", profile=PETG, t_through=3.0, t_into=5.2)
    assert sustained.use == pytest.approx(300 / (1170 * 0.8 / 4)) and any("x0.8 creep" in x for x in sustained.lines)
    held = jt.rate(jt.Share(0.0, 30.0), kind="insert", screw=screw, into=PETG_D, through=PETG_D, case_kind="short",
                   profile=PETG, t_through=3.0, t_into=5.2)
    assert held.use == 0 and "held by friction" in held.lines[0] and "against steel" in held.lines[0]
    slips = jt.rate(jt.Share(0.0, 400.0), kind="insert", screw=screw, into=PETG_D, through=PETG_D, case_kind="short",
                    profile=PETG, t_through=3.0, t_into=5.2)
    assert slips.governs == "shank bearing" and slips.use == pytest.approx(400 / (65.94 * 3 * 3 / 2.5))
    unknown = jt.rate(jt.Share(100.0, 0.0), kind="insert", screw=M2, into=PETG_D, through=PETG_D, case_kind="short",
                      profile=PETG, t_through=3.0, t_into=3.0)
    assert "capacity unknown" in unknown.unknown


def test_a_tabs_bending_stress():
    assert jt.tab_stress(100.0, 12.0, 14.0, 6.0) == pytest.approx(6 * 100 * 12 / (14 * 36))


class Base(Part):
    process = "fdm"
    size = "M3"

    def build(self):
        self.block = Box(40 * mm, 20 * mm, 20 * mm)
        insert = M3_HEATSET if self.size == "M3" else M2_HEATSET
        self.inserts = Holes(hole.insert(insert), at=[(-10 * mm, 0 * mm), (10 * mm, 0 * mm)]).through(self.block.top)


class Lid(Part):
    process = "fdm"
    size = "M3"

    def build(self):
        self.plate = Box(40 * mm, 20 * mm, 3 * mm)
        spec = hole.clearance(M3_FLAT, seat="countersink") if self.size == "M3" else hole.clearance(M2)
        self.screws = Holes(spec, at=[(-10 * mm, 0 * mm), (10 * mm, 0 * mm)]).through(self.plate.top)


def _stack(**kw):
    size, temp = kw.pop("size", "M3"), kw.pop("temp", 25)

    class Stack(Assembly):
        service_temp = temp

        def build(self):
            self.base = type("B", (Base,), {"size": size})()
            self.lid = type("L", (Lid,), {"size": size})().at(0 * mm, 0 * mm, 20 * mm)

        def checks(self):
            screw, length = (M3_FLAT, 8 * mm) if size == "M3" else (M2, 6 * mm)
            yield screw_fits(screw, length, through=self.lid.screws, into=self.base.inserts, **kw)

    [c] = [c for c in build(Stack(), PETG).checks if c.name.startswith("screw_fits")]
    return c


def test_screw_fits_rates_its_screws_under_load():
    ok = _stack(load=600 * N, kind="short")
    assert ok.passed and "each of 2 screws carries 300N along it" in ok.message and "pull-out governs" in ok.message
    assert any("pull-out 300N against 1.17kN" in str(i) for i in ok.inputs)
    over = _stack(load=600 * N)  # sustained: x0.8 creep, / 4
    assert not over.passed and "pull-out is x1.28 of its capacity" in over.message and "nut trap" in over.message
    unchanged = _stack()
    assert unchanged.passed and "carries" not in unchanged.message


def test_screw_fits_rates_the_plastic_at_its_temperature():
    """#286: an insert's pull-out was the room figure whatever the part's `service_temp`."""
    warm = _stack(load=600 * N, kind="short", temp=50)
    assert not warm.passed and "k_temp 0.52" in " ".join(map(str, warm.inputs)), (warm.message, warm.inputs)
    assert not _stack(load=1 * N, kind="short", temp=90).passed  # over PETG's HDT: nothing holds


def test_screw_fits_warns_when_its_capacity_is_unknown():
    c = _stack(size="M2", load=50 * N, kind="short")
    assert c.passed and c.warns == "capacity-unknown" and "capacity unknown" in c.message


def test_screw_fits_refuses_a_bad_load():
    with pytest.raises(UnitError):  # as its length is: a force like 10*N
        screw_fits(M3_FLAT, 8 * mm, through=Lid().screws, into=Base().inserts, load=5 * mm)
    for kw in ({"shear": -1 * N}, {"kind": "forever"}):
        with pytest.raises(ModelError) as err:
            screw_fits(M3_FLAT, 8 * mm, through=Lid().screws, into=Base().inserts, **kw)
        assert err.value.code == "bad-check-args"


# --- E1 Fix B (the Task 6 review): forces through force_text, a clamp the plastic can carry, caps by size, pull and
# shear together, every figure's provenance, the nut trap's, pilot's and bearing paths


def _rate(share, **kw):
    args = dict(kind="insert", screw=M3_FLAT, into=PETG_D, through=PETG_D, case_kind="short", profile=PETG,
                t_through=3.0, t_into=5.2)
    args.update(kw)
    return jt.rate(share, **args)


def test_forces_print_through_force_text():
    lines = " ".join(_rate(jt.Share(1200.0, 0.0)).lines)
    assert "1.2kN" in lines and "e+03" not in lines


def test_the_clamp_is_what_the_plastic_carries():
    # 1.5N·m gives 1.67kN by T/(K·d), past the insert's 1.17kN pull-out: the clamp is 1.17kN, a week's creep x0.8,
    # μ 0.098 / 2.5: 36.7N of friction (not the 52.3N the torque alone gives)
    held = _rate(jt.Share(0.0, 36.0))
    assert held.use == 0 and "held by friction" in held.lines[0] and "clamp 1.17kN" in held.lines[0]
    assert "its pull-out 1.17kN" in held.lines[0]
    slips = _rate(jt.Share(0.0, 40.0))
    assert slips.governs == "shank bearing" and "past friction's 36.7N" in slips.lines[-1]


def test_a_pull_takes_clamp_off_the_friction():
    pulled = _rate(jt.Share(200.0, 30.0))  # 936N of clamp less 200N: 28.9N of friction
    assert any("past friction's 28.9N" in x for x in pulled.lines)


def test_torque_caps_are_by_size_or_unknown():
    assert d.capacity("insert", "M4", "petg").cap == pytest.approx(3.75)
    assert d.capacity("insert", "M2", "petg").cap is None and d.capacity("pilot", "M5", "pla").cap is None
    m2 = _rate(jt.Share(0.0, 20.0), screw=M2, t_through=3.0, t_into=3.0)
    assert "held by friction" not in " ".join(m2.lines) and m2.governs == "shank bearing"
    assert "no torque cap" in m2.unknown
    tapped = _rate(jt.Share(0.0, 20.0), kind="tapped", into=d.material("steel"))
    assert "no torque cap" in tapped.unknown


def test_pull_and_shear_are_rated_together():
    # each at 0.8 of its own capacity: together (P/Pa)² + (V/Va)² = 1.28, x1.13
    pa = 1170 / 2.5
    va = 65.94 * 3 * 3 / 2.5
    both = _rate(jt.Share(0.8 * pa, 0.8 * va), t_through=3.0)
    assert both.governs == "pull and shear" and both.use == pytest.approx((0.8 ** 2 + 0.8 ** 2) ** 0.5, rel=1e-3)
    assert any("design choice" in x and "(P/Pa)²" in x for x in both.lines)


def test_each_figure_names_its_provenance():
    lines = " ".join(_rate(jt.Share(300.0, 100.0), case_kind="sustained").lines)
    assert "SF 4 (design choice)" in lines and "Amza" in lines and "K 0.3" in lines
    assert "torque cap assumed" in lines and "creep (derived" in lines


class TrapBase(Part):
    process = "fdm"
    slot = False

    def build(self):
        self.block = Box(40 * mm, 20 * mm, 20 * mm)
        spec = hole.nut_trap(M3, slot="+u", inset=5 * mm) if self.slot else hole.nut_trap(M3)
        self.traps = Holes(spec, at=[(-10 * mm, 0 * mm), (10 * mm, 0 * mm)]).through(self.block.bottom)


class PilotBase(Part):
    process = "fdm"

    def build(self):
        self.block = Box(40 * mm, 20 * mm, 20 * mm)
        self.pilots = Holes(hole.pilot(M3, "machine"), at=[(-10 * mm, 0 * mm), (10 * mm, 0 * mm)]).through(self.block.top)


class SocketLid(Part):
    process = "fdm"

    def build(self):
        self.plate = Box(40 * mm, 20 * mm, 3 * mm)
        self.screws = Holes(hole.clearance(M3), at=[(-10 * mm, 0 * mm), (10 * mm, 0 * mm)]).through(self.plate.top)


def _fits(base, length, **kw):
    class Joined(Assembly):
        def build(self):
            self.base = base()
            self.lid = SocketLid().at(0 * mm, 0 * mm, 20 * mm)

        def checks(self):
            into = getattr(self.base, "traps", None) or self.base.pilots
            yield screw_fits(M3, length * mm, through=self.lid.screws, into=into, **kw)

    [c] = [c for c in build(Joined(), PETG).checks if c.name.startswith("screw_fits")]
    return c


def test_a_nut_traps_pocket_holds_more_than_its_side_slot():
    solid = _fits(TrapBase, 25, load=700 * N, kind="short")  # 350N a screw: 1.63kN / 2.5 = 652N holds
    assert solid.passed and any("against 1.63kN" in str(i) for i in solid.inputs)
    side = _fits(type("Side", (TrapBase,), {"slot": True}), 20, load=700 * N, kind="short")  # 840N / 2.5 = 336N
    assert not side.passed and "pull-out is x1.04" in side.message and any("against 840N" in str(i) for i in side.inputs)


def test_a_pilot_holds_its_direct_screw():
    c = _fits(PilotBase, 12, load=400 * N, kind="short")  # 200N a screw: 1.16kN / 2.5 = 464N
    assert c.passed and any("against 1.16kN" in str(i) for i in c.inputs)


def test_head_bearing_and_shank_bearing_govern_where_they_are_least():
    # a socket head's 14.7mm² (5.5mm over its 3.4mm ISO 273 hole) on PETG at 65.94MPa / 2.5: 387N, under the pilot's
    # 464N
    head = _fits(PilotBase, 12, load=900 * N, kind="short")
    assert not head.passed and "head bearing is x1.16" in head.message and "washer" in head.message
    # 200N across each screw: past friction, on 3mm of lid: 65.94 x 3 x 3 / 2.5 = 237N
    shank = _fits(PilotBase, 12, shear=500 * N, kind="short")
    assert not shank.passed and "shank bearing" in shank.message and "thicker plies" in shank.message


def test_a_bosss_share_of_pull_out_rises_with_its_walls_without_a_cliff():
    # SPIROL: a solid boss (walls a quarter of the hole, about 1.33 x d) keeps all of it, an infill-only one its
    # infill; between, linear in the walls (E1 Fix C1: an M4's 1.2mm walls, 0.13mm short of solid, kept 0.4)
    assert jt.boss_share(1.2, 0.4, 3.0) == 1.0  # M3: 1.2mm >= 0.25 x 1.33 x 3 = 1.0mm
    assert jt.boss_share(1.2, 0.4, 4.0) == pytest.approx(0.4 + 0.6 * 1.2 / (0.25 * 1.33 * 4))
    assert jt.boss_share(0.0, 0.4, 4.0) == pytest.approx(0.4)
    assert jt.boss_share(1.33 - 1e-9, 0.4, 4.0) == pytest.approx(1.0)


# --- E1 Fix C1: a nut trap's wall, a head's bearing on infill and under creep, kind= with no load ----------------


def test_a_nut_traps_rating_names_the_wall_over_its_nut():
    # TrapBase's trap is drilled up from the block's underside: the nut bears on its pocket's floor, 20 - 2.9 = 17.1mm
    # under the block's top; the test's 1.63kN is a nut in solid plastic, and the line says what wall this one has
    solid = _fits(TrapBase, 25, load=700 * N, kind="short")
    [line] = [str(i.value) for i in solid.inputs if "pull-out" in str(i.value)]
    assert "the nut under 17.1mm of wall" in line and "a thinner wall may punch through first" in line


def test_a_heads_bearing_counts_the_infill_beyond_the_walls_and_creeps_when_sustained():
    # an M3 flat head (6.72mm) over its 3.4mm hole (ISO 273 medium): solid within 3 walls (1.2mm) of the hole; the
    # ring beyond, to r 3.36mm, on 40% infill (x0.605, Krawulski); sustained, a week's creep x0.8 (Amza)
    r = 3.4 / 2  # M3_FLAT's own clearances (the fasteners spec: every made screw carries ISO 273's)
    solid = math.pi * ((r + 1.2) ** 2 - r ** 2)
    ring = math.pi * (3.36 ** 2 - (r + 1.2) ** 2)
    k = d.infill_strength(0.4).value
    short = _rate(jt.Share(300.0, 0.0), kind="nut_trap", t_into=2.4)
    [line] = [x for x in short.lines if x.startswith("head bearing")]
    bearing = 65.94 * (solid + k * ring)
    assert f"= {force_text(Quantity(bearing / 2.5, 'force'))}" in line and "beyond the walls" in line
    assert "countersunk cone: its projected area" in line
    held = _rate(jt.Share(300.0, 0.0), kind="nut_trap", t_into=2.4, case_kind="sustained")
    [line] = [x for x in held.lines if x.startswith("head bearing")]
    assert f"= {force_text(Quantity(bearing * 0.8 / 4, 'force'))}" in line and "x0.8 creep" in line


def test_kind_without_a_load_is_refused():
    with pytest.raises(ModelError) as err:
        screw_fits(M3_FLAT, 8 * mm, through=Lid().screws, into=Base().inserts, kind="short")
    assert err.value.code == "bad-check-args" and "give load= or shear=" in err.value.message


# --- E1 final fixes (the final review's m3, m8) ---------------------------------------------------------------------


def test_float_noise_neither_governs_nor_prints():
    # a seam's pull of 1.5e-08N beside its shear: "shank bearing" governs, not "pull and shear", and no pull line
    seam = _rate(jt.Share(1.49e-08, 400.0))
    assert seam.governs == "shank bearing"
    assert not any(x.startswith(("pull-out", "head bearing", "pull and shear")) for x in seam.lines), seam.lines
    both = _rate(jt.Share(300.0, 400.0))
    assert both.governs == "pull and shear"


def test_the_shank_bearing_line_names_the_weaker_plys_strength():
    # ASA has no sourced compressive strength: its σ_XY stands in, and the line says so, not "Amza"
    asa = d.material("asa")
    line = next(x for x in _rate(jt.Share(0.0, 400.0), into=asa, through=asa).lines if "shank bears" in x)
    bears = line.split("the shank bears")[1]
    assert "σ_XY for σ_c: none sourced" in bears and "Amza" not in bears
    line = next(x for x in _rate(jt.Share(0.0, 400.0)).lines if "shank bears" in x)
    assert "σ_c, Amza 2021" in line.split("the shank bears")[1]


def test_a_brackets_guessed_stiffness_is_a_placeholder_whatever_its_count():
    """No coupon test behind a bracket's stiffness makes the joint a placeholder, one bracket or two, one of them
    given (#208)."""
    from aicad.kits.structure.joint_springs import bracket

    kinds = {bracket(size=20.0, count=n, given=given).kind for n, given in ((1, ()), (2, ()), (2, (1e6, None)))}
    assert kinds == {"placeholder"}
