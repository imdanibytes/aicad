"""R3 Task 6 (spec §2, §10.1): the traced outlines through the kernel's warping solve. The two item fixtures (their
outlines in tests/fixtures/extrusions/, not the catalogue) land within the ±7% the catalogue's single-module band
takes from them; the catalogue's solved It and C_w (`frame_data.SOLVED`, made once by tools/solve_extrusions.py) are a
fresh solve of its outlines."""
import json
from pathlib import Path

import pytest

from aicad.strength.kernel import warping
from aicad.kits.cnc import frame_data as fd
from aicad.kits.structure import member_bands as mb

FIXTURES = Path(__file__).parents[1] / "fixtures" / "extrusions" / "item_outlines.json"


def _item():
    data = json.loads(FIXTURES.read_text(encoding="utf-8"))
    out = {}
    for p in data["profiles"]:
        loops = p["outline"]
        out[p["name"]] = (tuple(map(fd._segment, loops["outer"])),
                          tuple(tuple(map(fd._segment, h)) for h in loops["holes"]), p["published"]["It_mm4"],
                          p["checks"]["J_mm4"])
    return out


ITEM = _item()


@pytest.mark.parametrize("name", sorted(ITEM))
def test_the_item_fixtures_solve_within_the_bands_seven_percent(name):
    """item's 20x20 (It 0.07cm⁴) and 40x40 (1.88cm⁴): the kernel's solve of their traced outlines at the catalogue's
    mesh lands within ±7% (`member_bands.IT_FIXTURE`) of the published It (the kernel's −5.2% and −6.8%; the research's −5.3% and −6.9%)."""
    outer, holes, it, research = ITEM[name]
    s = warping.solve_outline(outer, holes)
    assert abs(s.j / it - 1) <= mb.IT_FIXTURE, (name, s.j, it)
    assert s.j == pytest.approx(research, rel=0.005), (name, s.j, research)
    assert "mesh A/2000" in s.source


@pytest.mark.parametrize("name", sorted(fd.OUTLINES))
def test_the_catalogues_it_is_a_fresh_solve_of_its_outline(name):
    """The data were solved once (tools/solve_extrusions.py); the outline solved now agrees within 0.5% (J and C_w),
    with the same element count, under the version the catalogue names."""
    o = fd.OUTLINES[name]
    s = warping.solve_outline(o.outer, o.holes)
    j, cw, elements = fd.SOLVED[name]
    assert s.j == pytest.approx(j, rel=0.005) and s.cw == pytest.approx(cw, rel=0.005), (name, s.j, s.cw)
    assert s.mesh == elements and max(abs(v) for v in s.shear_centre) < 5e-3  # symmetric: the centroid
    area = warping.outline_polygon(o.outer, o.holes).area
    assert area == pytest.approx(o.area, rel=2e-3)  # the arcs at the kernel's chord: the trace's own area
    assert fd.SOLVED_WITH == (warping.version().rsplit("|mesh", 1)[0] + f"|mesh A/{warping.CATALOGUE_MESH}")


def test_the_slices_mesh_is_a_two_hundredth_of_its_area():
    """Task 5's review: A/200 read 0 to +0.32% over A/400 on the router's sections, 18s faster cold."""
    assert warping.MESH == 200 and "mesh A/200" in warping.version() and "cytriangle 3." in warping.version()


def test_a_solve_leaves_nothing_of_its_mesh_behind():
    """sectionproperties keeps every triangle's shape functions for the process's life: over the engine's sections
    that took all of a 15GB machine."""
    from sectionproperties.analysis import fea
    from shapely.geometry import box

    from aicad.strength.kernel.warping import _solve

    _solve(box(0, 0, 10, 20))
    assert getattr(fea, "__shape_function_cached").cache_info().currsize == 0
