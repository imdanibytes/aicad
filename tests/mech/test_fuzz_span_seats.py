"""Fuzzing W1 fix batch 6 (a span against another stop's part) on `test_span_seats`' bench, against the geometry
worked by hand: a cable from a junction on a carriage, down to a clip on the base and along the base to a terminal
(its span 1, from x 200 to x -250 along y 0 at z d/2: both its stops on the base, so it never moves). The carriage
carries a skirt of random size and place (its own body, or a part jointed to it and carried), and a still post may
stand on the base by the terminal.

- every part that reaches into a span at some pose fails turns or clear, unless it is that span's own stop's part
  (here: the skirt and the carriage against the junction's span, the base against both spans);
- with no post, turns fails exactly when the skirt's sweep along the stroke meets span 1: the skirt is the junction's
  part, not one of span 1's stops', so turns sweeps it against that span (and against no other)."""
import math

from hypothesis import assume, given
from hypothesis import strategies as st

from aicad import Assembly, Box, Datum, Length, Part, build, joint, mm
from aicad.kits import mech
from aicad.kits.wiring import JST_XH, Cable, cables_ok
from aicad.kits.wiring import rules as cr
from tests.mech.test_span_seats import R, Base

MARGIN = 0.05  # mm: a drawn place this close to touching is left out (the sweep's and the classifier's own noise)
PLATE_Z = 100.0  # the carriage's plate's underside: a skirt reaches down from it


class Carried(Part):
    """A plate 100mm up (60 x 120 x 10) with its junction `j` 5mm over its +x edge (n +x); with `skirt`, a skirt of
    its own body, `wx` x `wy` across, its middle at (`ox`, `oy`), from the plate down to `zb` over the base."""

    process = "none"
    material = "aluminium_6061"
    skirt = True
    ox: Length = 0 * mm
    oy: Length = 0 * mm
    wx: Length = 10 * mm
    wy: Length = 120 * mm
    zb: Length = 1 * mm

    def build(self):
        self.plate = Box(60 * mm, 120 * mm, 10 * mm).at(0 * mm, 0 * mm, PLATE_Z * mm)
        if self.skirt:
            self.skirt_body = Box(self.wx, self.wy, PLATE_Z * mm - self.zb).at(self.ox, self.oy, self.zb)
        self.j_frame = Datum.frame(at=(30 * mm, 0 * mm, 115 * mm), normal="+x")
        self.port("j", self.j_frame, hardware=JST_XH)
        self.s_frame = Datum.frame(at=(0 * mm, 0 * mm, PLATE_Z * mm), normal="-z")
        self.port("s", self.s_frame)


class Bare(Carried):
    skirt = False


class LooseSkirt(Part):
    """The skirt as a part of its own, its top's middle its port `top` (jointed under the carriage's plate)."""

    process = "none"
    material = "aluminium_6061"
    wx: Length = 10 * mm
    wy: Length = 120 * mm
    h: Length = 99 * mm

    def build(self):
        self.body = Box(self.wx, self.wy, self.h).at(0 * mm, 0 * mm, -self.h)
        self.top_frame = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        self.port("top", self.top_frame)


class Post(Part):
    """A still post standing on the base, `w` x `d`, `h` tall, its middle at (`px`, `py`)."""

    process = "none"
    material = "aluminium_6061"
    px: Length = -220 * mm
    py: Length = 0 * mm
    w: Length = 5 * mm
    d: Length = 5 * mm
    h: Length = 5 * mm

    def build(self):
        self.body = Box(self.w, self.d, self.h).at(self.px, self.py, 0 * mm)


def _bench(skirt: dict, jointed: bool, lo: float, hi: float, post: dict | None):
    class Bench(Assembly):
        def build(self):
            self.base = Base()
            if jointed:
                self.carriage = Bare().at(100 * mm, 0 * mm, 0 * mm)
                self.skirt = LooseSkirt(wx=skirt["wx"] * mm, wy=skirt["wy"] * mm, h=(PLATE_Z - skirt["zb"]) * mm)
                joint(self.carriage.s, self.skirt.top)
                carried = [self.skirt]
            else:
                self.carriage = Carried(**{k: v * mm for k, v in skirt.items()}).at(100 * mm, 0 * mm, 0 * mm)
                carried = []
            if post is not None:
                self.post = Post(**{k: v * mm for k, v in post.items()})
            self.slide = mech.Slide(self.carriage, along="+x", range=(lo * mm, hi * mm), at=0 * mm, carried=carried)
            self.cable = Cable("CF9_4X05", ends=(self.carriage.j, self.base.t), via=[self.base.c])

        def checks(self):
            yield mech.turns_ok(self, self.slide)
            yield from (d for d in cables_ok(self, by=[self.slide]) if d.rule == "clear")

    return Bench()


def _box(built, path: str) -> tuple:
    """The placed body of the unit at `path` as `(lo, hi)` corners (its boxes are axis-aligned)."""
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib

    from aicad.kernel.measure import _shape, _walk

    unit = next(b for b in _walk(built) if b.part.path == path)
    box = Bnd_Box()
    BRepBndLib.Add_s(_shape(unit), box, False)
    lo, hi = box.CornerMin(), box.CornerMax()
    return (lo.X(), lo.Y(), lo.Z()), (hi.X(), hi.Y(), hi.Z())


def _off(lo: tuple, hi: tuple) -> float:
    """The distance across x (in y and z) from span 1's centre line (y 0, z d/2) to a box's section."""
    dy = max(lo[1], -hi[1], 0.0)
    dz = max(lo[2] - R, R - hi[2], 0.0)
    return math.hypot(dy, dz)


@given(ox=st.floats(-25, 25), oy=st.floats(-50, 50), wx=st.floats(1, 20), wy=st.floats(1, 100),
       zb=st.floats(0.5, 12), jointed=st.booleans(), lo=st.floats(-250, -10), hi=st.floats(10, 50),
       post=st.none() | st.fixed_dictionaries({"px": st.floats(-240, -195), "py": st.floats(-15, 15),
                                               "w": st.floats(1, 10), "d": st.floats(1, 20), "h": st.floats(0.5, 10)}))
def test_a_part_reaching_into_a_span_not_its_stops_fails_turns_or_clear(ox, oy, wx, wy, zb, jointed, lo, hi, post):
    """Span 1 lies along the base from x 200 to x -250 whatever the carriage does, so the skirt reaches into it at some
    pose exactly when its section across x comes within d/2 of the span's centre line (its sweep along x spans x -185
    to 185, inside the span's); a still post by the terminal (x -249 to -186: off the skirt's way) likewise, as built,
    but clear forgives aicad's 0.01mm of contact. A jointed skirt hangs centred under the plate (its x and y read off
    the build, whichever way the joint turns it)."""
    skirt = {"ox": 0.0 if jointed else ox, "oy": 0.0 if jointed else oy, "wx": wx, "wy": wy, "zb": zb}
    if post is not None:
        assume(post["px"] - post["w"] / 2 >= -249 and post["px"] + post["w"] / 2 <= -186)
    rig = _bench(skirt, jointed, lo, hi, post)
    result = build(rig)
    assert not [d for d in result.diagnostics if d.level == "error"], [d.message for d in result.diagnostics]
    turns = next(c for c in result.checks if c.name.startswith("turns"))
    clear = next(c for c in result.checks if c.name.endswith("clear"))

    from aicad.kits.wiring.kernel.solve import solve_cable
    from aicad.kits.wiring.path import PathLine

    [line] = solve_cable(result.built, rig.cable).free[1].pieces  # the base span: straight, still
    assert isinstance(line, PathLine) and math.dist(line.start, (200, 0, R)) < 1e-6 and \
        math.dist(line.end, (-250, 0, R)) < 1e-6, line
    s_lo, s_hi = _box(result.built, rig.skirt.path) if jointed else (
        (100 + ox - wx / 2, oy - wy / 2, zb), (100 + ox + wx / 2, oy + wy / 2, PLATE_Z))
    skirt_off = _off(s_lo, s_hi)  # its sweep (x from s_lo + lo to s_hi + hi) lies inside the span's x
    assume(abs(skirt_off - R) > MARGIN)
    post_off = math.inf
    if post is not None:
        post_off = _off((0, post["py"] - post["d"] / 2, 0.0), (0, post["py"] + post["d"] / 2, post["h"]))
        assume(abs(post_off - R) > MARGIN and abs(post_off - (R - cr.CONTACT.value)) > MARGIN)
    if skirt_off < R or post_off < R - cr.CONTACT.value:
        assert not (turns.passed and clear.passed), (skirt_off, post_off, turns.message, clear.message)
    if post is None:
        assert turns.passed == (skirt_off > R), (skirt_off, turns.message)
        if not turns.passed:
            hit = "skirt" if jointed else "carriage"
            assert f".cable and bench.{hit} touch or overlap" in turns.message or \
                f".{hit} and bench.cable touch or overlap" in turns.message, turns.message
