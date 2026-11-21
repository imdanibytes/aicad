"""cables_ok's chain rules and its bend, turn and rated rules (W1 spec §6, §10): one call, a check per rule, each
naming its source and the catalogue entry that passes. A rig: a carriage over a 300mm stroke with its chain on the
base; each cable from a port on the carriage through the chain to a port on the base."""
import pytest

from aicad.kits.cnc import chain_data
from aicad import Assembly, Box, Datum, Length, Part, build, deg, mm
from aicad.core.graph import ModelError
from aicad.kits import mech
from aicad.parts import Cable, CableSpec, cables_ok
from aicad.kits.cnc import DragChain, chain_data


class Base(Part):
    process = "none"
    material = "aluminium_6061"
    count = 3

    def build(self):
        self.body = Box(700 * mm, 300 * mm, 20 * mm).at(0 * mm, 0 * mm, -20 * mm)
        for i in range(self.count):  # terminals 150mm behind the fixed bracket, 30mm apart across
            setattr(self, f"t{i}_frame", Datum.frame(at=(-150 * mm, (30 * i - 30) * mm, 30 * mm), normal="+x"))
            self.port(f"t{i}", getattr(self, f"t{i}_frame"))
        self.side_frame = Datum.frame(at=(0 * mm, 120 * mm, 30 * mm), normal="-y")
        self.port("side", self.side_frame)


class Carriage(Part):
    process = "none"
    material = "aluminium_6061"
    count = 3

    def build(self):
        self.body = Box(120 * mm, 80 * mm, 10 * mm).at(0 * mm, 0 * mm, 200 * mm)
        for i in range(self.count):  # junctions 150mm short of the moving bracket, the run going on along +x
            setattr(self, f"j{i}_frame", Datum.frame(at=(-150 * mm, (30 * i - 30) * mm, 160 * mm), normal="+x"))
            self.port(f"j{i}", getattr(self, f"j{i}_frame"))


class Rig(Assembly):
    """`chain` its chain's catalogue name (or a ChainSpec), `cables` the specs through it, `pos` the carriage's place."""

    chain_name = "IGUS_08_30_R48"
    cables = ("CF10_4G15C", "CF10_4X05C")
    separator: Length = 0 * mm
    pos: Length = 0 * mm
    side = None  # a cable straight from the carriage to the base's side: a span across the slide
    carriage_kind = Carriage
    base_kind = Base

    def build(self):
        self.base = self.base_kind()
        spec = self.chain_name if isinstance(self.chain_name, chain_data.ChainSpec) else chain_data.drag_chain(self.chain_name)
        h = spec.outer_h.value
        self.chain = DragChain(spec=spec, stroke=300 * mm, position=self.pos, separator=self.separator,
                               pitch=0 * mm if spec.pitch is not None else 15 * mm, tray=self.base)
        self.carriage = self.carriage_kind().at(self.pos, 0 * mm, 2 * spec.r + h / 2 * mm - 160 * mm)
        self.slide = mech.Slide(self.carriage, along="+x", range=(-150 * mm, 150 * mm), at=self.pos,
                                chains=[self.chain])
        for i, name in enumerate(self.cables):
            setattr(self, f"c{i}", Cable(name, ends=(getattr(self.carriage, f"j{i}"), getattr(self.base, f"t{i}")),
                                         via=[self.chain]))
        if self.side is not None:
            self.cside = Cable(self.side, ends=(self.carriage.j0, self.base.side))

    def checks(self):
        yield from cables_ok(self, by=[self.slide])


def _rules(params=None, **attrs) -> dict:
    """The rig with `attrs` its class attributes and `params` its parameters, built: its checks by rule."""
    result = build(type("Rig", (Rig,), attrs)(**(params or {})))
    assert not [d for d in result.diagnostics if d.level == "error"], [d.message for d in result.diagnostics]
    return {c.name.removeprefix("cables_ok(").replace("): ", ":"): c for c in result.checks}, result


def test_the_generic_chain_carries_no_catalogued_chain_cable():
    """Spec §10: CHAIN_10X15_R18 fails bend with CF9_3X014, naming R20 and IGUS_08_10_R25 (the research's "the
    plotter moves from R18 to R25")."""
    rules, _ = _rules(chain_name="CHAIN_10X15_R18", cables=("CF9_3X014",))
    bend = rules["c0:bend"]
    assert not bend.passed and "chain bends at R18 (CHAIN_10X15_R18): CF9_3X014 needs R20 (5·4mm, igus" in \
        bend.message and "IGUS_08_10_R25, the smallest catalogue chain that bends at R20" in bend.message, bend.message


def test_the_generic_chain_with_two_6mm_cables():
    """Spec §10: R18 under the 30 they need; 14mm of slots in its 15 and 6 + 6 ≤ 1.2·10: a separator up to 1mm."""
    six = CableSpec("SIX", od=6 * mm, cores=4, k_moving=5, k_fixed=5, source="the research's example")
    rules, result = _rules(chain_name="CHAIN_10X15_R18", cables=(six, six))
    assert not rules["c0:bend"].passed and "SIX needs R30" in rules["c0:bend"].message
    width = rules["chain:width"]
    assert width.warns == "chain-separator" and "| SIX | sep | SIX |: 14mm of slots and 1 separator in 15mm: passes " \
        "for a separator up to 1mm" in width.message, width.message
    assert any(d.code == "chain-separator" and d.level == "warning" for d in result.diagnostics)


def test_r38_carries_no_spindle_cable_and_names_r48():
    """Spec §8: the router's old chain fails bend on the spindle cable (R45 needed), naming IGUS_08_20_R48."""
    rules, _ = _rules(chain_name="IGUS_08_20_R38")
    bend = rules["c0:bend"]
    assert not bend.passed and "CF10_4G15C needs R45 (5·9mm" in bend.message and \
        "IGUS_08_20_R48, the smallest catalogue chain that bends at R45 or more (its stiffest cable, CF10_4G15C) " \
        "and holds its cables' 18mm of slots" in bend.message, bend.message
    assert rules["c1:bend"].passed  # CF10_4X05C needs R35


def test_an_08_30_r48_carries_both_with_its_separator_unknown_or_given():
    rules, _ = _rules()
    assert rules["c0:bend"].passed and "its inner wall at R45 (R − (hi − d)/2)" in rules["c0:bend"].message
    assert rules["chain:width"].warns == "chain-separator" and "a separator up to 12mm" in rules["chain:width"].message
    assert rules["chain:stack"].passed and "| CF10_4G15C | sep | CF10_4X05C |" in rules["chain:stack"].message
    assert rules["chain:slot"].passed and "CF10_4G15C 10mm, CF10_4X05C 8mm" in rules["chain:slot"].message
    assert "23% of chain's 30 x 15mm section" in rules["chain:fill"].message  # 102mm² of 450
    assert "at least 2·hi" in rules["chain:narrow"].message
    assert "its cables weigh 0.21kg/m against the 0.3kg/m fill" in rules["chain:mass"].message
    given, _ = _rules(params={"separator": 1.5 * mm})
    assert given["chain:width"].warns is None and "19.5mm of 30mm" in given["chain:width"].message


def test_a_slot_over_the_inner_height_and_a_second_row_fail():
    big = CableSpec("BIG", od=14.5 * mm, cores=4, k_moving=3, k_fixed=3, source="a test")
    rules, _ = _rules(cables=(big,))
    assert not rules["chain:slot"].passed and "BIG's slot is 15.9mm" in rules["chain:slot"].message
    many, _ = _rules(chain_name="IGUS_08_30_R48", cables=("CF10_4G15C",) * 3)
    assert many["chain:stack"].passed  # 30mm of slots in 30: one row (no width for its separators: width fails)
    rules, _ = _rules(chain_name="IGUS_08_20_R48", cables=("CF10_4G15C",) * 3)
    stack = rules["chain:stack"]
    assert not stack.passed and "need a second row (30mm of slots in 20mm)" in stack.message and \
        "a wider chain (IGUS_08_40_R48)" in stack.message, stack.message  # W1 fixes: an 08_30 has no separator room


def test_a_layout_with_no_width_left_for_its_separators_fails():
    """W1 fixes (task 5 review 2): three 9mm cables need two separators; their 30mm of slots fill an 08_30's 30mm, so
    no separator fits, whatever its unpublished thickness: width fails (it passed "for a separator up to 0mm"), and
    the chain it names leaves width for them."""
    rules, _ = _rules(chain_name="IGUS_08_30_R48", cables=("CF10_4G15C",) * 3)
    width = rules["chain:width"]
    assert not width.passed and "30mm of slots and 2 separators in 30mm: no width left for a separator" in \
        width.message and "a wider chain (IGUS_08_40_R48)" in width.message, width.message


def test_a_separator_under_aicads_floor_is_a_slot_overflow():
    """Fix batch 2 (rules re-review M2): three 8.8mm cables in an 08_30 leave 0.6mm for two separators; width passed
    "for a separator up to 0.3mm" and an allow made it pass. igus publishes no separator thickness for series 08, so
    the floor is aicad's own, 1mm, said so; the chain a fix names leaves 1mm for each. W1 fix batch 4 (final review
    m1): the message no longer says no maker publishes one (Kabelschlepp's dividers are 0.30in, chain_fill_rules.md),
    and the stack record's separator input says whose is unpublished."""
    thin = CableSpec("THIN", od=8.8 * mm, cores=4, k_moving=5, k_fixed=5, source="a test")
    rules, _ = _rules(chain_name="IGUS_08_30_R48", cables=(thin,) * 3)
    width = rules["chain:width"]
    assert not width.passed and "29.4mm of slots and 2 separators in 30mm: 0.3mm for each separator, under 1mm, " \
        "the thinnest aicad takes one to be (aicad's own floor: igus publishes no separator thickness for series 08)" \
        in width.message and "a wider chain (IGUS_08_40_R48)" in width.message, width.message
    assert "it can only fail a layout, never pass one" in width.message, width.message
    [separator] = [i for i in rules["chain:stack"].inputs if i.name == "separator"]
    assert separator.source == "igus publishes no separator thickness for series 08: width gives its bound", \
        separator.source


def test_the_chain_a_fix_names_bends_for_its_stiffest_cable():
    """W1 fixes (task 5 review 3, Decision 22): with an 08_20_R28 too narrow and too tight for three CF10_4X05C (R35
    each), bend, width and stack all name IGUS_08_30_R38 (width and stack named IGUS_08_30_R28, which fails bend)."""
    rules, _ = _rules(chain_name="IGUS_08_20_R28", cables=("CF10_4X05C",) * 3)
    for rule in ("c0:bend", "chain:width", "chain:stack"):
        assert not rules[rule].passed and "IGUS_08_30_R38" in rules[rule].message, (rule, rules[rule].message)


def test_a_compartment_over_60_percent_warns():
    """Kabelschlepp p.2.05: a 9mm cable alone in a chain of your own 10mm square inside: 64%."""
    tight = chain_data.ChainSpec("MY_10X10", *(v * mm for v in (10, 10, 14, 16, 48, 110, 125)), pitch=20 * mm)
    rules, _ = _rules(chain_name=tight, cables=("CF10_4G15C",))
    fill = rules["chain:fill"]
    assert fill.warns == "chain-fill" and "a compartment is 64% full, over 60%" in fill.message, fill.message
    assert rules["chain:narrow"].warns == "chain-narrow"  # 10 < 2·10 and R48 > 3·14
    # W1 fix batch 4 (final review m10): each names the catalogue chain that passes, which does
    import re

    for rule in ("fill", "narrow"):
        line = rules[f"chain:{rule}"].message
        named = re.search(r"a wider chain \((IGUS_\w+)\), or allow\('chain-" + rule, line)
        assert named, line
        again, _ = _rules(chain_name=named[1], cables=("CF10_4G15C",))
        assert again[f"chain:{rule}"].passed and again[f"chain:{rule}"].warns is None, again[f"chain:{rule}"].message
        assert again["c0:bend"].passed and again["chain:width"].passed, named[1]


class Back(Carriage):
    """The carriage with a port `u` 30mm short of the chain's moving bracket and 70mm over it, facing away from it:
    the cable must turn back into the bracket."""

    def build(self):
        super().build()
        self.u_frame = Datum.frame(at=(-30 * mm, 0 * mm, 230 * mm), normal="-x")
        self.port("u", self.u_frame)


class Turned(Rig):
    cables = ()
    carriage_kind = Back

    def build(self):
        super().build()
        self.c0 = Cable("CF10_4G15C", ends=(self.carriage.u, self.base.t0), via=[self.chain])


def test_a_span_that_cant_turn_is_named_with_the_room_it_needs():
    """Spec §4: the span, the pose and the room it needs, naming the end to move (a junction, not the bracket)."""
    result = build(Turned())
    turn = next(c for c in result.checks if c.name.endswith("c0): turn"))
    assert not turn.passed and "its span 0 (carriage.u to chain.moving) can't turn at R49.5 (k_fixed 5·9mm" in \
        turn.message and "as built" in turn.message and "a turn this sharp needs" in turn.message and \
        "move carriage.u" in turn.message, turn.message


class Side(Base):
    """The base with a port `s` 50mm behind mid-stroke, 10mm across, at the junctions' height, facing +y: a cable from
    j0 turns there as built (102mm apart), and can't once the carriage is past 19mm (the verifier's probe)."""

    def build(self):
        super().build()
        self.s_frame = Datum.frame(at=(-50 * mm, -10 * mm, 105.65 * mm), normal="+y")
        self.port("s", self.s_frame)


class Sided(Rig):
    cables = ()
    base_kind = Side

    def build(self):
        super().build()
        self.cside = Cable("CF9_4X05", ends=(self.carriage.j0, self.base.s))


@pytest.fixture(scope="module")
def sided():
    result = build(Sided())
    return {c.name.removeprefix("cables_ok(").replace("): ", ":"): c for c in result.checks}


def test_a_span_that_cant_turn_at_a_sampled_pose_names_the_room_there(sided):
    """W1 fixes (task 5 review 1): the span turns as built, so the room is read at its broken poses, not as built
    ("102mm between them, ... needs 102mm: move 0mm" was the as-built gap): past some pose no distance along the line
    gives a span at R27.5, so the fix is to turn the port."""
    turn = sided["cside:turn"]
    assert not turn.passed and "its span 0 (carriage.j0 to base.s) can't turn at R30.25 (k_moving" in turn.message and \
        "at -o pos=" in turn.message and "no distance along that line gives one: turn carriage.j0's port (its n) " \
        "toward base.s" in turn.message, turn.message
    assert "102mm between them" not in turn.message


def test_the_room_is_read_from_the_samplers_broken_poses_not_a_second_solve(monkeypatch):
    """Fix batch 2 (sweeps re-review minor 5): the turn line read the room by solving the sampler's whole grid again
    (on a three-slide grid that can't turn over most of it, 19s twice); it now reads the poses the sampler found
    broken, and solves none."""
    import aicad.cables.kernel.measured as kc
    from aicad.cables.kernel import cable_lengths

    placed = []

    def place(way, moves, keys, ats, grid):
        placed.append(len(grid))
        return _place(way, moves, keys, ats, grid)

    from aicad.cables.path import _place

    from aicad.cables.kernel import cable_lengths

    for module in (kc, cable_lengths):  # the clearance reads its grid in one, the room in the other
        monkeypatch.setattr(module, "_place", place)
    turn = {c.name: c for c in build(Sided()).checks}["cables_ok(cside): turn"]
    assert not turn.passed and "no distance along that line gives one: turn carriage.j0's port (its n) toward " \
        "base.s" in turn.message, turn.message
    assert placed and max(placed) <= cable_lengths.ROOM_POSES, placed  # the grid has 301 poses


def test_a_span_with_no_length_at_a_sampled_pose_has_no_cut(sided):
    """W1 fixes (soundness 4): the worst over the poses that solve is not the span's worst: no cut, no record."""
    length = sided["cside:length"]
    assert not length.passed and "cside: no length where its span 0 (carriage.j0 to base.s) can't turn at R30.25 at " \
        "-o pos=" in length.message and "the turn line's fix first" in length.message, length.message
    assert not length.inputs
    assert "cut to length" in sided["cside:reaches"].message  # no fixed length to reach: the length line fails
    assert "its span 0 (carriage.j0 to base.s): not measured (it can't turn at -o pos=" in sided["cside:slack"].message


def test_a_span_across_the_slide_turns_at_k_moving_and_is_sampled():
    """Spec §4: a span whose ends the slide moves apart takes k_moving (5·d for CF9) and is checked at every pose."""
    rules, _ = _rules(cables=(), side="CF9_4X05")
    turn = rules["cside:turn"]
    assert turn.passed and "R30.25 (k_moving: its ends move apart)" in turn.message, turn.message
    assert rules["cside:rated"].passed and "CF9_4X05 is rated for a moving chain" in rules["cside:rated"].message


def test_an_unrated_cable_in_a_chain_warns_naming_a_rated_one():
    plain = CableSpec("PLAIN4", od=5 * mm, cores=4, flex_rated=False)
    rules, _ = _rules(cables=(plain,))
    rated = rules["c0:rated"]
    assert rated.warns == "cable-unrated" and "PLAIN4 is not rated for a moving chain or span" in rated.message and \
        "CF9_INI_4X034" in rated.message, rated.message
    assert not rules["c0:bend"].passed  # its 10·d is 50: R48 too tight


def test_a_cable_no_catalogue_chain_bends_for_is_told_to_give_a_chain_of_its_own():
    """W1 fix batch 3 (Task 11 review, minor 9): with no catalogue chain at R50 the line read "none in the catalogue:
    a chain of your own (...), the smallest catalogue chain that bends at R50 or more", as if one were named."""
    plain = CableSpec("PLAIN4", od=5 * mm, cores=4, flex_rated=False)
    bend = _rules(cables=(plain,))[0]["c0:bend"]
    assert not bend.passed and "no catalogue chain bends at R50 or more (its stiffest cable, PLAIN4) and holds its " \
        "cables'" in bend.message and "a chain of your own (DragChain(spec=ChainSpec(...)))" in bend.message, \
        bend.message
    assert "the smallest catalogue chain" not in bend.message, bend.message


def test_the_rated_cable_named_matches_its_section_and_shield():
    """W1 fixes (task 5 minor): an unrated shielded 4 x 1.5mm² spindle cable was pointed at CF9_INI_4X034 (0.34mm²,
    unshielded); the row named carries its current and its shield: CF10_4G15C."""
    from aicad.core.units import mm2

    plain = CableSpec("PLAIN_SPINDLE", od=8 * mm, cores=4, mm2=1.5 * mm2, shielded=True, flex_rated=False)
    rated = _rules(cables=(plain,))[0]["c0:rated"]
    assert rated.warns == "cable-unrated" and "CF10_4G15C, or allow('cable-unrated'" in rated.message, rated.message


def test_the_chain_lines_say_what_they_can_and_cannot_read():
    """W1 fixes (task 5 minors): fill reads no compartment when the slots overflow the width (it gave 64% of a 20mm
    chain and every compartment under 60%); mass counts nothing twice when no cable weighs anything; the stack
    record's unpublished separator is refused, not typical, and a given one declared."""
    rules, _ = _rules(chain_name="IGUS_08_20_R48", cables=("CF10_4G15C",) * 3)
    assert "its slots overflow its 20mm width (the width line): no compartment read" in rules["chain:fill"].message
    assert rules["chain:fill"].warns is None
    lapp, _ = _rules(chain_name="IGUS_08_30_R48", cables=("LAPP_SERVO_FD796CP_4G15",))
    assert "none weighs anything in mass(), so nothing is counted twice" in lapp["chain:mass"].message
    assert "mass() counts them twice" in _rules()[0]["chain:mass"].message
    for params, kind in (({}, "refused"), ({"separator": 1.5 * mm}, "declared")):
        stack = _rules(params=params)[0]["chain:stack"]
        assert {i.name: i.provenance for i in stack.inputs}["separator"] == kind


def test_a_motion_left_out_of_by_is_refused():
    class Bare(Rig):
        def checks(self):
            yield from cables_ok(self, by=[])

    result = build(Bare())
    [check] = [c for c in result.checks if c.name.startswith("cables_ok")]
    assert not check.passed and "c0's j0 moves with carriage's motion, which by= does not list" in check.message


def _refused(assembly) -> str:
    result = build(assembly)
    [check] = [c for c in result.checks if c.name.startswith("cables_ok")]
    assert not check.passed and check.name == "cables_ok", check
    return check.message


class Unkept(Rig):
    """The slide made again in checks(), as examples/plotter_axis makes its own: build() keeps none, so the side
    cable's span would be laid at k_fixed."""

    cables = ()
    side = "CF9_4X05"

    def build(self):
        super().build()
        del self.slide

    def checks(self):
        yield from cables_ok(self, by=[mech.Slide(self.carriage, along="+x", range=(-150 * mm, 150 * mm), at=self.pos,
                                                  chains=[self.chain])])


def test_a_motion_no_build_keeps_is_refused():
    """W1 fixes (soundness 5, Decision 6): a by= motion that moves a waypoint but that build() does not keep."""
    message = _refused(Unkept())
    assert "cables_ok by= lists Slide(carriage, -150 to 150mm), which no build() keeps (made in checks() or by a " \
        "method): it moves cside's j0" in message and "make it in build() (self.slide = mech.Slide(...)" in message, \
        message


def test_a_motion_listed_twice_is_one_axis():
    """W1 fixes (task 5 minor): by= is read once per motion; twice it was two axes, a 301 x 301 grid and a 1mm bound."""
    class Twice(Rig):
        cables = ()
        side = "CF9_4X05"

        def checks(self):
            yield from cables_ok(self, by=[self.slide, self.slide])

    result = build(Twice())
    length = next(c for c in result.checks if c.name == "cables_ok(cside): length")
    bound = {i.name: i for i in length.inputs}["bound"]
    assert bound.value.value == pytest.approx(0.5)
    # W1 fix batch 4 (final review m2): the record names the bound's source, aicad's own sampling
    assert "aicad's own sampling" in bound.source, bound.source


class Collar(Part):
    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.block = Box(5 * mm, 4 * mm, 4 * mm).at(33.5 * mm, 10 * mm, 3 * mm)
        self.j_frame = Datum.frame(at=(33.5 * mm, 12 * mm, 3 * mm), normal="+y")
        self.port("j", self.j_frame)


class Post(Part):
    process = "none"
    material = "aluminium_6061"
    at_y = 200.0
    at_z = 3.0

    def build(self):
        self.block = Box(5 * mm, 5 * mm, 5 * mm).at(33.5 * mm, self.at_y * mm, self.at_z * mm)
        self.t_frame = Datum.frame(at=(33.5 * mm, (self.at_y - 2.5) * mm, self.at_z * mm), normal="-y")
        self.port("t", self.t_frame)


class PenLift(Assembly):
    """A servo's horn lifting a collar (a Follower), a cable from the collar to a post: the plotter's pen lift."""

    listed = ("swing",)

    def build(self):
        from aicad import deg
        from aicad.kits.mech import Servo, ServoHorn

        self.servo = Servo("SG90").at(0 * mm, 0 * mm, 0 * mm, axis="+x")
        self.horn = ServoHorn("SG90", "single").at(30.3 * mm, 0 * mm, 0 * mm, axis="+x")
        self.collar = Collar()
        self.post = Post()
        self.swing = mech.Swing(self.horn, about=self.servo.shaft, range=(0 * deg, 30 * deg), rides=[self.servo])
        self.follow = mech.Follower(self.collar, along="+z", rides_on=self.swing)
        self.c = Cable("CF9_4X05", ends=(self.collar.j, self.post.t))

    def checks(self):
        yield from cables_ok(self, by=[getattr(self, n) for n in self.listed])


@pytest.mark.parametrize("listed", [(), ("swing",), ("swing", "follow")])
def test_a_follower_is_refused_in_one_way(listed):
    """W1 fixes (task 5 review 4): a cable to a part a Follower lifts was refused with by=[swing] for leaving the
    Follower out, and with it listed for listing it, each sending the agent to the other; now every by= gets the
    same fix: end the cable on a part a Slide or a Swing moves."""
    message = _refused(type("PenLift", (PenLift,), {"listed": listed})())
    assert "a Follower (Follower(collar on horn)), which cables_ok can't sample (it samples a mech.Slide's travel, " \
        "a mech.Swing's turn and a mech.Linkage's drive, each over its range): end the cable on a part a Slide, a " \
        "Swing or a Linkage moves (horn, which the Follower rides on) or on a still part" in message, message


class CarriedLift(PenLift):
    """The rules re-review's N1 (`p_follower_carried.py`): the collar carried by a kept Slide and lifted by a
    Follower riding on a Swing, a cable from the collar to a post."""

    listed = ("slide", "swing")

    def build(self):
        from aicad import deg
        from aicad.kits.mech import Servo, ServoHorn

        self.servo = Servo("SG90").at(0 * mm, 0 * mm, 0 * mm, axis="+x")
        self.horn = ServoHorn("SG90", "single").at(30.3 * mm, 0 * mm, 0 * mm, axis="+x")
        self.collar = Collar()
        self.post = Post()
        self.slide = mech.Slide(self.servo, along="+x", range=(-20 * mm, 20 * mm), at=0 * mm,
                                carried=[self.horn, self.collar])
        self.swing = mech.Swing(self.horn, about=self.servo.shaft, range=(0 * deg, 30 * deg), rides=[self.servo])
        self.follow = mech.Follower(self.collar, along="+z", rides_on=self.swing)
        self.c = Cable("CF9_4X05", ends=(self.collar.j, self.post.t))


@pytest.mark.parametrize("listed", [("slide", "swing"), ("slide",)])
def test_a_follower_lifting_a_part_a_kept_slide_carries_is_refused(listed):
    """Fix batch 2 (rules re-review N1): a Slide that carries the collar covered the Follower that lifts it, so its
    lift was never sampled and all ten lines passed; a Train's slid member is the only one a Slide covers."""
    message = _refused(type("CarriedLift", (CarriedLift,), {"listed": listed})())
    assert "c's j moves with collar's motion, a Follower (Follower(collar on horn)), which cables_ok can't sample" \
        in message, message


class StillPosts(PenLift):
    """The rules re-review's M1 (`p_follower_listed.py`): a Follower in by= that moves no cable's end or clip."""

    listed = ("swing", "follow")

    def build(self):
        from aicad import deg
        from aicad.kits.mech import Servo, ServoHorn

        self.servo = Servo("SG90").at(0 * mm, 0 * mm, 0 * mm, axis="+x")
        self.horn = ServoHorn("SG90", "single").at(30.3 * mm, 0 * mm, 0 * mm, axis="+x")
        self.collar = Collar()
        self.post = Post()
        self.post2 = type("Post2", (Post,), {"at_y": 120.0, "at_z": 40.0})()
        self.swing = mech.Swing(self.horn, about=self.servo.shaft, range=(0 * deg, 30 * deg), rides=[self.servo])
        self.follow = mech.Follower(self.collar, along="+z", rides_on=self.swing)
        self.c = Cable("CF9_4X05", ends=(self.post2.t, self.post.t))


def test_a_follower_in_by_that_moves_no_cable_is_told_to_leave_it_out():
    """Fix batch 2 (rules re-review M1): it was told to end the cable on a part a Slide or a Swing moves, which it
    already does; the fix that works is to leave the Follower out of by=."""
    message = _refused(StillPosts())
    assert "by= lists a Follower (Follower(collar on horn)), which moves no cable's end, clip or chain here: " \
        "leave it out of by=" in message, message


class NoCable(StillPosts):
    """StillPosts with no cable: by= still lists the Follower."""

    def build(self):
        from aicad import deg
        from aicad.kits.mech import Servo, ServoHorn

        self.servo = Servo("SG90").at(0 * mm, 0 * mm, 0 * mm, axis="+x")
        self.horn = ServoHorn("SG90", "single").at(30.3 * mm, 0 * mm, 0 * mm, axis="+x")
        self.collar = Collar()
        self.swing = mech.Swing(self.horn, about=self.servo.shaft, range=(0 * deg, 30 * deg), rides=[self.servo])
        self.follow = mech.Follower(self.collar, along="+z", rides_on=self.swing)


def test_a_model_with_no_cable_is_told_to_declare_one_before_anything_about_by():
    """W1 fix batch 4 (fix 2 re-review minor 4): the Follower refusal ran first, so a model with no cable was told
    to leave the Follower out of by=, then, once it had, that it has no cable."""
    message = _refused(NoCable())
    assert "has no Cable below it: declare one in build()" in message and "Follower" not in message, message


class ArmLift(PenLift):
    """The collar swung on the servo's shaft itself (no Follower): a span a Swing moves."""

    listed = ("swing",)

    def build(self):
        from aicad import deg
        from aicad.kits.mech import Servo

        self.servo = Servo("SG90").at(0 * mm, 0 * mm, 0 * mm, axis="+x")
        self.collar = Collar()
        self.post = Post()
        self.swing = mech.Swing(self.collar, about=self.servo.shaft, range=(0 * deg, 30 * deg), rides=[self.servo])
        self.c = Cable("CF9_4X05", ends=(self.collar.j, self.post.t))


def test_a_span_a_swing_moves_is_sampled_in_degrees():
    """Spec §4 (task 5 test gap, task 6 minor 1): a Swing in by= is sampled at the step that keeps its bound (Decision
    5), and the length line says that step in degrees, not "1mm"."""
    result = build(ArmLift())
    rules = {c.name.removeprefix("cables_ok(").replace("): ", ":"): c for c in result.checks}
    assert rules["c:turn"].passed and "R30.25 (k_moving: its ends move apart)" in rules["c:turn"].message
    length = rules["c:length"]
    assert length.passed and "deg, its " in length.message and "sampled at 1mm" not in length.message, length.message


@pytest.mark.parametrize("keep", [False, True])
def test_a_trains_carriage_is_sampled_through_its_slide(monkeypatch, keep):
    """W1 fixes (task 5 review 4): R1's TrainAxis keeps its drive as a Train and makes its slide in a method, so a
    cable to its table was refused whatever by= said; the one refusal names the slide to keep, and kept, it covers
    the Train's member (the table) and passes."""
    import tests.mech.test_r1_drives as rd

    class JTable(rd.Table):
        def build(self):
            super().build()
            self.j_frame = Datum.frame(at=(0 * mm, 60 * mm, 6 * mm), normal="+y")
            self.port("j", self.j_frame)

    monkeypatch.setattr(rd, "Table", JTable)

    class Wired(rd.TrainAxis):
        def build(self):
            super().build()
            self.post = type("TablePost", (Post,), {"at_y": 200.0, "at_z": 51.0})()
            self.c = Cable("CF9_4X05", ends=(self.table.j, self.post.t))
            if keep:
                self.travel = self.slide()

        def checks(self):
            yield from cables_ok(self, by=[self.travel] if keep else [])

    if not keep:
        message = _refused(Wired())
        assert "c's j moves with table's motion, a Train (" in message and "keep the mech.Slide that carries table " \
            "in build() (self.travel = mech.Slide(...)) and list it in by=" in message, message
        return
    result = build(Wired())
    rules = [c for c in result.checks if c.name.startswith("cables_ok")]
    # W1 fix batch 3: twelve rules a cable (seated and clear joined)
    assert len(rules) == 16 and rules[1].name == "cables_ok(c): turn" and rules[1].passed, rules[1].message  # W2: 14
    # sheaths: 15 (apart); crossings: 16 (crossing)
    assert "R30.25 (k_moving: its ends move apart)" in rules[1].message


class NestedStage(Assembly):
    """A cable declared in a sub-assembly: its collar on the stage's own exported travel, its post still; `whole`
    another cable whose ends are both still in the stage."""

    def build(self):
        self.collar = Collar()
        self.post = Post()
        self.lug = type("Lug", (Collar,), {})()  # the collar's twin, still
        self.post3 = type("Post3", (Post,), {"at_y": 300.0, "at_z": 60.0})()
        self.c = Cable("CF9_4X05", ends=(self.collar.j, self.post.t))
        self.whole = Cable("CF9_4X05", ends=(self.lug.j, self.post3.t))
        self.travel = mech.Slide(self.collar, along="+x", range=(-20 * mm, 20 * mm), at=0 * mm)
        self.port("travel", self.travel)

    def checks(self):
        yield from cables_ok(self, by=[self.travel])


class NestedGantry(Assembly):
    def build(self):
        self.stage = NestedStage()
        self.y = mech.Slide(self.stage, along="+y", range=(-50 * mm, 50 * mm), at=0 * mm)


def test_a_nested_cables_spans_read_the_motions_below_its_owner():
    """Fix batch 2 (task-1 minor 3, the owner gap): `motions_of` stops at the cable's owner. The stage's own travel
    moves the collar from the post (k_moving, sampled); the gantry's slide, declared above, moves the stage whole, so
    every waypoint with it: no span's ends apart (k_fixed, one length), and the stage's cables_ok, which can't name
    it, is not asked to list it."""
    result = build(NestedGantry())
    assert not [d for d in result.diagnostics if d.level == "error"], [d.message for d in result.diagnostics]
    rules = {c.name: c for c in result.checks}
    assert "(k_moving: its ends move apart)" in rules["cables_ok(c): turn"].message
    assert "(k_fixed)" in rules["cables_ok(whole): turn"].message
    assert "one length: no listed motion moves its ends apart" in rules["cables_ok(whole): length"].message


class Sled(Assembly):
    """A cable declared here, its collar on a slide its parent declares (through an exported part port): the fix 2
    re-review's owner_gap.py, its sub variant."""

    def build(self):
        self.collar = Collar()
        self.post = Post()
        self.c = Cable("CF9_4X05", ends=(self.collar.j, self.post.t))
        self.port("collar", self.collar)

    def checks(self):
        yield from cables_ok(self)


class SledRoot(Assembly):
    def build(self):
        self.s = Sled()
        self.slide = mech.Slide(self.s.collar, along="+x", range=(-50 * mm, 50 * mm), at=0 * mm)


def test_a_motion_declared_above_the_cables_assembly_moving_a_part_below_it_is_refused():
    """W1 fix batch 4 (fix 2 re-review minor 2, the owner gap's residual): the sled's cables_ok passed with k_fixed and
    one length while the root's slide, declared above the sled, moved the cable's end (its cut short by up to the
    travel); a root check reading that slide refuses it, in turns' words. cables_ok refuses it too."""
    result = build(SledRoot())
    [error] = [d for d in result.diagnostics if d.level == "error"] or [None]
    lines = [c for c in result.checks if c.name.startswith("cables_ok")]
    assert error is None and len(lines) == 1 and not lines[0].passed, \
        [c.message for c in result.checks if c.name.startswith("cables_ok")]
    assert "c's j moves with collar's motion, declared above s in SledRoot.build(): it can't be sampled here " \
        "(the motions a cable's spans are laid from are its assembly's): the Slide is made inside" in \
        lines[0].message, lines[0].message


def test_a_pose_is_named_as_its_override():
    """Decision 21: `-o pos=...` (the root's own parameter), a slide given a plain number has none."""
    from aicad.cables.ok import override_of

    rig = Rig()
    rig.record()
    assert override_of(rig.slide) == "pos"
    loose = mech.Slide(rig.carriage, along="+x", range=(-150 * mm, 150 * mm), at=0 * mm)
    assert override_of(loose) is None


SHARED = 0 * mm  # one object, two parameters' default


class Inner(Assembly):
    pos: Length = 0 * mm

    def build(self):
        self.carriage = Carriage()
        self.slide = mech.Slide(self.carriage, along="+x", range=(-150 * mm, 150 * mm), at=self.pos)


def test_a_pose_below_the_root_is_named_by_its_path_and_never_guessed():
    """Decision 21 below the root (`-o outer.inner.pos=`), and W1 fixes (task 5 minor): two parameters holding one
    shared object can't say which the slide reads; it named the last, now none (the slide's label is used)."""
    from aicad.cables.ok import override_of

    class Outer(Assembly):
        def build(self):
            self.inner = Inner(pos=12 * mm)

    class Two(Assembly):
        a: Length = SHARED
        b: Length = SHARED

        def build(self):
            self.inner = Inner(pos=self.a)

    outer, two = Outer(), Two()
    outer.record()
    two.record()
    assert override_of(outer.inner.slide) == "outer.inner.pos"
    assert override_of(two.inner.slide) is None


# --- cable-probe b's stuck point 7: the cables through a chain laid end for end (reverse=True) ----------------------


class EndForEnd(Rig):
    """Rig turned half round z, its carriage built at `pos` on a slide along +x: the chain laid end for end
    (turn=180deg, its runs along the world's -x), the cables leaving its fixed end toward +x. `reverse`: the chain
    takes the slide's position as is (position=self.pos, reverse=True); else position=self.pos alone, the probe's
    first build."""

    reverse = True

    def build(self):
        turn = 180 * deg
        self.base = self.base_kind().at(0 * mm, 0 * mm, 0 * mm, turn=turn)
        spec = chain_data.drag_chain(self.chain_name)
        h = spec.outer_h.value
        self.chain = DragChain(spec=spec, stroke=300 * mm, position=self.pos, tray=self.base,
                               reverse=self.reverse).at(0 * mm, 0 * mm, 0 * mm, turn=turn)
        self.carriage = self.carriage_kind().at(self.pos, 0 * mm, 2 * spec.r + h / 2 * mm - 160 * mm, turn=turn)
        self.slide = mech.Slide(self.carriage, along="+x", range=(-150 * mm, 150 * mm), at=self.pos,
                                chains=[self.chain])
        for i, name in enumerate(self.cables):
            setattr(self, f"c{i}", Cable(name, ends=(getattr(self.carriage, f"j{i}"), getattr(self.base, f"t{i}")),
                                         via=[self.chain]))


def _turned(pos, reverse=True) -> dict:
    result = build(type("EndForEnd", (EndForEnd,), {"reverse": reverse})(pos=pos * mm))
    return {c.name.removeprefix("cables_ok(").replace("): ", ":"): c for c in result.checks}, result


def _readings(rules: dict, flip: bool = False) -> dict:
    """Each rule's (passed, message), a pose's -o pos= negated with `flip` (the turned rig's pose p is the rig's
    -p)."""
    import re

    def negated(m):
        return f"-o pos={-float(m.group(1)):g}mm"

    return {k: (c.passed, re.sub(r"-o pos=(-?[\d.]+)mm", negated, c.message) if flip else c.message)
            for k, c in rules.items()}


def _half_turned(text: str) -> str:
    """`text`'s points `(x, y, z)` turned half round z: x and y negated."""
    import re

    def turned(m):
        x, y, z = (float(v) for v in m.groups())
        return f"({-x + 0.0:g}, {-y + 0.0:g}, {z:g})"

    return re.sub(r"\((-?[\d.]+), (-?[\d.]+), (-?[\d.]+)\)", turned, text)


@pytest.mark.parametrize("pos", [150, -100])
def test_cables_through_a_chain_laid_end_for_end_read_as_the_rig_turned(pos):
    """The turned rig at pos is the rig at -pos seen from the other side: with reverse=True every rule reads the
    same, word for word, a pose's -o pos= negated (at 150: each cut 700mm, its free and chain lengths, the turns at
    every pose; at -100 the same spans that can't turn at the same poses). Without it (the probe's first build) the
    chain's moving end is built 2·pos from the carriage: its spans can't turn."""
    turned, result = _turned(pos)
    assert not [d for d in result.diagnostics if d.level == "error"], [d.message for d in result.diagnostics]
    plain, _ = _rules(params={"pos": -pos * mm})
    readings, expected = _readings(turned, flip=True), _readings(plain)
    # W2 Task 5: the stack line's slot places are points in the rig's axes, which the turned rig turns half round:
    # each (x, y, z) read with x and y negated, the rest word for word
    passed, stack = readings.pop("chain:stack")
    assert (passed, _half_turned(stack)) == expected.pop("chain:stack")
    assert readings == expected
    if pos == 150:
        assert "c0: cut 700mm" in turned["c0:length"].message and turned["c0:turn"].passed, \
            turned["c0:length"].message
        unreversed, _ = _turned(pos, reverse=False)
        assert not unreversed["c0:turn"].passed and "can't turn" in unreversed["c0:turn"].message
