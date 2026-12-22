"""`mech.LinkSlide` (the engine's slider-cranks): a prismatic joint in `mech.Linkage`. The piston's travel against the
closed form over two turns of the crank, centred and offset either side, its refusals, and the linkage with a slide
placed, swept by `turns`, posed for `reach(at=)`, animated, and refused by `stands`."""
import math

import pytest

from aicad import Angle, Assembly, Box, Length, N, Part, SignedLength, build, deg, mm
from aicad.kits import mech
from aicad.kits.mech import LinkageError


class Block(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)


def x_closed(r: float, l: float, e: float, theta: float) -> float:
    """The piston pin's distance along the bore from the crank's axis: the crank pin at (r cos, r sin), the bore the
    line v = e, the rod `l` long between them."""
    t = math.radians(theta)
    return r * math.cos(t) + math.sqrt(l * l - (r * math.sin(t) - e) ** 2)


def slider_crank(r=40.0, l=140.0, e=0.0, *, along=(1, 0), **kw):
    """Ground, crank (turning on the ground at the origin), rod (crank pin to piston pin), piston (sliding on the
    ground along u, `e` off the crank's axis), built at crank 0 with the rod along +u."""
    g, crank, rod, piston = Block(), Block(), Block(), Block()
    x0 = r + math.sqrt(l * l - e * e)
    pins = [mech.LinkPin("main", g, (0, 0), crank, (0, 0)),
            mech.LinkPin("big end", crank, (r, 0), rod, (0, 0)),
            mech.LinkPin("gudgeon", rod, (x0 - r, e), piston, (0, 0))]
    slides = [mech.LinkSlide("bore", piston, (0, 0), g, (0, e), along=along)]
    kw.setdefault("range", (0 * deg, 720 * deg))
    kw.setdefault("guess", {rod: (r, 0, 0 * deg), piston: (x0, e, 0 * deg)})
    return mech.Linkage(g, pins, slides=slides, drive="main", **kw), (g, crank, rod, piston)


@pytest.mark.parametrize("e", [0.0, 12.0, -12.0])
def test_the_piston_follows_the_closed_form_over_two_turns(e):
    r, l = 40.0, 140.0
    lk, (g, crank, rod, piston) = slider_crank(r, l, e)
    for k in range(0, 721, 3):
        assert lk.travel("bore", k) == pytest.approx(x_closed(r, l, e, k), abs=1e-6), k
        assert lk.pose(crank, k)[2] == pytest.approx(k, abs=1e-6)
        u, v, turn = lk.pose(piston, k)
        assert v == pytest.approx(e, abs=1e-6) and turn == pytest.approx(0.0, abs=1e-6)
        for pin in lk.pins:
            assert math.dist(lk.point(pin.a, pin.pa, k), lk.point(pin.b, pin.pb, k)) < 1e-6
    # top and bottom dead centre: no false toggle there, and the stroke is the closed form's
    assert lk.travel("bore", 360) == pytest.approx(x_closed(r, l, e, 0), abs=1e-6)
    assert lk.travel("bore", 540) == pytest.approx(x_closed(r, l, e, 180), abs=1e-6)


def test_a_range_either_side_of_zero_and_a_short_rod():
    # rod barely longer than crank plus offset: the rod leans to 66deg, still no toggle from the crank
    r, l, e = 50.0, 60.0, 5.0
    lk, _ = slider_crank(r, l, e, range=(-360 * deg, 360 * deg), at=-90 * deg)
    for k in range(-360, 361, 5):
        assert lk.travel("bore", k) == pytest.approx(x_closed(r, l, e, k), abs=1e-6), k


def test_a_slide_along_a_turned_line_in_its_links_frame():
    # the bore along the ground's own (0, 1), the crank built pointing along it: x along the bore as before
    g, crank, rod, piston = Block(), Block(), Block(), Block()
    r, l = 30.0, 100.0
    pins = [mech.LinkPin("main", g, (0, 0), crank, (0, 0)),
            mech.LinkPin("big end", crank, (0, r), rod, (0, 0)),
            mech.LinkPin("gudgeon", rod, (0, l), piston, (0, 0))]
    lk = mech.Linkage(g, pins, slides=[mech.LinkSlide("bore", piston, (0, 0), g, (0, 0), along=(0, 3))],
                      drive="main", range=(0 * deg, 360 * deg),
                      guess={rod: (0, r, 0 * deg), piston: (0, r + l, 0 * deg)})
    for k in range(0, 361, 10):
        assert lk.travel("bore", k) == pytest.approx(x_closed(r, l, 0, k), abs=1e-6)
        assert lk.pose(piston, k)[0] == pytest.approx(0.0, abs=1e-6)


def test_a_rod_too_short_for_its_offset_does_not_close():
    # offset 30 with r 40: the crank pin reaches 70 off the bore at 90deg, the rod only 60
    with pytest.raises(LinkageError, match="do not close .* at") as err:
        lk, _ = slider_crank(40.0, 60.0, -30.0, range=(0 * deg, 360 * deg))
        lk.solve(360)
    assert err.value.code == "bad-linkage"


@pytest.mark.parametrize("case, message", [
    ("dof", "4 links, 3 pins and 2 slides move with -1 degrees of freedom"),
    ("no slide", "4 links, 3 pins move with 3 degrees of freedom"),
    ("off line", "slide bore's point on .* lies 7mm off its line"),
    ("drive", "Linkage range is 0deg, but linkage is driven by slide bore.s displacement along its line"),
    ("twice", "two joints .* are named 'main'"),
    ("slides", "slides is a list of mech.LinkSlide"),
])
def test_it_refuses_a_slider_crank_it_cannot_drive(case, message):
    g, crank, rod, piston = Block(), Block(), Block(), Block()
    pins = [mech.LinkPin("main", g, (0, 0), crank, (0, 0)), mech.LinkPin("big end", crank, (40, 0), rod, (0, 0)),
            mech.LinkPin("gudgeon", rod, (140, 0), piston, (0, 0))]
    bore = mech.LinkSlide("main" if case == "twice" else "bore", piston, (0, 0), g, (0, 7 if case == "off line" else 0),
                          along=(1, 0))
    slides = {"dof": [bore, mech.LinkSlide("x", piston, (0, 0), g, (0, 0), along=(1, 0))], "no slide": [],
              "slides": [pins[0]]}.get(case, [bore])
    with pytest.raises(LinkageError, match=message) as err:
        mech.Linkage(g, pins, slides=slides, drive="bore" if case == "drive" else "main", range=(0 * deg, 360 * deg),
                     guess={rod: (40, 0, 0 * deg), piston: (180, 0, 0 * deg)})
    assert err.value.code == "bad-linkage"


@pytest.mark.parametrize("kw, message", [
    (dict(same=True), "joins .* to itself: a slide joins two links"),
    (dict(along=(0, 0)), "along has no direction"),
    (dict(along=(1, 0, 0)), "along is a direction \\(u, v\\)"),
    (dict(along="x"), "along is a direction \\(u, v\\)"),
    (dict(along=(1, math.nan)), "along is a direction \\(u, v\\)"),
    (dict(guides=[(1, 2, 3)]), "guides are pairs"),
    (dict(name=""), "Slide name is a name"),
])
def test_a_slide_refuses_what_is_no_slide(kw, message):
    g, piston = Block(), Block()
    with pytest.raises(LinkageError, match=message):
        mech.LinkSlide(kw.get("name", "bore"), piston, (0, 0), piston if kw.get("same") else g, (0, 0),
                       along=kw.get("along", (1, 0)), guides=kw.get("guides", ()))


def test_stands_refuses_a_linkage_with_slides():
    lk, (g, crank, rod, piston) = slider_crank()
    with pytest.raises(LinkageError, match="bore\\) are not modelled yet"):
        mech.stands_ok(lk, loads=[mech.Push(piston, (0, 0), (-100 * N, 0 * N))], feet=[(g, (0, 0))])


# --- a built slider-crank: placed, swept, posed, animated --------------------------------------------------------

R, L = 40.0, 140.0


class Bar(Part):
    """A flat bar from (0, 0) along its own x `length`, 5mm thick from `z0` up its own z."""

    length: Length = 100 * mm
    z0: Length = 0 * mm

    def build(self):
        self.bar = Box(self.length + 20 * mm, 12 * mm, 5 * mm).at(self.length / 2, 0 * mm, self.z0)


class Piston(Part):
    z0: SignedLength = 12 * mm

    def build(self):
        self.body = Box(24 * mm, 20 * mm, 5 * mm).at(0 * mm, 0 * mm, self.z0)


class Engine(Assembly):
    crank_at: Angle = 0 * deg
    on_bed = False  # the piston in the bed's layer, running in it (by design, with guides)
    guided = True

    def build(self):
        self.bed = Bar(length=(R + L + 60) * mm)
        self.crank = Bar(length=R * mm, z0=6 * mm)
        self.rod = Bar(length=L * mm, z0=12 * mm)
        self.piston = Piston(z0=(0 if self.on_bed else 18) * mm)
        guides = [(self.piston, self.bed)] if self.on_bed and self.guided else []
        self.lk = mech.Linkage(self.bed, [
            mech.LinkPin("main", self.bed, (0, 0), self.crank, (0, 0)),
            mech.LinkPin("big end", self.crank, (R, 0), self.rod, (0, 0)),
            mech.LinkPin("gudgeon", self.rod, (L, 0), self.piston, (0, 0))],
            slides=[mech.LinkSlide("bore", self.piston, (0, 0), self.bed, (0, 0), along=(1, 0), guides=guides)],
            drive="main", range=(0 * deg, 720 * deg), at=self.crank_at, name="crank",
            guess={self.rod: (R, 0, 0 * deg), self.piston: (R + L, 0, 0 * deg)})
        self.lk.place()
        self.port("crank_motion", self.lk)

    def checks(self):
        yield mech.turns_ok(self, self.lk)


class OnBed(Engine):
    on_bed = True


class Unguided(OnBed):
    guided = False


def test_a_built_piston_stands_where_the_solve_puts_it():
    from aicad.kernel.measure_expr import measure

    result = build(Engine(crank_at=130 * deg))
    want = x_closed(R, L, 0, 130)
    got = measure(result, "engine.piston.bbox")["location"]
    assert got == pytest.approx([want, 0.0, 20.5], abs=1e-6)


def test_turns_sweeps_two_turns_of_the_crank():
    result = build(Engine(), level="heavy")
    sweep = next(c for c in result.checks if c.name == "turns(crank)")
    assert sweep.passed, sweep.message
    assert "crank at 0deg to crank at 720deg" in sweep.message


def test_guides_run_on_each_other_and_are_never_swept():
    result = build(OnBed())
    sweep = next(c for c in result.checks if c.name == "turns(crank)")
    assert sweep.passed, sweep.message
    unguided = build(Unguided())
    sweep = next(c for c in unguided.checks if c.name == "turns(crank)")
    assert not sweep.passed
    assert "piston" in sweep.message and "bed" in sweep.message, sweep.message


def test_guides_are_parts_of_the_slides_links():
    g, crank, rod, piston, other = Block(), Block(), Block(), Block(), Block()
    with pytest.raises(LinkageError, match="does not move with"):
        mech.Linkage(g, [mech.LinkPin("main", g, (0, 0), crank, (0, 0)),
                         mech.LinkPin("big end", crank, (40, 0), rod, (0, 0)),
                         mech.LinkPin("gudgeon", rod, (140, 0), piston, (0, 0))],
                     slides=[mech.LinkSlide("bore", piston, (0, 0), g, (0, 0), along=(1, 0), guides=[(other, g)])],
                     drive="main", range=(0 * deg, 360 * deg),
                     guess={rod: (40, 0, 0 * deg), piston: (180, 0, 0 * deg)})


def test_a_pose_moves_the_piston_along_its_bore():
    result = build(Engine())
    lk = result.built.part.lk
    piston = result.built.part.piston
    moved = dict((id(p), m) for p, m in lk.to(450 * deg).moves)
    m = moved[id(piston)]
    assert m.turn == pytest.approx(0.0, abs=1e-9)
    assert m.shift == pytest.approx((x_closed(R, L, 0, 450) - (R + L), 0.0, 0.0), abs=1e-6)


def test_animate_draws_two_turns(tmp_path):
    from aicad.kernel.animate import animate

    result = build(Engine())
    (out,) = animate(result, "crank_motion", views=("top",), size=(200, 150), frames=5)
    assert out.motions == (("crank_motion", 0.0, 720.0, "deg"),)
    assert out.png.startswith(b"\x89PNG")
