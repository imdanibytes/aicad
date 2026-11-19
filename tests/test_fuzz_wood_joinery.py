"""Fuzz the wood kit's joinery, round two (spec 2026-10-28 wood and timber round two §A): a random dovetail either
builds, its two boards filling the corner's overlap between them (the pins board losing exactly its tails), or is
refused for the one rule its sizes break; a random mortise, routed or squared, any extra deep, is cut to the tenon's
section that much deeper or refused for its 6mm bottom; two tenons that collide in a leg, mitred where they meet,
never overlap and pass the check. Oracles are closed forms written here. `ci` profile in the suite;
`--hypothesis-profile=fuzz` for more."""
import math

from hypothesis import given
from hypothesis import strategies as st

from aicad import Assembly, Box, Length, Part, build, deg, mm
from aicad.processes.wood import wood_rules as rules
from aicad.kits import wood
from aicad.profile import Profile

OAK = Profile(process="wood", material="white_oak")


def _volume(shape) -> float:
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps

    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return props.Mass()


def _errors(result) -> list:
    return [d for d in result.diagnostics if d.level == "error"]


class Side(Part):
    grain = "x"
    t: Length = 12 * mm
    h: Length = 100 * mm

    def build(self):
        self.board = Box(300 * mm, self.t, self.h).at(150 * mm, self.t / 2, 0 * mm)


class Front(Part):
    grain = "y"
    t: Length = 20 * mm
    h: Length = 100 * mm

    def build(self):
        self.board = Box(self.t, 400 * mm, self.h).at(self.t / 2, 200 * mm, 0 * mm)


@given(st.floats(6, 25), st.floats(8, 30), st.floats(15, 200), st.floats(4, 10),
       st.one_of(st.none(), st.integers(1, 8)), st.booleans())
def test_a_random_dovetail_fills_its_corner_or_names_its_rule(side_t, front_t, width, run, count, half_blind):
    class Drawer(Assembly):
        def build(self):
            self.front = Front(t=front_t * mm, h=width * mm)
            self.side = Side(t=side_t * mm, h=width * mm)
            self.dt = wood.dovetail(self.side, self.front, slope=run, count=count, half_blind=half_blind)

    result = build(Drawer(), OAK)
    errors = _errors(result)
    lap = front_t * rules.DOVETAIL_LAP if half_blind else 0.0
    depth = front_t - lap
    lean = depth / run
    most = math.floor(width / (3 * rules.DOVETAIL_PIN_MIN + 4 * lean) + 1e-9)
    if not 5 - 1e-6 <= run <= 9 + 1e-6:
        why = "outside 1:5 to 1:9"
    elif half_blind and lap < 3 - 1e-6:
        why = "lap"
    elif most < 1:
        why = "too narrow for one tail"
    elif count is not None and count > most:
        why = "under 3mm"
    else:
        why = None
    if why is not None:
        assert len(errors) == 1 and errors[0].code == "bad-joinery" and why in errors[0].message, \
            [(e.code, e.message) for e in errors]
        return
    assert not errors, [(e.code, e.message) for e in errors]
    n = count if count is not None else max(1, min(most, math.floor(width / (2 * front_t) + 0.5)))
    pitch = width / n
    pin = (pitch - 4 * lean) / 3
    assert pin >= rules.DOVETAIL_PIN_MIN - 1e-6
    front = front_t * 400 * width - _volume(result.built.children["front"].local_body.shape)
    side = 300 * side_t * width - _volume(result.built.children["side"].local_body.shape)
    assert math.isclose(front, n * depth * (pitch - pin - lean) * side_t, rel_tol=1e-6)
    assert math.isclose(front + side, front_t * side_t * width, rel_tol=1e-6)


class Post(Part):
    grain = "z"

    def build(self):
        self.stock = Box(68 * mm, 68 * mm, 300 * mm)


@given(st.floats(6, 11), st.floats(20, 90), st.floats(10, 64), st.floats(0, 4), st.booleans())
def test_a_random_mortise_is_the_tenons_section_run_deeper(t, w, length, extra, routed):
    class Rail(Part):
        grain = "x"

        def build(self):
            self.board = Box(150 * mm, 22 * mm, 100 * mm).at(75 * mm, 0 * mm, 0 * mm)
            self.tenon = Box(length * mm, t * mm, w * mm).at(-length / 2 * mm, 0 * mm, (100 - w) / 2 * mm)

    class Joined(Assembly):
        def build(self):
            self.leg = Post()
            self.rail = Rail().at(34 * mm, 0 * mm, 100 * mm)
            self.j = wood.mortise_tenon(self.leg, self.rail, extra=extra * mm, routed=routed)

    result = build(Joined(), OAK)
    errors = _errors(result)
    if length + extra > 68 - 6 + 1e-6:
        assert len(errors) == 1 and "6mm" in errors[0].message, [(e.code, e.message) for e in errors]
        return
    assert not errors, [(e.code, e.message) for e in errors]
    section = t * w - ((4 - math.pi) / 4 * t * t if routed else 0.0)  # a slot's two round ends
    removed = 68 * 68 * 300 - _volume(result.built.children["leg"].local_body.shape)
    assert math.isclose(removed, (length + extra) * section, rel_tol=1e-6)


@given(st.floats(32, 60), st.floats(-6, 6), st.floats(0.5, 3), st.sampled_from(("mitre", "shorten")))
def test_two_tenons_that_meet_never_overlap(length, across, gap, how):
    class Rail(Part):
        grain = "x"

        def build(self):
            self.board = Box(200 * mm, 22 * mm, 100 * mm).at(100 * mm, 0 * mm, 0 * mm)
            self.tenon = Box(length * mm, 8 * mm, 75 * mm).at(-length / 2 * mm, 0 * mm, 12.5 * mm)

    class Corner(Assembly):
        def build(self):
            self.leg = Post()
            self.ra = Rail().at(34 * mm, 0 * mm, 100 * mm)
            self.rb = Rail().at(across * mm, 34 * mm, 100 * mm, turn=90 * deg)
            self.ja = wood.mortise_tenon(self.leg, self.ra, extra=0 * mm)
            self.jb = wood.mortise_tenon(self.leg, self.rb, extra=0 * mm)
            self.tm = wood.tenons_meet(self.ja, self.jb, how=how, gap=gap * mm)

        def checks(self):
            yield from wood.checks(self)

    result = build(Corner(), OAK)
    errors = _errors(result)
    # ra's tenon spans x from 34 - length to 34 and y from -4 to 4; rb's x from across - 4 to across + 4, y from
    # 34 - length to 34: they meet (within the gap) when each reaches past the other's near cheek
    meet = 34 - length < across + 4 + gap and 34 - length < 4 + gap
    if not meet:
        assert len(errors) == 1 and "do not meet" in errors[0].message, [(e.code, e.message) for e in errors]
        return
    if errors:  # only a cut that would take a whole tenon is refused
        assert len(errors) == 1 and ("would be gone" in errors[0].message or "cut away whole" in errors[0].message), \
            [(e.code, e.message) for e in errors]
        return
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common

    ra, rb = (result.built.children[n].body.shape for n in ("ra", "rb"))
    common = BRepAlgoAPI_Common(ra, rb).Shape()
    assert _volume(common) <= 1e-6
    assert all(c.passed for c in result.checks), [c.message for c in result.checks]
