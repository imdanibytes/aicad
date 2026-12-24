"""reach and cables (W2 baseline cable probe, stuck point 13): cables go in last and push aside, so reach leaves every
`Cable` out of the tool's way by default (and off a head's seat); `cables=True` puts them back, for a screw driven
with the cables already in. Drag chains and clips are parts fitted before the cables: they stay in the way."""
import pytest

from aicad import Assembly, Box, Datum, Part, build, mm, reach
from aicad.core.graph import ModelError
from aicad.kits import mech
from aicad.kits.wiring import Cable
from tests.reach.test_reach import Plate
from tests.helpers import swept_in_full

build = swept_in_full(build)  # check levels: these tests mean the whole approach


class Post(Part):
    """A 10mm post standing beside the plate at `x` (and `y`), a frame port `p` `z` up on its face toward the plate,
    pointing along x at it."""

    process = "none"
    material = "aluminium_6061"
    x, y, z = -40.0, 0.0, 20.0

    def build(self):
        self.body = Box(10 * mm, 10 * mm, 30 * mm).at(self.x * mm, self.y * mm, 0 * mm)
        inward = "+x" if self.x < 0 else "-x"
        self.p_frame = Datum.frame(at=((self.x + (5 if self.x < 0 else -5)) * mm, self.y * mm, self.z * mm),
                                   normal=inward)
        self.port("p", self.p_frame)


class Wired(Assembly):
    """The plate's M3 under a cable strung between two posts, 20mm up, straight over the screw's head."""

    include = None  # reach's cables=, None: left at its default

    def build(self):
        self.plate = Plate()
        self.a = Post()
        self.b = type("PostB", (Post,), {"x": 40.0})()
        self.wire = Cable("CF9_4X05", ends=(self.a.p, self.b.p))

    def checks(self):
        extra = {} if self.include is None else {"cables": self.include}
        yield reach(self.plate.screws, **extra)


def _reach(include=None):
    [c] = [c for c in build(type("W", (Wired,), {"include": include})()).checks if c.name.startswith("reach(")]
    return c


def test_a_cable_over_the_screw_is_left_out_by_default():
    c = _reach()
    assert c.status == "pass", c.message
    assert c.name == "reach(plate.screws)", c.name


def test_cables_true_puts_the_cable_in_the_way():
    c = _reach(include=True)
    assert c.status == "fail" and c.code == "tool-blocked" and "by wire" in c.message, c.message
    assert c.name == "reach(plate.screws) with cables", c.name
    # a cable is not drilled: it is routed elsewhere (a clip), as a belt's run is moved
    assert "access hole" not in c.message and "wire routed off the screw's axis" in c.message, c.message


def test_cables_false_is_the_default():
    assert _reach(include=False).status == "pass"
    assert _reach(include=False).name == "reach(plate.screws)"


def test_cables_takes_a_bool():
    with pytest.raises(ModelError, match="cables= is True or False"):
        reach(Plate().record().screws, cables="yes")


class Lifted(Wired):
    """The second post on a slide up z: at 10mm the cable, re-solved there, still runs over the screw."""

    def build(self):
        super().build()
        self.lift = mech.Slide(self.b, along="+z", range=(0 * mm, 10 * mm))

    def checks(self):
        extra = {} if self.include is None else {"cables": self.include}
        yield reach(self.plate.screws, at=self.lift.to(10 * mm), **extra)


def test_at_a_position_the_cable_is_left_out_unless_cables_true():
    def one(include):
        [c] = [c for c in build(type("L", (Lifted,), {"include": include})()).checks if c.name.startswith("reach(")]
        return c

    assert one(None).status == "pass", one(None).message
    c = one(True)
    assert c.status == "fail" and "by wire" in c.message and c.name.endswith("at b at 10mm with cables"), \
        (c.name, c.message)
