"""Property-based fuzz of the graduated sweeps (check levels T4, spec §7): random toy machines, a tool on one slide or
on a two-slide stage past a post, swept at fast, medium and heavy: every part an axis-aligned box
(`test_a_lighter_sweep_never_invents_a_clash`), or a curved tool and post, pins (cylinders) or balls, built at a
random pose, often tangent or nearly so there, on one slide, a stage or a stage whose y slide rides on the post
(`test_a_lighter_sweep_never_invents_a_clash_of_curved_bodies`).

The properties (a lower level may miss a clash, never invent one):

- every failure a fast or medium sweep reports is real: the pair it names touches at the pose it names (box
  arithmetic), and the heavy sweep fails too;
- a heavy pass is a pass at fast and at medium; a fast failure is a medium failure.

`ci` runs a few examples; the `fuzz` profile runs `FUZZ_EXAMPLES` (`AICAD_FUZZ_SWEEP_LEVELS` overrides it):

    uv run pytest -q -p no:randomly tests/mech/test_fuzz_sweep_levels.py --hypothesis-profile=fuzz
"""
import os
import re

import math

from hypothesis import Phase, event, example, given, note, settings
from hypothesis import strategies as st

from aicad import Assembly, Box, Cylinder, Datum, Length, Part, Revolve, SignedLength, Sketch, build, mm
from aicad.kits import mech

FUZZ = settings.default.max_examples >= 1000
FUZZ_EXAMPLES = int(os.environ.get("AICAD_FUZZ_SWEEP_LEVELS", "150"))
TOOL = 2.0  # mm: the tool's half width in plan
TOUCH = 1e-3  # mm: a reported touch this far apart at most (the sweep's own resolution)


def examples(ci: int) -> settings:
    return settings(max_examples=FUZZ_EXAMPLES if FUZZ else ci, deadline=None,
                    phases=[p for p in Phase if p is not Phase.explain])


class Blk(Part):
    process = "cnc"
    material = "aluminium_6061"
    sx: Length = 4 * mm
    sy: Length = 4 * mm
    sz: Length = 4 * mm

    def build(self):
        self.body = Box(self.sx, self.sy, self.sz)


class Machine(Assembly):
    """A tool (4mm square, z 0 to 4) at (`x_at`, `y_at`) carried by slide x (`x_lo` to `x_hi` along x) and, when
    `two`, by slide y on x's carriage (`y_lo` to `y_hi` along y); a post `pw` square at (`px`, `py`). The carriages
    ride high above the post, so only the tool can meet it."""

    two = False
    x_lo: Length = 0 * mm
    x_hi: SignedLength = 50 * mm
    x_at: Length = 0 * mm
    y_lo: Length = 0 * mm
    y_hi: SignedLength = 50 * mm
    y_at: Length = 0 * mm
    px: SignedLength = 30 * mm
    py: Length = 0 * mm
    pw: Length = 2 * mm

    def build(self):
        y = self.y_at if self.two else 0 * mm
        self.cx = Blk().at(self.x_at, y, 20 * mm)
        self.tool = Blk().at(self.x_at, y, 0 * mm)
        self.post = Blk(sx=self.pw, sy=self.pw).at(self.px, self.py, 0 * mm)
        carried = [self.tool]
        if self.two:
            self.cy = Blk().at(self.x_at, y, 40 * mm)
            carried.append(self.cy)
            self.y = mech.Slide(self.cy, along=(0, 1, 0), range=(self.y_lo, self.y_hi), at=self.y_at,
                                carried=[self.tool])
        self.x = mech.Slide(self.cx, along=(1, 0, 0), range=(self.x_lo, self.x_hi), at=self.x_at, carried=carried)

    def checks(self):
        yield mech.turns_ok(self, [self.x, self.y] if self.two else self.x, name="turns")


class Stage(Machine):
    two = True


@st.composite
def machines(draw):
    two = draw(st.booleans())

    def axis():
        lo = draw(st.integers(-30, 0))
        hi = draw(st.integers(lo + 5, 40))
        return lo, hi, draw(st.integers(lo, hi))

    (xl, xh, xa), (yl, yh, ya) = axis(), axis()
    kw = dict(x_lo=xl, x_hi=xh, x_at=xa, px=draw(st.integers(-40, 50)) + draw(st.sampled_from((0, 0.25, 0.5))),
              py=draw(st.integers(-40, 50)) if two else draw(st.integers(-8, 8)), pw=draw(st.integers(1, 6)))
    if two:
        kw.update(y_lo=yl, y_hi=yh, y_at=ya)
    return two, kw


def make(two: bool, kw: dict) -> Machine:
    return (Stage if two else Machine)(**{k: v * mm for k, v in kw.items()})


def pose(message: str, two: bool) -> tuple[float, float]:
    """The (x, y) a failure names: "at cx at 12mm, cy at 3mm, ..." (y 0 for one slide)."""
    found = re.match(r"at cx at (-?[\d.]+)mm(?:, cy at (-?[\d.]+)mm)?, ", message)
    assert found, message
    x = float(found.group(1))
    return x, float(found.group(2)) if two else 0.0


def separation(two: bool, kw: dict, x: float, y: float) -> float:
    """The tool's plan separation from the post with the slides at (x, y): the larger axis gap (< 0: overlap)."""
    reach = TOOL + kw["pw"] / 2
    dy = abs((y if two else 0.0) - kw["py"]) - reach
    return max(abs(x - kw["px"]) - reach, dy)


@examples(12)
@given(machines())
def test_a_lighter_sweep_never_invents_a_clash(case):
    two, kw = case
    note(f"{'stage' if two else 'line'} {kw}")
    got = {}
    for level in ("fast", "medium", "heavy"):
        [check] = [c for c in build(make(two, kw), level=level).checks if c.name == "turns"]
        note(f"{level}: {check.status} {check.message[:300]}")
        got[level] = check
    event(" ".join(f"{level} {c.status}" for level, c in got.items()))
    for level in ("fast", "medium"):
        c = got[level]
        if c.status == "fail":
            assert "tool and " in c.message and ".post" in c.message, c.message
            x, y = pose(c.message, two)
            assert separation(two, kw, x, y) <= TOUCH, (level, c.message)
            assert got["heavy"].status == "fail", got["heavy"].message
    if got["fast"].status == "fail":
        assert got["medium"].status == "fail", got["medium"].message
    if got["heavy"].status == "pass":
        assert got["fast"].status == "pass" and got["medium"].status == "pass"


class Pin(Part):
    """A pin `r` in radius, z 0 to 10mm."""

    process = "cnc"
    material = "aluminium_6061"
    r: Length = 5 * mm

    def build(self):
        self.body = Cylinder(self.r, 10 * mm)


class Ball(Part):
    """A ball `r` in radius about its origin."""

    process = "cnc"
    material = "aluminium_6061"
    r: Length = 5 * mm

    def build(self):
        self.axial = Datum.frame(normal="-y")
        half = Sketch.path(start=(0 * mm, -self.r)).arc_to((0 * mm, self.r), through=(self.r, 0 * mm)).close()
        self.body = Revolve(half.on(self.axial))


class Round(Assembly):
    """A curved tool (`Pin` or `Ball`, `rt` in radius) at (`x_at`, `y_at`, 0) on slide x and, unless `layout` is
    "line", slide y on x's carriage; a post of the same shape, `rp` in radius, at (`px`, `py`, `pz`). "riding": y
    rides on the post, so the pair is swept along x alone, y held where built. The carriages ride above it all."""

    layout = "line"
    ball = False
    rt: Length = 5 * mm
    rp: Length = 5 * mm
    x_lo: Length = -50 * mm
    x_hi: SignedLength = 50 * mm
    x_at: Length = 0 * mm
    y_lo: Length = -50 * mm
    y_hi: SignedLength = 50 * mm
    y_at: Length = 0 * mm
    px: SignedLength = 30 * mm
    py: Length = 0 * mm
    pz: Length = 0 * mm

    def build(self):
        shape = Ball if self.ball else Pin
        y = 0 * mm if self.layout == "line" else self.y_at
        self.cx = Blk().at(self.x_at, y, 40 * mm)
        self.tool = shape(r=self.rt).at(self.x_at, y, 0 * mm)
        self.post = shape(r=self.rp).at(self.px, self.py, self.pz)
        carried = [self.tool]
        if self.layout != "line":
            self.cy = Blk().at(self.x_at, y, 60 * mm)
            carried.append(self.cy)
            self.y = mech.Slide(self.cy, along=(0, 1, 0), range=(self.y_lo, self.y_hi), at=self.y_at,
                                carried=[self.tool], rides=[self.post] if self.layout == "riding" else [])
        self.x = mech.Slide(self.cx, along=(1, 0, 0), range=(self.x_lo, self.x_hi), at=self.x_at, carried=carried)

    def checks(self):
        yield mech.turns_ok(self, self.x if self.layout == "line" else [self.x, self.y], name="turns")


ROUNDS = {(kind, ball): type(f"{kind.title()}{'Balls' if ball else 'Pins'}", (Round,), {"layout": kind, "ball": ball})
          for kind in ("line", "stage", "riding") for ball in (False, True)}


@st.composite
def round_machines(draw):
    """A `Round`'s settings: the built pose in tenths of a mm (rarely one of heavy's steps, every tenth of the
    range); the post anywhere, or (half the time) at the tool's built pose plus the radii and `gap` (0: tangent;
    a micron either way; 0.1mm) along a direction (in plan for pins; any, straight up among them, for balls)."""
    kind = draw(st.sampled_from(("line", "stage", "riding")))
    ball = draw(st.booleans())

    def axis():
        lo = draw(st.integers(-30, 0))
        hi = draw(st.integers(lo + 5, 40))
        return lo, hi, draw(st.integers(10 * lo, 10 * hi)) / 10

    (xl, xh, xa), (yl, yh, ya) = axis(), axis()
    ya = ya if kind != "line" else 0.0
    rt, rp = draw(st.integers(1, 4)), draw(st.integers(1, 4))
    if draw(st.booleans()):
        gap = draw(st.sampled_from((0.0, 0.0, -1e-3, 1e-3, 0.1)))
        turn = math.radians(draw(st.sampled_from((90, 0, 45, 135, 30, 270))))
        rise = math.radians(draw(st.sampled_from((90, 0, 45)))) if ball else 0.0
        d = rt + rp + gap
        px, py, pz = (xa + d * math.cos(rise) * math.cos(turn), ya + d * math.cos(rise) * math.sin(turn),
                      d * math.sin(rise))
    else:
        px, py = draw(st.integers(-40, 50)) + draw(st.sampled_from((0, 0.25, 0.5))), draw(st.integers(-40, 50))
        pz = draw(st.sampled_from((0, 4, 8))) if ball else 0
        py = py if kind != "line" else py / 5
    kw = dict(x_lo=xl, x_hi=xh, x_at=xa, rt=rt, rp=rp, px=px, py=py, pz=pz)
    if kind != "line":
        kw.update(y_lo=yl, y_hi=yh, y_at=ya)
    return kind, ball, kw


def round_separation(kind: str, ball: bool, kw: dict, x: float, y: float) -> float:
    """The tool's distance from the post with the slides at (x, y) (< 0: overlap): pins by their axes in plan, balls
    by their centres."""
    dz = kw["pz"] if ball else 0.0
    dy = (y if kind != "line" else 0.0) - kw["py"]
    return math.sqrt((x - kw["px"]) ** 2 + dy ** 2 + dz ** 2) - kw["rt"] - kw["rp"]


def tangent(kind: str, ball: bool, up: bool = False) -> tuple:
    """A pin or ball built tangent to the post at (33.3, 12.7) (a line: y 0), the post across the stroke (+y), or
    straight above (`up`, balls): the touch lasts microns of travel at the rest pose, between heavy's steps."""
    ya = 12.7 if kind != "line" else 0.0
    kw = dict(x_lo=-30, x_hi=40, x_at=33.3, rt=3, rp=2, px=33.3, py=ya if up else ya + 5, pz=5 if up else 0)
    if kind != "line":
        kw.update(y_lo=-20, y_hi=30, y_at=ya)
    return kind, ball, kw


@examples(12)
@given(round_machines())
@example(tangent("line", False))
@example(tangent("stage", True, up=True))
@example(tangent("riding", True, up=True))
def test_a_lighter_sweep_never_invents_a_clash_of_curved_bodies(case):
    """As `test_a_lighter_sweep_never_invents_a_clash`, for pins and balls built at a random pose. The explicit
    examples are curved bodies built tangent between heavy's steps: before heavy read the rest pose exactly (its
    0.1mm bisection, and none from an interval that starts at a slack touch, step over a touch microns long),
    fast and medium failed there and heavy passed."""
    kind, ball, kw = case
    note(f"{kind} {'balls' if ball else 'pins'} {kw}")
    got = {}
    for level in ("fast", "medium", "heavy"):
        built = ROUNDS[(kind, ball)](**{k: v * mm for k, v in kw.items()})
        [check] = [c for c in build(built, level=level).checks if c.name == "turns"]
        note(f"{level}: {check.status} {check.message[:300]}")
        got[level] = check
    event(" ".join(f"{level} {c.status}" for level, c in got.items()))
    for level in ("fast", "medium"):
        c = got[level]
        if c.status == "fail":
            assert "tool and " in c.message and ".post" in c.message, c.message
            x, y = pose(c.message, kind != "line")
            assert round_separation(kind, ball, kw, x, y) <= TOUCH, (level, c.message)
            assert got["heavy"].status == "fail", got["heavy"].message
    if got["fast"].status == "fail":
        assert got["medium"].status == "fail", got["medium"].message
    if got["heavy"].status == "pass":
        assert got["fast"].status == "pass" and got["medium"].status == "pass"
