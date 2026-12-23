"""Outlines solved from their relations (`aicad.core.constrain`): what they solve to, and what they refuse."""
import math

import pytest

from aicad import deg, mm
from aicad.core.constrain import Constrained
from aicad.core.graph import ModelError


def _lever(reach=70, drop=None, near=70):
    """Two eyes joined by a line that touches both above and a hollow arc that touches both below."""
    k = Constrained()
    o = k.point(0 * mm, 0 * mm, "o", fixed=True)
    c = k.point(near * mm, 3 * mm, "c")
    a, b = k.point(8 * mm, 29 * mm, "a"), k.point(8 * mm, -29 * mm, "b")
    d, e = k.point((near + 3) * mm, 14 * mm, "d"), k.point((near - 3) * mm, -9 * mm, "e")
    q = k.point(45 * mm, -60 * mm, "q")
    big, belly = k.arc(a, b, o, key="big"), k.arc(b, e, q, key="belly", ccw=False)
    small, top = k.arc(e, d, c, key="small"), k.line(d, a, key="top")
    for name, relate in {
        "big": lambda: k.radius(big, 30 * mm), "small": lambda: k.radius(small, 12 * mm),
        "belly": lambda: k.radius(belly, 55 * mm), "reach": lambda: k.distance(o, c, reach * mm),
        "rise": lambda: k.up(o, c, 5 * mm), "t1": lambda: k.tangent(top, big), "t2": lambda: k.tangent(top, small),
        "t3": lambda: k.tangent(belly, big), "t4": lambda: k.tangent(belly, small),
    }.items():
        if name != drop:
            relate()
    return k, {"o": o, "c": c, "q": q, "a": a, "d": d, "top": top}


def _uv(k, p):
    return tuple(x / mm for x in k.at(p))


@pytest.mark.parametrize("reach", [50, 70, 95])
def test_every_relation_holds_whatever_the_guess(reach):
    k, at = _lever(reach)
    c, q, a, d = (_uv(k, at[n]) for n in "cqad")
    assert c == pytest.approx((math.sqrt(reach ** 2 - 25), 5))
    assert math.hypot(*q) == pytest.approx(55 + 30)  # the hollow arc touches both eyes from outside
    assert math.dist(q, c) == pytest.approx(55 + 12)
    assert math.hypot(*a) == pytest.approx(30)
    along = (a[0] - d[0], a[1] - d[1])
    assert along[0] * a[0] + along[1] * a[1] == pytest.approx(0, abs=1e-6)  # square to the radius where they touch
    other, there = _lever(reach, near=66)
    assert _uv(other, there["q"]) == pytest.approx(q)


def test_the_sketch_is_an_ordinary_one_with_the_segments_names():
    assert set(_lever()[0].close().keys) == {"big", "belly", "small", "top"}


def test_what_can_still_move_is_named():
    with pytest.raises(ModelError, match="1 more relation is needed.*b .*e ") as err:
        _lever(drop="t4")[0].close()
    assert err.value.code == "sketch-free"


def test_the_relations_that_cannot_all_hold_are_named():
    k, at = _lever()
    k.distance(at["o"], at["c"], 90 * mm)
    with pytest.raises(ModelError, match=r"^[^;]*o to c = 70; o to c = 90$") as err:
        k.close()
    assert err.value.code == "sketch-conflict"


def test_a_relation_said_twice_is_no_mistake():
    k, at = _lever()
    before = _uv(k, at["c"])
    k.up(at["o"], at["c"], 5 * mm)
    assert _uv(k, at["c"]) == pytest.approx(before)


def test_an_outline_is_drawn_in_order():
    k = Constrained()
    p = [k.point(u * mm, v * mm) for u, v in ((0, 0), (10, 0), (0, 10))]
    k.line(p[0], p[1], "low"), k.line(p[2], p[1], "slope")
    with pytest.raises(ModelError, match="low ends at p1 but slope starts at p2"):
        k.close()


def test_an_angle_turns_the_way_drawn():
    k = Constrained()
    o, e = k.point(0 * mm, 0 * mm, fixed=True), k.point(40 * mm, 0 * mm, fixed=True)
    t = k.point(20 * mm, 20 * mm)
    low, up, down = k.line(o, e, "low"), k.line(e, t, "up"), k.line(t, o, "down")
    k.angle(low, up, 120 * deg)
    k.angle(up, down, 120 * deg)
    assert _uv(k, t) == pytest.approx((20, 20 * math.sqrt(3)))
