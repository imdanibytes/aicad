"""Joints that carry load (E1 Task 6, spec §4, §9.1): a screw group's shares (even pull, prying about its patch's
edge, a lap's couple, twist), each screw rated against what a printed part holds (pull-out, head bearing, slip or the
shank's bearing), the M3 insert's 1.17kN in PETG, preload T/(K·d), a tab's bending, and screw_fits(load=)."""
import pytest

from aicad import M2, M2_HEATSET, M3_FLAT, M3_HEATSET, Assembly, Box, Holes, N, Part, build, hole, mm, screw_fits
from aicad.core.graph import ModelError
from aicad.core.units import UnitError
from aicad.profile import Profile
from aicad.structure import data as d
from aicad.structure import joints as jt

PETG = Profile(process="fdm", material="petg")
PETG_D = d.PRINTED["petg"]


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
    held = jt.rate(jt.Share(0.0, 50.0), kind="insert", screw=screw, into=PETG_D, through=PETG_D, case_kind="short",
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
    size = kw.pop("size", "M3")

    class Stack(Assembly):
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
    assert any("pull-out 300N against 1170N" in str(i) for i in ok.inputs)
    over = _stack(load=600 * N)  # sustained: x0.8 creep, / 4
    assert not over.passed and "pull-out is x1.3 of its capacity" in over.message and "nut trap" in over.message
    unchanged = _stack()
    assert unchanged.passed and "carries" not in unchanged.message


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
