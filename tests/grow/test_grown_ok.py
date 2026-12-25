"""`grown_ok`'s reading (grown bodies spec §6, plan T5) on hand-made bodies: `aicad.kits.grown.kernel.check.read` given a
layout and the body's sections, so each rule is seen alone: an orthotropic material's allowables along each member's
line, compression members' buckling, and signed contacts that only push."""
import math

import pytest
from shapely.geometry import LineString

from aicad import Part
from aicad.kits.grown.grown_types import Brief2D, GrownMember, Layout
from aicad.kits.grown.kernel.check import read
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


def test_a_slender_strut_thinned_below_its_buckling_width_fails_in_buckling():
    """A 200mm steel strut in compression, 2kN: strength needs 1.2mm at a margin of 3, buckling (in the plane, Euler,
    pin-ended) 4.18mm. Drawn 3mm wide it is strong enough (7.5) but buckles at 1.11 of its load: it fails, the
    buckling's margin the lesser."""
    from aicad.core.grow_types import GrowRules

    rules = GrowRules(min_member=1.0, min_gap=1.0, inside_r=0.0, outside_r=0.0, tension=250.0, compression=250.0,
                      modulus=200_000.0)
    strut, brief = _bar((0.0, 0.0), (200.0, 0.0), -2000.0, 4.2)
    reading = read(strut, None, brief, rules, sections=[_strip((0.0, 0.0), (200.0, 0.0), 3.0)])
    r = reading.members[0]
    euler = math.pi ** 2 * 200_000.0 * (T * 3.0 ** 3 / 12) / 200.0 ** 2
    assert r.margins[0] == pytest.approx(euler / 2000.0, rel=1e-6) and r.buckles == (True,)
    assert reading.least[0] < 3 < 250.0 * 3.0 * T / 2000.0
    held, brief = _bar((0.0, 0.0), (200.0, 0.0), 2000.0, 4.2)  # the same strip in tension: strength alone
    assert read(held, None, brief, rules, sections=[_strip((0.0, 0.0), (200.0, 0.0), 3.0)]).least[0] == \
        pytest.approx(7.5, rel=1e-6)


@pytest.mark.parametrize("push, holds", [(1000.0, True), (-1000.0, False)])
def test_a_signed_contact_only_pushes(push, holds):
    """A bar held at its root by a contact that pushes it +u ("u+v": two-way along v): a load pushing it back onto the
    contact (-u) is held; one pulling it off (+u) is not, and the case fails, naming the contact."""
    from aicad.core.grow_types import GrowRules

    rules = GrowRules(min_member=1.0, min_gap=1.0, inside_r=0.0, outside_r=0.0, tension=250.0, compression=250.0,
                      modulus=200_000.0)
    bar, brief = _bar((0.0, 0.0), (100.0, 0.0), -push, 10.0)
    brief = Brief2D(space=SPACE, keep=(), avoid=(), cases=((((100.0, 0.0), (-push, 0.0)),),),
                    supports=(((0.0, 0.0), "u+v"),), thickness=T)
    reading = read(bar, None, brief, rules, sections=[_strip((0.0, 0.0), (100.0, 0.0), 10.0)])
    if holds:
        assert reading.unread == (None,) and reading.least[0] == pytest.approx(250.0 * 10.0 * T / 1000.0)
    else:
        assert reading.unread[0] is not None and "(0.0, 0.0) u+v" in reading.unread[0]
        assert reading.least == (0.0,)
