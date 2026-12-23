"""`mech.Linkage` (the folding chair): a planar linkage's solve, its refusals, its motion as `Planar` moves, its sweep
by `turns`, and `mech.stands_ok`' statics of one pose."""
import math
import re

import pytest

from aicad import Angle, Assembly, Box, Length, N, Part, SignedLength, build, deg, mm
from aicad.kits import mech
from aicad.kits.mech import LinkageError
from tests.helpers import swept_in_full

build = swept_in_full(build)  # check levels: these tests mean the certified sweep

A, B, C, D = (0.0, 0.0), (200.0, 0.0), (40.0, 80.0), (190.0, 110.0)


class Block(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)


def four_bar(**kw):
    """A crank-rocker on unowned links: ground, crank (a to c), coupler (c to d), rocker (d to b)."""
    g, crank, coupler, rocker = Block(), Block(), Block(), Block()
    pins = [mech.LinkPin("a", g, A, crank, A), mech.LinkPin("c", crank, C, coupler, C),
            mech.LinkPin("d", coupler, D, rocker, D), mech.LinkPin("b", rocker, B, g, B)]
    kw.setdefault("range", (-20 * deg, 40 * deg))
    return mech.Linkage(g, pins, drive="a", **kw), (g, crank, coupler, rocker)


def _rot(axis, deg_, p):
    """`p` turned `deg_` about unit `axis` through the origin (Rodrigues)."""
    t = math.radians(deg_)
    k = axis
    dot = sum(a * b for a, b in zip(k, p))
    cross = (k[1] * p[2] - k[2] * p[1], k[2] * p[0] - k[0] * p[2], k[0] * p[1] - k[1] * p[0])
    return tuple(p[i] * math.cos(t) + cross[i] * math.sin(t) + k[i] * dot * (1 - math.cos(t)) for i in range(3))


def test_the_pins_stay_closed_and_the_drive_turns_the_crank():
    lk, (g, crank, coupler, rocker) = four_bar()
    for angle in (-20, -7.5, 0, 13, 40):
        for pin in lk.pins:
            assert math.dist(lk.point(pin.a, pin.pa, angle), lk.point(pin.b, pin.pb, angle)) < 1e-6
        assert lk.pose(crank, angle)[2] == pytest.approx(angle, abs=1e-6)
        assert lk.pose(g, angle) == (0.0, 0.0, 0.0)


def test_it_keeps_to_the_branch_it_is_built_on():
    lk, (_, _, coupler, rocker) = four_bar()
    d0 = lk.point(rocker, D, 0)
    # the open branch: d stays on the side of line b-c it starts on, at every angle and back again
    for angle in (40, -20, 0):
        c = lk.point(coupler, C, angle)
        d = lk.point(rocker, D, angle)
        side = (c[0] - B[0]) * (d[1] - B[1]) - (c[1] - B[1]) * (d[0] - B[0])
        assert side < 0
    assert math.dist(lk.point(rocker, D, 0), d0) < 1e-9


def test_planar_moves_a_link_from_its_build_pose_to_its_pose():
    lk, links = four_bar(normal="-y", origin=(10, 20, 30), at=12 * deg)
    for link in links[1:]:
        for angle in (-20, 3, 40):
            m = lk.planar(link, angle)
            p = (25.0, -40.0)
            built = lk.world(*lk.point(link, p, 12))
            rel = tuple(b - o for b, o in zip(built, m.origin))
            moved = tuple(o + r + s for o, r, s in zip(m.origin, _rot(m.normal, m.turn, rel), m.shift))
            want = lk.world(*lk.point(link, p, angle))
            assert math.dist(moved, want) < 1e-6, (link, angle)


def test_rates_bound_how_fast_a_point_moves():
    lk, (_, crank, coupler, rocker) = four_bar()
    rates = lk.rates()
    n = 400
    for link in (crank, coupler, rocker):
        w, s = rates[id(link)]
        p = (60.0, 30.0)
        reach = math.hypot(*lk.point(link, p, lk.at))
        for k in range(n):
            a0, a1 = -20 + 60 * k / n, -20 + 60 * (k + 1) / n
            step = math.dist(lk.point(link, p, a0), lk.point(link, p, a1))
            assert step * n <= (s + w * (reach + 300)) + 1e-6


@pytest.mark.parametrize("change, message", [
    (dict(pins=3), "degrees of freedom"),
    (dict(range=(5 * deg, 40 * deg)), "leaves out 0"),
    (dict(range=(-20 * deg, 120 * deg)), "do not close .* at 63.3deg"),
    (dict(apart=True), "lie 15mm apart"),
    (dict(drive="z"), "drive names one of its pins"),
])
def test_it_refuses_a_linkage_it_cannot_drive(change, message):
    g, crank, coupler, rocker = Block(), Block(), Block(), Block()
    d = (D[0], D[1] + 15) if change.get("apart") else D
    pins = [mech.LinkPin("a", g, A, crank, A), mech.LinkPin("c", crank, C, coupler, C),
            mech.LinkPin("d", coupler, d, rocker, D), mech.LinkPin("b", rocker, B, g, B)][:change.get("pins", 4)]
    with pytest.raises(LinkageError, match=message) as err:
        lk = mech.Linkage(g, pins, drive=change.get("drive", "a"), range=change.get("range", (-20 * deg, 40 * deg)))
        lk.solve(lk.hi)  # a lock past the build pose is found when the range is followed there
    assert err.value.code == "bad-linkage"


def test_a_pin_joins_two_links():
    g = Block()
    with pytest.raises(LinkageError, match="to itself"):
        mech.LinkPin("a", g, A, g, A)


# --- a built four-bar: placed, swept, animated ----------------------------------------------------------------


class Link(Part):
    """A flat bar from (x0, y0) to (x1, y1) of its own x and y, 5mm thick from `z0` up its own z."""

    x0: Length = 0 * mm
    y0: Length = 0 * mm
    x1: SignedLength = 100 * mm
    y1: Length = 0 * mm
    z0: Length = 0 * mm

    def build(self):
        dx, dy = (self.x1 - self.x0).value, (self.y1 - self.y0).value
        cx, cy = (self.x0 + self.x1) / 2, (self.y0 + self.y1) / 2
        self.bar = Box((math.hypot(dx, dy) + 20) * mm, 12 * mm, 5 * mm).at(
            cx, cy, self.z0, turn=math.degrees(math.atan2(dy, dx)) * deg)


def link(a, b, z0):
    return Link(x0=a[0] * mm, y0=a[1] * mm, x1=b[0] * mm, y1=b[1] * mm, z0=z0 * mm)


class FourBar(Assembly):
    crank: Angle = 0 * deg
    post = False

    def build(self):
        self.ground = link(A, B, 0)
        self.input = link(A, C, 6)
        self.coupler = link(C, D, 12)
        self.output = link(B, D, 6)
        if self.post:  # the crank turns into it at 21.4deg
            self.block = link((-40, 72), (-10, 72), 4)
        self.lk = mech.Linkage(self.ground, [
            mech.LinkPin("a", self.ground, A, self.input, A), mech.LinkPin("c", self.input, C, self.coupler, C),
            mech.LinkPin("d", self.coupler, D, self.output, D), mech.LinkPin("b", self.output, B, self.ground, B)],
            drive="a", range=(-20 * deg, 40 * deg), at=self.crank, name="crank")
        self.lk.place()
        self.port("crank_motion", self.lk)

    def checks(self):
        yield mech.turns_ok(self, self.lk)


class Posted(FourBar):
    post = True


def test_turns_sweeps_the_links_through_the_range():
    result = build(FourBar())
    sweep = next(c for c in result.checks if c.name == "turns(crank)")
    assert sweep.passed, sweep.message
    assert "crank at -20deg to crank at 40deg" in sweep.message
    # the chair's review: the layers proved apart along the normal are counted under their own reason
    assert re.search(r"; \d+ pairs side by side along \+z, which nothing here moves along, proved apart at once",
                     sweep.message), sweep.message


def test_turns_finds_the_crank_hitting_a_post():
    result = build(Posted())
    sweep = next(c for c in result.checks if c.name == "turns(crank)")
    assert not sweep.passed
    assert "input" in sweep.message and "block" in sweep.message, sweep.message


def test_a_built_pose_is_where_the_solve_puts_it():
    from aicad.kernel.measure_expr import measure

    result = build(FourBar(crank=25 * deg))
    lk = result.built.part.lk
    # the coupler's bar is centred on c-d's middle in its own frame: built at 25deg, it stands where the solve says
    want = lk.point(result.built.part.coupler, ((C[0] + D[0]) / 2, (C[1] + D[1]) / 2), 25)
    got = measure(result, "four_bar.coupler.bbox")["location"]
    assert got == pytest.approx([want[0], want[1], 14.5], abs=1e-6)


def test_animate_writes_a_looping_gif(tmp_path):
    from PIL import Image

    from aicad.kernel.animate import animate

    result = build(FourBar())
    (out,) = animate(result, "crank_motion", views=("top",), size=(200, 150), frames=5)
    path = tmp_path / "a.gif"
    path.write_bytes(out.gif)
    im = Image.open(path)
    assert im.n_frames == out.frames == 8  # 5 out, 3 back
    assert out.motions == (("crank_motion", -20.0, 40.0, "deg"),)
    assert out.png.startswith(b"\x89PNG")


def test_animate_refuses_what_is_not_a_motion():
    from aicad.errors import AicadError
    from aicad.kernel.animate import animate

    result = build(FourBar())
    with pytest.raises(AicadError, match="no motion port 'nope'; it has crank_motion"):
        animate(result, "nope")
    with pytest.raises(AicadError, match="frames is a whole number"):
        animate(result, "crank_motion", frames=1)


# --- stands -------------------------------------------------------------------------------------------------

# the folding chair's linkage, on unowned links: front frame (ground), rear legs, seat, struts
CA, CB, CC, CD = (235.7, 245.7), (118.9, 460.8), (304.5, 273.6), (172.4, 446.4)


def chair():
    f, r, s, k = Block(), Block(), Block(), Block()
    lk = mech.Linkage(f, [mech.LinkPin("a", f, CA, r, CA, d=8 * mm), mech.LinkPin("b", f, CB, s, CB, d=8 * mm),
                          mech.LinkPin("c", r, CC, k, CC, d=8 * mm), mech.LinkPin("d", k, CD, s, CD, d=8 * mm)],
                      drive="a", range=(0 * deg, 86 * deg), normal="-y", name="fold")
    return lk, (f, r, s, k)


def _by(checks):
    return {c.name.split(": ", 1)[1]: c for c in checks}


def test_a_stop_holds_the_open_chair_and_bears_the_load():
    lk, (f, r, s, k) = chair()
    got = _by(mech.stands_ok(lk, loads=[mech.Push(s, (280, 446), (0 * N, -1300 * N))],
                          feet=[(f, (430, 0)), (r, (-40, 0))], stops=[mech.Stop(r, (420, 418), s, (0, 1))],
                          weight=False))
    assert all(c.ok for c in got.values()), {n: c.fix for n, c in got.items()}
    stop = next(c for n, c in got.items() if n.startswith("stop"))
    assert stop.note == "bears 615N a side"  # 1.23kN shared by the two stop pads


def test_without_the_stop_the_floor_must_grip():
    lk, (f, r, s, k) = chair()
    got = _by(mech.stands_ok(lk, loads=[mech.Push(s, (280, 446), (0 * N, -1300 * N))],
                          feet=[(f, (430, 0)), (r, (-40, 0))], weight=False))
    assert got["held"].ok and not got["grip"].ok, got["grip"].fix
    assert float(got["grip"].measured) > 0.3
    blocked = _by(mech.stands_ok(lk, loads=[mech.Push(s, (280, 446), (0 * N, -1300 * N))],
                              feet=[(f, (430, 0)), (r, (-40, 0))], friction=None, weight=False))
    assert blocked["grip"].ok and "the feet blocked" in blocked["grip"].note


def test_the_grip_is_shared_by_push():
    lk, (f, r, s, k) = chair()
    stop = [mech.Stop(r, (420, 418), s, (0, 1))]
    got = _by(mech.stands_ok(lk, loads=[mech.Push(s, (280, 446), (0 * N, -1300 * N)),
                                     mech.Push(f, (30, 760), (-300 * N, 0 * N))],
                          feet=[(f, (430, 0)), (r, (-40, 0))], stops=stop, friction=1.0, weight=False))
    # 300N along the floor on 1300N of push: each foot needs about the same ratio when they share it by push
    assert float(got["grip"].measured) == pytest.approx(300 / 1300, rel=0.05)


def test_a_butted_members_section_is_its_thinnest_wall():
    """Review: a frame member read a butted tube's `wall` (its butts'); its section is the middle's, thinnest,
    conservative for its stress and its pin's bearing."""
    from aicad.kits import weld
    from aicad.kits.mech.stands import members_of

    class Frame(Assembly):
        def build(self):
            self.plain = weld.tube((0 * mm, 0 * mm, 0 * mm), (400 * mm, 0 * mm, 0 * mm), od=25.4 * mm, wall=1.2 * mm)
            self.butted = weld.tube((0 * mm, 50 * mm, 0 * mm), (400 * mm, 50 * mm, 0 * mm), od=25.4 * mm,
                                    wall=1.2 * mm, butt=weld.Butt(0.7 * mm, length=(80 * mm, 60 * mm)))

    r = build(Frame())
    [plain] = members_of(r.built.children["plain"].part)
    [butted] = members_of(r.built.children["butted"].part)
    assert plain.wall == 1.2 and butted.wall == 0.7
    assert butted.area == pytest.approx(math.pi * (25.4 ** 2 - 24.0 ** 2) / 4)


def test_a_stop_that_would_pull_fails():
    lk, (f, r, s, k) = chair()
    got = _by(mech.stands_ok(lk, loads=[mech.Push(s, (280, 446), (0 * N, 1300 * N))],  # lifting the seat
                          feet=[(f, (430, 0)), (r, (-40, 0))], stops=[mech.Stop(r, (420, 418), s, (0, 1))],
                          weight=False))
    stop = next(c for n, c in got.items() if n.startswith("stop"))
    assert not stop.ok


@pytest.mark.parametrize("kw, message", [
    (dict(friction=-1), "friction is the floor's grip"),
    (dict(loads=[]), "loads is a list"),
    (dict(material="unobtainium"), "material"),
])
def test_stands_refuses_bad_arguments(kw, message):
    lk, (f, r, s, k) = chair()
    args = dict(loads=[mech.Push(s, (280, 446), (0 * N, -1300 * N))], feet=[(f, (430, 0)), (r, (-40, 0))],
                weight=False)
    args.update(kw)
    with pytest.raises(Exception, match=message):
        mech.stands_ok(lk, **args)


TOY = '''import math
from aicad import Angle, Assembly, Box, Length, Part, SignedLength, deg, mm
from aicad.kits import mech


class Bar(Part):
    x0: Length = 0 * mm
    y0: Length = 0 * mm
    x1: SignedLength = 100 * mm
    y1: Length = 0 * mm
    z0: Length = 0 * mm

    def build(self):
        dx, dy = (self.x1 - self.x0).value, (self.y1 - self.y0).value
        self.bar = Box((math.hypot(dx, dy) + 20) * mm, 12 * mm, 5 * mm).at(
            (self.x0 + self.x1) / 2, (self.y0 + self.y1) / 2, self.z0, turn=math.degrees(math.atan2(dy, dx)) * deg)


def bar(a, b, z0):
    return Bar(x0=a[0] * mm, y0=a[1] * mm, x1=b[0] * mm, y1=b[1] * mm, z0=z0 * mm)


A, B, C, D = (0, 0), (200, 0), (40, 80), (190, 110)


class Crank(Assembly):
    crank: Angle = 0 * deg

    def build(self):
        self.ground, self.input = bar(A, B, 0), bar(A, C, 6)
        self.coupler, self.output = bar(C, D, 12), bar(B, D, 6)
        lk = mech.Linkage(self.ground, [
            mech.LinkPin("a", self.ground, A, self.input, A), mech.LinkPin("c", self.input, C, self.coupler, C),
            mech.LinkPin("d", self.coupler, D, self.output, D), mech.LinkPin("b", self.output, B, self.ground, B)],
            drive="a", range=(-10 * deg, 20 * deg), at=self.crank, name="crank")
        lk.place()
        self.port("swing", lk)


__main_part__ = Crank
'''


def test_render_animate_writes_a_gif_a_view(tmp_path, monkeypatch, capsys):
    from aicad.cli import main

    root = tmp_path / "toy"
    (root / "parts").mkdir(parents=True)
    (root / "project.toml").write_text('[project]\nprocess = "none"\n')
    (root / "parts" / "crank.py").write_text(TOY)
    monkeypatch.chdir(root)
    code = main(["render", "parts/crank.py", "--animate", "swing", "--frames", "3", "--views", "top,iso",
                 "--size", "160x120"])
    out = capsys.readouterr().out
    assert code == 0, out
    gif = root / "out" / "crank-animate-top.gif"
    assert out.splitlines()[0] == f"top  160x120  4 frames (swing -10 to 20deg)  {gif}"
    assert gif.read_bytes().startswith(b"GIF89a") and (root / "out" / "crank-animate-iso.gif").exists()
    assert main(["render", "parts/crank.py", "--animate", "swing", "--labels"]) == 1
    assert "animate and labels don't combine" in capsys.readouterr().out


@pytest.mark.parametrize("eps", [1e-6, 1e-8, 1e-9])
def test_the_closure_solve_does_not_square_its_conditioning(eps):
    """Läuchli's matrix: solved through aᵀa it is singular from eps 1e-8; by its QR it is √2 eps off a toggle
    and solves to [1.5, 0.5] (#211)."""
    from aicad.kits.mech.linkage import _solve

    x, near = _solve([[1.0, 1.0], [eps, 0.0], [0.0, eps]], [2.0, eps, 0.0])
    assert x == pytest.approx([1.5, 0.5], abs=1e-6) and near == pytest.approx(eps * math.sqrt(2), rel=1e-6)
    assert _solve([[1.0, 1.0], [2.0, 2.0]], [1.0, 2.0]) == (None, 0.0)
