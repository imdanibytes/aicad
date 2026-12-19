"""X1 Task 2: the pure exploded-view offsets (`aicad.explode`, spec §2), by worked examples: a part rides with its
supports (whichever way they went, unless back against its own way) and a part it passes that goes its way, its shown
distance cut to its extent plus a gap and to a third of the assembly, raised to clear a part it passes over."""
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
    shown,
)

Z, X, MX = (0.0, 0.0, 1.0), (1.0, 0.0, 0.0), (-1.0, 0.0, 0.0)
ROT_Z90 = ((0.0, -1.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0))  # +x -> +y


def _close(a, b):
    return all(abs(x - y) < 1e-9 for x, y in zip(a, b))


def stack():
    return ExplodeNode("a", steps=(ExplodeStep("base", direction=Z, travel=10.0),
                                   ExplodeStep("mid", direction=Z, travel=10.0, supports=("base",)),
                                   ExplodeStep("top", direction=Z, travel=10.0, supports=("mid",))))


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
                                   ExplodeStep("block", direction=Z, travel=8.0, supports=("base",)),
                                   ExplodeStep("side", direction=MX, travel=3.0, supports=("base",)),
                                   ExplodeStep("lid", direction=Z, travel=2.0, supports=("block", "side")),
                                   ExplodeStep("pin", direction=X, travel=4.0, supports=("side",))))
    off, _ = offsets([node])
    assert off["a.base"] == (0.0, 0.0, 0.0)
    assert off["a.block"] == (0.0, 0.0, 8.0)
    assert off["a.side"] == (-3.0, 0.0, 0.0)
    assert off["a.lid"] == (0.0, 0.0, 10.0)  # rides on the block, not on the side plate
    assert off["a.pin"] == (4.0, 0.0, 0.0)  # +x is not -x


def test_feet_on_the_base_alone_sit_level():
    """Five feet fitted one after another, each joined to the base only: no staircase (the router's feet were at
    0/30/61/91/122mm when a part rode every earlier part going its way)."""
    feet = tuple(ExplodeStep(f"foot{i}", direction=Z, travel=30.0, supports=("base",)) for i in range(5))
    plate = ExplodeStep("plate", direction=Z, travel=12.0, supports=tuple(f"foot{i}" for i in range(5)))
    off, _ = offsets([ExplodeNode("a", steps=(ExplodeStep("base", direction=Z, travel=1.0), *feet, plate))])
    assert {off[f"a.foot{i}"] for i in range(5)} == {(0.0, 0.0, 30.0)}
    assert off["a.plate"] == (0.0, 0.0, 42.0)  # on the feet, once


def test_feet_with_a_foot_as_step_one_sit_level_and_unmoved():
    """The router's case: a foot is step 1 and the other feet rest on nothing fitted before them (supports `()`): they
    are co-bases and stay put with it; the base on them lifts its own distance, once."""
    feet = tuple(ExplodeStep(f"foot{i}", direction=Z, travel=30.4, supports=()) for i in range(1, 5))
    base = ExplodeStep("base", direction=Z, travel=21.7, supports=tuple(f"foot{i}" for i in range(5)))
    node = ExplodeNode("r", steps=(ExplodeStep("foot0", direction=Z, travel=30.4, supports=()), *feet, base))
    off, skipped = offsets([node])
    assert {off[f"r.foot{i}"] for i in range(5)} == {(0.0, 0.0, 0.0)} and skipped == []
    assert off["r.base"] == (0.0, 0.0, 21.7)


def test_unknown_supports_ride_nothing_and_still_move():
    node = ExplodeNode("a", steps=(ExplodeStep("base", direction=Z, travel=1.0),
                                   ExplodeStep("mid", direction=Z, travel=10.0, supports=None),
                                   ExplodeStep("top", direction=Z, travel=10.0, supports=None)))
    off, _ = offsets([node])
    assert off["a.mid"] == off["a.top"] == (0.0, 0.0, 10.0)


def test_a_cover_is_shown_clear_of_the_board_it_passes():
    """A cover and a board both on the base, not touching: the cover's sweep passes the board. Its capped distance
    (the 18mm a third of a 60mm assembly gives) would leave it through the board; it is raised to clear the board's
    box (25mm) and a gap, past the board as placed when the board goes another way, past where it goes when it goes
    the same way (the cover rides it)."""
    def node(board_way):
        return ExplodeNode("a", size=60.0, steps=(
            ExplodeStep("base", direction=Z, travel=1.0),
            ExplodeStep("board", direction=board_way, travel=5.0, supports=("base",)),
            ExplodeStep("cover", direction=Z, travel=40.0, supports=("base",), extent=33.0,
                        passes=(("board", 25.0),))))
    off, _ = offsets([node(X)])
    assert shown(40.0, 33.0, 60.0) == 18.0 and off["a.cover"] == (0.0, 0.0, 35.0)  # 25 + the 10mm gap
    off, _ = offsets([node(Z)])  # the board lifts too: the cover rides it, and clears it where it goes
    assert off["a.board"] == (0.0, 0.0, 5.0) and off["a.cover"] == (0.0, 0.0, 40.0)


def test_a_part_rides_only_its_supports():
    """A screw joined to the bed (step 1) only, fitted after a carriage that slid far its way: it does not ride the
    carriage (the router's y screw at -980mm)."""
    node = ExplodeNode("a", steps=(ExplodeStep("bed", direction=Z, travel=1.0),
                                   ExplodeStep("car", direction=MX, travel=200.0, supports=("bed",)),
                                   ExplodeStep("screw", direction=MX, travel=15.0, supports=("bed",)),
                                   ExplodeStep("nut", direction=MX, travel=5.0, supports=("screw", "gone"))))
    off, _ = offsets([node])
    assert off["a.screw"] == (-15.0, 0.0, 0.0)
    assert off["a.nut"] == (-20.0, 0.0, 0.0)  # on the screw; a support no step names adds nothing


def test_a_support_fitted_with_a_companion_or_later_is_read_by_its_step():
    node = ExplodeNode("a", steps=(ExplodeStep("base", direction=Z, travel=1.0),
                                   ExplodeStep("lid", companions=("knob",), direction=Z, travel=4.0,
                                               supports=("base",)),
                                   ExplodeStep("cap", direction=Z, travel=2.0, supports=("knob", "later")),
                                   ExplodeStep("later", direction=Z, travel=50.0, supports=("base",))))
    off, _ = offsets([node])
    assert off["a.cap"] == (0.0, 0.0, 6.0)  # on the knob, which is the lid's: not on a part fitted after it


def test_the_shown_distance_is_cut_to_extent_gap_and_a_third_of_the_size():
    assert shown(200.0, None, None) == 200.0  # nothing known: the true travel
    assert shown(200.0, 45.0, None) == 55.0  # its extent and the 10mm gap
    assert shown(200.0, 45.0, 1000.0) == 75.0  # the gap is 3% of a large assembly
    assert shown(552.0, 900.0, 1000.0) == 300.0  # no part further than a third of the assembly
    assert shown(5.0, 45.0, 1000.0) == 5.0  # never more than the travel
    assert shown(50.0, 100.0, 20.0) == 10.0  # a small assembly's cap is the gap at least
    node = ExplodeNode("a", size=1000.0, steps=(ExplodeStep("rail", direction=Z, travel=1.0),
                                                ExplodeStep("car", direction=X, travel=200.0, supports=("rail",),
                                                            extent=45.0)))
    assert offsets([node])[0]["a.car"] == (75.0, 0.0, 0.0)


def test_a_part_rides_its_support_whichever_way_that_went():
    """The router's left side plate rests on the gantry (lifted off +z, on the base) and slides off -x: it goes up with
    the gantry, then its own way; it never rides a support that went against its own way (the pin)."""
    node = ExplodeNode("a", steps=(ExplodeStep("base", direction=Z, travel=1.0),
                                   ExplodeStep("gantry", direction=Z, travel=50.0, supports=("base",)),
                                   ExplodeStep("left", direction=MX, travel=20.0, supports=("gantry",)),
                                   ExplodeStep("pin", direction=X, travel=4.0, supports=("left",)),
                                   ExplodeStep("cap", direction=Z, travel=5.0, supports=("gantry", "left"))))
    off, _ = offsets([node])
    assert off["a.left"] == (-20.0, 0.0, 50.0)
    assert off["a.pin"] == (4.0, 0.0, 0.0)  # left went -x: against the pin's +x
    assert off["a.cap"] == (-20.0, 0.0, 55.0)  # both as far along +z: the further one, the side plate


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
    _step(direction=Z, travel=1.0, supports="base"),  # a str, not names
    _step(direction=Z, travel=1.0, extent=-1.0),
    _step(direction=Z, travel=1.0, extent=float("inf")),
    ExplodeNode("a", size=float("nan"), steps=stack().steps),
    ExplodeNode("a", size=-3.0, steps=stack().steps),
    _step(direction=Z, travel=1.0, passes=("base", 3.0)),  # not pairs
    _step(direction=Z, travel=1.0, passes=(("base", float("nan")),)),
    _step(direction=Z, travel=1.0, passes=((3.0, "base"),)),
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
