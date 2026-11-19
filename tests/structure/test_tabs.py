"""A foot's tab in holds_ok() (E1 Fix C1, the Fix A/B review's I1; E1 final fixes, R-I1): a post on a foot whose tab
runs out past the post, screwed down through the tab. The tab bends on its screws' pull, 6·T·e/(w·t²) from its nearest
screw out: the net pull across the joint (its screws and its patch's bearing) shared evenly, plus the prying of the
moment about the tab's root where that moment lifts the tab's side (an elastic bolt group turning about the patch's
far edge); a moment that presses the tab's own tip down unloads its root, and the moment along the tab never reaches
it. With its joints pinned the patch bears where statics needs it, at its extent along the screws' line, not at its
centroid. A footed tower pushed sideways (no net pull) bends its tab on the moment alone: across its layers it fails
where the same tab in them passes."""
import pytest

from aicad import M3, M3_HEATSET, Assembly, Box, Datum, Holes, N, Part, build, hole, mm, xyz
from aicad.profile import Profile
from aicad.structure import Load, Support, holds_ok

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
        yield holds_ok(self.post, self.base, loads=Load(self.post.top, (0 * N, SIDE * N, self.pull * N), kind="short"),
                    supports=Support(self.base.side, "fixed"))


@pytest.fixture(scope="module")
def footed():
    import aicad.structure.kernel.structure_measured as ks
    from aicad.structure.kernel import structure_readings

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
    # moment shifts between the screws and the patch's bearing; the tab carries it from its near screw, 12mm out. The
    # moment (the uplift behind the screws, the push along +y) presses the tab's tip down: no prying on the tab
    _, readings = footed
    for bound in ("rigid", "pinned"):
        [jr] = readings[bound].joints
        sigma, allow, name, e, width, t = jr.tab
        assert (name, e, width, t) == ("post", pytest.approx(E), pytest.approx(W), pytest.approx(T, rel=1e-3))
        assert sigma == pytest.approx(6 * P * E / (W * T ** 2), rel=1e-3), bound


def test_with_its_joints_pinned_the_patch_bears_on_the_screws_line(footed):
    # pinned, the joint turns freely about its screws' line (y); the uplift at y 0, 28mm before the screws' centroid,
    # and the push along y 40mm above them are held by the patch bearing at the tab's tip (y 40, 12mm past the
    # centroid) on that line, not by a moment through the joint's tie; at its centroid (y 15, short of the screws) the
    # patch could not, and the tie took all 0.96 N·m. The joint's reading is what crosses it, that bearing included
    # (E1 final fixes, R-I1): the whole 0.96 N·m
    _, readings = footed
    [jr] = readings["pinned"].joints
    assert abs(jr.moment[2]) == pytest.approx(P * 28 + SIDE * 40, rel=1e-6)  # what crosses: the patch's bearing in it
    [patch] = [tf for kind, c, tf in readings["pinned"].bonds if kind == "contact"]
    assert patch[0] == pytest.approx((P * 28 + SIDE * 40) / 12, rel=0.05)  # B·12 = P·28 + F·40 about the screws


def test_a_joints_screws_and_its_tab_are_reported_each_in_its_worst_reading(monkeypatch):
    # the screws fail only rigid (made so), the tab worst pinned: each is said, neither hidden behind the other
    from aicad.structure.joints import ScrewRating
    from aicad.structure.kernel import structure_readings as ks  # where the joints are rated

    real = structure_readings._rate_joint

    def rated(*args, **kw):
        out = real(*args, **kw)
        rigid = args[5] == "rigid"
        out.rating = ScrewRating(1.2 if rigid else 0.5, "pull-out", out.rating.lines)
        if rigid:
            out.tab = (out.tab[0] / 2, *out.tab[1:])
        return out

    monkeypatch.setattr(ks, "_rate_joint", rated)
    result = build(type("Hard", (Footed,), {"pull": 400.0})(), SOLID)  # the tab x3 pinned
    [c] = [c for c in result.checks if c.name.startswith("holds")]
    assert "the joint post–base (2 M3) (the short loads, rigid joints): pull-out x1.2 of its capacity" in c.message
    assert "the joint post–base (2 M3) (the short loads, pinned joints): its tab on post" in c.message


class Tower(Part):
    """A 20mm square column 80mm tall on a 60 x 20 x 6mm foot (the help's worked tower), two M3 down through the foot
    20mm either side of the column; a port at its top."""

    process = "fdm"
    material = "petg"
    print_direction = (0, 1, 0)

    def build(self):
        self.foot = Box(60 * mm, 20 * mm, 6 * mm)
        self.column = Box(20 * mm, 20 * mm, 80 * mm).at(0 * mm, 0 * mm, 6 * mm)
        self.foot_top = Datum.offset(self.origin, 6 * mm)
        self.screws = Holes(hole.clearance(M3), at=[xyz(x=x * mm, y=0 * mm) for x in (-20, 20)]).through(self.foot_top)
        self.top_frame = Datum.frame(at=(10 * mm, 0 * mm, 80 * mm), normal="+x")
        self.port("top", self.top_frame)


class Slab(Part):
    """A stiff 100 x 60 x 20mm PETG slab under z 0, an insert under each of the tower's screws; held at its side."""

    process = "fdm"
    material = "petg"

    def build(self):
        self.plate = Box(100 * mm, 60 * mm, 20 * mm).at(0 * mm, 0 * mm, -20 * mm)
        self.ins = Holes(hole.insert(M3_HEATSET), at=[xyz(x=x * mm, y=0 * mm) for x in (-20, 20)]).through(
            self.plate.top)
        self.side_frame = Datum.frame(at=(-50 * mm, 0 * mm, -10 * mm), normal="-x")
        self.port("side", self.side_frame)


PUSH = 100.0


def _tipped(printed):
    class Tipped(Assembly):
        """The tower pushed along -x at its top, 100N short: no net pull on its foot, 8 N·m tipping it."""

        def build(self):
            self.tower = type("Printed", (Tower,), {"print_direction": printed})()
            self.slab = Slab()

        def checks(self):
            yield holds_ok(self.tower, self.slab, loads=Load(self.tower.top, (-PUSH * N, 0 * N, 0 * N), kind="short"),
                        supports=Support(self.slab.side, "fixed"))

    result = build(Tipped(), Profile(process="fdm", material="petg"))
    [c] = [c for c in result.checks if c.name.startswith("holds")]
    return c


def _tab_figure(c, bound):
    [value] = [i.value.value for i in c.inputs if i.name == f"tower–slab (2 M3) tab (the short loads, {bound})"]
    return value


def test_a_footed_towers_tab_across_its_layers_fails_on_the_moment_alone():
    # the foot (u -30..30 about the screws' centroid) tips about its toe, lifting the +x side: the far screw (c 50
    # from the toe, the near one 10) takes M·c/Σc² = 8000 x 50/2600 = 154N, 10mm out from the column on a 20 x 6mm
    # tab: 12.8MPa, over PETG's short 9.4MPa across its layers. On the net pull alone it read 0MPa
    c = _tipped((1, 0, 0))
    pull = PUSH * 80 * 50 / (10 ** 2 + 50 ** 2)
    sigma = 6 * pull * 10 / (20 * 6 ** 2)
    for bound in ("rigid", "pinned"):
        assert _tab_figure(c, bound) == pytest.approx(sigma, rel=0.02), bound
    assert not c.passed and "its tab on tower (20mm wide, 6mm thick, the screw 10mm out) bends across its layers at " \
        f"{sigma:.3g}MPa over 9.4MPa" in c.message, c.message


def test_the_same_tab_in_its_layers_passes():
    c = _tipped((0, 1, 0))
    assert c.passed, c.message
    assert _tab_figure(c, "rigid") == pytest.approx(6 * (PUSH * 80 * 50 / 2600) * 10 / (20 * 36), rel=0.02)
