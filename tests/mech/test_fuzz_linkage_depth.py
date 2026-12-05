"""Property-based fuzz of `mech.Linkage` with links at any depth (relations spec §5.5): a four-bar whose moving links
sit 1 to 3 sub-assemblies down, each level placed somewhere of its own and the link placed back where the solve stands
it, solves, poses and sweeps as the flat one does.

The oracles are metamorphic: the nested four-bar against the flat one built at the same crank angle, with or without
a post in the crank's way: each link's built bounding box, its `planar` moves at a few angles, and the `turns` sweep's
verdict and measured clearance are the same.

`ci` runs a few examples (each builds and sweeps two assemblies); the `fuzz` profile runs `FUZZ_EXAMPLES`
(`AICAD_FUZZ_LINKAGE_DEPTH` overrides it):

    uv run pytest -q -p no:randomly tests/mech/test_fuzz_linkage_depth.py --hypothesis-profile=fuzz
"""
import math
import os

from hypothesis import HealthCheck, Phase, given, settings
from hypothesis import strategies as st

from aicad import Angle, Assembly, Length, build, deg, mm
from aicad.kits import mech
from tests.helpers import swept_in_full
from tests.mech.test_linkage import A, B, C, D, link

build = swept_in_full(build)

FUZZ = settings.default.max_examples >= 1000
FUZZ_EXAMPLES = int(os.environ.get("AICAD_FUZZ_LINKAGE_DEPTH", "40"))

LEVEL = (17.0, -9.0, 23.0)  # where each level stands in the one above it: x, y (mm), turn (deg)


def examples(ci: int) -> settings:
    return settings(max_examples=FUZZ_EXAMPLES if FUZZ else ci, deadline=None,
                    phases=[p for p in Phase if p is not Phase.explain],
                    suppress_health_check=[HealthCheck.too_slow])


def _compose(a, b) -> tuple:
    """Pose `b` (x, y, turn deg) in pose `a`'s axes, in the axes `a` is in."""
    c, s = math.cos(math.radians(a[2])), math.sin(math.radians(a[2]))
    return (a[0] + c * b[0] - s * b[1], a[1] + s * b[0] + c * b[1], a[2] + b[2])


def _inverse(a) -> tuple:
    c, s = math.cos(math.radians(a[2])), math.sin(math.radians(a[2]))
    return (-(c * a[0] + s * a[1]), s * a[0] - c * a[1], -a[2])


class Shell1(Assembly):
    """One level: a bar from `a` to `b` (its own frame's points), placed at (px, py, pt) in this level's axes."""

    ax: Length = 0 * mm
    ay: Length = 0 * mm
    bx: Length = 100 * mm
    by: Length = 0 * mm
    z0: Length = 0 * mm
    px: Length = 0 * mm
    py: Length = 0 * mm
    pt: Angle = 0 * deg

    def build(self):
        self.inner = link((self.ax.value, self.ay.value), (self.bx.value, self.by.value), self.z0.value)
        self.inner.at(self.px, self.py, 0 * mm, turn=self.pt)

    def params(self) -> dict:
        return {k: getattr(self, k) for k in ("ax", "ay", "bx", "by", "z0", "px", "py", "pt")}


class Shell2(Shell1):
    """Two levels: a `Shell1` placed at `LEVEL`."""

    def build(self):
        self.inner = Shell1(**self.params()).at(LEVEL[0] * mm, LEVEL[1] * mm, 0 * mm, turn=LEVEL[2] * deg)


class Shell3(Shell1):
    def build(self):
        self.inner = Shell2(**self.params()).at(LEVEL[0] * mm, LEVEL[1] * mm, 0 * mm, turn=LEVEL[2] * deg)


SHELLS = {1: Shell1, 2: Shell2, 3: Shell3}


class Flat(Assembly):
    """`test_linkage.FourBar`: ground, input, coupler and output, its own children, `place()`d at `crank`; `post` a
    block the crank turns into at 21.4deg."""

    crank: Angle = 0 * deg
    post = False

    def build(self):
        self.ground = link(A, B, 0)
        self.links = self.make()
        if self.post:
            self.block = link((-40, 72), (-10, 72), 4)
        i, c, o = self.links
        self.lk = mech.Linkage(self.ground, [
            mech.LinkPin("a", self.ground, A, i, A), mech.LinkPin("c", i, C, c, C),
            mech.LinkPin("d", c, D, o, D), mech.LinkPin("b", o, B, self.ground, B)],
            drive="a", range=(-20 * deg, 40 * deg), at=self.crank, name="crank")
        self.place()

    def make(self) -> list:
        return [link(A, C, 6), link(C, D, 12), link(B, D, 6)]

    def place(self):
        self.lk.place()

    def checks(self):
        yield mech.turns_ok(self, self.lk)


class Posted(Flat):
    post = True


ENDS = (((A, C), 6), ((C, D), 12), ((B, D), 6))


def nested(depths: tuple, crank: float, posted: bool) -> Assembly:
    """The flat four-bar at `crank` with its input, coupler and output `depths` levels down (`shells`), each where
    the flat one stands it: the solve's pose at `crank`, read from a linkage of unassigned links."""
    poses = _solved(crank)

    class Nested(Flat):
        post = posted

        def make(self) -> list:
            self.shells = [_shell(ends, z, d, pose) for (ends, z), d, pose in zip(ENDS, depths, poses)]
            return [_innermost(s) for s in self.shells]

        def place(self):
            self.ground.at(0 * mm, 0 * mm, 0 * mm)

    return Nested(crank=crank * deg)


def _shell(ends, z, depth, pose):
    """A shell `depth` levels deep holding the bar between `ends`, placed so it stands at `pose` in the four-bar's
    axes: back through `depth - 1` levels each at `LEVEL`."""
    chain = (0.0, 0.0, 0.0)
    for _ in range(depth - 1):
        chain = _compose(chain, LEVEL)
    px, py, pt = _compose(_inverse(chain), pose)
    return SHELLS[depth](ax=ends[0][0] * mm, ay=ends[0][1] * mm, bx=ends[1][0] * mm, by=ends[1][1] * mm, z0=z * mm,
                         px=px * mm, py=py * mm, pt=pt * deg)


def _innermost(shell):
    while isinstance(shell, Shell1):
        shell = shell.inner
    return shell


def _solved(crank: float) -> list:
    """The input's, coupler's and output's poses (x, y, turn deg) at `crank`, from a linkage of unassigned links."""
    g, *moving = (link(*ends, z) for ends, z in (((A, B), 0), *ENDS))
    i, c, o = moving
    lk = mech.Linkage(g, [mech.LinkPin("a", g, A, i, A), mech.LinkPin("c", i, C, c, C), mech.LinkPin("d", c, D, o, D),
                          mech.LinkPin("b", o, B, g, B)], drive="a", range=(-20 * deg, 40 * deg), at=crank * deg)
    return [lk.pose(k) for k in moving]


@examples(3)
@given(st.tuples(*(st.integers(1, 3) for _ in range(3))), st.floats(-20, 40), st.booleans())
def test_a_nested_four_bar_solves_poses_and_sweeps_as_the_flat_one(depths, crank, post):
    from aicad.kernel.measure_expr import measure

    flat = build((Posted if post else Flat)(crank=crank * deg))
    deep = build(nested(depths, crank, post))
    f, n = flat.built.part, deep.built.part
    for fl, nl in zip(f.links, n.links):
        got, want = measure(deep, f"{nl.path}.bbox"), measure(flat, f"{fl.path}.bbox")
        assert math.dist(got["location"], want["location"]) < 1e-6, (nl.path, depths)
        for end in ("min", "max"):
            corners = zip(got["value"][end], want["value"][end])
            assert max(abs(a["value"] - b["value"]) for a, b in corners) < 1e-6, (nl.path, depths)
        for angle in (-20, 7, 40):
            mf, mn = f.lk.planar(fl, angle), n.lk.planar(nl, angle)
            assert abs(mf.turn - mn.turn) < 1e-9 and math.dist(mf.shift, mn.shift) < 1e-9
    sf = next(c for c in flat.checks if c.name == "turns(crank)")
    sn = next(c for c in deep.checks if c.name == "turns(crank)")
    assert sf.passed == sn.passed, (sf.message, sn.message)
    assert sf.measured == sn.measured, (sf.message, sn.message)
