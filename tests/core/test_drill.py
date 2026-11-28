"""Matched holes (spec 2026-10-29-aicad-matched-holes-design.md §2, §3, §7): `drill(target, name, spec, under=...)`,
an assembly's step that drills its target where a placed mate's holes are, recorded as a `Holes` on the target and
cut after the placements; its refusals; the order it runs in; the cache key it gives the target."""
import math

import pytest
from hypothesis import given, strategies as st

from aicad import (M4, M5, Assembly, Box, Cut, Cylinder, Datum, Holes, Length, Part, Tool, attach, build, deg, drill,
                   hole, mm, screw_fits, xyz)
from aicad.core.graph import AicadError
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import bounds, volume_props
from aicad.hole.kernel.hole_checks import hole_axes

TOL = 1e-6
SLAB = (300, 200, 10)  # the plate: x, y, thickness (its bottom at z 0)
CORNERS = [(-40, -20), (40, 20)]  # the tray's two screws on its top, from its centre


class Plate(Part):
    process = "cnc"

    def build(self):
        self.slab = Box(SLAB[0] * mm, SLAB[1] * mm, SLAB[2] * mm)


class Tray(Part):
    """A 100 x 60 x 4 pan with clearance holes from its top, and the same holes as a hole-pattern port."""

    process = "cnc"

    def build(self):
        self.pan = Box(100 * mm, 60 * mm, 4 * mm)
        self.screws = Holes(hole.clearance(M4), at=[(u * mm, v * mm) for u, v in CORNERS]).through(self.pan.top)
        self.port("mount", self.screws)
        self.port("foot", self.pan.bottom)


class Foot(Part):
    """A 20mm cube with its stud's frame on its top (a frame port: one hole on its axis)."""

    process = "cnc"

    def build(self):
        self.block = Box(20 * mm, 20 * mm, 20 * mm)
        self.top_frame = Datum.frame(at=(0 * mm, 0 * mm, 20 * mm))
        self.port("screw", self.top_frame)


class Bay(Assembly):
    x: Length = 50 * mm
    y: Length = 20 * mm

    def build(self):
        self.base = Plate()
        self.tray = Tray().at(self.x, self.y, SLAB[2] * mm, turn=30 * deg)
        drill(self.base, "tray_taps", hole.tapped(M4), under=self.tray.screws)

    def checks(self):
        yield screw_fits(M4, 12 * mm, through=self.tray.screws, into=self.base.tray_taps)


def _axes(built, part_name, holes):
    node = built.children[part_name]
    return [(node.to_world(a.point), a.direction if node.placement is None else _turned(node, a.direction))
            for a in hole_axes(node, holes)]


def _turned(node, v):
    from aicad.kernel.drill import _direction

    return _direction(node.placement, v)


def _xy(axes):
    return [(round(p[0], 6), round(p[1], 6)) for p, _ in axes]


def _volume(built, name):
    return volume_props(built.children[name].body.shape).Mass()


def _error(part) -> AicadError:
    with pytest.raises(AicadError) as info:
        evaluate(part)
    return info.value


def _recording_error(part) -> AicadError:
    with pytest.raises(AicadError) as info:
        part.record()
    return info.value


# --- what it records and where the holes go ---------------------------------------------------------------------


def test_a_drill_records_a_holes_feature_on_the_target_named_as_given():
    bay = Bay()
    bay.record()
    taps = bay.base.tray_taps
    assert isinstance(taps, Holes) and taps.path == "bay.base.tray_taps" and taps in bay.base.features
    assert taps._matched.target is bay.base and taps._matched.under == (bay.tray.screws,)
    assert str(taps.spec) == "hole.tapped(M4)"
    assert evaluate(Plate()).body is not None and volume_props(evaluate(Plate()).body.shape).Mass() == pytest.approx(
        math.prod(SLAB), rel=1e-9)  # the part built alone has no drills


def test_the_holes_land_on_the_mates_hole_axes_and_go_through_the_plate():
    bay = Bay()
    built = evaluate(bay)
    mate = _axes(built, "tray", bay.tray.screws)
    drilled = _axes(built, "base", bay.base.tray_taps)
    assert _xy(drilled) == pytest.approx(_xy(mate), abs=TOL)
    for p, d in drilled:
        assert p[2] == pytest.approx(SLAB[2], abs=TOL) and d == pytest.approx((0, 0, -1), abs=TOL)
    assert _volume(built, "base") < math.prod(SLAB) - 2 * math.pi * 1.6 ** 2 * SLAB[2] * 0.9  # two M4 tap drills
    frame = built.children["base"].drilled[(bay.base.tray_taps, None)]
    assert frame.n == pytest.approx((0, 0, 1), abs=TOL)


def test_a_screw_through_the_mate_into_the_drilled_taps_fits_and_the_build_is_clean():
    result = build(Bay())
    assert result.ok, str(result)
    assert [c.status for c in result.checks] == ["pass"], str(result)
    assert not [d for d in result.diagnostics if d.level in ("error", "warning")], str(result)


def test_far_side_drills_from_under_with_its_counterbore_there():
    class Under(Assembly):
        def build(self):
            self.base = Plate()
            self.tray = Tray().at(0 * mm, 0 * mm, SLAB[2] * mm)
            drill(self.base, "tray_holes", hole.clearance(M4, seat="counterbore"), under=self.tray.screws,
                  side="far")

    bay = Under()
    built = evaluate(bay)
    frame = built.children["base"].drilled[(bay.base.tray_holes, None)]
    assert frame.n == pytest.approx((0, 0, -1), abs=TOL) and frame.origin[2] == pytest.approx(0, abs=TOL)
    drilled = _axes(built, "base", bay.base.tray_holes)
    assert _xy(drilled) == pytest.approx([(-40, -20), (40, 20)], abs=TOL)
    assert all(d == pytest.approx((0, 0, 1), abs=TOL) for _, d in drilled)
    seats = built.faces(bay.base.tray_holes.seat)
    assert len(seats) > 0
    assert max(bounds(f.face)[5] for f in seats) < SLAB[2] / 2  # the counterbore at the bottom


def test_depth_makes_a_blind_hole_and_a_spec_depth_pair_is_taken():
    class Blind(Assembly):
        def build(self):
            self.base = Plate()
            self.tray = Tray().at(-60 * mm, 0 * mm, SLAB[2] * mm)
            self.other = Tray().at(60 * mm, 0 * mm, SLAB[2] * mm)
            drill(self.base, "taps", hole.tapped(M4), 6 * mm, under=self.tray.screws)
            drill(self.base, "pair", (hole.tapped(M5), 7 * mm), under=self.other.mount, side="far")

    bay = Blind()
    built = evaluate(bay)
    assert bay.base.taps.depth == 6 and bay.base.pair.depth == 7
    bottoms = built.faces(bay.base.taps.bottom)
    assert len(bottoms) == 2
    assert all(bounds(f.face)[2] == pytest.approx(SLAB[2] - 6, abs=1e-4) for f in bottoms)
    bottoms = built.faces(bay.base.pair.bottom)
    assert all(bounds(f.face)[2] == pytest.approx(7, abs=1e-4) for f in bottoms)


def test_a_turned_mate_attached_to_the_plates_face_is_drilled_under_wherever_it_lands():
    class Attached(Assembly):
        def build(self):
            self.base = Plate().at(10 * mm, -5 * mm, 0 * mm, turn=90 * deg)
            self.tray = Tray()
            attach(self.tray.foot, to=self.base.facing("+z"), at=xyz(x=60 * mm, y=-30 * mm), turn=45 * deg)
            drill(self.base, "taps", hole.tapped(M4), under=self.tray.screws)

    bay = Attached()
    built = evaluate(bay)
    assert _xy(_axes(built, "base", bay.base.taps)) == pytest.approx(_xy(_axes(built, "tray", bay.tray.screws)),
                                                                     abs=TOL)


def test_a_list_of_mates_is_one_feature_with_holes_in_list_order_and_a_frame_port_is_one_hole():
    class Many(Assembly):
        def build(self):
            self.base = Plate()
            self.a = Tray().at(-80 * mm, 0 * mm, SLAB[2] * mm)
            self.b = Tray().at(80 * mm, 30 * mm, SLAB[2] * mm, turn=90 * deg)
            self.feet = [Foot().at(x * mm, y * mm, -20 * mm) for x, y in ((-120, -80), (120, 80))]
            drill(self.base, "taps", hole.tapped(M4), under=[self.b.mount, self.a.screws])
            drill(self.base, "foot_taps", hole.tapped(M5), 8 * mm, under=[f.screw for f in self.feet])

    bay = Many()
    built = evaluate(bay)
    want = _xy(_axes(built, "b", bay.b.screws)) + _xy(_axes(built, "a", bay.a.screws))
    assert _xy(_axes(built, "base", bay.base.taps)) == pytest.approx(want, abs=TOL)
    feet = _axes(built, "base", bay.base.foot_taps)
    assert _xy(feet) == pytest.approx([(-120, -80), (120, 80)], abs=TOL)
    assert all(p[2] == pytest.approx(0, abs=TOL) and d == pytest.approx((0, 0, 1), abs=TOL) for p, d in feet)


def test_a_drill_written_before_its_mate_is_placed_runs_after_it_and_after_a_later_cut():
    class Pocket(Tool):
        def build(self):
            self.block = Box(30 * mm, 30 * mm, 20 * mm)

    class Late(Assembly):
        def build(self):
            self.base = Plate()
            self.tray = Tray()
            drill(self.base, "taps", hole.tapped(M4), under=self.tray.screws)
            attach(self.tray.foot, to=self.base.facing("+z"), at=xyz(x=-50 * mm, y=40 * mm))
            self.pocket = Pocket().at(100 * mm, -60 * mm, -5 * mm)
            self.cut = Cut(self.base, by=self.pocket)

    bay = Late()
    built = evaluate(bay)
    assert _xy(_axes(built, "base", bay.base.taps)) == pytest.approx([(-90, 20), (-10, 60)], abs=TOL)
    assert len(built.faces(bay.base.taps.wall)) >= 2 and len(built.faces(bay.cut.faces)) > 0


def test_the_drilled_body_is_cached_under_a_key_that_covers_the_mates_place():
    from aicad.cache import BuildCache

    cache = BuildCache(None)
    first = build(Bay(), cache=cache, checks=False)
    assert first.ok, str(first)
    assert "bay.base.tray_taps" in first.cache["misses"]
    second = build(Bay(), cache=cache, checks=False)
    assert "bay.base.tray_taps" in second.cache["hits"]
    assert _volume(second.built, "base") == pytest.approx(_volume(first.built, "base"), rel=1e-9)
    assert len(second.built.faces(second.built.part.base.tray_taps.wall)) > 0
    moved = build(Bay(x=60 * mm), cache=cache, checks=False)
    assert "bay.base.tray_taps" in moved.cache["misses"]
    axes = _axes(moved.built, "base", moved.built.part.base.tray_taps)
    assert _xy(axes) == pytest.approx(_xy(_axes(moved.built, "tray", moved.built.part.tray.screws)), abs=TOL)


class _Slot(Tool):
    def build(self):
        self.peg = Cylinder(10 * mm, 20 * mm)


class CutBay(Bay):
    """`Bay` with its plate cut by an assembly `Cut` before the drill: the drilled body carries the cut's tags."""

    def build(self):
        self.base = Plate()
        self.slot = _Slot().at(-100 * mm, -60 * mm, 0 * mm)
        self.notch = Cut(self.base, by=self.slot)
        self.tray = Tray().at(self.x, self.y, SLAB[2] * mm, turn=30 * deg)
        drill(self.base, "tray_taps", hole.tapped(M4), under=self.tray.screws)


def test_a_drill_of_a_body_an_assembly_cut_is_stored_and_hit_by_a_later_build(tmp_path):
    """The router's base, cut by `zc_mount` before its sixteen drills, missed the cache for every drill on every
    build: storing the drilled body could not name the cut's tags, so it was never stored. Built in a fresh cache over
    the same directory (as a second `aicad build` is), the drill hits and its body carries the cut's faces."""
    from aicad.cache import BuildCache

    first = build(CutBay(), cache=BuildCache(tmp_path), checks=False)
    assert first.ok, str(first)
    assert "cut_bay.base.tray_taps" in first.cache["misses"]
    second = build(CutBay(), cache=BuildCache(tmp_path), checks=False)
    assert "cut_bay.base.tray_taps" in second.cache["hits"], second.cache
    assert _volume(second.built, "base") == pytest.approx(_volume(first.built, "base"), rel=1e-9)
    assert len(second.built.faces(second.built.part.notch.faces)) > 0
    assert len(second.built.faces(second.built.part.base.tray_taps.wall)) > 0


_TWICE = """
import json, sys
from aicad import build
from aicad.cache import BuildCache
from tests.core.test_drill import CutBay
runs = [build(CutBay(), cache=BuildCache(sys.argv[1]), checks=False) for _ in range(int(sys.argv[2]))]
print(json.dumps([r.cache for r in runs]))
"""


def _builds(directory, times: int, seed: str) -> list[dict]:
    import json
    import os
    import subprocess
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    out = subprocess.run([sys.executable, "-c", _TWICE, str(directory), str(times)], cwd=root, capture_output=True,
                         text=True, env={**os.environ, "PYTHONHASHSEED": seed}, check=True)
    return json.loads(out.stdout.strip().splitlines()[-1])


def test_a_fresh_process_hits_every_part_on_its_second_build_and_a_later_process_on_its_first(tmp_path):
    """Two regressions behind the router's warm rebuild missing: in a fresh process the first recording loaded the
    built-in kits, whose import-time profile reads (the mech kit's worm reading `gear_backlash`) were noted as the
    part's, so its second build in that process missed; and a cut-then-drilled body was never stored. Another process,
    under another hash seed, then hits every part from the disk cache."""
    first, second = _builds(tmp_path, 2, "1")
    assert first["hits"] == [] and "cut_bay.base.tray_taps" in first["misses"]
    assert second["misses"] == [], second
    (later,) = _builds(tmp_path, 1, "2")
    assert later["misses"] == [] and sorted(later["hits"]) == sorted(first["misses"]), later


def test_a_part_exported_by_a_sub_assembly_is_drilled_where_it_stands():
    class Holder(Assembly):
        def build(self):
            self.plate = Plate().at(20 * mm, 0 * mm, 0 * mm)
            self.port("plate", self.plate)

    class Outer(Assembly):
        def build(self):
            self.sub = Holder().at(0 * mm, 10 * mm, 0 * mm, turn=90 * deg)
            self.tray = Tray().at(-30 * mm, 40 * mm, SLAB[2] * mm)
            drill(self.sub.plate, "taps", hole.tapped(M4), under=self.tray.screws)

    bay = Outer()
    built = evaluate(bay)
    node = built.children["sub"].children["plate"]
    axes = [node.to_world(a.point) for a in hole_axes(node, bay.sub.plate.taps)]
    assert [(round(p[0], 6), round(p[1], 6)) for p in axes] == pytest.approx(
        _xy(_axes(built, "tray", bay.tray.screws)), abs=TOL)


# --- refusals ---------------------------------------------------------------------------------------------------


def _drilled_with(**kwargs):
    """An assembly whose build() drills as `kwargs` say (`target`, `spec`, `under`, `name`, `side`)."""

    class Odd(Assembly):
        def build(self):
            self.base = Plate()
            self.tray = Tray().at(0 * mm, 0 * mm, SLAB[2] * mm)
            self.posts = Foot().at_each([(x * mm, 0 * mm) for x in (-100, 100)])
            self.cutter = Pocket().at(0 * mm, 0 * mm, 0 * mm)
            self.sub = Sub()
            args = {"target": self.base, "name": "taps", "spec": hole.tapped(M4), "under": self.tray.screws,
                    "side": "near"}
            args.update({k: v(self) if callable(v) else v for k, v in kwargs.items()})
            drill(args["target"], args["name"], args["spec"], under=args["under"], side=args["side"])

    return Odd()


class Pocket(Tool):
    def build(self):
        self.block = Box(10 * mm, 10 * mm, 10 * mm)


class Sub(Assembly):
    def build(self):
        self.plate = Plate().at(0 * mm, 0 * mm, -100 * mm)


@pytest.mark.parametrize("kwargs, code, words", [
    ({"target": lambda a: a.posts[0]}, "bad-drill", "an instance of a part pattern"),
    ({"target": lambda a: a.posts}, "bad-drill", "is a part pattern"),
    ({"target": lambda a: a.cutter}, "bad-drill", "is a Tool"),
    ({"target": lambda a: a.sub}, "bad-drill", "is an Assembly"),
    ({"target": lambda a: Plate()}, "bad-drill", "the target is a part of"),
    ({"spec": 4 * mm}, "bad-drill", "a plain diameter"),
    ({"name": "slab"}, "duplicate-name", "already defined"),
    ({"name": "_x"}, "bad-drill", "public Python identifier"),
    ({"side": "under"}, "bad-drill", "side="),
    ({"under": []}, "bad-drill", "under= is empty"),
    ({"under": lambda a: a.tray.foot}, "bad-drill", "a face port"),
    ({"under": lambda a: a.base.slab}, "bad-drill", "under= takes"),
    ({"under": lambda a: [a.tray.screws, a.tray.screws]}, "bad-drill", "twice"),
])
def test_a_drill_is_refused_where_it_is_recorded(kwargs, code, words):
    err = _recording_error(_drilled_with(**kwargs))
    assert err.code == code and words in err.message, err.message
    assert err.source is not None and "test_drill.py" in err.source


def test_a_drill_of_the_targets_own_holes_is_refused():
    class Self(Assembly):
        def build(self):
            self.tray = Tray()
            self.base = Plate()
            drill(self.tray, "taps", hole.tapped(M4), under=self.tray.screws)

    err = _recording_error(Self())
    assert err.code == "bad-drill" and "own" in err.message


def test_a_drill_outside_an_assemblys_build_is_refused():
    class Lonely(Part):
        def build(self):
            self.slab = Box(10 * mm, 10 * mm, 10 * mm)
            drill(self, "taps", hole.tapped(M4), under=[])

    err = _recording_error(Lonely())
    assert err.code == "bad-drill" and "Assembly's build()" in err.message
    with pytest.raises(AicadError) as info:
        drill(Plate(), "taps", hole.tapped(M4), under=[])
    assert info.value.code == "bad-drill"


def test_a_mate_off_the_plate_or_tilted_to_it_is_refused_when_evaluated():
    class Off(Assembly):
        def build(self):
            self.base = Plate()
            self.tray = Tray().at(400 * mm, 0 * mm, SLAB[2] * mm)
            drill(self.base, "taps", hole.tapped(M4), under=self.tray.screws)

    err = _error(Off())
    assert err.code == "bad-drill" and "meets no face of off.base" in err.message, err.message

    class Tilted(Assembly):
        def build(self):
            self.base = Plate()
            self.tray = Tray().at(0 * mm, 0 * mm, 40 * mm, axis=(0.2, 0, 1))
            drill(self.base, "taps", hole.tapped(M4), under=self.tray.screws)

    err = _error(Tilted())
    assert err.code == "bad-drill" and "not square" in err.message, err.message


def test_holes_that_start_on_two_levels_are_refused():
    class Stepped(Part):
        process = "cnc"

        def build(self):
            self.slab = Box(300 * mm, 200 * mm, 10 * mm)
            self.step = Box(100 * mm, 200 * mm, 5 * mm).on(self.slab.top, offset=(100 * mm, 0 * mm))

    class Two(Assembly):
        def build(self):
            self.base = Stepped()
            self.a = Tray().at(-100 * mm, 0 * mm, 10 * mm)
            self.b = Tray().at(100 * mm, 0 * mm, 15 * mm)
            drill(self.base, "taps", hole.tapped(M4), under=[self.a.screws, self.b.screws])

    err = _error(Two())
    assert err.code == "bad-drill" and "one plane" in err.message, err.message


# --- fuzz: the holes land on the mate's axes ---------------------------------------------------------------------


@given(x=st.floats(-90, 90), y=st.floats(-50, 50),
       turn=st.one_of(st.sampled_from([0.0, 90.0, 180.0, 270.0]), st.floats(0, 360)),
       picks=st.lists(st.integers(0, 11), min_size=1, max_size=6, unique=True), far=st.booleans())
def test_fuzz_the_drilled_holes_axes_are_the_mates(x, y, turn, picks, far):
    spots = [(u, v) for u in (-40, -15, 15, 40) for v in (-20, 0, 20)]  # 12 spots on the tray, 15mm apart or more
    at = [(spots[i][0] * mm, spots[i][1] * mm) for i in picks]

    class Pan(Part):
        process = "cnc"

        def build(self):
            self.pan = Box(100 * mm, 60 * mm, 4 * mm)
            self.screws = Holes(hole.clearance(M4), at=at).through(self.pan.top)

    class Fuzzed(Assembly):
        def build(self):
            self.base = Plate().at(3 * mm, -2 * mm, 0 * mm, turn=15 * deg)
            self.tray = Pan()
            attach(self.tray.facing("-z"), to=self.base.facing("+z"), at=xyz(x=x * mm, y=y * mm), turn=turn * deg)
            drill(self.base, "taps", hole.tapped(M4), under=self.tray.screws, side="far" if far else "near")

    bay = Fuzzed()
    built = evaluate(bay)
    mate = _axes(built, "tray", bay.tray.screws)
    drilled = _axes(built, "base", bay.base.taps)
    assert len(drilled) == len(picks)
    for (p, d), (q, e) in zip(drilled, mate):
        assert (p[0], p[1]) == pytest.approx((q[0], q[1]), abs=TOL)
        assert p[2] == pytest.approx(0 if far else SLAB[2], abs=TOL)
        assert d == pytest.approx((0, 0, 1) if far else (0, 0, -1), abs=TOL)


def test_a_drill_goes_in_after_every_cut_so_a_face_read_off_the_part_sees_a_later_pocket():
    """Review 2: a post on the base's outer face waits for every cut on it, and the drills come after the cuts and
    the parts standing on the base, whatever order they are written in. So a pocket cut after a drill, under a post on
    the base's top, puts the post on the pocket's floor (it once stood 2mm up, on the top as it was)."""
    class Pit(Tool):
        approach = "-z"

        def build(self):
            self.body = Box(60 * mm, 60 * mm, 4 * mm)

    class Stand(Assembly):
        def build(self):
            self.base = Plate()
            self.tray = Tray().at(80 * mm, 50 * mm, SLAB[2] * mm)
            drill(self.base, "taps", hole.tapped(M4), under=self.tray.screws)
            self.pocket = Pit().at(0 * mm, 0 * mm, 8 * mm)
            self.pocketed = Cut(self.base, by=self.pocket)
            self.post = Foot()
            attach(self.post.facing("-z"), to=self.base.facing("+z", at=xyz(x=0 * mm, y=0 * mm)))

    assert bounds(evaluate(Stand()).children["post"].body.shape)[2] == pytest.approx(8, abs=1e-4)
