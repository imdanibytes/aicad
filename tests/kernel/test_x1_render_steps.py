"""X1 Task 4 (spec §3): `steps=True` numbers each part an exploded view moved by its build step (`k`, nested `k.j`),
at its visible pixel deepest inside its outline, with a legend `N  <part>  <way off>` (the world's axes, the true
travel), a `not visible` line for a part with no marker; the same build draws the same bytes; steps needs explode
and takes no labels."""
import pytest

from aicad import build
from aicad.errors import AicadError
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
    assert iso.legend == ("2  bench.bracket  off along +z, 10mm", "3  bench.lid (with top)  off along +z, 16mm")
    assert [(m.number, m.text) for m in iso.markers] == [("2", "bench.bracket"), ("3", "bench.lid")]
    for m in iso.markers:
        assert 0 <= m.x < iso.width - 150 and 0 <= m.y < iso.height  # on the model, left of the legend panel
    # seen from the front the 5mm bracket edge-on has no room for a marker: listed, after the numbered lines
    assert front.legend == ("3  bench.lid (with top)  off along +z, 16mm",
                            "\u2013 2  bench.bracket (not visible in this view)")


def test_nested_steps_are_numbered_down_the_plans():
    r = build(Rig(), deferred=True)
    [v] = render(r, views="iso", size=(600, 450), explode=1.0, steps=True)
    assert v.legend == (
        "1.2  rig.right.bracket  off along +z, 10mm",
        "1.3  rig.right.lid (with top)  off along +z, 16mm",
        "2.1  rig.left.base  with rig.left",  # step 1 of the left bench: moved only with it
        "2.2  rig.left.bracket  off along +z, 10mm",
        "2.3  rig.left.lid (with top)  off along +z, 16mm",
    )
    [whole] = render(r, views="iso", size=(600, 450), explode=1.0, explode_depth=1, steps=True)
    assert whole.legend == ("2  rig.left  off along +z, 46mm",)  # below the depth: the bench is one unit


def test_a_turned_sub_assemblys_way_off_reads_in_the_worlds_axes():
    r = build(Turned(), deferred=True)
    [v] = render(r, views="iso", size=(500, 400), explode=1.0, steps=True)
    car = next(line for line in v.legend if "turned.slide.car" in line)
    assert car.endswith(("off along +y, 127.7mm", "off along -y, 127.7mm")), car


def test_a_part_with_no_room_for_a_marker_is_listed_not_visible(bench):
    [v] = render(bench, views="iso", size=(48, 36), explode=1.0, steps=True)
    assert v.markers == ()
    assert v.legend == ("– 2  bench.bracket (not visible in this view)",
                        "– 3  bench.lid (not visible in this view)")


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
