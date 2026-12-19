"""M2d Task 3: `port(..., load=)` (spec §3.2, M2d §2). `load` is the
direction of the force the mating part puts on this part, in this part's
own axes: `"+x"` ... `"-z"`, `"down"` (= `"-z"`), `"up"` (= `"+z"`), or a
non-zero 3-tuple, normalised. Only face, datum and frame ports take one; a
hole-pattern port with `load=` is `bad-port`. Expected vectors are written
here, never read from the code under test."""
import math

import pytest

from aicad import Assembly, Box, Datum, Holes, Part, mm
from aicad.core.graph import AicadError
from aicad.tree import part_tree


def _error(part) -> AicadError:
    with pytest.raises(AicadError) as info:
        part.record()
    return info.value


def _loaded(load):
    class Arm(Part):
        def build(self):
            self.base = Box(40 * mm, 100 * mm, 5 * mm)
            self.port("shelf", self.base.top, load=load)

    arm = Arm()
    arm.record()
    return arm.ports["shelf"].load


@pytest.mark.parametrize("spelling, expected", [
    ("+x", (1.0, 0.0, 0.0)), ("-x", (-1.0, 0.0, 0.0)), ("+y", (0.0, 1.0, 0.0)), ("-y", (0.0, -1.0, 0.0)),
    ("+z", (0.0, 0.0, 1.0)), ("-z", (0.0, 0.0, -1.0)), ("down", (0.0, 0.0, -1.0)), ("up", (0.0, 0.0, 1.0)),
])
def test_the_accepted_spellings(spelling, expected):
    assert _loaded(spelling) == expected


def test_a_tuple_is_normalised():
    load = _loaded((3, 0, -4))
    assert load == pytest.approx((0.6, 0.0, -0.8), abs=1e-12)
    assert math.isclose(sum(c * c for c in load), 1.0)


def test_no_load_is_none():
    class Arm(Part):
        def build(self):
            self.base = Box(40 * mm, 100 * mm, 5 * mm)
            self.port("shelf", self.base.top)

    arm = Arm()
    arm.record()
    assert arm.ports["shelf"].load is None


@pytest.mark.parametrize("bad", [(0, 0, 0), "sideways", (1, 2), "x", (0.0, float("nan"), 1.0)])
def test_a_bad_load_is_bad_port(bad):
    class Arm(Part):
        def build(self):
            self.base = Box(40 * mm, 100 * mm, 5 * mm)
            self.port("shelf", self.base.top, load=bad)

    err = _error(Arm())
    assert err.code == "bad-port"
    assert str(err).startswith("arm.shelf: ")
    assert '"down"' in err.message and '"-z"' in err.message


def test_a_hole_pattern_port_takes_no_load():
    class Plate(Part):
        def build(self):
            self.base = Box(40 * mm, 40 * mm, 5 * mm)
            self.holes = Holes(3 * mm, at=[(-10 * mm, 0 * mm), (10 * mm, 0 * mm)]).through(self.base.top)
            self.port("mount", self.holes, load="down")

    err = _error(Plate())
    assert err.code == "bad-port"
    assert str(err).startswith("plate.mount: ")
    assert "hole-pattern" in err.message


def test_datum_and_frame_ports_take_a_load():
    class Post(Part):
        def build(self):
            self.base = Box(10 * mm, 10 * mm, 30 * mm)
            self.top_plane = Datum.offset(self.base.top, 0 * mm)
            self.mouth = Datum.frame(at=(0 * mm, 0 * mm, 30 * mm), normal="+x")
            self.port("cap", self.top_plane, load="down")
            self.port("side", self.mouth, load=(1, 0, 0))

    post = Post()
    post.record()
    assert post.ports["cap"].load == (0.0, 0.0, -1.0)
    assert post.ports["side"].load == (1.0, 0.0, 0.0)


class Leg(Part):
    def build(self):
        self.base = Box(10 * mm, 10 * mm, 30 * mm)
        self.port("foot", self.base.bottom, load="up")


def test_a_forwarded_port_keeps_its_childs_load_unless_given():
    class Stool(Assembly):
        def build(self):
            self.leg = Leg()
            self.port("foot", self.leg.foot)
            self.port("foot2", self.leg.foot, load="-x")

    stool = Stool()
    stool.record()
    assert stool.ports["foot"].load == (0.0, 0.0, 1.0)
    assert stool.ports["foot2"].load == (-1.0, 0.0, 0.0)


def test_the_tree_records_the_load():
    class Stool(Assembly):
        def build(self):
            self.leg = Leg()
            self.port("foot", self.leg.foot)

    tree = part_tree(Stool().record())
    [port] = tree["ports"]
    assert port["load"] == [0.0, 0.0, 1.0]
    [leg] = tree["children"]
    assert leg["ports"][0]["load"] == [0.0, 0.0, 1.0]

    class Bare(Part):
        def build(self):
            self.base = Box(10 * mm, 10 * mm, 30 * mm)
            self.port("foot", self.base.bottom)

    assert part_tree(Bare().record())["ports"][0]["load"] is None


def test_inspect_shows_the_load(tmp_path, capsys):
    from aicad.cli import main

    (tmp_path / "project.toml").write_text('[project]\nprocess = "fdm"\n')
    (tmp_path / "parts").mkdir()
    (tmp_path / "parts" / "arm.py").write_text(
        "from aicad import Box, Part, mm\n\n\n"
        "class Arm(Part):\n"
        "    def build(self):\n"
        "        self.base = Box(40 * mm, 100 * mm, 5 * mm)\n"
        "        self.port('shelf', self.base.top, load='down')\n"
    )
    assert main(["inspect", "parts/arm.py", "shelf", "--root", str(tmp_path)], supervise=False) == 0
    first = capsys.readouterr().out.splitlines()[0]
    assert first.startswith("port arm.shelf -> arm.base.top") and "load -z (down)" in first
