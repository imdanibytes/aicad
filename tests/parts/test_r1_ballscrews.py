"""Ball screws, their nuts and support units, and the couplers that drive them (R1 spec §2, §7): the research's worked
numbers (critical speed, DN, buckling, back-driving, stall thrust), each part's envelope and ports, the BK10's holes
for M6 under its own counterbore, a screw assembled into a BK10 and a BF10 with no interference, Misumi's couplers by
class and rating."""
import dataclasses

import pytest

from aicad import M2_5, M3, M4, M6, Assembly, Box, Holes, Part, build, deg, hole, joint, mm, no_interference, reach
from aicad import screw_fits, xyz
from aicad.errors import AicadError
from aicad.kits.mech import BallNut, BallScrew, Coupler, EndSupport, screw_data as sd
from aicad.parts import PartError
from aicad.kits.mech.catalogue import data


def test_the_screws_carry_hiwins_diameters_and_the_lower_rating():
    s = sd.SFU1204
    assert (s.d, s.lead, s.pitch_d, s.root) == (12 * mm, 4 * mm, 12.25 * mm, 9.7 * mm)
    # batch 7 (audit m2): the research's defaults table, 9.7 typical: Hiwin's 9.792 rounded down for TBI's 2.5mm ball
    assert s.root.source is sd.CLONE_ROOT and s.root.source.kind == "typical" and "derived" in s.root.source.note
    assert sd.SFU1605.root.source is sd.HIWIN_SHAFT and s.pitch_d.source is sd.HIWIN_SHAFT
    assert s.ca.value == pytest.approx(5800) and s.ca.source is sd.PHIDGETS  # the lower published rating
    assert s.ca_alt.value == pytest.approx(8850) and s.ca_alt.source is sd.TBI_NUTS
    assert sd.SFU1605.ca.value == pytest.approx(860 * 9.80665) and sd.SFU1605.ca.source is sd.HIWIN_ROLLED
    assert (s.play, sd.SFU1605.play) == (0.05 * mm, 0.08 * mm) and s.lead_error == 0.05 * mm
    assert (s.nut, s.fixed, s.floating) == ("SFU1204", "BK10", "BF10")


def test_the_research_worked_numbers():
    """R1 §7: an SFU1204 over 450mm fixed-supported: 7,233rpm critical (7,302 on Hiwin's 9.792 root: batch 7, the
    clone's 9.7), DN 4,082rpm, about 4.4kN buckling; 3.5kg on a vertical 1204 back-drives it with about 20mN·m; a
    2.26N·m motor stalls it at about 3.2kN (a BK10 is rated 3.1)."""
    s = sd.SFU1204
    assert sd.critical_speed(s.root.value, 450, "fixed-supported") == pytest.approx(7233, abs=1)
    assert sd.dn_speed(s.pitch_d.value) == pytest.approx(4082, abs=1)
    assert sd.buckling(s.root.value, 450, "fixed-supported") == pytest.approx(4372, rel=1e-3)
    eta1, eta2, theta = sd.efficiencies(4, 12.25)
    assert theta == pytest.approx(5.93, abs=0.01) and eta1 == pytest.approx(0.911, abs=1e-3)
    assert eta2 == pytest.approx(0.902, abs=1e-3)
    assert sd.backdrive_torque(3.5 * 9.80665, 4, eta2) * 1000 == pytest.approx(19.7, abs=0.1)  # mN·m
    assert sd.stall_thrust(2.26, 4, eta1) == pytest.approx(3234, abs=2)
    assert sd.BK10.axial.value == pytest.approx(3100) and sd.BK10.axial.source is sd.THK_UNITS
    assert sd.screw_yield(s.root.value) == pytest.approx(116 * 9.7 ** 2)
    assert sd.fixity(("fixed", "supported")) == "fixed-supported" and sd.fixity(("fixed",)) == "fixed-free"


def test_the_support_units_are_thks_envelopes():
    bk, bf, fk = sd.BK10, sd.BF10, sd.FK10
    assert (bk.length, bk.width, bk.height, bk.centre_h, bk.pitch) == (25 * mm, 60 * mm, 39 * mm, 22 * mm, 46 * mm)
    assert (bk.hole_d, bk.cbore_d, bk.cbore_h, bk.screw) == (6.6 * mm, 10.8 * mm, 5 * mm, M6)
    assert bf.bore == 8 * mm and bf.style == "supported" and bk.style == "fixed" and fk.shape == "flange"
    assert sd.FF10.screw.name == "M3" and sd.FK15.screw.name == "M5"
    assert "Ø5.5 under Ø9.5: M5" in sd.UNIT_SCREW.where  # batch 7 (audit m4): the FK15/FF15's M5 has its source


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
    # batch 7 (audit m9): a list where a name goes was a TypeError (unhashable)
    (lambda: BallScrew("SFU1204", floating=["BF10"]), "BallScrew floating end ['BF10']: the mech kit has floating"),
    (lambda: BallScrew("SFU1204", fixed=["BK10"]), "BallScrew fixed end ['BK10']: the mech kit has fixed ends"),
    (lambda: sd.ball_screw("SFU1204", floating=8), "BallScrew floating end 8: the mech kit has floating"),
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
    """The catalog's own cap screws (M3 on the 25mm class, M2.5 on the 20mm), never a SetScrew of the same name."""
    c = Coupler(6.35 * mm, 8 * mm, kind="slit").record()
    assert c.set_a.hardware is M3 and c.set_b.hardware is M3 and c.spec.stiffness.value == pytest.approx(380)
    small = Coupler(6.35 * mm, 8 * mm, kind="slit", od=20 * mm).record()
    assert small.set_a.hardware is M2_5
    helical = Coupler(5 * mm, 8 * mm).record()
    assert helical.set_a.hardware is not M3 and helical.set_a.hardware.name == "M3"  # the grub screw is another object


@pytest.mark.parametrize("call, words", [
    (lambda: Coupler(6.35 * mm, 8 * mm, kind="slit", spider="red"),
     ["spider 'red'", "a slit coupler has no spider", "drop spider=", 'kind="jaw"']),
    (lambda: Coupler(6.35 * mm, 8 * mm, kind="jaw", spider="green"),
     ["spider 'green'", "blue, red", 'spider="blue"']),
])
def test_a_spider_the_coupler_does_not_have_is_named(call, words):
    """The bores exist; it is the spider that does not: say so, not that 6.35x8mm is not among the sizes."""
    with pytest.raises(PartError) as exc:
        call()
    for word in words:
        assert word in exc.value.message, exc.value.message
    assert "has slit: " not in exc.value.message and "6.35x8mm, " not in exc.value.message, exc.value.message


@pytest.mark.parametrize("call, words", [
    (lambda: BallScrew("SFU1204", floating="BF15"),
     ["BallScrew SFU1204 floating end 'BF15'", "journal under the 12mm thread", "BF10, BF12, FF10, FF12"]),
    (lambda: BallScrew("SFU1204", journal=5 * mm), ["BallScrew journal 5mm", "16mm", "lock nut", "journal=36*mm"]),
    (lambda: BallScrew("SFU1204", journal=-5 * mm), ["BallScrew journal -5mm", "16mm"]),
    # a journal exactly the lock nut's thread long leaves the bearing no seat (R1 batch 2)
    (lambda: BallScrew("SFU1204", journal=16 * mm), ["BallScrew journal 16mm", "longer than", "seat", "journal=36*mm"]),
])
def test_a_screws_ends_that_cannot_be_machined_are_refused(call, words):
    """The floating end's journal must be thinner than the thread; the fixed end's bearing journal must be longer than
    its lock-nut thread (the bearing needs its seat too). Both are PartErrors naming the fix, not a nonsense model."""
    with pytest.raises(PartError) as exc:
        call()
    for word in words:
        assert word in exc.value.message, exc.value.message


def test_a_floating_end_under_the_thread_and_a_journal_past_the_lock_nut_are_accepted():
    assert _thread(floating="FF12") == (11.0, 396.0)
    assert BallScrew("SFU1605", 450 * mm, floating="BF15").record().thread_start == pytest.approx(13.0)
    assert BallScrew("SFU1204", 450 * mm, journal=17 * mm).record().thread_end == pytest.approx(418.0)


def test_an_end_fixity_with_no_factor_is_refused_naming_the_supports():
    """`fixity()` returns "free" for a screw with no fixed end; critical_speed and buckling refuse it as an AicadError
    (not a KeyError) naming the supports to give."""
    assert sd.fixity(()) == "free" and sd.fixity(("supported",)) == "free" and sd.fixity(("fixed",) * 3) == "free"
    for call in (lambda: sd.critical_speed(9.792, 400, "free"), lambda: sd.buckling(9.792, 400, "free")):
        with pytest.raises(AicadError) as exc:
            call()
        assert exc.value.code == "bad-check-args" and "'free'" in exc.value.message, exc.value.message
        assert "a fixed end" in exc.value.message and "fixed-supported" in exc.value.message, exc.value.message


def test_the_end_factors_are_sourced():
    """Every THK factor is a Factor on its source (the module's own rule); the supported-supported buckling factor is
    TBI's, THK's table having none."""
    assert sd.SPEED_FACTOR["fixed-supported"].value == pytest.approx(15.1)
    assert all(f.source is sd.THK_SPEED for f in sd.SPEED_FACTOR.values())
    assert sd.BUCKLING_FACTOR["fixed-supported"].source is sd.THK_BUCKLING
    assert sd.BUCKLING_FACTOR["supported-supported"].value == pytest.approx(5.0)
    assert sd.BUCKLING_FACTOR["supported-supported"].source is sd.TBI_BUCKLING
    assert sd.TBI_BUCKLING.kind == "maker" and "5.1" in sd.TBI_BUCKLING.where
    assert "C13" in sd.TBI_BUCKLING.where and "C16" in sd.TBI_BUCKLING.where  # the catalogue's pages (the research's)
    assert sd.TBI_BUCKLING.note.startswith("derived:") and "9.807" in sd.TBI_BUCKLING.note  # kgf to N, rounded
    assert sd.SLENDER.source.kind == "maker" and sd.YIELD_FACTOR.source is sd.THK_BUCKLING


@pytest.mark.parametrize("query, kind, part", [
    ("sfu1204", "ball_screw", "BallScrew"), ("sfu1204", "ball_nut", "BallNut"), ("bk10", "end_support", "EndSupport"),
])
def test_every_ball_screw_kind_has_a_your_own_line(capsys, query, kind, part):
    """`aicad catalog` says how to declare a ball screw, a nut or a support unit the tables lack."""
    from aicad.cli import main

    assert main(["catalog", query]) == 0
    out = capsys.readouterr().out
    assert any(line.startswith("your own: ") and f"{part}(spec=" in line for line in out.splitlines()), (kind, out)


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


# --- batch 8 (M3): a ball screw or support unit of your own -----------------------------------------------------------


def _call(line: str, head: str) -> str:
    """The balanced call starting at `head` in a catalog line."""
    start, depth = line.index(head), 0
    for i in range(start, len(line)):
        depth += 1 if line[i] == "(" else -1 if line[i] == ")" else 0
        if depth == 0 and line[i] == ")":
            return line[start:i + 1]
    return line[start:]


def _names() -> dict:
    import aicad
    import aicad.parts as parts
    from aicad.kits import mech

    return {**{n: getattr(aicad, n) for n in dir(aicad) if not n.startswith("_")},
            **{n: getattr(parts, n) for n in dir(parts) if not n.startswith("_")}, "parts": parts,
            **{n: getattr(mech, n) for n in mech.__all__}, "mech": mech}  # a motion row's lines: the mech kit's


@pytest.mark.parametrize("kind, head", [
    ("ball_screw", "BallScrew(spec="), ("end_support", "EndSupport(spec="),
])
def test_the_catalogs_own_examples_build(kind, head):
    """M3: the catalog's "your own:" lines for a ball screw and a support unit (a fixed block, and a floating flange)
    were placeholders, and a complete spec of your own crashed bare: each example builds."""
    from aicad.replies import own_lines

    calls = [_call(line, head) for line in own_lines(kind) if head in line]
    assert calls, own_lines(kind)
    for call in calls:
        assert build(eval(call, _names())).ok, call
    if kind == "end_support":
        specs = [eval(c, _names()).spec for c in calls]
        assert {(s.style, s.shape) for s in specs} == {("fixed", "block"), ("supported", "flange")}


def _mine(**changes):
    return dataclasses.replace(sd.SFU1204, name="MY1204", **changes)


@pytest.mark.parametrize("changes, words", [
    ({"fixed": ""}, ["MY1204", 'fixed=""', "BK10", "FK15", "fixed_end=FixedEnd("]),
    ({"fixed": "FK99"}, ['fixed="FK99"', "BK10", "fixed_end=FixedEnd("]),
    ({"floating": "BF99"}, ['floating="BF99"', "BF10", "FF15", "floating_end=FloatingEnd("]),
])
def test_an_end_aicad_does_not_know_is_refused_naming_the_ends(changes, words):
    """M3: `fixed` defaulting to "" or naming no unit raised a bare KeyError: refused, naming the ends aicad knows and
    how to give your own."""
    with pytest.raises(PartError) as exc:
        BallScrew(spec=_mine(**changes), length=400 * mm).record()
    for word in words:
        assert word in exc.value.message, exc.value.message


def test_a_screw_of_your_own_carries_its_own_journals():
    """M3: a spec of your own gives its ends' journals (FixedEnd, FloatingEnd from its drawing); a FixedEnd at the far
    end makes it fixed-fixed; fixed=None or floating=None is a plain thread to that tip."""
    bk, bf = sd.FIXED_ENDS["BK10"], sd.FLOATING_ENDS["BF10"]
    own = dataclasses.replace(bk, unit="MY_BK", e=30 * mm)
    r = BallScrew(spec=_mine(fixed="MY_BK", fixed_end=own, floating_end=bf), length=400 * mm).record()
    assert (r.thread_start, r.thread_end) == (pytest.approx(10.0), pytest.approx(400 - 30 - 15))
    both = BallScrew(spec=_mine(floating="BK10", floating_end=bk), length=400 * mm)
    r = both.record()
    assert (r.thread_start, r.thread_end) == (pytest.approx(39.0), pytest.approx(400 - 39 - 15))
    assert build(both).ok
    plain = BallScrew(spec=_mine(fixed=None, floating=None), length=400 * mm)
    r = plain.record()
    assert (r.thread_start, r.thread_end) == (pytest.approx(0.0), pytest.approx(400.0))
    assert build(plain).ok and "free" in plain.spec.extra()["ends"] and "plain" in plain.spec.extra()["ends"]


@pytest.mark.parametrize("spec, words", [
    (dataclasses.replace(sd.BK10, name="MY_BK", centre_h=None, ear_h=None), ["MY_BK", "centre_h=", "ear_h="]),
    (dataclasses.replace(sd.FK10, name="MY_FK", pilot=None), ["MY_FK", "pilot="]),
    (dataclasses.replace(sd.BK10, name="MY_BK", collar_d=None), ["MY_BK", "collar_d="]),
    (dataclasses.replace(sd.BK10, name="MY_BK", shape="cube"), ["MY_BK", 'shape="block"', '"flange"']),
])
def test_a_support_unit_missing_a_field_its_shape_draws_is_refused_naming_it(spec, words):
    """M3: `EndSupportSpec(style="fixed", shape="block", ...)` without its block's fields raised an AttributeError."""
    with pytest.raises(PartError) as exc:
        EndSupport(spec=spec).record()
    for word in words:
        assert word in exc.value.message, exc.value.message


@pytest.mark.parametrize("kind", ["slit", "jaw", "helical"])
def test_a_12mm_bore_says_no_catalogue_coupler_has_one_and_how_to_write_yours(kind):
    """Carry-over 4: an SFU2005's motor journal on a BK15 is 12mm, and no catalogue coupler has a 12mm bore (Misumi's
    30mm jaw class takes 7 to 12mm, untabulated): the refusal says so, and its CouplerSpec builds."""
    with pytest.raises(PartError) as exc:
        data.coupler(8 * mm, 12 * mm, kind)
    message = exc.value.message
    assert "no catalogue coupler has a 12mm bore" in message and "SFU2005" in message and "BK15" in message, message
    start = message.index("Coupler(spec=")
    call, depth = None, 0
    for i in range(start, len(message)):
        depth += 1 if message[i] == "(" else -1 if message[i] == ")" else 0
        if depth == 0 and message[i] == ")":
            call = message[start:i + 1]
            break
    part = eval(call, _names())  # noqa: S307 (the refusal's own call)
    assert build(part).ok and part.spec.d2.value == pytest.approx(12), call


@pytest.mark.parametrize("d1", [5, 8])
def test_the_12mm_bore_refusals_coupler_is_the_blue_spiders_and_names_its_placeholders(d1):
    """Batch 9 (review of carry-over 4): the CouplerSpec in the 12mm refusal rated the D30 at its red spider's 12.5N·m
    and gave set_screw=M4, set_from_end=8mm as if from "your coupler's drawing"; for a 5mm motor shaft it offered a 5mm
    bore the D30 lacks (bores 7 to 12mm). Now: the blue spider's 4N·m and 46N·m/rad (the least, Misumi's), the two
    unsourced fields named as placeholders, and the small bore at 8mm."""
    with pytest.raises(PartError) as exc:
        data.coupler(d1 * mm, 12 * mm, "jaw")
    message = exc.value.message
    start = message.index("Coupler(spec=")
    call, depth = None, 0
    for i in range(start, len(message)):
        depth += 1 if message[i] == "(" else -1 if message[i] == ")" else 0
        if depth == 0 and message[i] == ")":
            call = message[start:i + 1]
            break
    assert "torque=4*N*m" in call and 'spider="blue"' in call and "12.5*N*m" not in call, call
    assert "set_screw= and set_from_end= are placeholders" in message, message
    part = eval(call, _names())  # noqa: S307 (the refusal's own call)
    assert build(part).ok and part.spec.d1.value >= 7 and part.spec.d2.value == pytest.approx(12), call
