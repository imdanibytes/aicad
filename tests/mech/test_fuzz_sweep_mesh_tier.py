"""Sweep speed (issue #29) fuzz: the mesh tier, the swept bounds and the readings kept by relative pose
(`kernel.measure.triangles`, `kernel.measure.swept`, `sweep._reading`) never change what a `turns` says.

An arm swings about a pivot 1mm over its base, a rider on it (carried: the two move alike), a journal on it turning
in a bored block 0.4mm round it, and a post somewhere about the arm's way (met between two steps, just missed, or
nowhere near): the `turns` check says word for word, figure for figure, what it says with all of it bypassed
(`kernel.units._FRESH`, the speed caches' test hook), with the mesh tier read for every pair (`triangles.WORTH` 0: these
few-faced blocks would else go straight to OCCT) and as shipped.

`ci` runs a few examples; the `fuzz` profile `FUZZ_EXAMPLES` (`AICAD_FUZZ_SWEEP_MESH` overrides it), e.g.

    uv run pytest -q -p no:randomly tests/mech/test_fuzz_sweep_mesh_tier.py --hypothesis-profile=fuzz
"""
import contextlib
import math
import os

from hypothesis import Phase, example, given, settings
from hypothesis import strategies as st

from aicad import Assembly, Box, Cylinder, Datum, Holes, Part, build, deg, mm
from aicad.kernel.measure import triangles
from aicad.kits import mech
from tests.helpers import swept_in_full

build = swept_in_full(build)  # check levels: these tests mean the certified sweep

FUZZ = settings.default.max_examples >= 1000
FUZZ_EXAMPLES = int(os.environ.get("AICAD_FUZZ_SWEEP_MESH", "40"))


def examples(ci: int) -> settings:
    return settings(max_examples=FUZZ_EXAMPLES if FUZZ else ci, deadline=None,
                    phases=[p for p in Phase if p is not Phase.explain])


@contextlib.contextmanager
def _fresh():
    from aicad.kernel import units

    units._FRESH = True
    try:
        yield
    finally:
        units._FRESH = False


@contextlib.contextmanager
def _worth(faces: int):
    """`triangles.WORTH` as `faces` for the block, restored however it ends."""
    was, triangles.WORTH = triangles.WORTH, faces
    try:
        yield
    finally:
        triangles.WORTH = was


class Block(Part):
    process = "none"
    material = "aluminium_6061"
    size = (10.0, 10.0, 10.0)
    centre = (0.0, 0.0, 0.0)

    def build(self):
        self.body = Box(*(s * mm for s in self.size)).at(*(c * mm for c in self.centre))


def _block(size, centre):
    return type("B", (Block,), {"size": tuple(size), "centre": tuple(centre)})()


class Base(Part):
    """A plate under the arm, 1mm below it, with the pivot's port on the arm's axis."""

    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(140 * mm, 140 * mm, 8 * mm).at(0 * mm, 0 * mm, -5 * mm)
        self.axis = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        self.port("pivot", self.axis)


class Arm(Part):
    """The arm along +x from the pivot, a journal standing on its far end."""

    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(50 * mm, 8 * mm, 8 * mm).at(21 * mm, 0 * mm, 4 * mm)
        self.journal = Cylinder(3 * mm, 14 * mm).at(40 * mm, 0 * mm, 8 * mm)


class Housing(Part):
    """A block bored 6.8 round the arm's journal, 0.5mm over the arm: carried by the arm, or left where it is (the
    arm then swings its journal out through the block's wall)."""

    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(14 * mm, 14 * mm, 8 * mm).at(40 * mm, 0 * mm, 12.5 * mm)
        self.bore = Holes(6.8 * mm, at=[(0 * mm, 0 * mm)]).through(self.body.top)


@st.composite
def rigs(draw):
    return {
        "lo": draw(st.sampled_from((-170.0, -90.0, -20.0))),
        "hi": draw(st.sampled_from((15.0, 80.0, 175.0))),
        "radius": round(draw(st.floats(8, 60)), 2),
        "angle": round(draw(st.floats(-180, 180)), 1),
        "lift": draw(st.sampled_from((4.0, 4.0, 13.2, 14.0, 40.0))),  # the post's centre: in the arm's way, or over it
        "size": draw(st.sampled_from((1.0, 3.0, 8.0))),
        "housed": draw(st.booleans()),  # the housing rides the arm
    }


def _rig(spec: dict) -> Assembly:
    class Rig(Assembly):
        def build(self):
            self.base = Base()
            self.arm = Arm()
            self.rider = _block((10, 8, 4), (10, 0, 10.5))  # 0.5mm over the arm, carried
            self.housing = Housing()
            a = math.radians(spec["angle"])
            s = spec["size"]
            self.post = _block((s, s, s), (spec["radius"] * math.cos(a), spec["radius"] * math.sin(a), spec["lift"]))
            carried = [self.rider, self.housing] if spec["housed"] else [self.rider]
            self.swing = mech.Swing(self.arm, about=self.base.pivot, range=(spec["lo"] * deg, spec["hi"] * deg),
                                    at=0 * deg, carried=carried)

        def checks(self):
            yield mech.turns_ok(self, self.swing)

    return Rig()


def _said(result) -> list:
    assert result.built is not None, [d.message for d in result.diagnostics]
    return [(c.name, c.status, c.code, c.message, None if c.measured is None else c.measured.value)
            for c in result.checks]


# the post in the arm's way, met between two steps; the post just over the journal's top; the housing left behind
MET = {"lo": -90.0, "hi": 80.0, "radius": 30.0, "angle": 47.3, "lift": 4.0, "size": 1.0, "housed": True}
JUST_OVER = {"lo": -170.0, "hi": 175.0, "radius": 40.0, "angle": 100.0, "lift": 23.0, "size": 1.0, "housed": True}
LEFT_BEHIND = {"lo": -20.0, "hi": 15.0, "radius": 55.0, "angle": 180.0, "lift": 40.0, "size": 3.0, "housed": False}


@given(rigs())
@example(MET)
@example(JUST_OVER)
@example(LEFT_BEHIND)
@examples(ci=3)
def test_the_turns_check_says_what_it_says_with_the_speed_ups_bypassed(spec):
    with _fresh():
        plain = _said(build(_rig(spec)))
    assert len(plain) == 1
    assert _said(build(_rig(spec))) == plain
    with _worth(0):
        assert _said(build(_rig(spec))) == plain


def _counted(spec: dict, fresh: bool) -> tuple:
    """`(what the checks say, exact readings by pair, probes)` of a build of the rig."""
    from aicad.kernel import measure

    readings: dict = {}
    probes: list = []
    distance, probe = measure.Unit.distance, measure.sweep.probe_pair

    def reading(self, other, *args, **kwargs):
        key = tuple(u.built.part.path.rsplit(".", 1)[-1] for u in (self, other))
        readings[key] = readings.get(key, 0) + 1
        return distance(self, other, *args, **kwargs)

    def counting(*args, **kwargs):
        at = probe(*args, **kwargs)

        def asked(t):
            probes.append(t)
            return at(t)

        if hasattr(at, "swept"):
            asked.swept = at.swept
        return asked

    measure.Unit.distance, measure.sweep.probe_pair = reading, counting
    try:
        with contextlib.ExitStack() as stack:
            stack.enter_context(_fresh() if fresh else _worth(0))
            said = _said(build(_rig(spec)))
    finally:
        measure.Unit.distance, measure.sweep.probe_pair = distance, probe
    return said, readings, len(probes)


def test_a_clear_swing_is_proved_with_a_fraction_of_the_readings():
    """Nothing in the arm's way over 345deg, 1mm over its base: the arm over the base is read at its steps and proved
    between them by what the turn keeps (no probe at all), where the walk bisected it down to the gap; the housing,
    whose box overlaps nothing but is never within a millimetre of the base, is not measured (its triangles say)."""
    spec = {**JUST_OVER, "lift": 60.0}
    said, readings, probes = _counted(spec, fresh=False)
    plain, plain_readings, plain_probes = _counted(spec, fresh=True)
    assert said == plain and said[0][1] == "pass", said
    steps = readings[("arm", "base")]
    assert steps * 10 < plain_readings[("arm", "base")], (readings, plain_readings)
    assert ("housing", "base") not in readings and plain_readings[("housing", "base")] >= 1
    assert probes == 0 and plain_probes > 100, (probes, plain_probes)
