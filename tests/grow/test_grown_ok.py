"""`grown_ok`'s reading (grown bodies spec §6, plan T5) on hand-made bodies: `aicad.kernel.grow.check.read` given a
layout and the body's sections, so each rule is seen alone: an orthotropic material's allowables along each member's
line, compression members' buckling, and signed contacts that only push."""
import math

import pytest
from shapely.geometry import LineString

from aicad import Part
from aicad.core.grow_types import Brief2D, GrownMember, Layout
from aicad.kernel.grow.check import read
from aicad.process import grow_rules_of
from aicad.profile import Profile

T = 20.0  # mm: the bodies' thickness
SPACE = (((-200.0, -200.0), (200.0, -200.0), (200.0, 200.0), (-200.0, 200.0)),)


def _bar(a, b, force, width):
    """A one-member layout from `a` to `b` carrying `force` (N, tension +), sized `width`; its brief fixed at `a`
    and loaded at `b` along the bar."""
    d = (b[0] - a[0], b[1] - a[1])
    h = math.hypot(*d)
    f = (force * d[0] / h, force * d[1] / h)
    member = GrownMember(a=a, b=b, force=force, forces=(force,), width=width)
    brief = Brief2D(space=SPACE, keep=(), avoid=(), cases=(((b, f),),), supports=((a, "uv"),), thickness=T)
    return Layout((member,), 0.0, 0.0, 0.0), brief


def _strip(a, b, width):
    """The section of a straight strip `width` wide from `a` to `b`."""
    return LineString([a, b]).buffer(width / 2, cap_style="flat")


def test_an_across_grain_member_is_held_to_the_across_grain_allowables():
    """Oak with its grain along u: a member across it in tension, sized for the across-grain strength (0.6MPa) and
    drawn at half that width, fails; the same strip along the grain passes (18MPa)."""
    oak = type("Oak", (Part,), {"process": "wood", "material": "oak", "grain": "x", "build": lambda self: None})()
    rules = grow_rules_of(oak, Profile(), (0, 0, 1))
    force = 200.0
    sized = force * 3 / (T * rules.at(90.0)[0])
    across, brief = _bar((0.0, 0.0), (0.0, 100.0), force, sized)
    reading = read(across, None, brief, rules, sections=[_strip((0.0, 0.0), (0.0, 100.0), sized / 2)])
    assert reading.least[0] == pytest.approx(1.5, rel=1e-3)
    along, brief = _bar((0.0, 0.0), (100.0, 0.0), force, sized)
    reading = read(along, None, brief, rules, sections=[_strip((0.0, 0.0), (100.0, 0.0), sized / 2)])
    assert reading.least[0] == pytest.approx(1.5 * 18.0 / 0.6, rel=1e-3)
