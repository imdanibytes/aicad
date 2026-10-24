"""X1 Task 4 (spec §3): `steps=True` numbers each part an exploded view moved by its build step (`k`, nested `k.j`),
at its visible pixel deepest inside its outline, with a legend `N  <part>  <way off>` (the world's axes, the true
travel), a `not visible` line for a part with no marker; the same build draws the same bytes; steps needs explode
and takes no labels. Review fixes: two planned sub-assemblies fitted in one step are numbered on, not twice; step
1's companions and a no-way step's are in their step's unit; a slanted way off reads as its vector, not an axis; a
view that moved nothing says so."""
import math
from dataclasses import replace

import pytest

from aicad import build
from aicad.errors import AicadError
from aicad.explode import ExplodeNode, ExplodeStep
from aicad.kernel.build_order import orders_of
from aicad.kernel.exploded import step_units
from aicad.kernel.render import render
from tests.kernel.test_x1_render_explode import Rig, Turned
from tests.test_f1_build_order import Bench, _order


@pytest.fixture(scope="module")
def bench():
    r, c = _order(Bench)
    assert c.passed, c.message
    return r


def test_the_bench_legend_lists_each_moved_step_and_its_way_off(bench):
    """The base (step 1) stays put: no marker. The lid's companion, the knob, comes with it."""
    iso, front = render(bench, views=("iso", "front"), size=(500, 400), explode=1.0, steps=True)
    assert iso.legend == ("2  bracket  off along +z, 10mm", "3  lid (with top)  off along +z, 16mm")
    assert [(m.number, m.text) for m in iso.markers] == [("2", "bracket"), ("3", "lid")]
    for m in iso.markers:
        assert 0 <= m.x < iso.width - 150 and 0 <= m.y < iso.height  # on the model, left of the legend panel
    # seen from the front the 5mm bracket edge-on has no room for a marker: listed, after the numbered lines
    assert front.legend == ("3  lid (with top)  off along +z, 16mm",
                            "\u2013 2  bracket (not visible in this view)")


def test_nested_steps_are_numbered_down_the_plans():
    r = build(Rig(), deferred=True)
    # the benches stand apart: the left rests on nothing fitted before it, a co-base that stays put; read as an older
    # record (supports unknown) it comes off along +z, as this legend wants
    plans = orders_of(r)
    top = next(p for p in plans if p.node == "rig")
    plans = [replace(top, steps=(top.steps[0], replace(top.steps[1], supports=None))) if p is top else p
             for p in plans]
    [v] = render(r, views="iso", size=(600, 450), explode=1.0, steps=True, plans=plans)
    assert v.legend == (
        "1.2  right.bracket  off along +z, 10mm",
        "1.3  right.lid (with top)  off along +z, 16mm",
        "2.1  left.base  with left",  # step 1 of the left bench: moved only with it
        "2.2  left.bracket  off along +z, 10mm",
        "2.3  left.lid (with top)  off along +z, 16mm",
    )
    [whole] = render(r, views="iso", size=(600, 450), explode=1.0, explode_depth=1, steps=True, plans=plans)
    assert whole.legend == ("2  left  off along +z, 46mm",)  # below the depth: the bench is one unit


def test_a_turned_sub_assemblys_way_off_reads_in_the_worlds_axes():
    r = build(Turned(), deferred=True)
    [v] = render(r, views="iso", size=(500, 400), explode=1.0, steps=True)
    car = next(line for line in v.legend if "slide.car" in line)
    assert car.endswith("off along +y, 127.7mm"), car  # its own +x, turned 90 degrees about z


def test_a_part_with_no_room_for_a_marker_is_listed_not_visible(bench):
    [v] = render(bench, views="iso", size=(48, 36), explode=1.0, steps=True)
    assert v.markers == ()
    assert v.legend == ("– 2  bracket (not visible in this view)",
                        "– 3  lid (not visible in this view)")


def test_two_renders_are_byte_identical(bench):
    a = render(bench, views=("iso", "top"), size=(300, 220), explode=1.0, steps=True)
    b = render(bench, views=("iso", "top"), size=(300, 220), explode=1.0, steps=True)
    assert [v.png for v in a] == [v.png for v in b]
    assert a[0].png != render(bench, views="iso", size=(300, 220), explode=1.0)[0].png  # the markers and legend


@pytest.mark.parametrize("kw", [{"steps": True}, {"steps": True, "explode": 1.0, "labels": True}])
def test_steps_needs_explode_and_takes_no_labels(bench, kw):
    with pytest.raises(AicadError) as e:
        render(bench, views="iso", size=(120, 90), **kw)
    assert e.value.code == "bad-render-args"


UP = (0.0, 0.0, 1.0)


def _sub(path: str) -> ExplodeNode:
    """A sub-assembly of three, its x the base, y and z each lifted off it."""
    return ExplodeNode(path, steps=(ExplodeStep("x"), ExplodeStep("y", direction=UP, travel=5.0),
                                    ExplodeStep("z", direction=UP, travel=5.0)), children=("x", "y", "z"))


def _moving(nodes) -> dict:
    """Every path below the root moved (as in a moved sub-assembly): `step_units` keeps moved parts only."""
    return {f"{n.path}.{c}": (0.0, 0.0, 1.0) for n in nodes for c in n.child_names()}


def test_two_planned_sub_assemblies_fitted_in_one_step_are_numbered_on_not_twice():
    root = ExplodeNode("r", steps=(ExplodeStep("c"), ExplodeStep("a", companions=("b",), direction=UP, travel=9.0)),
                       children=("a", "b", "c"))
    nodes = [root, _sub("r.a"), _sub("r.b")]
    units = step_units(nodes, _moving(nodes))
    assert [(u.number, u.path) for u in units] == [("1", "r.c"),
        ("2.1", "r.a.x"), ("2.2", "r.a.y"), ("2.3", "r.a.z"), ("2.4", "r.b.x"), ("2.5", "r.b.y"), ("2.6", "r.b.z")]


def test_step_1s_and_a_no_way_steps_companions_are_in_their_steps_unit():
    node = ExplodeNode("r", steps=(ExplodeStep("base", companions=("clip",)), ExplodeStep("p", direction=UP, travel=4.0),
                                   ExplodeStep("q", companions=("s",))), children=("base", "clip", "p", "q", "s"))
    units = step_units([node], _moving([node]))
    assert [(u.number, u.members, u.text) for u in units] == [
        ("1", ("r.base", "r.clip"), "r.base (with clip)  with r"),
        ("2", ("r.p",), "r.p  off along +z, 4mm"),
        ("3", ("r.q", "r.s"), "r.q (with s)  with r"),
    ]


def test_a_slanted_way_off_reads_as_its_vector_not_an_axis():
    a = math.radians(23)
    slant = (math.sin(a), 0.0, math.cos(a))  # 23 degrees off z: its z component 0.92, above the old 0.9 cut
    node = ExplodeNode("r", steps=(ExplodeStep("base"), ExplodeStep("p", direction=slant, travel=4.0),
                                   ExplodeStep("q", direction=(0.0, 0.9995, math.sqrt(1 - 0.9995 ** 2)), travel=4.0)),
                       children=("base", "p", "q"))
    texts = [u.text for u in step_units([node], _moving([node]))]
    assert texts[1] == "r.p  off along (0.39, 0, 0.92), 4mm" and texts[2] == "r.q  off along +y, 4mm", texts


def test_steps_on_a_view_that_moved_nothing_says_so(bench):
    for kw in ({"explode": 0}, {"explode": 1.0, "plans": []}):
        [v] = render(bench, views="iso", size=(400, 300), steps=True, **kw)
        assert v.markers == () and v.legend == ("no moved parts to number",), kw
