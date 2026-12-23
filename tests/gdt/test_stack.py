"""`gdt.stack_ok` on a built assembly: from relations and tolerances to a verdict."""
import math

import numpy as np
import pytest

from aicad import Assembly, Length, build, mm, relate
from aicad.cache import BuildCache
from aicad.kits import gdt
from tests.gdt.rigs import Base, Plug, Rig


class Height(Rig):
    limit: Length = 0.03 * mm

    def checks(self):
        yield gdt.stack_ok(self.base.b.top, self.plug.f.top, at_least=8 * mm - self.limit, at_most=8 * mm + self.limit)


class Offset(Rig):
    how = "worst"
    limit: Length = 0.06 * mm

    def checks(self):
        yield gdt.stack_ok(self.base.h, self.plug.f.side, at_most=self.limit, how=self.how)


def only(part, **more):
    got = build(part, level="medium", only=["gdt.stack_ok"], **more)
    check, = [c for c in got.checks if c.name.startswith("gdt.stack_ok")]
    return check


def test_a_height_within_its_limits_passes_and_outside_them_says_what_takes_it_up():
    assert only(Height()).status == "pass"
    failed = only(Height(limit=0.02 * mm))
    assert (failed.status, failed.code) == ("fail", "stack-up")
    assert "plug.f.top profile of a surface 0.05 to A" in failed.message


def test_worst_case_bounds_every_sampled_assembly():
    """A million sets of parts drawn from their zones, each plug pushed as far as its clearance lets it: none is worse
    than the worst case, and the worst of them comes near it."""
    draw, n = np.random.default_rng(1), 1_000_000

    def inside(d):  # a point in a circle of diameter d, near its edge as often as a worst case is
        r, a = d / 2 * np.sqrt(draw.uniform(0.5, 1, n)), draw.uniform(0, 2 * math.pi, n)
        return r * np.array([np.cos(a), np.sin(a)])

    bore, pin = draw.uniform(0.0, 0.021, n), draw.uniform(-0.020, -0.007, n)
    angle = draw.uniform(0, 2 * math.pi, n)
    play = (bore - pin) / 2 * np.array([np.cos(angle), np.sin(angle)])
    side = inside(0.04)  # the flange's round from the spigot's axis; the spigot and bore each square to a mated face
    worst = only(Offset()).measured.value
    sampled = np.linalg.norm(play + side, axis=0).max()
    assert sampled <= worst
    assert sampled >= 0.7 * worst


def test_likely_is_narrower_than_worst():
    class Likely(Offset):
        how = "likely"

    assert only(Likely()).measured.value < only(Offset()).measured.value


def test_a_part_on_no_relation_is_said():
    class Apart(Assembly):
        def build(self):
            self.base = Base()
            self.plug = Plug().at(0 * mm, 0 * mm, 20 * mm)

        def checks(self):
            yield gdt.stack_ok(self.base.b.top, self.plug.f.top, at_most=9 * mm)

    failed = only(Apart())
    assert failed.code == "stack-loose" and "no relation joins" in failed.message


def test_the_order_of_relations_decides_what_each_holds():
    """Seated on its flange the plug stands square to the plate; held by its spigot first, it leans with the bore."""
    class Turned(Height):
        def build(self):
            self.base = Base()
            self.plug = Plug().at(0 * mm, 0 * mm, 20 * mm)
            for ends, kind in (((self.plug.s, self.base.h), "press"), ((self.plug.f.bottom, self.base.b.top), "rests")):
                relate(*ends, kind)

    assert only(Turned()).measured.value > only(Height()).measured.value


def test_a_changed_tolerance_is_measured_again(tmp_path):
    """The verdict is kept in the check cache by what the parts declare, so a new tolerance is a new verdict."""
    def worst(**more):
        return only(Height(limit=1 * mm, **more), cache=BuildCache(tmp_path)).measured.value

    first = worst()
    assert worst() == first
    assert worst(band=0.09 * mm) == pytest.approx(first + 0.02)


@pytest.mark.parametrize("wrong", [
    lambda p: gdt.datum(p, "I", p.b.top),
    lambda p: gdt.datum(p, "A", p.b.bottom),  # A is the top already
    lambda p: gdt.position(p, p.h, 0.1 * mm, "D"),
    lambda p: gdt.position(p, p.h, 0 * mm, "A"),
    lambda p: gdt.perpendicular(p, p.h, 0.02 * mm, "A"),  # said already
    lambda p: gdt.runout(p, p.h, 0.02 * mm),
    lambda p: gdt.profile(p, p.b.left, 0.02 * mm, shift=0.01 * mm),
])
def test_a_tolerance_that_makes_no_sense_is_refused_at_its_line(wrong):
    class Bad(Base):
        def build(self):
            super().build()
            wrong(self)

    codes = [d.code for d in build(Bad()).diagnostics]
    assert "bad-tolerance" in codes
