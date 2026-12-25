"""Flanged sections (grown bodies spec §5d): a web with full-thickness rims along its edges, `aicad.kits.grown.kernel.flange`,
`plane_fe.solve(web=)`, `Grow(section=)`, the process's default, the pocketed solid and `grown_ok`'s web and rims.

- The plane-stress solve with each element at its own thickness reads a cantilever's bending as beam theory does: an
  I section's (a web between two rims) and a tee's (one rim, the neutral axis off the middle) edge stress within 5%
  of M c / I at mid-span; a web as thick as the body reads as the flat body.
- The bucklings' closed forms: the plate interaction's load factor, a rim's Euler and outstand buckling.
- The pockets keep a rim `rim` wide along every edge, keep off the keeps, and round their corners.
- The sizer picks the lightest web and rims meeting the margin: every lighter pair it could try fails.
- `Grow(section=)`: checked; None is the process's, flanged for a casting drawn along the plane's normal, flat across
  it and for a milled plate.
- The test cap (`Cap`, 40 deep round a kept half ring) leaves no pocket worth making: flanged, it is drawn flat and
  says why.
- A flanged cast cap (the engine's brief, `Columns`) builds one valid solid with its pockets (`pocket` faces), its volume the one `volumes` counts,
  lighter than its flat twin, and its `grown_ok` reads the web and rims; a web too thin fails it, naming the web."""
import dataclasses
import math

import numpy as np
import pytest
from shapely.geometry import Polygon, box

from aicad import Datum, N, Sketch, mm
from aicad.kits.grown import Grow
from aicad.core.grow_types import GrowRules
from aicad.kits.grown.grown_types import Brief2D, Flanged
from aicad.errors import AicadError
from aicad.kits.grown.kernel import check_plane, flange, plane_fe
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import is_valid, volume
from aicad.kernel.measure import run_checks
from aicad.process import grow_rules_of
from aicad.profile import Profile
from tests.grow.test_grow_feature import Cap, Columns, _grown
from tests.grow.test_grow_rules import ACROSS, UP, part_of

STEEL = GrowRules(min_member=3.0, min_gap=3.0, inside_r=1.0, outside_r=1.0, tension=250.0, compression=250.0,
                  modulus=200_000.0)
L, H, T = 300.0, 40.0, 20.0     # the cantilever: its length along u, its depth in the plane, its thickness
F = 1000.0                      # N, down at its free end
X0 = 150.0                      # mid-span, where the beam's stress is read


def rect(u0, v0, u1, v1):
    return ((u0, v0), (u1, v0), (u1, v1), (u0, v1))


def cantilever(margin=3.0) -> Brief2D:
    """A 300 x 40 beam held by a block at its left end (two bolts), a pad at its right end loaded down."""
    return Brief2D(space=(rect(0, -H / 2, L, H / 2),), keep=(rect(0, -H / 2, 10, H / 2), rect(L - 10, -H / 2, L, H / 2)),
                   avoid=(), cases=((((L - 5, 0.0), (0.0, -F)),),),
                   supports=(((5.0, -15.0), "uv"), ((5.0, 15.0), "uv")), thickness=T, margin=margin)


def _edge_at(sol, u, v) -> float:
    e = sol.edges[0]
    k = int(np.argmin(np.hypot(e.points[:, 0] - u, e.points[:, 1] - v)))
    return float(e.sigma[0][k])


@pytest.mark.parametrize("web, rim", [(4.0, 5.0), (6.0, 4.0), (4.0, 8.0), (10.0, 3.0)])
def test_an_i_section_cantilever_bends_as_beam_theory_says(web, rim):
    brief = cantilever()
    f = Flanged(web, rim)
    region = box(0, -H / 2, L, H / 2)
    sol = flange.solve(region, brief, STEEL, f)
    assert sol.web.any() and set(np.unique(sol.thickness)) == {web, T}
    inertia = (T * H ** 3 - (T - web) * (H - 2 * rim) ** 3) / 12
    beam = F * (L - 5 - X0) * (H / 2) / inertia
    assert _edge_at(sol, X0, H / 2) == pytest.approx(beam, rel=0.05)
    assert _edge_at(sol, X0, -H / 2) == pytest.approx(-beam, rel=0.05)


def test_a_tee_section_bends_about_its_own_neutral_axis():
    """One rim along the top, the web running to the bottom edge: the neutral axis rises toward the rim, so the
    bottom (the web's edge) is stressed more than the top."""
    brief = cantilever()
    web, rim = 5.0, 8.0
    region = box(0, -H / 2, L, H / 2)
    pocket = box(10, -H / 2, L - 10, H / 2 - rim)
    sol = plane_fe.solve(region, brief, STEEL, web=(pocket, web))
    areas = ((T * rim, H / 2 - rim / 2), (web * (H - rim), -rim / 2))
    ybar = sum(a * y for a, y in areas) / sum(a for a, _ in areas)
    inertia = T * rim ** 3 / 12 + web * (H - rim) ** 3 / 12 + sum(a * (y - ybar) ** 2 for a, y in areas)
    m = F * (L - 5 - X0)
    top, bottom = m * (H / 2 - ybar) / inertia, m * (-H / 2 - ybar) / inertia
    assert _edge_at(sol, X0, H / 2) == pytest.approx(top, rel=0.05)
    assert _edge_at(sol, X0, -H / 2) == pytest.approx(bottom, rel=0.05)
    assert abs(bottom) > 1.5 * abs(top)


def test_a_web_as_thick_as_the_body_reads_as_the_flat_body():
    brief = cantilever()
    region = box(0, -H / 2, L, H / 2)
    flat = plane_fe.solve(region, brief, STEEL, h=2.0)
    same = flange.solve(region, brief, STEEL, Flanged(T, 5.0), h=2.0)
    assert _edge_at(same, X0, H / 2) == pytest.approx(_edge_at(flat, X0, H / 2), rel=0.01)
    assert same.peak() == pytest.approx(flat.peak(), rel=0.02)


def test_the_bucklings_closed_forms():
    assert flange.plate_factor(10.0, 0.0, 40.0, 50.0) == pytest.approx(4.0)
    assert flange.plate_factor(0.0, 10.0, 40.0, 50.0) == pytest.approx(5.0)
    lam = flange.plate_factor(10.0, 10.0, 40.0, 50.0)
    assert lam * 10 / 40 + (lam * 10 / 50) ** 2 == pytest.approx(1.0)
    assert flange.plate_factor(0.0, 0.0, 40.0, 50.0) == math.inf
    brief = cantilever()
    f = Flanged(4.0, 5.0)
    long = flange.rim_critical(1000.0, T ** 2 / 12, brief, STEEL, f)   # a rim alone: its own b x T section
    assert long == pytest.approx(math.pi ** 2 * 200_000 * T ** 2 / (12 * 1000.0 ** 2))
    short = flange.rim_critical(1.0, T ** 2 / 12, brief, STEEL, f)
    outstand = (T - 4.0) / 2
    assert short == pytest.approx(flange.K_OUTSTAND * math.pi ** 2 * 200_000 / (12 * (1 - 0.09)) * (5.0 / outstand) ** 2)


def test_a_rims_lateral_buckling_is_the_whole_struts():
    """A slender flanged strut (600 long, 20 wide, two 4mm rims at the full 20 round a 4mm web): its rim buckles
    laterally with the strut, Euler's on the true section (web and rims), not on the rim alone: the critical stress
    times the section's area is pi^2 E I / L^2."""
    W, b, tw, length = 20.0, 4.0, 4.0, 600.0
    brief, f = cantilever(), Flanged(tw, b)
    region, pocket = box(0, -W / 2, length, W / 2), box(0, -W / 2 + b, length, W / 2 - b)
    r2 = flange.strut_gyration2(region, pocket, (300.0, W / 2), (0.0, -1.0), brief, f)
    area = 2 * b * T + (W - 2 * b) * tw
    inertia = (2 * b * T ** 3 + (W - 2 * b) * tw ** 3) / 12
    assert r2 == pytest.approx(inertia / area)
    assert r2 < T ** 2 / 12   # the rim alone's
    critical = flange.rim_critical(length, r2, brief, STEEL, f)
    assert critical * area == pytest.approx(math.pi ** 2 * 200_000 * inertia / length ** 2)
    # no pocket across it: a rim alone, b x T
    assert flange.strut_gyration2(region, Polygon(), (300.0, W / 2), (0.0, -1.0), brief, f) == pytest.approx(T ** 2 / 12)


def test_the_pockets_keep_a_rim_along_every_edge_and_off_the_keeps():
    brief = cantilever()
    region = box(0, -H / 2, L, H / 2).difference(box(140, -5, 160, 5))   # an opening in the middle: rimmed too
    for f in (Flanged(4.0, 3.0), Flanged(4.0, 6.0)):
        pocket = flange.pockets(region, brief, STEEL, f)
        assert not pocket.is_empty and region.contains(pocket)
        assert region.boundary.distance(pocket) >= f.rim - 1e-3   # its arcs as chords (`flange.QUAD`)
        for k in brief.keep:
            assert Polygon(k).intersection(pocket).area <= 1e-6
        r = flange.radius(STEEL, brief, f)
        assert pocket.buffer(-r).buffer(r).symmetric_difference(pocket).area <= 1e-3 * pocket.area
    # a section narrower than its two rims and a pocket's corners leaves no pocket
    assert flange.pockets(box(0, -4, L, 4), brief, STEEL, Flanged(4.0, 3.0)).is_empty


def test_a_pocket_and_its_mirror_image_are_kept_or_dropped_together():
    """Two mirror pockets either side of `LEAST_POCKET`'s area by their polygons' noise (the engine's 26mm end caps:
    0.06% apart) are both kept; a piece no kept piece's image covers stays dropped."""
    brief = Brief2D(space=(rect(-L / 2, -H / 2, L / 2, H / 2),),
                    keep=(rect(-L / 2, -H / 2, -L / 2 + 10, H / 2), rect(L / 2 - 10, -H / 2, L / 2, H / 2)),
                    avoid=(), cases=((((0.0, 0.0), (0.0, -F)),),),
                    supports=(((-L / 2 + 5, 0.0), "uv"), ((L / 2 - 5, 0.0), "uv")), thickness=T)
    pieces = [box(40, -5, 60, 5), box(-60, -5, -40, 5), box(-20, 8, -10, 12)]
    assert flange._kept_with_images(pieces, [True, False, False], brief, STEEL) == [True, True, False]
    assert flange._kept_with_images(pieces, [False, False, False], brief, STEEL) == [False, False, False]


def test_the_sizer_picks_the_lightest_web_and_rims_meeting_the_margin():
    brief = cantilever(margin=2.5)
    region = box(0, -H / 2, L, H / 2)
    f, got = flange.size(region, brief, STEEL)
    assert f is not None and got.least() >= brief.margin
    assert got.volume < got.flat_volume
    for c in flange.candidates(brief, STEEL):
        pocket = flange.pockets(region, brief, STEEL, c)
        if pocket.is_empty or flange.volume(region, pocket, brief, c) >= got.volume - 1e-6:
            continue
        assert flange.read(region, brief, STEEL, c).least() < brief.margin, c


def test_the_section_argument_and_the_processs_default():
    with pytest.raises(AicadError) as err:
        Grow(Datum.frame(normal="+z"), thickness=10 * mm, space=Sketch.rect(40 * mm, 20 * mm),
             loads=[Grow.force((0 * mm, 0 * mm), (0 * N, -1 * N))],
             supports=[Grow.fixed((0 * mm, 0 * mm))], section="ribbed")
    assert err.value.code == "bad-feature-args"
    assert grow_rules_of(part_of("cast", "grey_iron"), Profile(), UP).section == "flanged"
    assert grow_rules_of(part_of("cast", "grey_iron"), Profile(), ACROSS).section == "flat"
    assert grow_rules_of(part_of("cnc", "aluminium_6061"), Profile(), UP).section == "flat"


class FlatColumns(Columns):
    """The engine cap's brief (`Columns`, flanged by its process), flat."""

    section = "flat"


@pytest.fixture(scope="module")
def caps():
    return evaluate(Columns()), evaluate(FlatColumns())


def test_a_flanged_cap_is_one_solid_with_its_pockets_lighter_than_its_flat_twin(caps):
    from aicad.kits.grown.kernel.apply import volumes

    flanged, flat = caps
    g = _grown(flanged)
    assert g.section == "flanged" and g.flanged is not None, g.flat_why
    assert is_valid(flanged.local_body.shape)
    assert flanged.faces(flanged.part.g.pocket)
    assert volume(flanged.local_body.shape) < 0.97 * volume(flat.local_body.shape)
    assert volumes(g)[0] == pytest.approx(volume(flanged.local_body.shape), rel=0.02)
    r = next(r for r in run_checks(flanged, Profile()) if r.name.startswith("grown_ok"))
    assert r.status == "pass", r.message
    assert "flanged (web" in r.message and "web buckling" in r.message and "the flat body" in r.message


class FlangedCap(Cap):
    section = "flanged"


def test_a_section_with_no_pocket_worth_making_stays_flat():
    g = _grown(evaluate(FlangedCap()))
    assert g.section == "flanged" and g.flanged is None and "drawn flat" in g.flat_why


def test_a_web_too_thin_fails_naming_the_web(caps):
    """Half the sized web (4mm of 8mm) keeps its pockets and is overstressed (its margin about 2.5). Much thinner, the
    pockets run so deep that their drafted walls widen `radius` past the room between the rims: none is left and
    the section reads flat."""
    from aicad.kits.grown.kernel.check import far_section

    g = _grown(caps[0])
    thin = dataclasses.replace(g.flanged, web=g.flanged.web / 2)
    reading = check_plane.read(far_section(g), g.brief, g.rules, flanged=thin)
    assert reading.flange.volume < reading.flange.flat_volume
    fails = check_plane.failures(reading, g.brief, g.rules)
    assert any(f"the web ({thin.web:g}mm) is at a margin" in f for f in fails), fails


def test_pockets_do_not_amplify_last_bits_on_collinear_edges():
    """#64: finely sampled collinear edges (0.05mm apart) jittered by 1e-12mm must not be simplified differently by
    GEOS between the opening's erosion and dilation."""
    import shapely

    brief = cantilever()
    region = shapely.segmentize(box(0, -H / 2, L, H / 2), 0.05)
    f = Flanged(4.0, 3.0)
    base = flange.pockets(region, brief, STEEL, f)
    assert not base.is_empty
    rng = np.random.default_rng(64)
    pts = np.asarray(region.exterior.coords)
    moved = pts + rng.uniform(-1e-12, 1e-12, pts.shape)
    moved[-1] = moved[0]
    jittered = flange.pockets(Polygon(moved), brief, STEEL, f)
    assert base.hausdorff_distance(jittered) < 1e-9


def test_flanged_grown_ok_reads_exact_volume_and_leaves_shared_body_unchanged(caps, monkeypatch):
    """Two instances of the flanged cast cap share one TShape: `grown_ok` and `no_interference` leave it
    byte-identical and unmeshed, and both `grown_ok` and `inspect` report its exact volume (`volume_props`,
    OCCT-029)."""
    import re

    from OCP.BRep import BRep_Tool
    from OCP.TopLoc import TopLoc_Location

    from aicad import Assembly, build, no_interference
    from aicad import _build as B
    from aicad.cache import BuildCache
    from aicad.kernel import serialize as S
    from aicad.kernel.faces import faces_of, volume_props
    from aicad.kits.grown.kernel.check import density_of, how_of

    class Pair(Assembly):
        def build(self):
            self.caps = [Columns().at(0 * mm, 0 * mm, 0 * mm), Columns().at(0 * mm, 120 * mm, 0 * mm)]

        def checks(self):
            yield no_interference(self.caps[0], self.caps[1])

    snapshots: list = []
    real_eval = B.evaluate

    def snapshot(*a, **k):
        built = real_eval(*a, **k)
        seen = []
        for name in ("caps[0]", "caps[1]"):
            bare = built.children[name].local_body.shape.Located(TopLoc_Location())
            if not any(bare.IsSame(o) for o, _, _ in seen):
                seen.append((bare, bare.Free(), S._write_brep(bare)))
        snapshots[:] = seen
        return built

    monkeypatch.setattr(B, "evaluate", snapshot)
    result = build(Pair(), cache=BuildCache(None))
    assert result.ok, str(result)
    nodes = [result.built.children["caps[0]"], result.built.children["caps[1]"]]
    assert nodes[0].local_body.shape.IsPartner(nodes[1].local_body.shape)
    assert len(snapshots) == 1
    for shape, free, brep in snapshots:
        assert all(BRep_Tool.Triangulation_s(f, TopLoc_Location()) is None for f in faces_of(shape))
        shape.Free(free)
        assert S._write_brep(shape) == brep
    exact_mass = volume_props(nodes[0].local_body.shape).Mass() * density_of(nodes[0], Profile()) / 1000
    grown_checks = [c for c in result.checks if c.name.startswith("grown_ok")]
    assert len(grown_checks) == 2 and all(c.status == "pass" for c in grown_checks)
    for c, node in zip(grown_checks, nodes):
        shown = float(re.search(r"mass ([\d.]+)g as built", c.message).group(1))
        assert shown == pytest.approx(exact_mass, rel=1e-3)
        inspected = float(how_of(node, node.part.g)["mass"].rstrip("g"))
        assert inspected == pytest.approx(exact_mass, rel=1e-3)
