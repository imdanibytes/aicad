"""Plan rev 2, item 2 (spec 2026-10-28-aicad-assemblies-build-order-design): riders (`Assembly.ride`) go on with
their host and move with it; a step says how its part goes on (`Step.how`); a part resting on nothing clear of the
ground notes what holds it up; a part with no straight way out comes off in two moves; the fab pack's
`build-order.md` prints like steps as one."""
import re
from types import SimpleNamespace

import pytest

from aicad import Assembly, Box, Part, build, build_order, mm, step_note
from aicad.core.part import riders_on


class Tray(Part):
    """A 100 x 60 x 10 plate (top at z 0); rims 2mm high round a 40 x 40 tile's place (x -30..10, y -20..20); a wall
    at x -50..-40 holding a 5mm roof 6mm over the tile (z 10..15, x -50..30): the tile lifts 6mm, clears its rims,
    then slides out from under the roof."""

    def build(self):
        self.plate = Box(100 * mm, 60 * mm, 10 * mm).at(0 * mm, 0 * mm, -10 * mm)
        self.left = Box(2 * mm, 44 * mm, 2 * mm).at(-31 * mm, 0 * mm, 0 * mm)
        self.right = Box(2 * mm, 44 * mm, 2 * mm).at(11 * mm, 0 * mm, 0 * mm)
        self.front = Box(40 * mm, 2 * mm, 2 * mm).at(-10 * mm, -21 * mm, 0 * mm)
        self.back = Box(40 * mm, 2 * mm, 2 * mm).at(-10 * mm, 21 * mm, 0 * mm)
        self.wall = Box(10 * mm, 60 * mm, 15 * mm).at(-45 * mm, 0 * mm, 0 * mm)
        self.roof = Box(80 * mm, 60 * mm, 5 * mm).at(-10 * mm, 0 * mm, 10 * mm)


class Tile(Part):
    def build(self):
        self.body = Box(40 * mm, 40 * mm, 4 * mm).at(-10 * mm, 0 * mm, 0 * mm)


class Under(Assembly):
    def build(self):
        self.tray = Tray()
        self.tile = Tile()

    def checks(self):
        yield build_order(self)


def _order(cls):
    r = build(cls(), level="heavy")
    [c] = [c for c in r.checks if c.name.startswith("build_order")]
    return r, c


def test_a_part_with_no_straight_way_comes_off_in_two_moves():
    _, c = _order(Under)
    assert c.passed, c.message
    assert "in two moves: along " in c.message and "mm along " in c.message, c.message


def test_two_legs_finds_the_lift_then_the_slide():
    """`states._two_legs` on the tile alone: up as far as the roof lets it, then out sideways."""
    from aicad.checks import Reach
    from aicad.kernel import states as S

    node = build(Under(), level="heavy").built
    decl = Reach(targets=(), at=None, desk=False, empty=(), name="t", source=None)
    _, bodies = S._scene_bodies(node, decl, None, frozenset())
    mine = [b for b in bodies if b.key == "tile"]
    others = [b for b in bodies if b.key != "tile"]
    ways = [(0.0, 0.0, 1.0), (1.0, 0.0, 0.0), (-1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, -1.0, 0.0)]
    tried = []
    for d in ways:
        hit = S._sweep(mine, others, d, S._extent(mine, d) + S.CLEAR)
        assert hit is not None, d  # no straight way
        tried.append((d, hit))
    two = S._two_legs(mine, others, tried, ways, set())
    assert two is not None and two[0] == (0.0, 0.0, 1.0), two
    assert 5.0 < two[1] < 6.0 and abs(two[2][2]) < 1e-9, two


# --- riders --------------------------------------------------------------------------------------------------------


class Piston(Part):
    def build(self):
        self.body = Box(20 * mm, 20 * mm, 30 * mm)


class Ring(Part):
    def build(self):
        self.body = Box(24 * mm, 24 * mm, 2 * mm).at(0 * mm, 0 * mm, 10 * mm)


class Rod(Assembly):
    def build(self):
        self.piston = Piston()
        self.ring = Ring()
        self.ride(self.ring, on=self.piston)


def test_a_rider_is_carried_by_its_host_and_its_hosts_owner():
    r = build(Rod())
    a = r.built.part
    assert riders_on((a.piston,)) == (a.ring,)
    assert riders_on((a.ring,)) == ()


@pytest.mark.parametrize("bad", ["self", "round", "stranger"])
def test_a_bad_ride_is_refused(bad):
    class Bad(Assembly):
        def build(self):
            self.piston = Piston()
            self.ring = Ring()
            if bad == "self":
                self.ride(self.ring, on=self.ring)
            elif bad == "round":
                self.ride(self.ring, on=self.piston)
                self.ride(self.piston, on=self.ring)
            elif bad == "stranger":
                self.ride(Ring(), on=self.piston)

    r = build(Bad())
    assert not r.ok and any(d.code == "bad-feature-args" and "ride()" in d.message for d in r.diagnostics), \
        [d.message for d in r.diagnostics]


# --- how a step goes on, held up -----------------------------------------------------------------------------------


class Post(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 50 * mm)


class Beam(Part):
    """Between the posts' inner faces (x -20..20), touching them only: nothing under it."""

    def build(self):
        self.body = Box(40 * mm, 10 * mm, 10 * mm).at(0 * mm, 0 * mm, 30 * mm)


class Cap(Part):
    """On the posts' and the beam's tops."""

    def build(self):
        self.body = Box(60 * mm, 10 * mm, 5 * mm).at(0 * mm, 0 * mm, 50 * mm)


class Ground(Part):
    def build(self):
        self.body = Box(100 * mm, 40 * mm, 10 * mm).at(0 * mm, 0 * mm, -10 * mm)


class Frame(Assembly):
    def build(self):
        self.ground = Ground()
        self.post_l = Post().at(-25 * mm, 0 * mm, 0 * mm)
        self.post_r = Post().at(25 * mm, 0 * mm, 0 * mm)
        self.beam = Beam()
        self.cap = Cap()

    def checks(self):
        yield build_order(self)
        yield step_note(self.cap, "shim it level", how="shimmed")


def test_a_part_on_nothing_clear_of_the_ground_notes_what_holds_it_up():
    _, c = _order(Frame)
    assert c.passed, c.message
    beam = next(x for x in c.message.splitlines() if re.match(r"\s*\d+\s+beam ", x))
    after = c.message.split(beam, 1)[1].splitlines()
    notes = [x for x in after if x.startswith("    note:")]
    assert notes and "nothing fitted holds it up" in notes[0], c.message


def test_a_step_notes_how_says_how_it_goes_on():
    _, c = _order(Frame)
    cap = next(x for x in c.message.splitlines() if re.match(r"\s*\d+\s+cap ", x))
    assert "(shimmed; " in cap, cap


def test_a_step_record_reads_back_with_its_how():
    from aicad.kernel.build_order import Step, _step_of

    s = Step("a", "as placed", (), "", (), (), (), "-z", "a: x", how="screwed into b")
    assert _step_of(s.plain()) == s
    assert _step_of(s.plain()[:15]).how == ""  # an older record


# --- build-order.md groups like steps ------------------------------------------------------------------------------


def _plan(*parts):
    from aicad.kernel.build_order import Plan, Step

    steps = tuple(Step(p, "as placed", (), "", (), (), (), "-z", f"{p}: no screw holds it", how=h) for p, h in parts)
    return Plan("kit", steps, True, False, 1.0, 1)


def test_like_steps_print_as_one(monkeypatch):
    from aicad.kernel import fab_export

    monkeypatch.setattr(fab_export, "_screw_ids", lambda bom: {})
    plan = _plan(("sole", ""), *((f"stud_{i}", "nailed to sole") for i in range(4)), ("top", "nailed to stud_0"))
    rows = {f"kit.stud_{i}": SimpleNamespace(id="P02") for i in range(4)}
    rows["kit.sole"] = SimpleNamespace(id="P01")
    rows["kit.top"] = SimpleNamespace(id="P01")
    text = fab_export.build_order_md([plan], SimpleNamespace(row_of=rows), "kit")
    lines = [x for x in text.splitlines() if re.match(r"\d+[.–]", x)]
    assert lines[0].startswith("1. P01 sole (") and lines[2].startswith("6. P01 top (nailed to stud_0; "), text
    assert lines[1].startswith("2–5. 4 x P02 stud_0..stud_3 (nailed to sole; "), text
    assert lines[1].endswith("— verified, each"), text


def test_names_of_a_run():
    from aicad.kernel.fab_export import _names

    assert _names(["stud_0", "stud_1", "stud_2"]) == "stud_0..stud_2"
    assert _names(["stud_0", "stud_2", "stud_3"]) == "stud_0, stud_2, stud_3"
    assert _names(["a", "b"]) == "a, b"
    assert _names(["bricks[4]", "bricks[5]", "bricks[6]"]) == "bricks[4]..bricks[6]"
