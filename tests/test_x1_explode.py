"""X1 Task 2: the pure exploded-view offsets (`aicad.explode`, spec §2), by worked examples."""
import pytest

from aicad.errors import AicadError
from aicad.explode import (
    FAILED,
    FLEXIBLE,
    NO_PLAN,
    NO_STEP,
    NO_WAY,
    ExplodeNode,
    ExplodeStep,
    level_offsets,
    offsets,
)

Z, X, MX = (0.0, 0.0, 1.0), (1.0, 0.0, 0.0), (-1.0, 0.0, 0.0)
ROT_Z90 = ((0.0, -1.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0))  # +x -> +y


def _close(a, b):
    return all(abs(x - y) < 1e-9 for x, y in zip(a, b))


def stack():
    return ExplodeNode("a", steps=(ExplodeStep("base", direction=Z, travel=10.0),
                                   ExplodeStep("mid", direction=Z, travel=10.0),
                                   ExplodeStep("top", direction=Z, travel=10.0)))


def test_a_stack_of_three_along_z():
    off, skipped = offsets([stack()])
    assert off == {"a": (0.0, 0.0, 0.0), "a.base": (0.0, 0.0, 0.0), "a.mid": (0.0, 0.0, 10.0),
                   "a.top": (0.0, 0.0, 20.0)}
    assert skipped == []


def test_the_factor_scales_and_zero_moves_nothing():
    off, _ = offsets([stack()], factor=2.5)
    assert off["a.top"] == (0.0, 0.0, 50.0)
    off0, _ = offsets([stack()], factor=0)
    assert all(v == (0.0, 0.0, 0.0) for v in off0.values())


@pytest.mark.parametrize("bad", [-1.0, float("nan"), float("inf"), "1", True])
def test_a_bad_factor_is_refused(bad):
    with pytest.raises(AicadError) as e:
        offsets([stack()], factor=bad)
    assert e.value.code == "bad-render-args"


@pytest.mark.parametrize("bad", [0, -1, 1.5, True])
def test_a_bad_depth_is_refused(bad):
    with pytest.raises(AicadError) as e:
        offsets([stack()], depth=bad)
    assert e.value.code == "bad-render-args"


def test_two_directions_do_not_add():
    # base; a block lifted off +z; a side plate slid off -x; a lid on the block, lifted +z; a pin slid +x
    node = ExplodeNode("a", steps=(ExplodeStep("base", direction=Z, travel=5.0),
                                   ExplodeStep("block", direction=Z, travel=8.0),
                                   ExplodeStep("side", direction=MX, travel=3.0),
                                   ExplodeStep("lid", direction=Z, travel=2.0),
                                   ExplodeStep("pin", direction=X, travel=4.0)))
    off, _ = offsets([node])
    assert off["a.base"] == (0.0, 0.0, 0.0)
    assert off["a.block"] == (0.0, 0.0, 8.0)
    assert off["a.side"] == (-3.0, 0.0, 0.0)
    assert off["a.lid"] == (0.0, 0.0, 10.0)  # rides on the block, not on the side plate
    assert off["a.pin"] == (4.0, 0.0, 0.0)  # +x is not -x


def test_companions_move_with_their_step():
    node = ExplodeNode("a", steps=(ExplodeStep("base", companions=("foot",), direction=Z, travel=1.0),
                                   ExplodeStep("cap", companions=("knob",), direction=Z, travel=4.0)))
    off, skipped = offsets([node])
    assert off["a.foot"] == (0.0, 0.0, 0.0)
    assert off["a.cap"] == off["a.knob"] == (0.0, 0.0, 4.0)
    assert skipped == []


def nested():
    # the top: a frame (step 1), then a carriage slid off +x by 50; the carriage, rotated 90 deg about z in the
    # world: a plate (step 1), then a block slid off its own +x by 20 (world +y)
    top = ExplodeNode("m", steps=(ExplodeStep("frame", direction=Z, travel=9.0),
                                  ExplodeStep("carriage", direction=X, travel=50.0)))
    sub = ExplodeNode("m.carriage", rotation=ROT_Z90,
                      steps=(ExplodeStep("plate", direction=Z, travel=1.0),
                             ExplodeStep("block", direction=X, travel=20.0)))
    return [top, sub]


def test_a_nested_sub_assembly_rotated_90_degrees():
    off, skipped = offsets(nested())
    assert off["m.frame"] == (0.0, 0.0, 0.0)
    assert off["m.carriage"] == (50.0, 0.0, 0.0)
    assert off["m.carriage.plate"] == (50.0, 0.0, 0.0)  # moves whole with its sub-assembly
    assert _close(off["m.carriage.block"], (50.0, 20.0, 0.0))  # its own +x is the world's +y
    assert skipped == []


def test_depth_one_moves_sub_assemblies_whole():
    off, skipped = offsets(nested(), depth=1)
    assert off["m.carriage"] == off["m.carriage.plate"] == off["m.carriage.block"] == (50.0, 0.0, 0.0)
    assert skipped == []
    assert offsets(nested(), depth=2) == offsets(nested())


def test_a_failed_plan_moves_none_of_its_children():
    top, sub = nested()
    stuck = ExplodeNode("m.carriage", rotation=ROT_Z90, passed=False, steps=sub.steps)
    off, skipped = offsets([top, stuck])
    assert off["m.carriage.plate"] == off["m.carriage.block"] == (50.0, 0.0, 0.0)  # still rides with its parent
    assert skipped == [("m.carriage.block", FAILED), ("m.carriage.plate", FAILED)]


def test_no_plan_none_direction_flexible_and_unnamed_are_reported():
    node = ExplodeNode("a", children=("base", "board", "belt", "loose", "b"), flexible=("belt",),
                       steps=(ExplodeStep("base", direction=Z, travel=1.0),
                              ExplodeStep("board", companions=("b",), direction=None, travel=0.0),
                              ExplodeStep("belt", direction=Z, travel=7.0)))
    off, skipped = offsets({"a": node, "a.b": ExplodeNode("a.b", has_plan=False, children=("x", "y"))})
    assert all(v == (0.0, 0.0, 0.0) for v in off.values())
    assert skipped == [("a.b", NO_WAY), ("a.b.x", NO_PLAN), ("a.b.y", NO_PLAN), ("a.belt", FLEXIBLE),
                       ("a.board", NO_WAY), ("a.loose", NO_STEP)]


def test_a_flexible_part_carries_nothing():
    node = ExplodeNode("a", flexible=("belt",), steps=(ExplodeStep("base", direction=Z, travel=1.0),
                                                       ExplodeStep("belt", direction=Z, travel=7.0),
                                                       ExplodeStep("cap", direction=Z, travel=2.0)))
    off, _ = offsets([node])
    assert off["a.belt"] == (0.0, 0.0, 0.0)
    assert off["a.cap"] == (0.0, 0.0, 2.0)


def test_a_negative_travel_is_refused():
    node = ExplodeNode("a", steps=(ExplodeStep("base", direction=Z, travel=1.0),
                                   ExplodeStep("cap", direction=Z, travel=-2.0)))
    with pytest.raises(AicadError):
        offsets([node])


def test_level_offsets_are_in_the_assembly_axes():
    local, out = level_offsets(nested()[1])
    assert local == {"block": (20.0, 0.0, 0.0)} and out == []


def test_an_already_off_companion_moves_with_its_step_and_is_not_reported():
    # build_order.try_off: the cap came off with the lid, so it has its own step (direction None) and is the lid's
    # companion
    node = ExplodeNode("a", steps=(ExplodeStep("base", direction=Z, travel=1.0),
                                   ExplodeStep("cap", direction=None, travel=0.0),
                                   ExplodeStep("lid", companions=("cap",), direction=Z, travel=3.0)))
    off, skipped = offsets([node])
    assert off["a.cap"] == off["a.lid"] == (0.0, 0.0, 3.0)
    assert skipped == []


def test_a_flexible_step_one_keeps_its_companions_as_the_base():
    node = ExplodeNode("a", flexible=("cable",),
                       steps=(ExplodeStep("cable", companions=("clip",), direction=Z, travel=1.0),
                              ExplodeStep("cover", direction=Z, travel=2.0)))
    off, skipped = offsets([node])
    assert off["a.clip"] == off["a.cable"] == (0.0, 0.0, 0.0)
    assert off["a.cover"] == (0.0, 0.0, 2.0)
    assert skipped == [("a.cable", FLEXIBLE)]


def _step(**kw):
    return ExplodeNode("a", steps=(ExplodeStep("base", direction=Z, travel=1.0), ExplodeStep("cap", **kw)))


@pytest.mark.parametrize("node", [
    _step(direction=("x", 0, 1), travel=1.0),  # not numbers
    _step(direction=(0.0, 1.0), travel=1.0),  # not three
    _step(direction=5.0, travel=1.0),  # not a vector
    _step(direction=Z, travel=None),  # no travel
    _step(direction=Z, travel=float("nan")),
    _step(direction=Z, travel=-2.0),
    _step(direction=(0.0, 0.0, 2.0), travel=1.0),  # not a unit vector
    _step(direction=(0.0, 0.0, 1.0 + 1e-4), travel=1.0),
    ExplodeNode("a", rotation=((1.0, 0.0), (0.0, 1.0)), steps=stack().steps),  # not 3x3
    ExplodeNode("a", rotation=None, steps=stack().steps),
    ExplodeNode("a", steps=(ExplodeStep("base", companions="foot", direction=Z, travel=1.0),)),  # a str, not names
    ExplodeNode("a", children=("base",), steps=stack().steps),  # steps name children not listed
    ExplodeNode("a", children=("base",), flexible=("belt",), steps=stack().steps[:1]),
], ids=lambda n: repr(n)[:60])
def test_malformed_input_is_bad_render_args(node):
    with pytest.raises(AicadError) as e:
        offsets([node])
    assert e.value.code == "bad-render-args"


def test_a_node_its_parent_does_not_list_is_refused():
    top, sub = nested()
    orphan = ExplodeNode("m.frame.bracket", steps=(ExplodeStep("bolt", direction=Z, travel=1.0),))
    with pytest.raises(AicadError) as e:
        offsets([top, sub, orphan])
    assert e.value.code == "bad-render-args" and "m.frame.bracket" in e.value.message
    deep = ExplodeNode("m.nowhere.bracket", steps=orphan.steps)  # no node at m.nowhere either
    with pytest.raises(AicadError):
        offsets([top, sub, deep])


def test_numpy_scalars_are_accepted():
    np = pytest.importorskip("numpy")
    assert offsets(nested(), np.float64(2.0), np.int64(1)) == offsets(nested(), 2.0, 1)
    assert offsets([stack()], np.float32(1.0))[0]["a.top"] == (0.0, 0.0, 20.0)
