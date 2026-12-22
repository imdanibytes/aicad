"""F1 Task 9 (spec §5): build_order plans by greedy disassembly read backwards, verifies, breaks ties support-first,
keeps an agent's order= or says where it breaks, names what blocks a part no order frees, takes sub-assemblies as
one unit, and is heavy alone (check levels): a fast or medium build declares it and does not run it, and says so above
its level."""

from aicad import M3, Assembly, Box, Datum, Holes, Part, build, build_order, deg, hole, joint, mm, step_note, xyz
from tests.reach.test_states import Base, Bracket, Lid, Knob, Shelf
from tests.test_states import Slide


class Bench(Assembly):
    def build(self):
        self.base = Base()
        self.bracket = Bracket()
        self.lid = Lid()
        self.top = Knob()
        joint(self.lid.seat, self.top.foot)

    def checks(self):
        yield build_order(self)
        yield step_note(self.lid, "the lid's screws: snug, then a quarter turn")


def _order(cls, **kw):
    r = build(cls(), level="heavy", **kw)
    [c] = [c for c in r.checks if c.name.startswith("build_order")]
    return r, c


def test_a_plain_build_declares_it_and_runs_nothing():
    r = build(Bench())
    assert not [c for c in r.checks if c.name.startswith("build_order")]
    assert [(a.level, a.path, a.name, a.state) for a in r.above] == [("heavy", "bench", "build_order", "never")]


def test_the_order_goes_base_first_and_verifies():
    r, c = _order(Bench)
    assert c.passed, c.message
    lines = [x for x in c.message.splitlines() if x[:2].strip().isdigit()]
    assert [x.split()[1] for x in lines] == ["base", "bracket", "lid"], c.message  # top comes with lid (joint())
    assert "verified" in c.message and "lid: its 2 M3 (2.5mm hex key)" in c.message, c.message
    assert "the lid's screws: snug, then a quarter turn" in c.message


def test_support_first_breaks_the_tie():
    """Base and bracket can both come off last-but-one in some order; the base, which the others stand on, goes on
    first."""
    r, c = _order(Bench)
    assert c.message.index(" base") < c.message.index(" bracket"), c.message


class Block(Part):
    SIZE = (40, 40, 40)

    def build(self):
        self.body = Box(*(x * mm for x in self.SIZE))


class Slab(Block):
    SIZE = (200, 200, 5)


class Post(Block):
    SIZE = (10, 10, 30)


class Yard(Assembly):
    """A slab and, beside it on the same ground, a post with a block on it."""

    def build(self):
        self.slab = Slab()
        self.post = Post().at(150 * mm, 0 * mm, 0 * mm)
        self.block = Block().at(150 * mm, 0 * mm, 30 * mm)

    def checks(self):
        yield build_order(self)


def test_an_assembly_goes_together_the_same_way_however_it_is_tilted():
    """The ground was read off each part's box in the world's axes, so a wide part tilted with the rest seemed to
    reach far below a narrow one: the standing fan's motor shell went on fourth, not first, once its head was tilted."""
    class Tilted(Assembly):
        def build(self):
            self.pivot = Datum.frame(at=(5 * mm, 0 * mm, 60 * mm), normal=(0.6, 0.0, 0.8))
            self.yard = Yard().on(self.pivot, turn=35 * deg)

    level, tilted = (next(c for c in build(m(), level="heavy").checks if c.name == "build_order" and "yard" in c.path)
                     for m in (Yard, Tilted))
    assert level.passed and level.message.index(" post ") < level.message.index(" block "), level.message
    assert tilted.message.replace("tilted.", "") == level.message


def test_an_order_the_plan_cannot_keep_is_broken_at_its_first_step():
    class Bad(Bench):
        def checks(self):
            yield build_order(self, order=[self.lid, self.bracket])

    _, c = _order(Bad)
    assert not c.passed and c.code == "build-order-broken", c.message
    assert c.message.startswith("build_order: order= entry 2, bracket after lid: ") and "lid" in c.message, c.message


def test_the_broken_orders_fix_names_its_blocker_and_works():
    """The part that cannot go on after its blocker goes on before it: the fix says so, and that order passes."""
    class Bad(Bench):
        def checks(self):
            yield build_order(self, order=[self.lid, self.bracket])

    class Fixed(Bench):
        def checks(self):
            yield build_order(self, order=[self.bracket, self.lid])

    _, c = _order(Bad)
    assert "fix: list bracket before lid in order=" in c.message, c.message
    _, c = _order(Fixed)
    assert c.passed, c.message


def test_an_order_with_a_part_over_the_screws_of_one_after_it_is_broken_naming_the_blocker():
    """Deviation from the plan's test: there `order=[self.lid, self.over]` (the shelf on after the lid) is a build
    order that works (the lid's screws are driven before the shelf goes on), so it passes. The shelf on before the lid
    covers the lid's screws: that order is the one that breaks."""
    class Caged(Bench):
        def build(self):
            super().build()
            self.over = Shelf()  # over the lid's screws, with nothing holding it down: it comes off first

        def checks(self):
            yield build_order(self, order=[self.over, self.lid])  # the shelf before the lid: the lid's screws covered

    _, c = _order(Caged)
    assert not c.passed and c.code == "build-order-broken", c.message
    assert c.message.startswith("build_order: order= entry 2, lid after over: ") and "blocked by over" in c.message, c.message
    assert "fix:" in c.message, c.message


class Plate(Part):
    """40 x 40 x 5 (z 0 to 5), a 10mm hole through its middle."""

    def build(self):
        self.body = Box(40 * mm, 40 * mm, 5 * mm)
        self.hole = Holes(10 * mm, at=[xyz(x=0 * mm, y=0 * mm)]).through(self.body.top)


class Pin(Part):
    """A 6mm square shaft through the plate's hole, a 16mm square head on its top and one under it: it leaves the
    plate in no straight line, nor the plate it."""

    def build(self):
        self.foot = Box(16 * mm, 16 * mm, 2 * mm).at(0 * mm, 0 * mm, -2 * mm)
        self.shaft = Box(6 * mm, 6 * mm, 7 * mm).at(0 * mm, 0 * mm, 0 * mm)
        self.head = Box(16 * mm, 16 * mm, 2 * mm).at(0 * mm, 0 * mm, 5 * mm)


class Locked(Assembly):
    def build(self):
        self.plate = Plate()
        self.pin = Pin()

    def checks(self):
        yield build_order(self)


def test_a_part_no_order_frees_names_what_blocks_it_and_the_fix():
    _, c = _order(Locked)
    assert not c.passed and c.code == "no-build-order", c.message
    assert c.message.startswith("build_order: no order frees pin, plate"), c.message
    assert "pin: no straight way out: it comes off " in c.message and "past plate after" in c.message, c.message
    assert "fix:" in c.message and "straight lines only" in c.message, c.message


class Table(Part):
    """60 x 60 x 12 standing on the carriage's top (13mm over the rail's base), as X's moving plate stands on its
    carriages: larger than an upright."""

    def build(self):
        self.body = Box(60 * mm, 60 * mm, 12 * mm).at(100 * mm, 0 * mm, 13 * mm)


def test_carriages_go_on_before_the_uprights():
    """Deviation from the plan's test: on the bare slide a carriage needs only one upright off to slide out of that
    end, so by the spec's tie-break (support-first, then the smallest off first) it goes on after the right upright,
    a valid order. The router's X carriages go on before either upright because its plate stands on them (they are
    supports until it is off); the slide gets a table on its carriage for the same reason."""
    class S(Slide):
        def build(self):
            super().build()
            self.table = Table()

        def checks(self):
            yield build_order(self)

    _, c = _order(S)
    assert c.passed, c.message
    names = [x.split()[1] for x in c.message.splitlines() if x[:2].strip().isdigit()]
    assert names.index("car") < min(names.index("right"), names.index("left")), names


def test_a_sub_assembly_goes_on_as_one_unit_after_its_own_order():
    class Outer(Assembly):
        def build(self):
            self.bench = Bench()

        def checks(self):
            yield build_order(self)

    r = build(Outer(), level="heavy")
    orders = [c for c in r.checks if c.name.startswith("build_order")]
    assert {c.path for c in orders} == {"outer", "outer.bench"} and all(c.passed for c in orders)


def test_only_runs_it():
    r = build(Bench(), only=["build_order"])
    [c] = [c for c in r.checks if c.name.startswith("build_order")]
    assert c.passed and r.above == []


def test_the_check_cache_replays_it(tmp_path):
    from aicad.cache import BuildCache
    cache = BuildCache(tmp_path)
    a, b = [build(Bench(), level="heavy", cache=cache) for _ in range(2)]  # one line: the same key
    assert [c.message for c in a.checks] == [c.message for c in b.checks]
    assert b.cache["misses"] == [], b.cache  # the whole verdicts replay: nothing re-measured


def test_a_plain_builds_cached_verdicts_never_stand_in_for_the_packs(tmp_path):
    from aicad.cache import BuildCache
    cache = BuildCache(tmp_path)
    build(Bench(), cache=cache)
    r = build(Bench(), level="heavy", cache=cache)
    assert [c for c in r.checks if c.name.startswith("build_order")], "the level is in the verdict key"


def test_the_default_at_is_the_nodes_own_reach_positions():
    from aicad.kernel.build_order import default_at
    r = build(Bench(), checks=False)
    assert default_at(r.built) is None  # Bench declares no reach(at=)


def test_step_note_refuses_a_part_not_a_child():
    """Deviation from the plan's test: a build never raises an AicadError (`_build`: every one is a diagnostic or a
    check's failure), so the refusal is checks()' failure at its line, as any refused declaration's."""
    class Bad(Bench):
        def checks(self):
            yield step_note(Base(), "x")

    r = build(Bad(), level="heavy")
    [c] = [c for c in r.checks if c.name == "checks"]
    assert not c.passed and c.code == "bad-check-args" and "step_note(self.<child>, " in c.message, c.message
    assert c.source and c.source.endswith(f"test_build_order.py:{Bad.checks.__code__.co_firstlineno + 1}")


def test_step_note_refuses_an_empty_text():
    class Bad(Bench):
        def checks(self):
            yield step_note(self.lid, "  ")

    r = build(Bad())
    [c] = [c for c in r.checks if c.name == "checks"]
    assert not c.passed and c.code == "bad-check-args" and "says nothing" in c.message, c.message


def test_build_order_refuses_an_order_of_parts_not_its_children():
    class Bad(Bench):
        def checks(self):
            yield build_order(self, order=[self.lid, Base()])

    r = build(Bad())
    [c] = [c for c in r.checks if c.name == "checks"]
    assert not c.passed and c.code == "bad-check-args" and "order=[self.<child>" in c.message, c.message


def test_the_text_form_names_the_heavy_check_and_how_to_run_it():
    r = build(Bench())
    assert str(r).splitlines()[1:3] == ["heavy: 1 never run (build_order):", "  aicad build --level heavy"], str(r)
    assert r.to_dict()["above"] == {"heavy": {"current": [], "stale": [], "never": [
        {"path": "bench", "name": "build_order", "form": "heavy"}]}}
    assert build(Bench(), level="heavy").to_dict()["above"] == {}


def test_the_record_reads_back_as_the_plan():
    from aicad.kernel.build_order import orders_of
    r, c = _order(Bench)
    [plan] = orders_of(r)
    assert plan.node == "bench" and plan.verified and not plan.default
    assert [s.part for s in plan.steps] == ["base", "bracket", "lid"]
    lid = plan.steps[2]
    assert lid.companions == ("top",) and lid.fitted == ("base", "bracket") and lid.way == "-z"
    assert lid.screws == (("bench.lid|bench.base|M3", 2),) and lid.tool == "2.5mm hex key", lid
    assert lid.notes == ("the lid's screws: snug, then a quarter turn",)


def test_the_pack_runs_a_default_order_where_none_is_declared():
    from aicad.kernel.build_order import orders_of
    from tests.reach.test_states import Bench as Plain
    r = build(Plain(), level="heavy")
    [c] = [c for c in r.checks if c.name.startswith("build_order")]
    assert c.passed and "default: no build_order declared" in c.message, c.message
    assert orders_of(r)[0].default
    # a plain build declares the default too, and leaves it to heavy
    assert [(a.name, a.state) for a in build(Plain()).above] == [("build_order", "never")]


def test_the_check_cache_keeps_it_for_the_next_run_of_an_unchanged_subtree(tmp_path):
    """Its result is stored per check (`aicad.check_cache`): `--only build_order` (a partial build, which keeps no
    whole verdicts) replays it; a changed step note re-measures it."""
    from aicad.cache import BuildCache
    cache = BuildCache(tmp_path)
    a, b = [build(Bench(), only=["build_order"], cache=cache) for _ in range(2)]  # one line: the same key
    assert a.check_cache["misses"] == ["bench: build_order"], a.check_cache
    assert b.check_cache["hits"] == ["bench: build_order"], b.check_cache
    assert [c.message for c in a.checks] == [c.message for c in b.checks]

    class Noted(Bench):
        def checks(self):
            yield build_order(self)
            yield step_note(self.lid, "another note")

    c = build(Noted(), only=["build_order"], cache=cache)
    assert "another note" in c.checks[0].message, c.checks[0].message


# The check cache's key, each input proved: a part's screws (in its subtree), a step note and a reach declaration it
# reads (both only in checks(), whose method is keyed by where its code is: a module global they read changes neither
# the part's key nor the method's, so only the check key's own material sees them).
KNOBS = {"note": "snug, then a quarter turn", "empty": False}


class Unscrewed(Lid):
    """The lid, or (`screwed = False`) the lid with no screw holes: nothing screws it down."""

    screwed = True

    def build(self):
        if self.screwed:
            return super().build()
        self.plate = Box(70 * mm, 30 * mm, 3 * mm).at(0 * mm, 0 * mm, 20 * mm)


class Keyed(Assembly):
    def build(self):
        self.base = Base()
        self.bracket = Bracket()
        self.lid = Unscrewed()

    def checks(self):
        from aicad import reach

        yield build_order(self)
        yield step_note(self.lid, KNOBS["note"])
        yield reach(self.bracket.screw, empty=[self.base.post_taps] if KNOBS["empty"] else None)


def _replayed(tmp_path, change):
    """`--only build_order` on Keyed twice through one cache with `change()` between: the second run's build_order
    check (hit or missed) and its message."""
    from aicad.cache import BuildCache
    cache = BuildCache(tmp_path)

    def run():  # one line makes each: the line that made a part is in its key
        return build(Keyed(), only=["build_order"], cache=cache)

    a = run()
    assert a.check_cache["misses"] == ["keyed: build_order"], a.check_cache
    change()
    b = run()
    [c] = [c for c in b.checks if c.name == "build_order"]
    return b.check_cache, a.checks[0].message, c.message


def test_the_check_cache_re_measures_it_when_a_parts_screws_change(tmp_path, monkeypatch):
    stats, before, after = _replayed(tmp_path, lambda: monkeypatch.setattr(Unscrewed, "screwed", False))
    assert stats["misses"] == ["keyed: build_order"], stats
    assert "lid: its 2 M3" in before and "lid: no screw holds it" in after, after


def test_the_check_cache_re_measures_it_when_a_step_note_changes(tmp_path, monkeypatch):
    stats, before, after = _replayed(tmp_path, lambda: monkeypatch.setitem(KNOBS, "note", "torque them to 1 Nm"))
    assert stats["misses"] == ["keyed: build_order"], stats
    assert "note: snug, then a quarter turn" in before and "note: torque them to 1 Nm" in after, after


def test_the_check_cache_re_measures_it_when_a_reach_declaration_it_reads_changes(tmp_path, monkeypatch):
    """`reach(empty=)` leaves the post taps empty: the lid's screws into them are no step's fastening screws."""
    stats, before, after = _replayed(tmp_path, lambda: monkeypatch.setitem(KNOBS, "empty", True))
    assert stats["misses"] == ["keyed: build_order"], stats
    assert "lid: its 2 M3" in before and "lid: no screw holds it" in after, after


def test_the_check_cache_replays_it_when_nothing_it_reads_changes(tmp_path):
    stats, before, after = _replayed(tmp_path, lambda: None)
    assert stats["hits"] == ["keyed: build_order"] and before == after, stats


class Strip(Part):
    """30 x 40 x 3 at z 40 over the lid's x -30 screw; on a slide along x, at 60mm it is over the other."""

    def build(self):
        self.plate = Box(30 * mm, 40 * mm, 3 * mm).at(-30 * mm, 0 * mm, 40 * mm)


class Shuttle(Assembly):
    """The lid on the posts, a strip on a slide over one of its screws at either end of the slide: the lid's screws
    are driven one at each end, the strip there before the lid (order=)."""

    def build(self):
        from aicad.kits import mech

        self.base = Base()
        self.lid = Lid()
        self.roof = Strip()
        self.slide = mech.Slide(self.roof, along="+x", range=(0 * mm, 60 * mm))

    def checks(self):
        from aicad import any_of

        yield build_order(self, order=[self.roof, self.lid],
                          at=any_of([self.slide.to(0 * mm), self.slide.to(60 * mm)]))


def test_a_step_whose_screws_need_two_positions_names_both():
    """Principle 4: the step is verified in the state it prints. The lid's way on is clear at the first position, but
    one of its screws is reached only at the other: the step says where each is driven."""
    from aicad.kernel.build_order import orders_of
    r, c = _order(Shuttle)
    assert c.passed, c.message
    [lid] = [s for s in orders_of(r)[0].steps if s.part == "lid"]
    assert lid.pose == "roof at 0mm" and lid.screws_at == ("roof at 0mm", "roof at 60mm"), lid
    assert "its screws driven at roof at 0mm and roof at 60mm" in c.message, c.message


# --- review T11 I1: a part that only hangs from another is no support of it -----------------------------------------


class HungLid(Lid):
    """The lid with an M3 clearance hole at its middle, down into the hanger's tap."""

    def build(self):
        super().build()
        self.hang = Holes(hole.clearance(M3), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.plate.top)


class Hanger(Part):
    """20 x 20 x 5 under the lid's middle (z 15 to 20), between the posts and clear of the base: an M3 tap down from its
    top, the lid's screw into it its only fixing. The lid stands on it (their contact's normal points up into the lid),
    but it holds nothing up: it hangs from the lid."""

    def build(self):
        self.body = Box(20 * mm, 20 * mm, 5 * mm).at(0 * mm, 0 * mm, 15 * mm)
        self.top_frame = Datum.frame(at=(0 * mm, 0 * mm, 20 * mm), normal="+z")
        self.tap = Holes(hole.tapped(M3), 4 * mm, at=[xyz(x=0 * mm, y=0 * mm)]).through(self.top_frame)


class Hung(Assembly):
    def build(self):
        self.base = Base()
        self.lid = HungLid()
        self.hanger = Hanger()

    def checks(self):
        yield build_order(self)


def test_a_part_screwed_under_another_alone_goes_on_after_it():
    """Review T11 I1 (X's mast and riser under its plate): the hanger is smaller than the lid and comes off with the
    lid on, so it is no support of the lid: the lid goes on first, the hanger after, screwed to it at its own step,
    never fitted in mid-air with "no screw holds it"."""
    _, c = _order(Hung)
    assert c.passed, c.message
    lines = [x for x in c.message.splitlines() if x[:2].strip().isdigit()]
    assert [x.split()[1] for x in lines] == ["base", "lid", "hanger"], c.message
    assert "hanger: its 1 M3" in lines[2], c.message


def test_holds_up_keeps_ground_and_parts_held_elsewhere_and_drops_a_hanger():
    from aicad.kernel.build_order import _holds_up

    stands = {("lid", "base"), ("lid", "hanger"), ("chain", "riser"), ("plate", "riser"), ("box", "loose")}
    screwed = {"base": {"lid"}, "lid": {"base", "hanger"}, "hanger": {"lid"}, "riser": {"plate"}, "plate": {"riser"}}
    bottoms = {"base": -10.0, "lid": 20.0, "hanger": 15.0, "riser": 30.0, "plate": 40.0, "chain": 35.0, "box": 5.0,
               "loose": 2.0}
    # the base, screwed to the lid alone, is ground (the lowest); the hanger, screwed to the lid alone, hangs from it;
    # the riser holds up the chain (it is screwed to the plate), not the plate; a loose block, no screw, clear of the
    # ground holds nothing up (it hangs: the valve's washer pushed up into its socket), but on the ground it does
    assert _holds_up(stands, screwed, bottoms) == {("lid", "base"), ("chain", "riser")}
    assert ("box", "loose") in _holds_up(stands, screwed, {**bottoms, "loose": -9.5})
    assert ("lid", "base") not in _holds_up(stands, screwed, {**bottoms, "base": 12.0})  # off the ground: it hangs


# --- the final review's fixes -------------------------------------------------------------------------------------

class RootOnly(Assembly):
    """A build_order on the root alone: its sub-assembly (r2's Bench, which declares none) still gets its default."""

    def build(self):
        from tests.reach.test_states import Bench as Plain

        self.bench = Plain()
        self.spare = Base().at(400 * mm, 0 * mm, 0 * mm)

    def checks(self):
        yield build_order(self)


def test_an_order_on_the_root_alone_still_orders_each_sub_assembly_by_default():
    from aicad.kernel.build_order import orders_of

    r = build(RootOnly(), level="heavy")
    assert r.ok, [c.message for c in r.checks if not c.passed]
    plans = {p.node: p for p in orders_of(r)}
    assert set(plans) == {"root_only", "root_only.bench"}, plans
    assert plans["root_only.bench"].default and not plans["root_only"].default
    # a plain build declares each, and leaves them to heavy
    assert [(a.path, a.name) for a in build(RootOnly()).above] == [("root_only", "build_order"),
                                                                    ("root_only.bench", "build_order")]


def test_the_pack_writes_the_sub_assemblys_default_section(tmp_path):
    from aicad.kernel.export import export

    reply = export(build(RootOnly(), level="heavy"), "fab", out_dir=tmp_path)
    assert "error" not in reply, reply
    text = (tmp_path / "fab" / "build-order.md").read_text()
    assert "## bench (" in text and "## root_only (" in text, text
    assert text.count("Default order: no build_order is declared on this assembly.") == 1, text


def test_a_joint_only_rider_listed_in_order_is_told_to_leave_it_out():
    """`top` goes on with `lid` (joint() alone): listing it fails, and the fix is to leave it out, not to list it
    earlier; the number is order='s entry, said as such."""
    class Bad(Bench):
        def checks(self):
            yield build_order(self, order=[self.lid, self.top])

    _, c = _order(Bad)
    assert not c.passed and c.code == "build-order-broken", c.message
    assert c.message.startswith("build_order: order= entry 2, top after lid: "), c.message
    assert "fix: leave top out of order=: it goes on with lid (joint() alone)" in c.message, c.message
    assert "list top earlier" not in c.message, c.message
