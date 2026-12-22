"""`mech.Linkage.synthesise` (mechanisms round two): four-bars designed through two or three positions, function and
motion generation, each found one rebuilt as a `mech.Linkage` and checked to reach its positions; the ranking, the
drops and the refusals."""
import math

import pytest

from aicad import deg
from aicad.kits import mech
from aicad.kits.mech import LinkageError
from tests.mech.test_linkage import A, B, C, D, Block, four_bar


def rebuild(f, lo: float, hi: float):
    """A found four-bar as a `mech.Linkage`: ground, input (a0 to a1), coupler (a1 to b1), output (b1 to b0)."""
    g, i, c, o = Block(), Block(), Block(), Block()
    lk = mech.Linkage(g, [mech.LinkPin("a", g, f.a0, i, f.a0), mech.LinkPin("c", i, f.a1, c, f.a1),
                          mech.LinkPin("d", c, f.b1, o, f.b1), mech.LinkPin("b", o, f.b0, g, f.b0)],
                      drive="a", range=(lo * deg, hi * deg))
    return lk, (g, i, c, o)


def _turns(lk, links, inputs):
    """The test four-bar's output turns at `inputs` (deg)."""
    return [lk.pose(links[3], a)[2] for a in inputs]


@pytest.mark.parametrize("inputs", [(0.0, 30.0), (-15.0, 5.0, 35.0)])
def test_function_generation_reaches_each_position(inputs):
    lk, links = four_bar()
    outs = _turns(lk, links, inputs)
    # the turns from the first position (the found linkage is drawn there)
    pairs = [(a * deg, o * deg) for a, o in zip(inputs, outs)]
    first = lk.solve(inputs[0])
    b1 = lk.point(links[3], D, inputs[0])
    found = mech.Linkage.synthesise(turns=pairs, input=A, output=B, pin=((b1[0] - 30, b1[1] - 30), (b1[0] + 30, b1[1] + 30)),
                                    centre=((-60, -60), (120, 160)))
    assert len(found) >= 1 and found.tried > 0
    assert [f.transmission for f in found] == sorted((f.transmission for f in found), reverse=True)
    span = inputs[-1] - inputs[0]
    for f in found:
        built, (g, i, c, o) = rebuild(f, min(0.0, span), max(0.0, span))
        for a, out in zip(inputs, outs):
            got = built.pose(o, a - inputs[0])[2]
            assert got == pytest.approx(out - outs[0], abs=0.1), (f.text(), a)
        check = mech.transmission_ok(built, "d", between=("c", "b"))
        assert check.measured.value == pytest.approx(f.transmission, abs=1.0), f.text()
    assert first is not None


def test_motion_generation_puts_the_coupler_at_each_pose():
    lk, links = four_bar()
    coupler = links[2]
    inputs = (-15.0, 5.0, 35.0)
    poses = [lk.pose(coupler, a) for a in inputs]
    # the coupler's frame is at the origin, unturned, at drive 0: its pose at the first position is where it is drawn
    u0, v0, t0 = poses[0]

    def drawn(p):  # a point of the coupler's own frame where it stands at the first position
        c, s = math.cos(math.radians(t0)), math.sin(math.radians(t0))
        return (u0 + c * p[0] - s * p[1], v0 + s * p[0] + c * p[1])

    found = mech.Linkage.synthesise(poses=[(u * 1.0, v * 1.0, t * deg) for u, v, t in poses],
                                    pins=(((C[0] - 25, C[1] - 25), (C[0] + 25, C[1] + 25)),
                                          ((D[0] - 25, D[1] - 25), (D[0] + 25, D[1] + 25))),
                                    centres=(((-80, -80), (80, 80)), ((120, -80), (280, 80))))
    assert len(found) >= 1
    for f in found[:3]:
        span = f.turns[-1] - f.turns[0]
        built, (g, i, c, o) = rebuild(f, min(0.0, span), max(0.0, span))
        for k, pose in enumerate(poses):
            # the coupler's pins a1 and b1 (drawn at the first pose) stand where the target pose puts them
            for p in (f.a1, f.b1):
                local = _unturn(p, poses[0])
                want = _turn(local, pose)
                got = built.point(c, p, f.turns[k] - f.turns[0])
                assert math.dist(got, want) < 0.1, (f.text(), k)
    assert drawn((0, 0)) == pytest.approx((u0, v0))


def _unturn(p, pose):
    u, v, t = pose
    c, s = math.cos(math.radians(-t)), math.sin(math.radians(-t))
    x, y = p[0] - u, p[1] - v
    return (c * x - s * y, s * x + c * y)


def _turn(p, pose):
    u, v, t = pose
    c, s = math.cos(math.radians(t)), math.sin(math.radians(t))
    return (u + c * p[0] - s * p[1], v + s * p[0] + c * p[1])


def test_an_avoid_drops_what_comes_too_close():
    lk, links = four_bar()
    outs = _turns(lk, links, (0.0, 30.0))
    pairs = [(0 * deg, 0 * deg), (30 * deg, (outs[1] - outs[0]) * deg)]
    kw = dict(turns=pairs, input=A, output=B, pin=((160, 80), (220, 140)), centre=((-60, -60), (120, 160)))
    free = mech.Linkage.synthesise(**kw)
    near = free.best.clearance
    assert near is None
    wall = mech.Avoid("ground", (100, -100), (100, 300), 15, of="pins")
    held = mech.Linkage.synthesise(avoid=[wall], **kw)
    assert held.dropped["too close"] > 0
    assert all(f.clearance >= 15 for f in held)
    with pytest.raises(LinkageError, match="no four-bar reaches every position"):
        mech.Linkage.synthesise(avoid=[mech.Avoid("ground", (100, -100), (100, 300), 400, of="pins")], **kw)


def test_least_refuses_a_poor_best():
    lk, links = four_bar()
    outs = _turns(lk, links, (0.0, 30.0))
    with pytest.raises(LinkageError, match="under least=89deg"):
        mech.Linkage.synthesise(turns=[(0, 0), (30, outs[1] - outs[0])], input=A, output=B,
                                pin=((160, 80), (220, 140)), centre=((-60, -60), (120, 160)), least=89 * deg)


def test_along_searches_a_line_of_places():
    lk, links = four_bar()
    outs = _turns(lk, links, (0.0, 30.0))
    found = mech.Linkage.synthesise(turns=[(0, 0), (30, outs[1] - outs[0])], input=A, output=B,
                                    pin=mech.Along((150, 110), (230, 110)), centre=((-60, -60), (120, 160)))
    assert all(f.b1[1] == pytest.approx(110) for f in found)


@pytest.mark.parametrize("kw, message", [
    (dict(), "takes turns="),
    (dict(turns=[(0, 0)], input=A, output=B, pin=((0, 0), (1, 1))), "two or three"),
    (dict(turns=[(0, 0), (30, 10)], input=A, output=B, pin=((0, 0), (1, 1))), "needs centre="),
    (dict(turns=[(0, 0), (30, 10), (20, 15)], input=A, output=B, pin=((0, 0), (1, 1))), "run one way"),
    (dict(turns=[(0, 0), (30, 10)], poses=[(0, 0, 0), (1, 1, 1)]), "not both"),
    (dict(poses=[(0, 0, 0), (1, 1, 1)], pins=(((0, 0), (1, 1)), ((2, 2), (3, 3)))), "needs centres="),
    (dict(turns=[(0, 0), (30, 10)], input=A, output=B, pin=((0, 0), (1, 1)), centre=((0, 0), (1, 1)), grid=1),
     "grid is a whole number"),
])
def test_the_refusals(kw, message):
    with pytest.raises(LinkageError, match=message) as err:
        mech.Linkage.synthesise(**kw)
    assert err.value.code == "bad-linkage"


def test_grashof_classes():
    from aicad.kits.mech.synthesis import grashof

    assert grashof((200, 50, 180, 160)).startswith("Grashof crank-rocker")
    assert grashof((50, 200, 180, 160)).startswith("Grashof double crank")
    assert grashof((200, 150, 180, 160)).startswith("non-Grashof")
    assert grashof((100, 100, 100, 100)).startswith("change point")


def test_an_obstacle_on_the_coupler_is_in_the_couplers_own_frame():
    """Motion generation reads a coupler obstacle as it reads `pins=`: one on the pins' own line leaves nothing, one
    80mm off it leaves what no obstacle does, wherever the first pose stands (#211)."""
    ask = {"poses": [(100.0, 50.0, 0.0), (140.0, 80.0, 30.0)], "grid": 9,
           "pins": (((0.0, 0.0), (10.0, 0.0)), ((40.0, 0.0), (50.0, 0.0))),
           "centres": (((80.0, -40.0), (200.0, 120.0)), ((100.0, -40.0), (220.0, 120.0)))}
    with pytest.raises(LinkageError, match="too close"):
        mech.synthesise(**ask, avoid=[mech.Avoid("coupler", (20.0, 0.0), (30.0, 0.0), 10.0, of="coupler")])
    far = mech.synthesise(**ask, avoid=[mech.Avoid("coupler", (20.0, 80.0), (30.0, 80.0), 10.0, of="coupler")])
    assert far.best.clearance == pytest.approx(80.0, abs=0.01)
