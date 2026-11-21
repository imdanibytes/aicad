"""F1 Task 2 (spec §1.3, the feasibility study §4): every screw's length by rule C (2·d into tapped aluminium, 1·d
into steel, capped by a blind floor and a through tap's part, else the longest that engages min_engagement, short),
a declared screw_fits length winning, the graph's screws counted with reach(empty=)'s holes left out, the clip mount's
hole, and the screws a bought part brings."""
import pytest

from aicad import M5, Assembly, Box, Holes, Part, build, hole, mm, reach, screw_fits, xyz
from aicad.parts import Clip, Foot
from aicad.kits.mech import Coupler
from aicad.hole.checks import derived_length
from aicad.kernel.fab_screws import fasteners, screw_rows, supplied_rows


# --- the rule, pure ---------------------------------------------------------------------------------------------

@pytest.mark.parametrize("grip, target, cap, want", [
    (3.5, 6.0, None, (10.0, False)),    # the rails' M3 into the beds' taps: 96 M3x10
    (27.5, 12.0, None, (40.0, False)),  # BK10/BF10's M6 into the beds: M6x40
    (6.5, 10.0, 12.0, (16.0, True)),    # the stage mounts: 20 would stand out of the 12mm plate
    (2.8, 10.0, 10.0, (12.0, True)),    # the brackets' down M5: the 10mm floor
    (11.8, 10.0, 10.0, (20.0, True)),   # the spoilboard's fix
])
def test_rule_c_on_the_routers_joints(grip, target, cap, want):
    assert derived_length(M5, grip, target, 5.0, cap) == want


def test_nothing_fits_is_none_and_short():
    assert derived_length(M5, 6.0, 10.0, 5.0, 4.0) == (None, True)


def test_an_inch_screw_has_no_metric_length():
    from aicad.catalog.data import UNC6_32 as inch  # the catalogue has no bolts() listing: its 6-32, by name
    assert derived_length(inch, 3.0, 6.0, 6.0, None) == (None, True)


# --- fixtures -----------------------------------------------------------------------------------------------------

class Block(Part):
    """40 x 40 x 20 under z 0, an M5 tap down its top `depth` deep (None: through)."""
    process = "cnc"
    material = "aluminium_6061"
    depth = 12.0

    def build(self):
        self.body = Box(40 * mm, 40 * mm, 20 * mm).at(0 * mm, 0 * mm, -20 * mm)
        d = None if self.depth is None else self.depth * mm
        self.taps = (Holes(hole.tapped(M5), d, at=[xyz(x=0 * mm, y=0 * mm)]) if d is not None
                     else Holes(hole.tapped(M5), at=[xyz(x=0 * mm, y=0 * mm)])).through(self.body.top)


class SteelBlock(Block):
    material = "steel"


class Plate(Part):
    """40 x 40 x `t` on z 0, an M5 clearance hole through it."""
    process = "cnc"
    material = "aluminium_6061"
    t = 6.0

    def build(self):
        self.body = Box(40 * mm, 40 * mm, self.t * mm)
        self.holes = Holes(hole.clearance(M5), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.body.top)


def _joint(block=Block, plate=Plate, declare=None):
    """`block` and `plate` a class, or a dict of class attributes over `Block`'s or `Plate`'s; `declare` returns one
    declaration or a list of them."""
    block = type("B", (Block,), block) if isinstance(block, dict) else block
    plate = type("P", (Plate,), plate) if isinstance(plate, dict) else plate

    class J(Assembly):
        def build(self):
            self.block = block()
            self.plate = plate()

        def checks(self):
            if declare is not None:
                got = declare(self)
                yield from (got if isinstance(got, list) else [got])

    result = build(J(), checks=False)
    assert result.ok, [d.message for d in result.diagnostics]
    return screw_rows(result.built, result.profile)


def test_into_tapped_aluminium_engages_two_d():
    rows, gaps = _joint()
    [r] = rows
    assert (r.screw.name, r.length, r.count, r.source) == ("M5", 16.0, 1, "derived"), r
    assert r.grip == pytest.approx(6.0) and r.engaged == pytest.approx(10.0) and not gaps


def test_into_steel_engages_one_d():
    [r], _ = _joint(block=SteelBlock)
    assert r.length == 12.0 and r.engaged == pytest.approx(6.0), r


def test_a_shallow_blind_tap_takes_the_longest_that_engages_min_engagement_and_says_short():
    [r], gaps = _joint(block={"depth": 8.0})
    assert r.length == 12.0 and r.note.startswith("short: engages 6mm of the 10mm target"), r
    assert not gaps


def test_no_stock_length_is_a_gap_naming_the_shortest_and_how_far_it_bottoms():
    rows, [g] = _joint(block={"depth": 4.0})
    assert not [r for r in rows if r.length is not None]
    assert g.what.startswith("no stock length fits M5 into a 4mm blind tap past a 6mm grip: shortest "), g
    assert "ClipSpec" not in g.fill and "screw_fits" in g.fill, g


def test_a_tap_through_its_part_is_capped_by_its_thickness():
    [r], _ = _joint(block={"depth": None})
    assert r.length == 16.0 and not r.note, r  # 6 + 10 within 6 + 20
    # a through tap in an 8mm part: 6 + 10 would stand out; the longest within 6 + 8 that engages 5
    class Thin(Block):
        depth = None

        def build(self):
            self.body = Box(40 * mm, 40 * mm, 8 * mm).at(0 * mm, 0 * mm, -8 * mm)
            self.taps = Holes(hole.tapped(M5), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.body.top)
    [r], _ = _joint(block=Thin)
    assert r.length == 12.0 and r.note.startswith("short"), r


def test_a_counterbored_heads_grip_starts_at_its_seat():
    class Cb(Plate):
        t = 12.0

        def build(self):
            self.body = Box(40 * mm, 40 * mm, 12 * mm)
            self.holes = Holes(hole.clearance(M5, seat="counterbore"), at=[xyz(x=0 * mm, y=0 * mm)]
                               ).through(self.body.top)
    [r], _ = _joint(plate=Cb, block={"depth": 16.0})
    flat, _ = _joint(plate={"t": r.grip}, block={"depth": 16.0})
    assert r.grip < 12.0 and r.length == flat[0].length, (r, flat)


def test_a_countersunk_hole_names_its_flat_head_iso_10642():
    from aicad import M5_FLAT

    class Cs(Plate):
        def build(self):
            self.body = Box(40 * mm, 40 * mm, 6 * mm)
            self.holes = Holes(hole.clearance(M5_FLAT, seat="countersink"), at=[xyz(x=0 * mm, y=0 * mm)]
                               ).through(self.body.top)
    rows, _ = _joint(plate=Cs, block={"depth": 16.0})
    [r] = rows
    assert (r.screw.name, r.head) == ("M5_FLAT", "flat") and r.grip < 6.0, r
    [f, _] = fasteners(rows, [], [])
    assert f.designation == f"ISO 10642 M5x{r.length:g}", f


def test_a_declared_screw_fits_wins_and_says_where_it_differs():
    rows, _ = _joint(declare=lambda a: screw_fits(M5, 20 * mm, through=a.plate.holes, into=a.block.taps))
    [r] = rows
    assert (r.length, r.source) == (20.0, "screw_fits") and r.note == "declared 20, derived 16", r


def test_holes_reach_names_empty_are_not_screws():
    class Grid(Block):
        def build(self):  # its taps named grid: a clamp grid
            self.body = Box(40 * mm, 40 * mm, 20 * mm).at(0 * mm, 0 * mm, -20 * mm)
            self.grid = Holes(hole.tapped(M5), 12 * mm, at=[xyz(x=0 * mm, y=0 * mm)]).through(self.body.top)

    rows, _ = _joint(block=Grid, declare=lambda a: reach(a.plate.holes, empty=[a.block.grid]))
    assert rows == [], rows


def test_holes_reach_leaves_empty_at_its_step_still_take_screw_fits_screws():
    """A reach's empty= is that step's: a hole a screw_fits names takes its screws in the BOM (the router's mains box,
    its four M5 left empty while the panel's screws are reached, were in no BOM row)."""
    rows, _ = _joint(declare=lambda a: [reach(a.plate.holes, empty=[a.block.taps]),
                                        screw_fits(M5, 16 * mm, through=a.plate.holes, into=a.block.taps)])
    [r] = rows
    assert (r.length, r.source, r.count) == (16.0, "screw_fits", 1), r


def test_one_row_per_joint_and_size_and_fasteners_merge_across_joints():
    rows, _ = _joint()
    [f, washers] = fasteners(rows + rows, [], [])
    assert (washers.designation, washers.qty, washers.note) == ("washers", 0, "none in the model"), washers
    assert (f.designation, f.qty, f.source) == ("ISO 4762 M5x16", 2, "derived: grip 6 + engagement 10 (rule C)"), f
    assert f.joints == ["plate–block x 2"], f.joints


# --- clips and the screws parts bring ---------------------------------------------------------------------------

def _no_base():
    """HT_MB4A without its base at the hole (spec §6 gives the catalogue's a typical one): its screw is to suit."""
    import dataclasses

    from aicad.cables.clip_catalogue import clip

    return dataclasses.replace(clip("HT_MB4A"), base=None)


class Clipped(Assembly):
    """One screwed HT_MB4A on a 6061 plate (as W2's `tests/mech/test_w2_bundle.py`), its tap blind in the plate, its
    base unpublished (`_no_base`)."""

    def build(self):
        self.base = Block()
        self.a = Clip(_no_base(), on=self.base, face="+z", at=xyz(x=10 * mm, y=10 * mm), along="x", fix="screw")


def test_a_clip_mount_records_its_tap_as_a_hole():
    from aicad.cables.kernel.clip_bodies import mount_hole
    from aicad.cables.clips import MountHole

    result = build(Clipped(), checks=False)
    h = mount_hole(result.built, result.built.part.a)  # read from the build, never written into the model
    assert isinstance(h, MountHole) and h.screw.name == "M3" and h.host == "clipped.base", h
    assert h.point[:2] == pytest.approx((10.0, 10.0)) and h.axis == pytest.approx((0, 0, -1)) and h.drill == 2.5, h


def test_a_build_leaves_the_recorded_mount_cut_as_it_was():
    """The model layer is frozen once recorded: the kernel's cut writes nothing into the `MountCut` (whose state the
    check cache keys by value, `check_cache._feature`), so a built model's features are a recorded one's."""
    from aicad.cables.clips import MountCut

    def cut_of(model):
        [cut] = [f for f in model._features if isinstance(f, MountCut)]
        return dict(vars(cut))

    built, recorded = Clipped(), Clipped()
    build(built, checks=False)
    recorded.children  # recorded, not built
    assert cut_of(built).keys() == cut_of(recorded).keys(), set(cut_of(built)) ^ set(cut_of(recorded))


def test_a_clip_with_a_base_gets_a_stock_length_and_one_without_stays_to_suit():
    from aicad.cables.clip_catalogue import clip
    from aicad.cables.clip_rules import bought, mount_plan

    import dataclasses

    spec = dataclasses.replace(clip("HT_MB4A"), base=None)  # spec §6 gives HT_MB4A's base: a row without one
    blind = mount_plan(spec, "screw", None, "cnc", 20.0)  # a screwed clip on a 20mm 6061 wall: a blind M3 tap
    [(_, _, _, why)] = [b for b in bought(spec, blind) if b[0] == "screw"]
    assert "length to suit" in why, why
    [(_, item, _, why)] = [b for b in bought(spec.with_base(1.5 * mm), blind) if b[0] == "screw"]
    # 1.5 + 6 (2·d) = 7.5 within 1.5 + the tap's 6: none; the longest within it engaging 3 is 6, short
    assert item == "M3x6" and "rule C" in why and "short" in why, (item, why)


def test_a_couplers_clamp_screws_and_a_foots_stud_come_with_them():
    from aicad.kits.mech import Coupler
    from aicad.parts import Foot

    class Two(Assembly):
        def build(self):
            self.coupler = Coupler(6.35 * mm, 8 * mm, kind="slit")  # the router's
            self.foot = Foot("NEWPORT_M_SA2_FT_70")  # the router's: an M6 stud

    result = build(Two(), checks=False)
    got = {(path, s.designation.split(" x")[0], s.qty) for path, s in supplied_rows(result.built)}
    assert {p for p, _, _ in got} == {"two.coupler", "two.foot"}, got
    [(_, coupler, n)] = [g for g in got if g[0] == "two.coupler"]
    assert n == 2 and coupler.startswith("ISO 4762 M3"), got  # its two clamp screws
    [(_, stud, n)] = [g for g in got if g[0] == "two.foot"]
    assert n == 1 and "M6" in stud, got


# --- nuts and inserts: the holes that take them (review) --------------------------------------------------------

class Under(Part):
    """40 x 40 x 10 under z 0, an M5 clearance hole through it: a nut beyond."""
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(40 * mm, 40 * mm, 10 * mm).at(0 * mm, 0 * mm, -10 * mm)
        self.holes = Holes(hole.clearance(M5), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.body.top)


class Trap(Part):
    """40 x 40 x 15 printed under z 0, an M5 nut trap 12mm deep down its top."""
    process = "fdm"
    material = "petg"

    def build(self):
        self.body = Box(40 * mm, 40 * mm, 15 * mm).at(0 * mm, 0 * mm, -15 * mm)
        self.holes = Holes(hole.nut_trap(M5), 12 * mm, at=[xyz(x=0 * mm, y=0 * mm)]).through(self.body.top)


def test_a_nut_beyond_takes_its_nut_and_a_pitch_and_gets_a_nut_row():
    rows, _ = _joint(block=Under)
    [r] = rows
    # through the 6mm plate and the 10mm part (16), then the ISO 4032 nut (4.7) and a pitch (0.8): 21.5, so 25
    assert (r.length, r.grip) == (25.0, pytest.approx(16.0)) and r.goes_into == (("nut", "ISO 4032 M5 nut", 1),), r
    screw, nut, washers = fasteners(rows, [], [])
    assert (screw.designation, nut.designation, nut.qty) == ("ISO 4762 M5x25", "ISO 4032 M5 nut", 1), (screw, nut)


def test_a_nut_trap_reaches_a_pitch_past_its_nut_short_of_its_floor():
    [r], _ = _joint(block=Trap)
    # the nut at the trap's mouth: grip 6 + 4.7 = 10.7, a pitch past it (11.5) and no deeper than 6 + 12: 12
    assert (r.length, r.grip) == (12.0, pytest.approx(10.7)) and r.goes_into[0][0] == "nut", r


def test_an_insert_engages_its_length_less_1mm_and_gets_an_insert_row():
    from aicad import M3
    from aicad.catalog.data import M3_HEATSET

    class P3(Plate):
        def build(self):
            self.body = Box(40 * mm, 40 * mm, 3 * mm)
            self.holes = Holes(hole.clearance(M3), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.body.top)

    class Ins(Trap):
        def build(self):
            self.body = Box(40 * mm, 40 * mm, 15 * mm).at(0 * mm, 0 * mm, -15 * mm)
            self.holes = Holes(hole.insert(M3_HEATSET), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.body.top)

    rows, _ = _joint(block=Ins, plate=P3)
    [r] = rows
    assert (r.length, r.engaged) == (8.0, pytest.approx(5.0)), r  # 3 + the insert's 5.7 - 1 = 7.7: 8, not 2·d's 10
    [_, insert, _] = fasteners(rows, [], [])
    assert (insert.designation, insert.qty) == ("M3_HEATSET heat-set insert", 1), insert


# --- F1 Task 4: one item is one row (Task 2's review) ------------------------------------------------------------

def test_a_clips_nut_and_insert_carry_the_graphs_names():
    """The graph names a nut `ISO 4032 M3 nut` and an insert `M3_HEATSET heat-set insert`; a clip's mount buys the same
    items under `M3 nut` and `M3_HEATSET`, which would list each twice: the clip's rows take the graph's names."""
    from aicad.kernel.fab_screws import clip_screws

    class Sheet(Part):
        process = "cnc"
        material = "aluminium_6061"

        def build(self):
            self.body = Box(40 * mm, 40 * mm, 2 * mm).at(0 * mm, 0 * mm, -2 * mm)

    class Printed(Part):
        process = "fdm"
        material = "petg"

        def build(self):
            self.body = Box(40 * mm, 40 * mm, 12 * mm).at(0 * mm, 0 * mm, -12 * mm)

    class Both(Assembly):
        def build(self):
            self.s, self.p = Sheet(), Printed().at(100 * mm, 0 * mm, 0 * mm)
            self.a = Clip("HT_MB4A", on=self.s, face="+z", at=xyz(x=10 * mm, y=10 * mm), along="x", fix="screw")
            self.b = Clip("HT_MB4A", on=self.p, face="+z", at=xyz(x=10 * mm, y=10 * mm), along="x", fix="screw")

    result = build(Both(), checks=False)
    got = [item for r in clip_screws(result.built) for item in r.goes_into]
    assert got == [("nut", "ISO 4032 M3 nut", 1), ("insert", "M3_HEATSET heat-set insert", 1)], got


def test_a_clips_length_to_suit_and_a_graph_gap_of_one_size_stay_two_rows():
    from aicad import M3
    from aicad.kernel.fab_screws import ScrewRow

    gap = ScrewRow(M3, None, "socket", "r.a", "r.b", 2, 3.0, None, "derived", "no stock length fits")
    suit = ScrewRow(M3, None, "socket", "r.clip", "r.b", 1, None, None, "clip", "length to suit")
    out = [f for f in fasteners([gap], [suit], []) if f.size == "M3"]
    assert sorted((f.designation, f.qty) for f in out) == [("ISO 4762 M3, length to suit", 1),
                                                           ("ISO 4762 M3, no stock length (GAP)", 2)], out


# --- the final review's fixes -------------------------------------------------------------------------------------

def _after_a_buy(declare):
    """`_joint` with a `buy` and a `step_note` yielded before `declare(self)`: records and a build_order refuse outside
    `_CHECKING`, so `declarations()` must read them as a build does or lose every declaration after them."""
    from aicad import build_order, buy, step_note

    def all_of(a):
        yield buy("Loctite 243", 10, unit="ml", why="the screws")
        yield step_note(a.plate, "the screws: snug")
        yield build_order(a)
        yield declare(a)

    block = Block

    class J(Assembly):
        def build(self):
            self.block = block()
            self.plate = Plate()

        def checks(self):
            yield from all_of(self)

    return J


def test_a_screw_fits_after_a_buy_is_still_seen():
    from aicad.kernel.fab_screws import declarations

    J = _after_a_buy(lambda a: screw_fits(M5, 20 * mm, through=a.plate.holes, into=a.block.taps))
    result = build(J(), checks=False)
    fits, _ = declarations(result.built)
    assert len(fits) == 1, fits
    [r], _ = screw_rows(result.built, result.profile)
    assert (r.length, r.source) == (20.0, "screw_fits"), r


def test_a_reach_empty_after_a_buy_is_still_seen():
    from aicad.kernel.fab_screws import declarations

    J = _after_a_buy(lambda a: reach(a.plate.holes, empty=[a.block.taps]))
    result = build(J(), checks=False)
    _, empties = declarations(result.built)
    assert len(empties) == 1, empties
    rows, _ = screw_rows(result.built, result.profile)
    assert rows == [], rows


def _one_clip():
    from aicad.parts import Clip

    class Sheet(Part):
        process = "cnc"
        material = "aluminium_6061"

        def build(self):
            self.body = Box(40 * mm, 40 * mm, 2 * mm).at(0 * mm, 0 * mm, -2 * mm)

    class OneClip(Assembly):
        """An HT_MB4A screwed through a 2mm sheet with a nut beyond: its tip unblocked, its height known, no base."""

        def build(self):
            self.s = Sheet()
            self.a = Clip(_no_base(), on=self.s, face="+z", at=xyz(x=10 * mm, y=10 * mm), along="x", fix="screw")

    return OneClip


def test_a_clip_screw_with_a_length_is_not_said_to_be_length_to_suit():
    from aicad.kernel.fab_screws import clip_screws

    result = build(_one_clip()(), checks=False)
    clips = clip_screws(result.built)
    assert [c.length for c in clips] == [10.0], clips
    [screw] = [f for f in fasteners([], clips, []) if f.head is not None]
    assert screw.designation == "ISO 4762 M3x10", screw
    assert "length to suit" not in screw.source and "full height" in screw.source, screw.source


def test_the_packs_diagnostics_say_short_differs_and_nothing_fits():
    """Decisions 4 and 5: with `diags`, a screw no stock length fits is a `fab-screw-length` warning (and no Gap), a
    short one and a declared length that differs are infos; each names its fix."""
    from aicad.kernel.fab_screws import screw_rows as rows_of

    def diags_of(**kw):
        block = type("B", (Block,), kw.pop("block", {}))
        declare = kw.pop("declare", None)

        class J(Assembly):
            def build(self):
                self.block = block()
                self.plate = Plate()

            def checks(self):
                if declare is not None:
                    yield declare(self)

        result = build(J(), checks=False)
        out: list = []
        _, gaps = rows_of(result.built, result.profile, out)
        return out, gaps

    out, gaps = diags_of(block={"depth": 4.0})
    assert not gaps and [(d.level, d.code, d.path) for d in out] == [("warning", "fab-screw-length", "j.block")], out
    assert out[0].message.startswith("plate–block: no stock length fits M5") and "fix: " in out[0].message, out
    out, _ = diags_of(block={"depth": 8.0})
    assert [(d.level, d.code) for d in out] == [("info", "fab-screw-length")], out
    assert "M5x12 is short" in out[0].message and "fix: " in out[0].message, out
    out, _ = diags_of(declare=lambda a: screw_fits(M5, 20 * mm, through=a.plate.holes, into=a.block.taps))
    assert [(d.level, d.code) for d in out] == [("info", "fab-screw-length")], out
    assert "screw_fits declares M5x20, rule C derives M5x16" in out[0].message, out
    out, _ = diags_of()  # 16 by rule C: nothing to say
    assert out == [], out
