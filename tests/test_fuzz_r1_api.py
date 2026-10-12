"""Fuzzing R1's public API for robustness (R1 spec §2 to §4): random wrong-type and out-of-range arguments to every R1
constructor, lookup and check declaration (BallScrew, BallNut, EndSupport, Coupler, Spindle, EndMill, collet, Extrusion,
TNut, Bracket, DragChain, Nema(model=), cutting_force, drives, BallScrewPair, covers, feet_ok, turns allow=) only ever
raise an `AicadError` carrying a kebab-case code, never a built-in exception; a part that records also evaluates (in
a worker process: a native OCCT crash is a finding, `tests/kernel/fuzz_isolation.py`) raising nothing else.

And what an accepted value does: drives' four results do not get easier when a speed, acceleration, friction or force
changes sign, and no result passes on a NaN input; cutting_force returns a finite, positive force or refuses.

Known bugs, pinned strict-xfail at the bottom and their domains skipped in the properties (the comments name them):
- drives takes a negative `speed`, `accel` or `friction` (the torque passes at -200mm/s, "at -3000rpm", -2000mm/s²
  or -400N, where the positive values fail it);
- drives takes a NaN `speed`, `accel`, `friction` or `force`: all four results pass ("at nanrpm", "nanN·m needed
  ... nothing asked");
- cutting_force takes an infinite fz or kc and returns an infinite force;
- DragChain(stroke=inf*mm) or (pitch=1e-308*mm) raises a bare OverflowError (ChainSpec.length), and one of a
  2e291mm stroke and a 1.7e15mm pitch records, then segfaults OCCT in sketch_face (no bound on its size); no R1
  part bounds its sizes: a BallScrew 3.6e81mm long records, then its evaluation spins in OCCT's fuse (past 120s);
- covers takes a corner with a NaN x or y and passes ("(0mm x 0mm) ... to spare nanmm"), and an infinite one fails
  as "the kernel failed to measure this check (cannot convert float infinity to integer)", a built-in error caught;
- an Extrusion 15mm long or shorter records, then fails to evaluate ("extrusion.end_b: cut had no effect")."""
import math
import re

import pytest
from hypothesis import assume, event, given, settings
from hypothesis import strategies as st

from aicad import M4, N, build, feet_ok, mm, s, xyz
from aicad.core.units import _DIMS, Quantity
from aicad.errors import AicadError
from aicad.kits import mech
from aicad.parts import (BallNut, BallScrew, Bracket, Coupler, DragChain, EndMill, EndSupport, Extrusion, Nema,
                         Spindle, TNut, ball_nut, ball_screw, bracket, collet, coupler, cutting_force, data, drag_chain,
                         drive_data, end_mill, end_support, extrusion, frame_data, nema, screw_data, spindle, t_nut,
                         tool_data)
from aicad.parts.cutting import CUT_MATERIALS
from tests.kernel import fuzz_isolation
from tests.mech.test_r1_drives import Axis
from tests.mech.test_r1_turns import Mill

FUZZ = settings.default.max_examples > 25  # `--hypothesis-profile=fuzz`


def budget(ci: int) -> settings:
    """`ci` examples in the suite's profile, the profile's own under `fuzz`."""
    return settings(max_examples=settings.default.max_examples if FUZZ else ci)


CODE = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")


def robust(call):
    """`call()`'s value, or None when it refuses with an AicadError carrying a code; anything else raised fails."""
    try:
        return call()
    except AicadError as err:
        assert isinstance(err.code, str) and CODE.fullmatch(err.code), (type(err).__name__, err.code, err)
        return None


# --- values -----------------------------------------------------------------------------------------------------------

NAN, INF = float("nan"), float("inf")
NUMS = st.one_of(st.floats(allow_nan=True, allow_infinity=True),
                 st.sampled_from([0.0, -0.0, -1.0, 1e-300, 1e300, NAN, INF, -INF]))
WILD = st.one_of(NUMS, st.floats(-1e4, 1e4))
quantities = st.builds(Quantity, NUMS, st.sampled_from(sorted(_DIMS)))
NAMES = sorted({*screw_data.BALL_SCREWS, *screw_data.BALL_NUTS, *screw_data.END_SUPPORTS, *tool_data.COLLETS,
                *tool_data.END_MILLS, *tool_data.SPINDLES, *frame_data.EXTRUSIONS, *frame_data.TNUTS,
                *frame_data.BRACKETS, *frame_data.CHAINS, *drive_data.NEMA23_MODELS, *screw_data.FIXED_ENDS,
                *screw_data.FLOATING_ENDS, *CUT_MATERIALS, "helical", "slit", "oldham", "jaw", "red", "blue"})
names = st.one_of(st.sampled_from(NAMES), st.sampled_from(NAMES).map(lambda n: f" {n.lower()}\t"),
                  st.text(max_size=12))
OBJECTS = [object(), M4, data.NEMA17, screw_data.BK10, screw_data.SFU1204, tool_data.ER11, tool_data.C3D_201,
           tool_data.DC52_500W, frame_data.HBLFSN5, frame_data.HNTT5_5, int, len, ..., NotImplemented]
JUNK = st.one_of(st.none(), st.booleans(), st.integers(-10 ** 12, 10 ** 12), NUMS, names, quantities,
                 st.lists(st.integers(-3, 3), max_size=3), st.lists(st.integers(-3, 3), max_size=3).map(tuple),
                 st.dictionaries(st.text(max_size=3), st.integers(), max_size=2), st.sampled_from(OBJECTS),
                 st.sets(st.integers(), max_size=2))


def of(dim: str, lo: float, hi: float):
    """A quantity of `dim`: sensible (lo to hi), or any value at all (NaN, infinite, negative, zero)."""
    return st.one_of(st.floats(lo, hi).map(lambda v: Quantity(round(v, 3), dim)), st.builds(Quantity, WILD,
                                                                                          st.just(dim)))


def arg(valid):
    """A parameter: a valid value most often, else anything."""
    return st.one_of(valid, valid, valid, JUNK)


# --- lookups ----------------------------------------------------------------------------------------------------------

LOOKUPS = {
    "ball_screw": (ball_screw, st.fixed_dictionaries(
        {"name": arg(st.sampled_from(list(screw_data.BALL_SCREWS)))},
        optional={"fixed": arg(st.sampled_from([None, *screw_data.FIXED_ENDS])),
                  "floating": arg(st.sampled_from(["", None, *screw_data.FLOATING_ENDS])),
                  "journal": arg(of("length", 0, 60))})),
    "ball_nut": (ball_nut, st.fixed_dictionaries({"name": arg(st.sampled_from(list(screw_data.BALL_NUTS)))})),
    "end_support": (end_support, st.fixed_dictionaries({"name": arg(st.sampled_from(list(screw_data.END_SUPPORTS)))})),
    "collet": (collet, st.fixed_dictionaries({"name": arg(st.sampled_from(list(tool_data.COLLETS)))})),
    "end_mill": (end_mill, st.fixed_dictionaries({"name": arg(st.sampled_from(list(tool_data.END_MILLS)))})),
    "spindle": (spindle, st.fixed_dictionaries({"name": arg(st.sampled_from(list(tool_data.SPINDLES)))})),
    "extrusion": (extrusion, st.fixed_dictionaries({"name": arg(st.sampled_from(list(frame_data.EXTRUSIONS)))})),
    "t_nut": (t_nut, st.fixed_dictionaries({"name": arg(st.sampled_from(list(frame_data.TNUTS)))})),
    "bracket": (bracket, st.fixed_dictionaries({"name": arg(st.sampled_from(list(frame_data.BRACKETS)))})),
    "drag_chain": (drag_chain, st.fixed_dictionaries({"name": arg(st.sampled_from(list(frame_data.CHAINS)))})),
    "coupler": (coupler, st.fixed_dictionaries({}, optional={
        "d1": arg(st.sampled_from([5, 6.35, 8, 10]).map(lambda v: v * mm)),
        "d2": arg(st.sampled_from([5, 6.35, 8, 10]).map(lambda v: v * mm)),
        "kind": arg(st.sampled_from(["helical", "slit", "oldham", "jaw"])),
        "od": arg(st.sampled_from([None, 20 * mm, 25 * mm])),
        "spider": arg(st.sampled_from([None, "red", "blue"]))})),
    "nema": (nema, st.fixed_dictionaries({}, optional={
        "size": arg(st.sampled_from([14, 17, 23])), "length": arg(st.one_of(st.none(), of("length", 20, 120))),
        "torque": arg(st.one_of(st.none(), of("torque", 0, 3))),
        "inertia": arg(st.one_of(st.none(), of("inertia", 0, 1000))),
        "model": arg(st.sampled_from([None, *drive_data.NEMA23_MODELS])),
        "brake": arg(st.one_of(st.none(), of("torque", 0, 3)))})),
}


@pytest.mark.parametrize("which", sorted(LOOKUPS))
@budget(40)
@given(data=st.data())
def test_a_catalogue_lookup_refuses_only_with_an_aicad_error(which, data):
    fn, kwargs = LOOKUPS[which]
    kw = data.draw(kwargs, label="kwargs")
    robust(lambda: fn(**kw))


# --- parts: construct, record, evaluate -------------------------------------------------------------------------------

def _parts(arg, tray):
    """Each R1 part's constructor and its arguments, each drawn through `arg` (`arg` itself: valid most often, else
    junk; or the identity: typed values only, their numbers still wild)."""
    LEN = lambda lo, hi: arg(of("length", lo, hi))  # noqa: E731
    return {
        "BallScrew": (BallScrew, st.fixed_dictionaries({}, optional={
            "name": arg(st.sampled_from(list(screw_data.BALL_SCREWS))), "length": LEN(50, 900),
            "fixed": arg(st.sampled_from([None, *screw_data.FIXED_ENDS])),
            "floating": arg(st.sampled_from(["", None, *screw_data.FLOATING_ENDS])), "journal": LEN(10, 60)})),
        "BallNut": (BallNut, st.fixed_dictionaries({}, optional={
            "name": arg(st.sampled_from(list(screw_data.BALL_NUTS)))})),
        "EndSupport": (EndSupport, st.fixed_dictionaries({}, optional={
            "name": arg(st.sampled_from(list(screw_data.END_SUPPORTS)))})),
        "Coupler": (Coupler, st.fixed_dictionaries({}, optional={
            "d1": arg(st.sampled_from([5, 6.35, 8, 10]).map(lambda v: v * mm)),
            "d2": arg(st.sampled_from([5, 6.35, 8, 10]).map(lambda v: v * mm)),
            "kind": arg(st.sampled_from(["helical", "slit", "oldham", "jaw"])),
            "od": arg(st.sampled_from([None, 20 * mm, 25 * mm])),
            "spider": arg(st.sampled_from([None, "red", "blue"]))})),
        "Spindle": (Spindle, st.fixed_dictionaries({"name": arg(st.sampled_from(list(tool_data.SPINDLES)))},
                                                   optional={"nose": LEN(0, 100), "nose_d": LEN(0, 80)})),
        "EndMill": (EndMill, st.fixed_dictionaries({}, optional={
            "name": arg(st.sampled_from(list(tool_data.END_MILLS))),
            "collet": arg(st.one_of(st.sampled_from(list(tool_data.COLLETS)), st.sampled_from(list(
                tool_data.COLLETS.values())))), "insert": LEN(0, 40)})),
        "Extrusion": (Extrusion, st.fixed_dictionaries({}, optional={
            "name": arg(st.sampled_from(list(frame_data.EXTRUSIONS))), "length": LEN(1, 600)})),
        "TNut": (TNut, st.fixed_dictionaries({}, optional={"name": arg(st.sampled_from(list(frame_data.TNUTS)))})),
        "Bracket": (Bracket, st.fixed_dictionaries({}, optional={
            "name": arg(st.sampled_from(list(frame_data.BRACKETS)))})),
        "DragChain": (DragChain, st.fixed_dictionaries({}, optional={
            "name": arg(st.sampled_from(list(frame_data.CHAINS))), "stroke": LEN(1, 600), "pitch": LEN(0, 30),
            "position": LEN(-300, 300), "tray": tray})),
        "Nema": (Nema, st.fixed_dictionaries({}, optional={
            "size": arg(st.sampled_from([14, 17, 23])), "length": arg(st.one_of(st.none(), of("length", 20, 120))),
            "torque": arg(st.one_of(st.none(), of("torque", 0, 3))),
            "inertia": arg(st.one_of(st.none(), of("inertia", 0, 1000))),
            "model": arg(st.sampled_from([None, *drive_data.NEMA23_MODELS])),
            "brake": arg(st.one_of(st.none(), of("torque", 0, 3)))})),
    }


PARTS = _parts(arg, JUNK)
TYPED = _parts(lambda valid: valid, st.none())  # right types, wild numbers: most reach evaluate
_PLAIN = (type(None), bool, int, float, str, Quantity)


def _evaluate(kind: str, kwargs: dict):
    """In the worker: make the part and evaluate it; its refusal's code, None when it evaluates; any other exception
    raised (re-raised in the test process)."""
    from aicad.kernel.evaluate import evaluate

    part = PARTS[kind][0](**kwargs)
    try:
        evaluate(part)
    except AicadError as err:
        assert CODE.fullmatch(err.code or ""), (type(err).__name__, err.code, err)
        return err.code
    return None


@pytest.mark.parametrize("typed", [False, True], ids=["junk", "typed"])
@pytest.mark.parametrize("kind", sorted(PARTS))
@budget(20)
@given(data=st.data())
def test_an_r1_part_refuses_only_with_an_aicad_error(kind, typed, data):
    """Constructed, recorded and (its arguments plain values or catalogue specs) evaluated in a worker: each step
    returns or refuses with an AicadError and a code. `typed`: every argument of its own type, the numbers wild
    (NaN, infinite, negative, zero, huge). (Known bugs' domains left out: Extrusions 15mm or shorter, a DragChain's
    huge stroke or pitch, and evaluating any size over a kilometre.)"""
    cls, kwargs = (TYPED if typed else PARTS)[kind]
    kw = data.draw(kwargs, label="kwargs")
    length = kw.get("length")
    assume(not (kind == "Extrusion" and isinstance(length, Quantity) and 0 < length.value <= 15))  # known bug
    if kind == "DragChain":  # known bug: no bound on its size: an infinite or 1e291mm stroke, or a 1e-308mm pitch,
        #                      overflows (stroke / pitch links) or segfaults
        assume(not any(isinstance(kw.get(k), Quantity) and abs(kw[k].value) > 1e6 for k in ("stroke", "pitch")))
        assume(not (isinstance(kw.get("pitch"), Quantity) and 0 < kw["pitch"].value < 1e-6))
    part = robust(lambda: cls(**kw))
    if part is None or robust(part.record) is None:
        return
    if not all(isinstance(v, _PLAIN) or type(v).__module__.startswith("aicad.parts") for v in kw.values()):
        return
    # known bug (no part bounds its sizes): a finite absurd size makes OCCT spin (a BallScrew 3.6e81mm long: its fuse
    # ran past the worker's 120s) or segfault (the DragChain pinned below); evaluated up to a kilometre
    if any(isinstance(v, Quantity) and math.isfinite(v.value) and abs(v.value) > 1e6 for v in kw.values()):
        event("not evaluated: an absurd size")
        return
    code = fuzz_isolation.run(_evaluate, kind, kw)
    event(f"evaluated: {code or 'built'}")


# --- cutting_force ----------------------------------------------------------------------------------------------------

cutters = st.one_of(st.sampled_from(list(tool_data.END_MILLS.values())),
                    st.sampled_from(list(tool_data.END_MILLS)).map(lambda n: EndMill(n)))
heads = st.one_of(st.none(), st.sampled_from(list(tool_data.SPINDLES.values())))


def _finite_force(cut) -> bool:
    return all(math.isfinite(q.value) for q in (cut.ft, cut.feed, cut.across, cut.axial))


@budget(80)
@given(arg(st.sampled_from(list(CUT_MATERIALS))), arg(cutters), arg(of("length", 0.005, 0.2)),
       arg(of("length", 0.1, 30)), arg(of("length", 0.05, 12)), arg(heads),
       st.one_of(st.none(), arg(of("angular speed", 5000, 30000))), st.one_of(st.none(), arg(of("stress", 1, 2000))))
def test_cutting_force_refuses_only_with_an_aicad_error_and_else_gives_a_finite_force(
        material, cutter, fz, ap, ae, head, rpm, kc):
    """Any arguments: a Cut with a finite, positive mean force, or an AicadError. (Infinite fz, ap or kc are the known
    bug's domain: skipped here, pinned below.)"""
    for v in (fz, kc):
        assume(not (isinstance(v, Quantity) and math.isinf(v.value)))  # known bug: an infinite force returned
    cut = robust(lambda: cutting_force(material, cutter, fz=fz, ap=ap, ae=ae, spindle=head, rpm=rpm, kc=kc))
    if cut is not None:
        assert _finite_force(cut) and cut.ft.value > 0, cut.text
        assert cut.cap is None or (math.isfinite(cut.cap.value) and cut.cap.value > 0), cut.text


@budget(60)
@given(st.sampled_from(list(CUT_MATERIALS)), st.sampled_from(list(tool_data.END_MILLS.values())),
       st.floats(0.005, 0.2), st.floats(0.05, 1.0), st.floats(0.05, 1.0), st.floats(1.1, 3.0))
def test_cutting_force_grows_with_the_depth_and_the_chip(material, cutter, fz, ap_frac, ae_frac, k):
    """F̄t = kc·ap·ae·fz·z/(π·D): exactly proportional to ap (kc does not read it), and growing with fz (Kienzle's kc
    falls as hm^-mc, mc < 1, so F̄t still grows) and with ae."""
    D, flute = cutter.d.value, cutter.flute_l.value
    ap, ae = ap_frac * flute / k, ae_frac * D / k

    def ft(fz_, ap_, ae_):
        return cutting_force(material, cutter, fz=fz_ * mm, ap=ap_ * mm, ae=ae_ * mm).ft.value

    base = ft(fz, ap, ae)
    assert base > 0 and math.isfinite(base)
    assert ft(fz, ap * k, ae) == pytest.approx(base * k, rel=1e-9)
    assert ft(fz * k, ap, ae) > base
    assert ft(fz, ap, ae * k) > base


# --- drives -----------------------------------------------------------------------------------------------------------


def _axis():
    a = Axis()
    a.record()
    return a


AXIS = _axis()


def _drives(a=AXIS, **over):
    pair = mech.BallScrewPair(a.screw, a.nut, supports=(a.bk, a.bf), coupler=a.coupler)
    kw = dict(via=pair, accel=1000 * mm / s ** 2, speed=100 * mm / s, supply=48)
    kw.update(over)
    motor, load = kw.pop("motor", a.motor), kw.pop("load", a.slide())
    return mech.drives(motor, load, **kw)


DRIVES_ARGS = st.fixed_dictionaries({}, optional={
    "accel": arg(of("acceleration", 1, 5000)), "speed": arg(of("speed", 1, 300)),
    "safety": arg(st.floats(1, 4)), "closed_loop": arg(st.booleans()), "friction": arg(of("force", 0, 50)),
    "supply": arg(st.sampled_from([12, 24, 36, 48, 75])), "force": arg(of("force", 0, 100)),
    "counter": arg(of("force", 0, 100)), "via": JUNK, "motor": JUNK, "load": JUNK, "name": arg(st.text(max_size=8)),
})


@budget(120)
@given(DRIVES_ARGS)
def test_drives_refuses_only_with_an_aicad_error(kw):
    robust(lambda: _drives(**kw))


@budget(80)
@given(arg(st.just(AXIS.screw)), arg(st.just(AXIS.nut)),
       arg(st.sampled_from([(AXIS.bk, AXIS.bf), (AXIS.bk,), (), [AXIS.bk, AXIS.bf], (AXIS.bf, AXIS.bk)])),
       arg(st.sampled_from([None, AXIS.coupler])))
def test_a_ball_screw_pair_refuses_only_with_an_aicad_error(screw, nut, supports, coupler_):
    robust(lambda: mech.BallScrewPair(screw, nut, supports=supports, coupler=coupler_))


# Each a range across the torque's pass/fail boundary on the test Axis (200mm/s and 2000mm/s² fail it)
DRIVE_VALUES = {"speed": ("speed", 50.0, 250.0), "accel": ("acceleration", 500.0, 6000.0),
                "friction": ("force", 1.0, 400.0), "force": ("force", 5.0, 400.0)}
# Known bugs (pinned below): a negative speed, acceleration or friction passes the torque the same value positive
# fails; a NaN speed, acceleration, friction or force passes all four results
KNOWN = {("speed", "negative"), ("accel", "negative"), ("friction", "negative"), *((w, "nan") for w in DRIVE_VALUES)}


def _results(**over) -> dict:
    """The test Axis built with its drives declared as `_drives(**over)`: each result's status."""
    class Over(Axis):
        def checks(self):
            yield _drives(self, **over)

    return {c.name: c.status for c in build(Over()).checks if c.name.startswith("drives")}


@budget(4)
@given(st.sampled_from(sorted(DRIVE_VALUES)), st.sampled_from(["negative", "nan"]), st.floats(0, 1))
def test_drives_takes_no_easier_verdict_from_a_flipped_sign_or_a_nan(what, how, at):
    """drives with `what` made negative gives the verdicts of its size, or refuses it; with a NaN no result passes,
    or it refuses."""
    assume((what, how) not in KNOWN)  # the known bugs' domains
    dim, lo, hi = DRIVE_VALUES[what]
    size = round(lo + at * (hi - lo), 1)
    q = Quantity(-size if how == "negative" else NAN, dim)
    if robust(lambda: _drives(**{what: q})) is None:
        return  # refused at the user's line
    got = _results(**{what: q})
    if how == "negative":
        assert got == _results(**{what: Quantity(size, dim)}), got
    else:
        assert not all(v == "pass" for v in got.values()), (what, how, got)


# --- covers, feet_ok, turns allow= ------------------------------------------------------------------------------------


def _mill():
    m = Mill()
    m.record()
    return m


MILL = _mill()
X, Y, Z = MILL.slides()
corner = st.builds(lambda x, y: xyz(x=x * mm, y=y * mm, z=6 * mm), st.floats(-80, 80), st.floats(-80, 80))
wild_corner = st.tuples(arg(of("length", -80, 80)), arg(of("length", -80, 80)), arg(of("length", 0, 10)))  # xyz'd
#                                                                                         in the test: it refuses too


@budget(120)
@given(arg(st.sampled_from([MILL.pin.tip, MILL.board.face])),
       arg(st.one_of(st.just(MILL.board.face), st.tuples(corner, corner), st.lists(wild_corner, min_size=2,
                                                                                   max_size=2).map(tuple))),
       arg(st.one_of(st.lists(st.sampled_from([X, Y, Z]), max_size=4), st.sampled_from([X, Y, Z]))),
       st.one_of(st.none(), arg(st.sampled_from([MILL.board, MILL.table]))))
def test_covers_refuses_only_with_an_aicad_error(tip, area, by, on):
    def call():
        corners = area
        if isinstance(area, tuple) and len(area) == 2 and all(isinstance(c, tuple) and len(c) == 3 for c in area):
            corners = tuple(xyz(x=x, y=y, z=z) for x, y, z in area)
        return mech.covers(tip, corners, by=by, on=on)

    robust(call)


@budget(40)
@given(JUNK)
def test_feet_ok_refuses_only_with_an_aicad_error(machine):
    robust(lambda: feet_ok(machine))


allow_item = st.tuples(arg(st.sampled_from([MILL.pin, MILL.board, MILL.head])),
                       arg(st.sampled_from([MILL.board, MILL.pin, MILL.table])), arg(of("length", 0.1, 5)))


@budget(120)
@given(arg(st.one_of(st.lists(allow_item, max_size=3), allow_item, st.lists(allow_item, max_size=3).map(tuple))),
       arg(st.sampled_from([[X, Y, Z], [X, Y], X, [X]])))
def test_turns_allow_refuses_only_with_an_aicad_error(allow, slides):
    robust(lambda: mech.turns(MILL, slides, allow=allow))


@budget(5)
@given(st.floats(-60, 60), st.floats(-60, 60), st.floats(0.5, 40), st.floats(0.5, 40), st.floats(10, 20))
def test_covers_passes_iff_the_area_lies_within_the_slides_reach(x0, y0, w, h, z):
    """The Mill's pin (built at x = y = 0, its tip at z 20, z sliding -10 to 0) over x and z, and an area on the
    table (y moves it, the other way: the tip's reach along y relative to it is the slide's): covers passes iff the
    rectangle lies within x and y -40 to 40 (to 1µm), and a failure names each side it falls short on."""
    x0, y0, w, h, z = (round(v, 2) for v in (x0, y0, w, h, z))
    x1, y1 = x0 + w, y0 + h
    assume(all(abs(abs(v) - 40) > 1e-3 for v in (x0, x1, y0, y1)))

    class M(Mill):
        def checks(self):
            x, y, zs = self.slides()
            yield mech.covers(self.pin.tip, (xyz(x=x0 * mm, y=y0 * mm, z=z * mm), xyz(x=x1 * mm, y=y1 * mm, z=z * mm)),
                              by=[x, y, zs], on=self.table, name="c")

    c = next(c for c in build(M()).checks if c.name == "c")
    inside = -40 <= x0 and x1 <= 40 and -40 <= y0 and y1 <= 40
    assert c.passed == inside, (c.message, (x0, x1, y0, y1))
    if not inside:
        for side, short in (("-x", x0 < -40), ("+x", x1 > 40), ("-y", y0 < -40), ("+y", y1 > 40)):
            assert (f"on {side}" in c.message) == short, (side, c.message)


# --- the known bugs, pinned -------------------------------------------------------------------------------------------


def _refused_or(check, **over) -> bool:
    if robust(lambda: _drives(**over)) is None:
        return True
    return check(_results(**over))


@pytest.mark.xfail(strict=True, reason="drives takes a negative speed: -200mm/s passes all four results ('at "
                                       "-3000rpm'), where 200mm/s fails the torque")
def test_a_negative_speed_is_refused_or_judged_as_its_size():
    assert _refused_or(lambda got: got == _results(speed=200 * mm / s), speed=-200 * mm / s)


@pytest.mark.xfail(strict=True, reason="drives takes a negative acceleration: the torque at -2000mm/s² passes, "
                                       "at 2000mm/s² fails (T_a = J·α taken with its sign)")
def test_a_negative_accel_is_refused_or_judged_as_its_size():
    assert _refused_or(lambda got: got == _results(accel=2000 * mm / s ** 2), accel=-2000 * mm / s ** 2)


@pytest.mark.xfail(strict=True, reason="drives takes a negative friction: the torque at -400N passes, at 400N fails")
def test_a_negative_friction_is_refused_or_judged_as_its_size():
    assert _refused_or(lambda got: got == _results(friction=400 * N), friction=-400 * N)


@pytest.mark.xfail(strict=True, reason="drives takes a NaN speed, acceleration, friction or force: all four "
                                       "results pass ('at nanrpm, nanN·m available'; 'nanN·m needed ... nothing "
                                       "asked'; 'peak thrust nanN')")
@pytest.mark.parametrize("what", sorted(DRIVE_VALUES))
def test_a_nan_is_refused_or_fails(what):
    assert _refused_or(lambda got: not all(v == "pass" for v in got.values()),
                       **{what: Quantity(NAN, DRIVE_VALUES[what][0])})


@pytest.mark.xfail(strict=True, reason="cutting_force takes an infinite fz or kc: F̄t infN")
@pytest.mark.parametrize("over", [{"fz": INF * mm}, {"kc": Quantity(INF, "stress")}])
def test_an_infinite_cut_is_refused(over):
    kw = {"fz": 0.05 * mm, "ap": 1 * mm, "ae": 6.35 * mm, **over}
    cut = robust(lambda: cutting_force("mdf", tool_data.C3D_201, **kw))
    assert cut is None or _finite_force(cut), cut.text


@pytest.mark.xfail(strict=True, reason="an Extrusion 15mm long or shorter (at most its end taps' depth) records, then "
                                       "fails to evaluate: 'extrusion.end_b: cut had no effect' (kernel no-effect), "
                                       "where a short length is refused at the user's line or builds")
def test_a_short_extrusion_builds_or_is_refused_naming_its_length():
    def made():
        part = Extrusion("HFS5-2020", length=15 * mm)
        part.record()
        return part

    part = robust(made)
    if part is None:
        return  # refused at construction, naming the length
    from aicad.kernel.evaluate import evaluate

    evaluate(part)


@pytest.mark.xfail(strict=True, reason="DragChain(stroke=inf*mm) or (pitch=1e-308*mm) raises a bare OverflowError "
                                       "(ChainSpec.length: math.ceil of infinity)")
@pytest.mark.parametrize("kw", [{"stroke": INF * mm}, {"pitch": 1e-308 * mm}], ids=["stroke", "pitch"])
def test_a_drag_chain_of_an_infinite_stroke_is_refused(kw):
    try:
        robust(lambda: DragChain(**kw).record())
    except OverflowError as err:
        pytest.fail(f"a built-in error: {err!r}")


@pytest.mark.xfail(strict=True, reason="covers takes a NaN corner and passes it ('(0mm x 0mm) ... to spare nanmm'), "
                                       "an infinite one fails as 'the kernel failed to measure this check (cannot "
                                       "convert float infinity to integer)'")
@pytest.mark.parametrize("bad", [NAN, INF])
def test_a_non_finite_corner_is_refused_or_fails_with_a_code(bad):
    area = (xyz(x=bad * mm, y=-20 * mm, z=15 * mm), xyz(x=20 * mm, y=20 * mm, z=15 * mm))
    if robust(lambda: mech.covers(MILL.pin.tip, area, by=[X, Y, Z], on=MILL.table)) is None:
        return

    class M(Mill):
        def checks(self):
            x, y, z = self.slides()
            yield mech.covers(self.pin.tip, area, by=[x, y, z], on=self.table, name="c")

    c = next(c for c in build(M()).checks if c.name == "c")
    assert not c.passed and c.code is not None, (c.status, c.code, c.message)


@pytest.mark.xfail(strict=True, raises=fuzz_isolation.NativeCrash,
                   reason="a DragChain of a 2e291mm stroke and a 1.7e15mm pitch records, then segfaults OCCT in "
                          "sketch_face (its half-ring cut's sketch at x 5e290mm): no bound on its size")
def test_a_drag_chain_of_an_absurd_size_is_refused_not_a_native_crash():
    kw = {"name": "IGUS_08_10_R25", "position": 0 * mm, "pitch": 1681218273811815.0 * mm,
          "stroke": 2.0000000000000005e+291 * mm}
    if robust(lambda: DragChain(**kw).record()) is not None:
        fuzz_isolation.run(_evaluate, "DragChain", kw)
