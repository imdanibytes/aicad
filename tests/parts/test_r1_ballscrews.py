"""Ball screws, their nuts and support units, and the couplers that drive them (R1 spec §2, §7): the research's worked
numbers (critical speed, DN, buckling, back-driving, stall thrust), each part's envelope and ports, the BK10's holes
for M6 under its own counterbore, a screw assembled into a BK10 and a BF10 with no interference, Misumi's couplers by
class and rating."""
import pytest

from aicad import M4, M6, Assembly, Box, Holes, Part, build, deg, hole, joint, mm, no_interference, reach
from aicad import screw_fits, xyz
from aicad.parts import BallNut, BallScrew, Coupler, EndSupport, PartError, data, screw_data as sd


def test_the_screws_carry_hiwins_diameters_and_the_lower_rating():
    s = sd.SFU1204
    assert (s.d, s.lead, s.pitch_d, s.root) == (12 * mm, 4 * mm, 12.25 * mm, 9.792 * mm)
    assert s.ca.value == pytest.approx(5800) and s.ca.source is sd.PHIDGETS  # the lower published rating
    assert s.ca_alt.value == pytest.approx(8850) and s.ca_alt.source is sd.TBI_NUTS
    assert sd.SFU1605.ca.value == pytest.approx(860 * 9.80665) and sd.SFU1605.ca.source is sd.HIWIN_ROLLED
    assert (s.play, sd.SFU1605.play) == (0.05 * mm, 0.08 * mm) and s.lead_error == 0.05 * mm
    assert (s.nut, s.fixed, s.floating) == ("SFU1204", "BK10", "BF10")


def test_the_research_worked_numbers():
    """R1 §7: an SFU1204 over 450mm fixed-supported: 7,302rpm critical, DN 4,082rpm, about 4.5kN buckling; 3.5kg on a
    vertical 1204 back-drives it with about 20mN·m; a 2.26N·m motor stalls it at about 3.2kN (a BK10 is rated 3.1)."""
    s = sd.SFU1204
    assert sd.critical_speed(s.root.value, 450, "fixed-supported") == pytest.approx(7302, abs=1)
    assert sd.dn_speed(s.pitch_d.value) == pytest.approx(4082, abs=1)
    assert sd.buckling(s.root.value, 450, "fixed-supported") == pytest.approx(4540, rel=1e-3)
    eta1, eta2, theta = sd.efficiencies(4, 12.25)
    assert theta == pytest.approx(5.93, abs=0.01) and eta1 == pytest.approx(0.911, abs=1e-3)
    assert eta2 == pytest.approx(0.902, abs=1e-3)
    assert sd.backdrive_torque(3.5 * 9.80665, 4, eta2) * 1000 == pytest.approx(19.7, abs=0.1)  # mN·m
    assert sd.stall_thrust(2.26, 4, eta1) == pytest.approx(3234, abs=2)
    assert sd.BK10.axial.value == pytest.approx(3100) and sd.BK10.axial.source is sd.THK_UNITS
    assert sd.screw_yield(s.root.value) == pytest.approx(116 * 9.792 ** 2)
    assert sd.fixity(("fixed", "supported")) == "fixed-supported" and sd.fixity(("fixed",)) == "fixed-free"


def test_the_support_units_are_thks_envelopes():
    bk, bf, fk = sd.BK10, sd.BF10, sd.FK10
    assert (bk.length, bk.width, bk.height, bk.centre_h, bk.pitch) == (25 * mm, 60 * mm, 39 * mm, 22 * mm, 46 * mm)
    assert (bk.hole_d, bk.cbore_d, bk.cbore_h, bk.screw) == (6.6 * mm, 10.8 * mm, 5 * mm, M6)
    assert bf.bore == 8 * mm and bf.style == "supported" and bk.style == "fixed" and fk.shape == "flange"
    assert sd.FF10.screw.name == "M3" and sd.FK15.screw.name == "M5"


@pytest.fixture(scope="module")
def bodies():
    parts = {"screw": BallScrew("SFU1204", 450 * mm), "nut": BallNut("SFU1204"), "bk": EndSupport("BK10"),
             "bf": EndSupport("BF10"), "fk": EndSupport("FK10"), "ff": EndSupport("FF10")}
    from aicad import evaluate
    from aicad.kernel.faces import bounds

    return {k: [round(v, 2) for v in bounds(evaluate(p).shape)] for k, p in parts.items()}


def test_each_part_is_its_envelope(bodies):
    assert bodies["screw"] == [-6.0, -6.0, 0.0, 6.0, 6.0, 450.0]
    assert bodies["nut"] == [-20.0, -15.0, -10.0, 20.0, 15.0, 30.0]  # Ø40 flange, 30 across its flats, 40 long
    x0, y0, z0, x1, y1, z1 = bodies["bk"]
    assert (x0, x1, z0, z1) == (-30.0, 30.0, 0.0, 39.0)
    x0, y0, z0, x1, y1, z1 = bodies["fk"]
    assert (z1, x1 - x0) == (10.0, 42.0)


def test_the_nut_has_six_holes_for_its_m4_from_the_flanges_far_side():
    nut = BallNut("SFU1204").record()
    assert len(nut.holes.at) == 6 and nut.holes.spec.item is M4 and nut.holes.spec.bore_d == 4.5 * mm
    assert str(nut.holes.spec) == "hole.clearance(M4, d=4.5*mm)" and nut.screws.hardware is M4


class Base(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.slab = Box(600 * mm, 100 * mm, 15 * mm).at(0 * mm, 0 * mm, -15 * mm)
        u, c = sd.BK10.pitch.value / 2, sd.BK10.pitch_along.value / 2
        # under the BK10's four holes once it is turned -90deg about z at x = 200: its x along world -y
        self.taps = Holes(hole.tapped(M6), 12 * mm, at=[xyz(x=200 * mm + a * mm, y=b * mm) for a in (-c, c)
                                                        for b in (-u, u)]).through(self.slab.top)


class Drive(Assembly):
    """A BK10 at x = 200 (its bore along -x after the turn), the screw from it to a BF10, the coupler on its tip."""

    def build(self):
        self.base = Base()
        self.bk = EndSupport("BK10").at(200 * mm, 0 * mm, 0 * mm, turn=-90 * deg)
        self.screw = BallScrew("SFU1204", 450 * mm)
        joint(self.bk.shoulder, self.screw.shoulder)
        self.bf = EndSupport("BF10")
        joint(self.screw.float_shoulder, self.bf.shoulder)
        self.coupler = Coupler(6.35 * mm, 8 * mm, kind="slit")
        joint(self.screw.motor_tip, self.coupler.seat_b)

    def checks(self):
        for a, b in ((self.bk, self.screw), (self.bf, self.screw), (self.coupler, self.bk), (self.bk, self.base),
                     (self.bf, self.base)):
            yield no_interference(a, b)
        yield screw_fits(M6, 35 * mm, through=self.bk.holes, into=self.base.taps)
        yield reach(self.bk.holes)


@pytest.fixture(scope="module")
def drive():
    return build(Drive())


def test_a_screw_in_its_bk10_and_bf10_with_its_coupler(drive):
    assert drive.ok, [d.message for d in drive.diagnostics]
    assert all(c.passed for c in drive.checks), [c.message for c in drive.checks if not c.passed]
    [fit] = [c for c in drive.checks if c.name.startswith("screw_fits")]
    assert "M6x35 engages 7.5mm" in fit.message, fit.message  # 32.5 ears less the 5mm counterbore: a 27.5 grip


def test_the_bk10s_holes_are_its_own_for_m6():
    bk = EndSupport("BK10").record()
    assert str(bk.holes.spec) == "hole.clearance(M6, d=6.6*mm, cbore=(10.8*mm, 5*mm))"
    assert bk.screws.hardware is M6 and len(bk.holes.at) == 4  # 46 across, 13 along (THK's P, C1)


@pytest.mark.parametrize("call, words", [
    (lambda: BallScrew("SFU1208"), "SFU1204, SFU1605, SFU1610, SFU2005"),
    (lambda: EndSupport("BK8"), "BK10, BK12, BK15, BF10"),
    (lambda: BallScrew("SFU1204", 50 * mm).record(), "leaves no thread"),
    (lambda: BallScrew("SFU1204", fixed="BK12"), "take a 10mm journal: BK10, FK10"),  # R1 Task 2 (more refusals)
    (lambda: BallScrew("SFU1204", fixed="BK99"), "BK10, BK12, BK15, FK10, FK12, FK15"),
    (lambda: BallScrew("SFU1204", floating="BF99"), "BF10, BF12, BF15, FF10, FF12, FF15, or None"),
    (lambda: BallNut("SFU9999"), "SFU1204, SFU1605, SFU1610, SFU2005"),
    (lambda: Coupler(5 * mm, 8 * mm, kind="oldham"), "oldham: 6.35x10mm (od 25), 6.35x8mm (od 20)"),
])
def test_unknown_sizes_and_short_screws_are_refused(call, words):
    with pytest.raises(PartError) as exc:
        call()
    assert words in exc.value.message, exc.value.message


@pytest.mark.parametrize("kind, od, spider, name, torque", [
    ("slit", None, None, "COUPLER_SLIT_25_6_35X8", 2.0),  # the highest rated with the bores: the 25mm class
    ("slit", 20 * mm, None, "COUPLER_SLIT_20_6_35X8", 1.0),
    ("oldham", None, None, "COUPLER_OLDHAM_20_6_35X8", 1.2),
    ("jaw", None, None, "COUPLER_JAW_20R_6_35X8", 5.0),  # red, the stiffer spider, by default
    ("jaw", None, "blue", "COUPLER_JAW_20B_6_35X8", 1.8),
    ("helical", None, None, "COUPLER_6_35X8", 1.0),  # typical: taken as Misumi's 20mm slit coupling
])
def test_couplers_by_kind_and_class(kind, od, spider, name, torque):
    c = data.coupler(6.35 * mm, 8 * mm, kind, od, spider)
    assert c.name == name and c.torque.value == pytest.approx(torque)
    if kind != "helical":
        assert c.clamped and c.torque.source.kind == "maker"
    else:
        assert c.torque.source is data.HELICAL_RATED and c.torque.source.kind == "typical"


def test_a_slit_couplers_clamp_screws_are_cap_screws():
    c = Coupler(6.35 * mm, 8 * mm, kind="slit").record()
    assert c.set_a.hardware.name == "M3" and c.spec.stiffness.value == pytest.approx(380)


def _thread(**ends) -> tuple:
    r = BallScrew("SFU1204", 450 * mm, **ends).record()
    return round(r.thread_start, 6), round(r.thread_end, 6)


def test_a_screw_machined_for_other_units_or_for_none():
    """The thread runs between its journals: 10mm of floating journal (BF10's) and 39 + 15 of fixed end on a BK10;
    none at the floating end (fixed-free) starts it at the tip; an FK10's 36 and a clone's 36mm journal each end it
    3mm further out."""
    assert _thread() == (10.0, 396.0)
    assert _thread(floating=None) == (0.0, 396.0)
    assert _thread(fixed="FK10", floating="FF10") == (10.0, 399.0)
    assert _thread(journal=36 * mm) == (10.0, 399.0)
