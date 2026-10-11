"""A foot's tab in holds() (E1 Fix C1, the Fix A/B review's I1): a post on a foot whose tab runs out past the post,
screwed down through the tab. The tab bends on the foot's net pull alone (the joint's pull less its own patch's
bearing), from its nearest screw out: 6·P·e/(w·t²); the prying is the screws' own rating. With its joints pinned the
patch bears where statics needs it, at its extent along the screws' line, not at its centroid."""
import pytest

from aicad import M3, M3_HEATSET, Assembly, Box, Datum, Holes, N, Part, build, hole, mm, xyz
from aicad.profile import Profile
from aicad.structure import Load, Support, holds

SOLID = Profile(process="fdm", material="petg", infill=1.0)
P, SIDE = 20.0, 10.0  # N: the post pulled up at its top, and pushed along +y there (a moment on the foot's joint)
SCREWS = (22.0, 34.0)  # the tab's screws along y, 12 and 24mm past the post's face at y 10
W, T, E = 14.0, 6.0, 12.0  # the tab's width, its thickness, its near screw's lever


class Post(Part):
    """A 14 x 20 x 40mm post (y -10..10) on a 6mm foot running on to y 40 (the tab), two M3 down through the tab."""

    process = "fdm"
    material = "petg"

    def build(self):
        self.leg = Box(14 * mm, 20 * mm, 40 * mm)
        self.foot = Box(14 * mm, 30 * mm, 6 * mm).at(0 * mm, 25 * mm, 0 * mm)
        self.foot_top = Datum.offset(self.origin, 6 * mm)
        self.mount = Holes(hole.clearance(M3), at=[xyz(x=0 * mm, y=y * mm) for y in SCREWS]).through(self.foot_top)
        self.top_frame = Datum.frame(at=(0 * mm, 0 * mm, 40 * mm), normal="+z")
        self.port("top", self.top_frame)


class Base(Part):
    """A 100mm square, 10mm plate under it (z -10..0), an insert under each screw."""

    process = "fdm"
    material = "petg"

    def build(self):
        self.plate = Box(100 * mm, 100 * mm, 10 * mm).at(0 * mm, 0 * mm, -10 * mm)
        self.ins = Holes(hole.insert(M3_HEATSET), at=[xyz(x=0 * mm, y=y * mm) for y in SCREWS]).through(
            self.plate.top)
        self.side_frame = Datum.frame(at=(-50 * mm, 0 * mm, -5 * mm), normal="-x")
        self.port("side", self.side_frame)


class Footed(Assembly):
    pull = P

    def build(self):
        self.post = Post()
        self.base = Base()

    def checks(self):
        yield holds(self.post, self.base, loads=Load(self.post.top, (0 * N, SIDE * N, self.pull * N), kind="short"),
                    supports=Support(self.base.side, "fixed"))


@pytest.fixture(scope="module")
def footed():
    import aicad.kernel.structure as ks

    readings = []
    real = ks.verdict

    def kept(node, decl, model, path, rs, profile):
        readings.extend(rs)
        return real(node, decl, model, path, rs, profile)

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(ks, "verdict", kept)
        result = build(Footed(), SOLID)
    [c] = [c for c in result.checks if c.name.startswith("holds")]
    return c, {r.bound: r for r in readings}


def test_the_tab_bends_on_the_feet_net_pull_alone(footed):
    # the post joins the base through this joint and its patch alone: what crosses is the load's P up, whatever the
    # moment shifts between the screws and the patch's bearing; the tab carries it from its near screw, 12mm out
    _, readings = footed
    for bound in ("rigid", "pinned"):
        [jr] = readings[bound].joints
        sigma, allow, name, e, width, t = jr.tab
        assert (name, e, width, t) == ("post", pytest.approx(E), pytest.approx(W), pytest.approx(T, rel=1e-3))
        assert sigma == pytest.approx(6 * P * E / (W * T ** 2), rel=1e-3), bound


def test_with_its_joints_pinned_the_patch_bears_on_the_screws_line(footed):
    # pinned, the joint turns freely about its screws' line (y); the uplift at y 0, 28mm before the screws' centroid,
    # and the push along y 40mm above them are held by the patch bearing at the tab's tip (y 40, 12mm past the
    # centroid) on that line, not by a moment through the joint (a few % of it: the solver's even split of what both
    # hold); at its centroid (y 15, short of the screws) the patch could not, and the joint took all 0.96 N·m
    _, readings = footed
    [jr] = readings["pinned"].joints
    assert abs(jr.moment[2]) < 0.05 * (P * 28 + SIDE * 40), jr.moment
    [patch] = [tf for kind, c, tf in readings["pinned"].bonds if kind == "contact"]
    assert patch[0] == pytest.approx((P * 28 + SIDE * 40) / 12, rel=0.05)  # B·12 = P·28 + F·40 about the screws


def test_a_joints_screws_and_its_tab_are_reported_each_in_its_worst_reading(monkeypatch):
    # the screws fail only rigid (made so), the tab worst pinned: each is said, neither hidden behind the other
    import aicad.kernel.structure as ks
    from aicad.structure.joints import Rating

    real = ks._rate_joint

    def rated(*args, **kw):
        out = real(*args, **kw)
        rigid = args[5] == "rigid"
        out.rating = Rating(1.2 if rigid else 0.5, "pull-out", out.rating.lines)
        if rigid:
            out.tab = (out.tab[0] / 2, *out.tab[1:])
        return out

    monkeypatch.setattr(ks, "_rate_joint", rated)
    result = build(type("Hard", (Footed,), {"pull": 400.0})(), SOLID)  # the tab x3 pinned
    [c] = [c for c in result.checks if c.name.startswith("holds")]
    assert "the joint post–base (2 M3) (the short loads, rigid joints): pull-out x1.2 of its capacity" in c.message
    assert "the joint post–base (2 M3) (the short loads, pinned joints): its tab on post" in c.message
