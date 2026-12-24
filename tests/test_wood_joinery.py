"""Wood and timber round two, joinery (spec 2026-10-28-aicad-wood-timber-round-two-design.md §A; the table's findings
2 to 4): `wood.dovetail` (through and half-blind), `wood.mortise_tenon`'s `extra=`, `routed=`, `drawbore=` and
`wedged=`, `wood.tenons_meet`, and `wood.checks`' failure for two tenons that collide in one leg. Each joint is
built and its cuts' volumes read against closed forms written here; each refusal names its rule."""
import math

import pytest

from aicad import Assembly, Box, Length, Part, build, deg, mm
from aicad.kits.wood import wood_rules as rules
from aicad.kits import wood
from aicad.profile import Profile

OAK = Profile(process="wood", material="white_oak")
PINE = Profile(process="wood", material="pine")


def _volume(result, name: str) -> float:
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps

    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(result.built.children[name].local_body.shape, props)
    return props.Mass()


def _errors(result) -> list:
    return [d for d in result.diagnostics if d.level == "error"]


def _refused(asm, profile=OAK, code="bad-joinery") -> str:
    errors = _errors(build(asm, profile))
    assert len(errors) == 1 and errors[0].code == code, [(e.code, e.message) for e in errors]
    return errors[0].message


def _loud(result) -> list:
    return [(d.code, d.message[:200]) for d in result.diagnostics if d.level in ("error", "warning")]


# --- dovetails ------------------------------------------------------------------------------------------------------


class Side(Part):
    """A drawer side, the tails board: along x from x = 0, `t` thick in y from y = 0, `h` tall in z from z = 0."""

    grain = "x"
    t: Length = 12 * mm
    h: Length = 100 * mm

    def build(self):
        self.board = Box(300 * mm, self.t, self.h).at(150 * mm, self.t / 2, 0 * mm)


class Front(Part):
    """A drawer front, the pins board: along y from y = 0, `t` thick in x from x = 0."""

    grain = "y"
    t: Length = 20 * mm
    h: Length = 100 * mm

    def build(self):
        self.board = Box(self.t, 400 * mm, self.h).at(self.t / 2, 200 * mm, 0 * mm)


def _drawer(side_t=12.0, front_t=20.0, h=100.0, side_grain="x", front_at=(0.0, 0.0), **kw):
    class Tails(Side):
        grain = side_grain

    class Drawer(Assembly):
        def build(self):
            self.front = Front(t=front_t * mm, h=h * mm).at(front_at[0] * mm, front_at[1] * mm, 0 * mm)
            self.side = Tails(t=side_t * mm, h=h * mm)
            self.dt = wood.dovetail(self.side, self.front, **kw)

        def checks(self):
            yield from wood.checks(self)

    return Drawer()


def _layout(width, depth, run, count=None, thick=None):
    """The closed form of the kit's layout: `n` tails at pitch p, each pin pn at its narrow end, a tail twice a pin's
    widest (pn + 2 lean)."""
    lean = depth / run
    n = count if count is not None else max(1, min(math.floor(width / (9 + 4 * lean) + 1e-9),
                                                   math.floor(width / (2 * thick) + 0.5)))
    p = width / n
    pn = (p - 4 * lean) / 3
    return n, p, pn, lean


def test_a_through_dovetail_fills_the_overlap():
    result = build(_drawer(), OAK)
    assert not _loud(result), _loud(result)
    n, p, pn, lean = _layout(100, 20, 8, thick=20)
    assert n == 3
    tails = n * 20 * ((p - pn) - lean) * 12  # each tail a trapezoid, 20mm long, (p - pn) wide at the end, through 12
    front = 20 * 400 * 100 - _volume(result, "front")
    side = 300 * 12 * 100 - _volume(result, "side")
    assert front == pytest.approx(tails, rel=1e-6)
    assert front + side == pytest.approx(20 * 12 * 100, rel=1e-6)  # the two boards fill the corner between them
    [check] = result.checks
    assert check.passed and "3 tails at 1:8 (through)" in check.message, check.message
    assert f"its pins {pn:.3g}mm at their narrow end" in check.message


def test_a_half_blind_dovetail_keeps_its_lap():
    result = build(_drawer(half_blind=True), OAK)
    assert not _loud(result), _loud(result)
    lap = 20 / 4  # a quarter of the front's thickness (wood_rules.DOVETAIL_LAP)
    n, p, pn, lean = _layout(100, 20 - lap, 8, thick=20)
    front = 20 * 400 * 100 - _volume(result, "front")
    side = 300 * 12 * 100 - _volume(result, "side")
    assert front == pytest.approx(n * (20 - lap) * ((p - pn) - lean) * 12, rel=1e-6)
    assert front + side == pytest.approx(20 * 12 * 100, rel=1e-6)  # the side loses the lap: its tails stop short
    assert "half-blind, a 5mm lap" in result.checks[0].message
    lapped = build(_drawer(half_blind=True, lap=8 * mm), OAK)
    assert "a 8mm lap" in lapped.checks[0].message


def test_dovetail_options():
    # a softwood's tails slope 1:6, a hardwood's 1:8
    assert "1:6" in build(_drawer(), PINE).checks[0].message
    assert "1:6" in build(_drawer(), Profile(process="wood", material="spf")).checks[0].message  # #142: read as a hardwood
    assert "1:7" in build(_drawer(slope="1:7"), OAK).checks[0].message
    assert "1:5" in build(_drawer(slope=(2, 10)), OAK).checks[0].message
    result = build(_drawer(count=2, slope=6), OAK)
    n, p, pn, lean = _layout(100, 20, 6, count=2)
    assert "2 tails at 1:6" in result.checks[0].message
    assert 20 * 400 * 100 - _volume(result, "front") == pytest.approx(n * 20 * (p - pn - lean) * 12, rel=1e-6)
    # a clearance: half of it off each flank of each board
    loose = build(_drawer(clearance=0.4 * mm), OAK)
    assert not _loud(loose)
    gaps = 300 * 12 * 100 - _volume(loose, "side") + 20 * 400 * 100 - _volume(loose, "front") - 20 * 12 * 100
    assert gaps > 0


def test_dovetail_refusals():
    assert "1:4 is outside 1:5 to 1:9" in _refused(_drawer(slope=4))
    assert "1:10 is outside" in _refused(_drawer(slope="1:10"))
    assert "under 3mm" in _refused(_drawer(count=12))
    assert "too narrow for one tail" in _refused(_drawer(h=10))
    assert "short grain" in _refused(_drawer(side_grain="z"))
    assert "a 2mm lap" in _refused(_drawer(half_blind=True, lap=2 * mm))
    assert "a 11mm lap" in _refused(_drawer(half_blind=True, lap=11 * mm))
    assert "tee" in _refused(_drawer(front_at=(100.0, 0.0)))  # the front across the side's middle
    assert "only touch" in _refused(_drawer(front_at=(-20.0, 0.0)))  # the side's end on the front's face
    for kw, word in (({"lap": 5 * mm}, "half_blind=True"), ({"slope": "steep"}, "rise:run"), ({"count": 0}, "count"),
                     ({"clearance": -1 * mm}, "negative")):
        assert word in _refused(_drawer(**kw), code="bad-feature-args")


# --- the mortise and tenon, round two -------------------------------------------------------------------------------


class Post(Part):
    """A 68mm leg, its grain up (z)."""

    grain = "z"

    def build(self):
        self.stock = Box(68 * mm, 68 * mm, 300 * mm)


class Rail(Part):
    """A rail along +x from x = 0 (its shoulder), 22 thick (y), 100 tall (z); a tenon on its -x end, 75 tall.
    Quartersawn, as the table's aprons: its 75mm tenon moves under 1mm across its glue line (no wood-tenon-width)."""

    grain, sawn = "x", "quarter"
    tenon_t: Length = 8 * mm
    tenon_w: Length = 75 * mm
    tenon_l: Length = 40 * mm

    def build(self):
        self.board = Box(200 * mm, 22 * mm, 100 * mm).at(100 * mm, 0 * mm, 0 * mm)
        self.tenon = Box(self.tenon_l, self.tenon_t, self.tenon_w).at(-self.tenon_l / 2, 0 * mm, 12.5 * mm)


RAIL = 200 * 22 * 100


def _joined(tenon_l=40.0, leg_grain="z", **kw):
    class Leg(Post):
        grain = leg_grain

    class Joined(Assembly):
        def build(self):
            self.leg = Leg()
            self.rail = Rail(tenon_l=tenon_l * mm).at(34 * mm, 0 * mm, 100 * mm)
            self.j = wood.mortise_tenon(self.leg, self.rail, **kw)

        def checks(self):
            yield from wood.checks(self)

    return Joined()


LEG = 68 * 68 * 300


def test_the_mortise_runs_deeper_than_its_tenon():
    assert LEG - _volume(build(_joined(), OAK), "leg") == pytest.approx(42 * 8 * 75, rel=1e-6)
    assert LEG - _volume(build(_joined(extra=3 * mm), OAK), "leg") == pytest.approx(43 * 8 * 75, rel=1e-6)
    assert LEG - _volume(build(_joined(extra=0 * mm), OAK), "leg") == pytest.approx(40 * 8 * 75, rel=1e-6)
    # a through tenon's mortise goes through: no extra
    through = build(_joined(tenon_l=68, through=True), OAK)
    assert not _errors(through) and LEG - _volume(through, "leg") == pytest.approx(68 * 8 * 75, rel=1e-6)
    # the 6mm bottom is read under the mortise: a 61mm tenon leaves 5mm under its 63mm mortise
    assert "63mm deep" in _refused(_joined(tenon_l=61))
    assert not _errors(build(_joined(tenon_l=61, extra=1 * mm), OAK))
    assert "through tenon" in _refused(_joined(tenon_l=68, through=True, extra=1 * mm), code="bad-feature-args")
    assert "negative" in _refused(_joined(extra=-1 * mm), code="bad-feature-args")


def test_a_routed_mortise_has_round_ends_and_the_tenon_is_rounded_to_match():
    result = build(_joined(routed=True), OAK)
    assert not _loud(result), _loud(result)
    r = 4.0  # half the tenon's thickness
    section = 8 * (75 - 2 * r) + math.pi * r * r  # a slot: the box between the rounds, and the two half circles
    assert LEG - _volume(result, "leg") == pytest.approx(42 * section, rel=1e-6)
    tenon = 40 * 8 * 75
    assert RAIL + tenon - _volume(result, "rail") == pytest.approx(40 * (8 * 75 - section), rel=1e-6)
    assert "routed (round ends" in result.checks[0].message
    # the rail no longer overlaps the leg anywhere: the rounded tenon sits in its round-ended mortise
    assert not [d for d in result.diagnostics if d.code == "parts-overlap"]


def test_a_drawbored_tenon_takes_a_peg_through_offset_holes():
    result = build(_joined(drawbore=10 * mm), OAK)
    assert not _loud(result), _loud(result)
    hole = math.pi * 25
    # the leg: the mortise, and the peg's hole through the leg less where it crosses the mortise
    assert LEG - _volume(result, "leg") == pytest.approx(42 * 8 * 75 + hole * (68 - 8), rel=1e-6)
    assert RAIL + 40 * 8 * 75 - _volume(result, "rail") == pytest.approx(hole * 8, rel=1e-6)
    peg = result.built.children["j_peg"]
    assert _volume(result, "j_peg") == pytest.approx(hole * 68, rel=1e-6)  # cut flush with both faces of the leg
    assert peg.part.designation == "hardwood dowel 10mm, cut to the leg"
    # the peg overlaps the tenon by its offset, by design: no parts-overlap
    assert not [d for d in result.diagnostics if d.code == "parts-overlap"]
    # its place: a third of the tenon's length (13.3mm) is under 1.5 diameters (15mm), so 15mm in from the leg's face;
    # the tenon's hole 1.5mm nearer the shoulder
    from aicad.kernel.boolean import bounds_of

    lo, hi = bounds_of(peg.body.shape)
    assert (lo[0] + hi[0]) / 2 == pytest.approx(34 - 15, abs=1e-6)
    assert (lo[1], hi[1]) == pytest.approx((-34, 34), abs=1e-6)


def test_a_routed_drawbored_joints_drawings_read_its_slot_its_peg_holes_and_rounds():
    from aicad.drawing.kernel.drawing import part_drawing

    result = build(_joined(routed=True, drawbore=10 * mm), OAK)
    leg = part_drawing(result, "joined.leg", OAK)[0]
    texts = {r["text"] for r in leg.auto if r.get("placed") == "drawn"}
    assert {"slot 8 × 75 ↧42", "⌀10 THRU"} <= {t.strip() for t in texts}, texts
    rail = part_drawing(result, "joined.rail", OAK)[0]
    rounds = [r for r in rail.auto if r["text"] == "4× R4" and r.get("placed") == "drawn"]
    assert len(rounds) == 1 and not rail.notes, rail.notes


def test_drawbore_refusals():
    assert "at most a third of its width" in _refused(_joined(drawbore=26 * mm))
    assert "offset of 4mm" in _refused(_joined(drawbore=(10 * mm, 4 * mm)))
    assert "offset of 0.2mm" in _refused(_joined(drawbore=(10 * mm, 0.2 * mm)))
    assert "lengthen the tenon" in _refused(_joined(tenon_l=20, drawbore=10 * mm))
    assert "drawbore diameter" in _refused(_joined(drawbore="big"), code="unit-mismatch")
    assert "more than 0mm" in _refused(_joined(drawbore=0 * mm), code="bad-feature-args")


def test_a_wedged_through_tenon():
    result = build(_joined(tenon_l=68, through=True, wedged=True), OAK)
    assert not _loud(result), _loud(result)
    slope, share = rules.WEDGE_FLARE
    depth = 68 * share
    flare = depth / slope
    # the mortise through the leg, its two ends flared on the far face
    assert LEG - _volume(result, "leg") == pytest.approx(68 * 8 * 75 + 2 * (depth * flare / 2) * 8, rel=1e-6)
    kerf = rules.WEDGE_KERF * 8 * rules.WEDGE_KERF_DEPTH * 68
    assert RAIL + 68 * 8 * 75 - _volume(result, "rail") == pytest.approx(2 * kerf, rel=1e-6)
    length, head = rules.WEDGE_KERF_DEPTH * 68, rules.WEDGE_KERF + flare
    for i in range(2):
        assert _volume(result, f"j_wedge_{i}") == pytest.approx(head * length / 2 * 8, rel=1e-6)
    assert not [d for d in result.diagnostics if d.code == "parts-overlap"]
    stock = [d for d in result.diagnostics if d.code == "wood-stock" and d.path.endswith("j_wedge_0")]
    assert stock, "a wedge is shop-made wood"


def test_wedge_refusals():
    # a leg whose grain runs across the tenon's width: the wedges would split it
    assert "split leg" in _refused(_joined(tenon_l=68, through=True, wedged=True, leg_grain="y"))
    assert "through=True" in _refused(_joined(wedged=True), code="bad-feature-args")
    assert "routed" in _refused(_joined(tenon_l=68, through=True, wedged=True, routed=True), code="bad-feature-args")


# --- two tenons in one leg ------------------------------------------------------------------------------------------


def _corner(tenon_l=40.0, b_at=0.0, how=None, **kw):
    """Two rails into one leg's +x and +y faces, their tenons centred in it (they collide when 34mm long or more), the
    second's `b_at` across it."""

    class Corner(Assembly):
        def build(self):
            self.leg = Post()
            self.ra = Rail(tenon_l=tenon_l * mm).at(34 * mm, 0 * mm, 100 * mm)
            self.rb = Rail(tenon_l=tenon_l * mm).at(b_at * mm, 34 * mm, 100 * mm, turn=90 * deg)
            self.ja = wood.mortise_tenon(self.leg, self.ra)
            self.jb = wood.mortise_tenon(self.leg, self.rb)
            if how is not None:
                self.tm = wood.tenons_meet(self.ja, self.jb, how=how, **kw)

        def checks(self):
            yield from wood.checks(self)

    return Corner()


def test_two_tenons_that_collide_fail_naming_the_fix():
    result = build(_corner(), OAK)
    first, second = result.checks
    assert first.passed and not second.passed
    assert "collide in leg" in second.message and "wood.tenons_meet(self.ja, self.jb" in second.message
    # within 0.5mm: the second rail 10.3mm across, its tenon (8mm thick) ends 0.3mm short of the first's end (x = -6)
    near = build(_corner(b_at=-10.3), OAK)
    assert not near.checks[1].passed and "comes within 0.3mm" in near.checks[1].message, near.checks[1].message
    clear = build(_corner(b_at=-11), OAK)
    assert all(c.passed for c in clear.checks) and "clear of ja's tenon by 1mm" in clear.checks[1].message


def test_tenons_mitred_where_they_meet():
    result = build(_corner(how="mitre"), OAK)
    assert all(c.passed for c in result.checks), [c.message for c in result.checks]
    assert not [d for d in result.diagnostics if d.code == "parts-overlap"]
    # each tenon loses what lies past the 45deg plane through the middle of where they cross, less half the 1mm gap:
    # across its 8mm thickness (y from -4 to 4) its end runs from x = -6 to x = y + 0.5 * sqrt(2)
    lost = 8 * (6 + 0.5 * math.sqrt(2)) * 75
    for rail in ("ra", "rb"):
        assert RAIL + 40 * 8 * 75 - _volume(result, rail) == pytest.approx(lost, rel=1e-6)
    assert "its end cut where it meets another" in result.checks[0].message


def test_a_tenon_shortened_where_it_meets_another():
    result = build(_corner(how="shorten", gap=2 * mm), OAK)
    assert all(c.passed for c in result.checks), [c.message for c in result.checks]
    assert RAIL + 40 * 8 * 75 - _volume(result, "ra") == pytest.approx(0, abs=1e-6)
    # rb's tenon now ends 2mm past ra's (y = 4 + 2): it lost y from -6 to 6
    assert RAIL + 40 * 8 * 75 - _volume(result, "rb") == pytest.approx(12 * 8 * 75, rel=1e-6)
    assert "28mm long" in result.checks[1].message
    assert {d.path for d in result.diagnostics if d.code == "wood-tenon"} == {"corner"}  # 28mm, under 5 x 8mm


def test_tenons_meet_refusals():
    assert "do not meet" in _refused(_corner(tenon_l=20, how="mitre"))
    assert "would be gone" in _refused(_corner(tenon_l=40, how="shorten", gap=40 * mm))

    def bad(**kw):
        class Bad(Assembly):
            def build(self):
                self.leg, self.leg2 = Post(), Post().at(300 * mm, 0 * mm, 0 * mm)
                self.ra = Rail().at(34 * mm, 0 * mm, 100 * mm)
                self.rb = Rail().at(334 * mm, 0 * mm, 100 * mm)
                self.ja = wood.mortise_tenon(self.leg, self.ra)
                self.jb = wood.mortise_tenon(self.leg2, self.rb)
                self.tm = wood.tenons_meet(self.ja, kw.get("other", self.jb), how=kw.get("how", "mitre"))

        return Bad()

    assert "same leg" in _refused(bad(), code="bad-feature-args")
    assert "\"mitre\"" in _refused(_corner(how="bevel"), code="bad-feature-args")
    assert "two assigned wood.mortise_tenon" in _refused(bad(other=None), code="bad-feature-args")


def test_tenons_from_one_face_are_refused_mitred_or_shortened():
    class Side(Assembly):
        def build(self):
            self.leg = Post()
            self.ra = Rail().at(34 * mm, 0 * mm, 100 * mm)
            self.rb = Rail().at(34 * mm, 8.3 * mm, 100 * mm)  # its tenon 0.3mm beside ra's
            self.ja = wood.mortise_tenon(self.leg, self.ra)
            self.jb = wood.mortise_tenon(self.leg, self.rb)
            self.tm = wood.tenons_meet(self.ja, self.jb, how=self.how)

    for how in ("mitre", "shorten"):
        Side.how = how
        assert "from the same face" in _refused(Side())


def test_a_blank_too_small_for_its_peg_or_wedge_is_refused():
    from types import SimpleNamespace

    from aicad.kits.wood.wood_tenons import _Drawbore, _peg_trim, _wedge_trim

    tenon = SimpleNamespace(ins=0, sgn=-1, tk=1, wd=2, lo=(-34, -4, 0), hi=(34, 4, 75), end=-34.0, w=75.0, t=8.0,
                            length=500.0, entry=34.0)
    leg = ((-34, -250, -100), (34, 250, 400))
    assert "longer than the peg's 400mm blank" in _peg_trim(tenon, leg, _Drawbore(10, 1.5), 400)
    assert "past its 300mm blank" in _wedge_trim(tenon, leg, 0, 300)
