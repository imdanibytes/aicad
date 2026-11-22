"""The `wood_screws` card (M2e Task 9): #6 to #12 wood screws through a carried piece into a holding piece. A joint made
with the card's helpers passes every rule; a joint that breaks one rule fails that rule alone, citing its source; the
helpers give the research note's values (docs/superpowers/research/cards/wood_screws.md); `aicad card wood_screws`
shows them."""
import json
import math

import pytest

from aicad import Assembly, Chamfer, Extrude, Holes, Part, Sketch, build, clearance, deg, inch, mm
from aicad.cards import CardError, find_cards, get_card, spec_call, wood_screws
from aicad.catalog import WOOD_6, WOOD_8, WOOD_8_PAN, WOOD_10, WOOD_12, WoodScrew
from aicad.cli import main
from aicad.core.units import Quantity
from aicad.profile import Profile
from tests.cards._helpers import assert_fails_alone, failed, rules_of

SPEC = wood_screws.screw(8, 2 * inch)
PAN = wood_screws.screw(8, 2 * inch, "pan")
RULES = ["clearance", "pilot", "embedment", "countersink"]
AT = [(-30 * mm, 0 * mm), (30 * mm, 0 * mm)]


class Side(Part):
    """The carried piece: 100 x 60mm, `t` thick (z 0..t), the clearance holes through it from its top (`hole_d`,
    default `clearance(spec.screw)`), countersunk from the top with the card's helpers (`seat`: "cone", "none", or
    `taper`, a cone of another angle)."""

    spec = SPEC
    t = 19 * mm
    hole_d = None
    hole_depth = None  # through
    seat = "cone"
    taper = None
    mouth = None  # the countersink's width, else the helper's
    from_back = False  # the countersink cut from the bottom face

    def build(self):
        s = self.spec
        self.board = Extrude(Sketch.rect(100 * mm, 60 * mm), self.t)
        d = self.hole_d or clearance(s.screw)
        holes = Holes(d, at=AT) if self.hole_depth is None else Holes(d, self.hole_depth, at=AT)
        self.holes = holes.through(self.board.end)
        if self.seat == "cone":
            if self.taper is None and self.mouth is None:  # the card's helpers
                mouth, depth, taper = s.countersink_sketch(), s.countersink_depth(), s.countersink_taper
            else:  # a cone of another angle or width
                across = self.mouth or s.head_d + 0.3 * mm
                taper = self.taper or s.countersink_taper
                mouth = Sketch.circle(across / 2)
                depth = (across - s.d) / 2 / math.tan(math.radians(taper.value))
            face = self.board.start if self.from_back else self.board.end
            self.csk = Extrude(mouth.on(face).at_each(AT), depth, taper=taper, cut=True)
        self.port("top", self.board.end)
        self.port("screws", self.holes)


class Post(Part):
    """The holding piece: 100 x 60mm, `t` thick (z 0..t), the pilots `pilot_d` (default the softwood's) `depth` deep
    from its top at `points`."""

    spec = SPEC
    t = 38 * mm
    pilot_d = None
    depth = 32 * mm
    points = AT
    from_below = False  # the pilots drilled from the bottom face
    upstand = False  # a 19mm upstand beside the side (the post 140mm wide): the side sits in a rebate

    def build(self):
        self.board = Extrude(Sketch.rect(140 * mm if self.upstand else 100 * mm, 60 * mm), self.t)
        if self.upstand:
            self.stand = Extrude(Sketch.rect(20 * mm, 60 * mm).on(self.board.end, offset=(60 * mm, 0 * mm)), 19 * mm)
        face = self.board.start if self.from_below else self.board.end
        self.leads = Holes(self.pilot_d or self.spec.pilot("softwood"), self.depth, at=self.points).through(face)
        self.port("pilots", self.leads)


class Joint(Assembly):
    """The side screwed down onto the post's top; the assembly follows the spec (`spec`, made for the side's and
    the post's attributes `side_attrs` and `post_attrs`), the seat bound unless `bind_seat` is False."""

    spec = SPEC
    side_attrs = {}
    post_attrs = {}
    bind_seat = True
    turn = 0 * deg
    gap = 0 * mm
    side_cls = None  # a Side subclass to draw the carried piece with
    post_cls = None  # a Post subclass to draw the holding piece with

    def build(self):
        spec = self.spec
        post = type("Post", (self.post_cls or Post,), {"spec": spec, **self.post_attrs})()
        side = type("Side", (self.side_cls or Side,), {"spec": spec, **self.side_attrs})()
        self.post = post.at(0 * mm, 0 * mm, 0 * mm, turn=self.turn)
        self.side = side.at(0 * mm, 0 * mm, post.t + self.gap, turn=self.turn)
        roles = dict(clearance_hole=self.side.ports["screws"], pilot_hole=self.post.ports["pilots"],
                     holding_piece=self.post)
        if self.bind_seat:
            roles["seat"] = self.side.ports["top"]
        self.follows(spec, **roles)


def joint(**attrs) -> Joint:
    return type("Joint", (Joint,), attrs)()


class HelperSide(Part):
    """The carried piece drawn with the card's hole helpers alone: the clearance holes and, for a flat head, the
    countersinks."""

    spec = SPEC
    t = 19 * mm

    def build(self):
        s = self.spec
        self.board = Extrude(Sketch.rect(100 * mm, 60 * mm), self.t)
        self.holes = Holes(s.clearance_hole(), at=AT).through(self.board.end)
        if s.head == "countersunk":
            self.csk = s.countersink(self.board.end, at=AT)
        self.port("top", self.board.end)
        self.port("screws", self.holes)


class HelperPost(Part):
    """The holding piece drawn with the card's pilot helper: the pilots for `species`, as deep as the screw reaches
    through the carried piece (19mm)."""

    spec = SPEC
    t = 38 * mm
    species = "softwood"

    def build(self):
        self.board = Extrude(Sketch.rect(100 * mm, 60 * mm), self.t)
        self.leads = Holes(*self.spec.pilot_hole(HelperSide.t, self.species), at=AT).through(self.board.end)
        self.port("pilots", self.leads)


# --- joints that follow the card ----------------------------------------------------------------------------------


@pytest.mark.parametrize("spec", [SPEC, PAN, wood_screws.screw(4 * mm, 50 * mm)], ids=str)
def test_a_joint_made_with_the_helpers_passes_every_rule(spec):
    result = build(joint(spec=spec, side_attrs={"seat": "cone" if spec.head == "countersunk" else "none"}))
    checks = rules_of(result)
    assert list(checks) == RULES
    assert all(c.passed for c in checks.values()), {k: c.message for k, c in checks.items()}
    assert result.ok
    assert checks["embedment"].measured.startswith("pilots 32mm deep, the screw reaching")


@pytest.mark.parametrize("spec, post", [
    (SPEC, {}), (PAN, {}), (SPEC, {"species": "hardwood"}), (wood_screws.screw(4 * mm, 50 * mm), {}),
    (wood_screws.screw(6, 1.75 * inch), {}), (wood_screws.screw(12, 2.5 * inch), {"t": 50 * mm}),
], ids=lambda x: str(x) if not isinstance(x, dict) else ",".join(x) or "-")
def test_a_joint_made_only_with_the_hole_helpers_passes_every_rule(spec, post):
    result = build(joint(spec=spec, side_cls=HelperSide, post_cls=HelperPost, post_attrs=post))
    checks = rules_of(result)
    assert list(checks) == RULES
    assert all(c.passed for c in checks.values()), {k: c.message for k, c in checks.items()}
    assert result.ok
    reach = spec.length.value - HelperSide.t.value  # the pilots as deep as the screw reaches
    assert checks["embedment"].measured.startswith(f"pilots {reach:g}mm deep, the screw reaching {reach:g}mm")


def test_the_modules_example_with_the_helpers_passes():
    class Carried(Part):  # the module docstring's carried piece, as written there
        def build(self):
            spec = wood_screws.screw(8, 2 * inch)
            self.side = Extrude(Sketch.rect(100 * mm, 60 * mm), 19 * mm)
            self.holes = Holes(spec.clearance_hole(), at=AT).through(self.side.end)
            self.csk = spec.countersink(self.side.end, at=AT)
            self.port("screws", self.holes)
            self.port("top", self.side.end)

    class Holding(Part):
        def build(self):
            spec = wood_screws.screw(8, 2 * inch)
            self.post = Extrude(Sketch.rect(100 * mm, 60 * mm), 38 * mm)
            self.leads = Holes(*spec.pilot_hole(19 * mm, "softwood"), at=AT).through(self.post.end)
            self.port("pilots", self.leads)

    for line in ("self.holes = Holes(spec.clearance_hole(), at=AT).through(self.side.end)",
                 "self.csk = spec.countersink(self.side.end, at=AT)",
                 'self.leads = Holes(*spec.pilot_hole(19 * mm, "softwood"), at=AT).through(self.post.end)'):
        assert line in wood_screws.__doc__, line

    class Example(Assembly):
        def build(self):
            spec = wood_screws.screw(8, 2 * inch)
            self.post = Holding()
            self.side = Carried().at(0 * mm, 0 * mm, 38 * mm)
            self.follows(spec, clearance_hole=self.side.ports["screws"], pilot_hole=self.post.ports["pilots"],
                         holding_piece=self.post, seat=self.side.ports["top"])

    result = build(Example())
    assert list(rules_of(result)) == RULES and failed(result) == [] and result.ok


def test_the_hole_helpers_give_the_research_notes_values():
    profile = Profile(fits={"clearance": 0.5 * mm, "close": 0.15 * mm, "press": -0.1 * mm})
    assert SPEC.clearance_hole() == clearance(WOOD_8) == 11 / 64 * inch + 0.3 * mm
    assert SPEC.clearance_hole(0.5 * mm) == clearance(WOOD_8, profile=profile)
    assert SPEC.pilot_hole(19 * mm) == (7 / 64 * inch, 31.8 * mm)  # 2in less 19mm
    assert PAN.pilot_hole(19 * mm, "hardwood") == (1 / 8 * inch, 31.8 * mm)
    with pytest.raises(CardError, match="the species is"):
        SPEC.pilot_hole(19 * mm, "oak")
    with pytest.raises(CardError, match="no longer than the screw") as info:
        SPEC.pilot_hole(60 * mm)
    assert info.value.code == "unknown-spec"
    with pytest.raises(CardError, match="a pan head takes no countersink"):
        PAN.countersink(None, at=AT)


def test_the_measured_values_of_the_conforming_joint():
    checks = rules_of(build(joint()))
    assert checks["clearance"].measured == "4.67mm"  # 11/64in plus the 0.3mm allowance
    assert checks["pilot"].measured == "2.78mm across"  # 7/64in
    assert checks["embedment"].measured == ("pilots 32mm deep, the screw reaching 31.8mm into the holding piece "
                                            "(through 19mm of the carried piece)")
    assert checks["countersink"].measured == "82deg, 8.73mm across; 82deg, 8.73mm across"


def test_a_joint_turned_in_an_assembly_passes():
    result = build(joint(turn=35 * deg))
    assert list(rules_of(result)) == RULES and failed(result) == [], {k: c.message for k, c in rules_of(result).items()}


def test_the_hardwood_pilot_and_a_moderately_larger_allowance_pass():
    assert failed(build(joint(post_attrs={"pilot_d": SPEC.pilot("hardwood")}))) == []
    profile = Profile(fits={"clearance": 0.5 * mm, "close": 0.15 * mm, "press": -0.1 * mm})
    result = build(joint(side_attrs={"hole_d": clearance(WOOD_8, profile=profile)}), profile)
    assert failed(result) == []


def test_without_a_seat_the_countersink_is_skipped():
    result = build(joint(bind_seat=False))
    assert list(rules_of(result)) == RULES[:3] and failed(result) == []


class Example(Assembly):  # the module docstring's example, as written there
    def build(self):
        spec = wood_screws.screw(8, 2 * inch)
        self.post = Post()                                # 38mm, holds the points: pilots 32mm deep
        self.side = Side().at(0 * mm, 0 * mm, 38 * mm)    # 19mm on it: clearance holes, countersunk
        self.follows(spec, clearance_hole=self.side.ports["screws"], pilot_hole=self.post.ports["pilots"],
                     holding_piece=self.post, seat=self.side.ports["top"])


def test_the_modules_example_passes():
    assert ('self.follows(spec, clearance_hole=self.side.ports["screws"], pilot_hole=self.post.ports["pilots"],'
            in wood_screws.__doc__)
    result = build(Example())
    assert list(rules_of(result)) == RULES and failed(result) == [] and result.ok


# --- each rule broken alone ------------------------------------------------------------------------------------------


def test_a_clearance_hole_too_wide_fails_the_clearance():
    check = assert_fails_alone(build(joint(side_attrs={"hole_d": 6 * mm})), "clearance")
    assert check.measured == "6mm"
    assert check.expected == "4.37mm to 5.06mm (the #8's 4.37mm shank hole, 0.3mm allowance)"


def test_a_clearance_hole_under_the_screw_says_the_thread_bites():
    check = assert_fails_alone(build(joint(spec=PAN, side_attrs={"hole_d": 3.5 * mm, "seat": "none"})), "clearance")
    assert check.measured == ("3.5mm: under the screw's 4.17mm, the thread bites the carried piece and the joint "
                              "never pulls tight")


@pytest.mark.parametrize("post, measured", [
    ({"pilot_d": 4 * mm}, "4mm across: over the hardwood's pilot, the thread bites too little"),
    ({"pilot_d": 2 * mm}, "2mm across: under the softwood's pilot, the screw splits the wood"),
    ({"points": [(-30 * mm, 1 * mm), (30 * mm, 0 * mm)]}, "2.78mm across, but pilot 1 is 1mm off the nearest free "
                                                      "clearance hole's axis: the screw cannot pass both"),
    ({"points": AT[:1]}, "2.78mm across, but 1 pilots for 2 clearance holes: a screw with no pilot, or a pilot with "
                         "no screw"),
])
def test_a_pilot_of_the_wrong_size_or_place_fails_the_pilot(post, measured):
    check = assert_fails_alone(build(joint(post_attrs=post)), "pilot")
    assert check.measured == measured


def test_a_shallow_pilot_fails_the_embedment():
    check = assert_fails_alone(build(joint(post_attrs={"depth": 20 * mm})), "embedment")
    assert check.measured == ("pilots 20mm deep, the screw reaching 31.8mm into the holding piece (through 19mm of the "
                              "carried piece): the pilots stop short")
    assert check.expected == ("at least 29.16mm (7 x the #8's 4.17mm) into the holding piece, for the pilots and the "
                              "50.8mm screw, its tip inside")


def test_a_screw_too_short_fails_the_embedment():
    check = assert_fails_alone(build(joint(spec=wood_screws.screw(8, 1.25 * inch))), "embedment")
    assert check.measured.endswith(": the screw is too short, at least 48.16mm long")


def test_a_screw_through_the_far_side_fails_the_embedment():
    check = assert_fails_alone(build(joint(spec=wood_screws.screw(8, 2.5 * inch))), "embedment")
    assert check.measured.endswith(": its tip comes 6.5mm out of the holding piece's far side (38mm deep there)")


def test_a_blind_clearance_hole_fails_the_embedment():
    check = assert_fails_alone(build(joint(side_attrs={"hole_depth": 10 * mm})), "embedment")
    assert check.measured == ("the clearance holes end 9mm before the pilots begin: a blind clearance hole or a gap "
                              "between the pieces (the shank threads the carried piece, or the joint never closes), or "
                              "pilots drilled from the holding piece's far face")


def test_pilots_drilled_from_the_far_face_fail_the_embedment():
    check = assert_fails_alone(build(joint(post_attrs={"from_below": True})), "embedment")
    assert check.measured.startswith("the clearance holes end 6mm before the pilots begin")


def test_a_gap_between_the_pieces_fails_the_embedment():
    # the carried piece's thickness is its own (19mm, as the conforming joint reads), never the gap with it
    check = assert_fails_alone(build(joint(gap=1 * mm)), "embedment")
    assert check.measured.startswith("the clearance holes end 1mm before the pilots begin")


class Spans:
    """A `Measure` giving the embedment rule its spans along +z (from the carried piece into the holding piece), as
    `(lo, hi)` in mm by role, and no countersinks."""

    def __init__(self, **spans):
        self.spans = spans

    def axis(self, role):
        return (0.0, 0.0, 1.0)

    def span(self, role, axis):
        return tuple(Quantity(v, "length") for v in self.spans[role])

    def countersinks(self, role):
        return [None for _ in AT]


@pytest.mark.parametrize("pilots, ok", [((0, 51), True), ((10, 51), True), ((19, 51), True)])
def test_pilots_that_start_in_the_carried_piece_count_from_the_holding_pieces_face(pilots, ok):
    # pilots drilled through both pieces (the holes' walls run on up into the carried piece, its clearance holes
    # wider): the embedment counts from where the holding piece begins, not from where the pilots do (M2e final
    # review: pins `face = max(p[0], h[0])`)
    m = Spans(clearance_hole=(0, 19), pilot_hole=pilots, holding_piece=(19, 57))
    outcome = wood_screws.embedment.fn(m, SPEC)
    assert outcome.ok is ok
    assert outcome.measured == ("pilots 32mm deep, the screw reaching 31.8mm into the holding piece (through 19mm of "
                                "the carried piece)")


def test_a_carried_piece_set_in_a_rebate_passes():
    # the holding piece's material stands 19mm up beside the carried piece, as a notched leg's does round its beam
    result = build(joint(post_attrs={"upstand": True}))
    checks = rules_of(result)
    assert list(checks) == RULES and failed(result) == [], {k: c.message for k, c in checks.items()}
    assert checks["embedment"].measured == ("pilots 32mm deep, the screw reaching 31.8mm into the holding piece "
                                            "(through 19mm of the carried piece)")


def test_a_countersink_too_wide_fails_the_countersink():
    check = assert_fails_alone(build(joint(side_attrs={"mouth": 16 * mm})), "countersink")
    assert check.measured == "hole 1: the cone is 16mm across, the head sinks 4.35mm below the seat"
    assert check.expected == "a 80 to 82deg cone at each hole, opening on the seat, 8.43mm to 9.73mm across"


def test_a_countersink_from_the_other_face_fails_the_countersink():
    check = assert_fails_alone(build(joint(side_attrs={"from_back": True})), "countersink")
    assert check.measured == "hole 1: its cone opens 19mm off the seat (countersunk from the other face?)"


def test_a_wood_screw_of_your_own_works_end_to_end():
    # the catalog reply's printed example, as printed
    from aicad.replies import CUSTOM_WOOD_SCREW

    namespace = {"WoodScrew": WoodScrew, "mm": mm, "deg": deg}
    exec(CUSTOM_WOOD_SCREW[0].removeprefix("your own: "), namespace)
    mine = namespace["MY_4MM"]
    assert "wood_screws.screw(MY_4MM, 40*mm)" in CUSTOM_WOOD_SCREW[1]
    spec = wood_screws.screw(mine, 50 * mm)
    assert spec.screw is mine and str(spec) == "wood_screws MY_4MM x 50mm" and spec.head_angle == 90 * deg
    assert spec.shank == 4.5 * mm and spec.embed_min == 28 * mm and spec.d.source.kind == "typical"
    assert clearance(mine) == 4.5 * mm + Profile().fits["clearance"]
    result = build(joint(spec=spec, side_attrs={"taper": 45 * deg}, post_attrs={"depth": 30 * mm}))
    assert list(rules_of(result)) == RULES and failed(result) == [], {k: c.message for k, c in rules_of(result).items()}
    assert wood_screws.screw(WOOD_8, 40 * mm) == wood_screws.screw(8, 40 * mm)  # a catalog screw is its gauge


def test_pilots_outside_the_holding_piece_fail_the_embedment():
    class Wrong(Joint):
        def build(self):
            super().build()

        def follows(self, spec, **roles):  # the holding piece bound to the side, which the pilots are not in
            return super().follows(spec, **{**roles, "holding_piece": self.side})

    check = assert_fails_alone(build(Wrong()), "embedment")
    assert check.measured == "the pilot holes are not in the holding piece"


@pytest.mark.parametrize("side, measured", [
    ({"seat": "none"}, "hole 1 has no cone: the head stands proud of the seat"),
    ({"taper": 50 * deg}, "hole 1: a 100deg cone under the 82deg head (cut it with spec.countersink())"),
])
def test_a_missing_or_wrong_countersink_fails_the_countersink(side, measured):
    check = assert_fails_alone(build(joint(side_attrs=side)), "countersink")
    assert check.measured == measured


class Chamfered(Side):
    """The carried piece countersunk with a `Chamfer` on the holes' top edges (as the pilot's workbench did): an
    equal-distance chamfer is always a 90deg cone."""

    seat = "none"
    chamfer = 2 * mm  # the 4.67mm hole opens to 8.67mm: inside the #8's 8.43 to 9.73mm

    def build(self):
        super().build()
        self.csk = Chamfer(self.chamfer, edges_between=(self.board.end, self.holes.wall))


def test_a_45deg_chamfer_on_a_us_screw_fails_the_countersink():
    # the pilot's false pass: a 90deg cone under an 82deg #8 flat head passed, as the rule took either angle for any
    # screw; the head bears on the cone's rim alone
    check = assert_fails_alone(build(joint(side_attrs={"seat": "none"}, side_cls=Chamfered)), "countersink")
    assert check.measured == ("hole 1: a 90deg cone under the 82deg head (cut it with spec.countersink()); a metric "
                              "screw? give its diameter: screw(4.2 * mm, ...)")
    # the angle failed: the message cites the angle bands' sources, ASME B18.6.3's and ISO 15065's (M2e final review)
    assert check.message.endswith(f"({wood_screws.CSK_RULE})")
    assert "ASME B18.6.3" in str(wood_screws.CSK_RULE) and "ISO 15065" in str(wood_screws.CSK_RULE)


def test_a_metric_screw_takes_a_90deg_countersink_and_refuses_an_82deg_one():
    metric = wood_screws.screw(4 * mm, 50 * mm)
    assert metric.head_angle == 90 * deg and metric.countersink_taper == 45 * deg
    assert failed(build(joint(spec=metric, side_cls=Chamfered))) == []
    check = assert_fails_alone(build(joint(spec=metric, side_attrs={"taper": 41 * deg})), "countersink")
    assert check.measured == "hole 1: a 82deg cone under the 90deg head (cut it with spec.countersink())"
    assert check.message.endswith(f"({wood_screws.CSK_RULE})")


@pytest.mark.parametrize("taper, ok", [(40 * deg, True), (40.5 * deg, True), (41 * deg, True), (39.5 * deg, False),
                                       (41.5 * deg, False), (42 * deg, False)])
def test_a_us_cone_in_the_heads_band_passes(taper, ok):
    # a US flat head is 80 to 82deg (ASME B18.6.3 table 1): the cone in that band, the 82deg cutter at its top
    assert (failed(build(joint(side_attrs={"taper": taper}))) == []) is ok


@pytest.mark.parametrize("taper, ok", [(44.5 * deg, True), (45 * deg, True), (45.5 * deg, True), (44 * deg, False),
                                       (46 * deg, False)])
def test_a_metric_cone_in_iso_15065s_band_passes(taper, ok):
    # a metric screw's countersink is 90deg +/-1deg (ISO 15065)
    spec = wood_screws.screw(4 * mm, 50 * mm)
    assert (failed(build(joint(spec=spec, side_attrs={"taper": taper}))) == []) is ok


def test_a_metric_screw_has_a_metric_head():
    # a screw by its diameter is DIN 7983's head (dk), not the #8's US one: an 8.4mm 90deg cone seats it
    spec = wood_screws.screw(4 * mm, 50 * mm)
    assert spec.head_d == 8.1 * mm and spec.head_d.source is wood_screws.FULLER_DIN
    assert [wood_screws.screw(d * mm, 50 * mm).head_d.value for d in (3.5, 4.2, 4.8, 5.5)] == [6.8, 8.1, 9.5, 10.8]
    assert wood_screws.screw(4 * mm, 50 * mm, "pan").head_d == wood_screws.screw(8, 50 * mm, "pan").head_d
    result = build(joint(spec=spec, side_attrs={"mouth": 8.4 * mm, "taper": 45 * deg}))
    assert failed(result) == []
    assert rules_of(result)["countersink"].measured == "90deg, 8.4mm across; 90deg, 8.4mm across"
    assert (spec.head_h, spec.head_h.source) == (2.5 * mm, wood_screws.FULLER_DIN)  # DIN 7983's k


@pytest.mark.parametrize("mouth, ok", [(9.4 * mm, True), (9.5 * mm, True), (9.6 * mm, True), (9.7 * mm, False)])
def test_a_metric_countersink_may_be_iso_15065s_width(mouth, ok):
    # ISO 15065's countersink for ST4.2 is Dc 9.4 to 9.6mm: a metric screw's cone may be as wide, though wider than
    # its 8.1mm head plus the allowance and margin (9.4mm)
    spec = wood_screws.screw(4 * mm, 50 * mm)
    assert spec.csk_max == 9.6 * mm and spec.csk_max.source is wood_screws.ISO_15065 and SPEC.csk_max is None
    result = build(joint(spec=spec, side_attrs={"mouth": mouth, "taper": 45 * deg}))
    if ok:
        assert failed(result) == [], {k: c.message for k, c in rules_of(result).items()}
    else:
        assert rules_of(result)["countersink"].expected.endswith("8.1mm to 9.6mm across")
        assert failed(result) == ["countersink"]


def test_a_pan_head_in_a_countersink_fails_the_countersink():
    check = assert_fails_alone(build(joint(spec=PAN, side_attrs={"taper": 41 * deg})), "countersink")
    assert check.measured == "hole 1 is countersunk: the pan head bears on the cone's edge alone"


# --- the helpers give the research note's values ------------------------------------------------------------------


def test_the_values():
    expect = {  # gauge: d, root, flat head, pan head, shank hole, pilots (in)
        6: (0.138, 0.092, 0.279, 0.270, 9 / 64, 3 / 32, 7 / 64),
        8: (0.164, 0.112, 0.332, 0.322, 11 / 64, 7 / 64, 1 / 8),
        10: (0.190, 0.130, 0.385, 0.373, 3 / 16, 1 / 8, 9 / 64),
        12: (0.216, 0.148, 0.438, 0.425, 7 / 32, 9 / 64, 5 / 32),
    }
    for gauge, (d, root, flat, pan, shank, soft, hard) in expect.items():
        spec, pan_spec = wood_screws.screw(gauge, 3 * inch), wood_screws.screw(gauge, 3 * inch, "pan")
        assert (spec.d, spec.root_d, spec.head_d, pan_spec.head_d) == (d * inch, root * inch, flat * inch, pan * inch)
        assert (spec.shank, spec.pilot("softwood"), spec.pilot("hardwood")) == (shank * inch, soft * inch, hard * inch)
        assert spec.embed_min.value == pytest.approx(7 * d * 25.4)
        assert spec.head_angle == 82 * deg and (spec.angle_min, spec.angle_max) == (80 * deg, 82 * deg)
        assert pan_spec.head_angle is None and pan_spec.angle_min is None
        assert spec.iso == {6: "ST3.5", 8: "ST4.2", 10: "ST4.8", 12: "ST5.5"}[gauge]
    assert SPEC.clear_margin == inch / 64 and SPEC.withdrawal_coef == Quantity(108.25, "stress")


def test_the_helpers():
    assert SPEC.screw is WOOD_8 and PAN.screw is WOOD_8_PAN
    assert SPEC.min_length(19 * mm).value == pytest.approx(19 + 7 * 0.164 * 25.4)  # a #8 about 48mm through 19mm
    assert SPEC.countersink_taper == 41 * deg
    p = SPEC.withdrawal(0.42)  # SPF: 108.25 x 0.42^2 x 4.1656 x 29.159mm
    assert p.dim == "force" and p.value == pytest.approx(108.25 * 0.42 ** 2 * 0.164 * 25.4 * 7 * 0.164 * 25.4, rel=1e-6)
    assert SPEC.withdrawal(0.42, 20 * mm).value == pytest.approx(108.25 * 0.1764 * 4.1656 * 20, rel=1e-6)
    with pytest.raises(CardError):
        SPEC.pilot("oak")
    with pytest.raises(CardError):
        SPEC.withdrawal(42)
    with pytest.raises(CardError, match="a pan head takes no countersink"):
        PAN.countersink_depth()


@pytest.mark.parametrize("size, gauge", [(4 * mm, 8), (4.2 * mm, 8), (3.5 * mm, 6), (4.8 * mm, 10), (5.5 * mm, 12),
                                         (8.0, 8)])
def test_a_screw_by_its_diameter_is_its_gauges(size, gauge):
    spec = wood_screws.screw(size, 40 * mm)
    assert spec.gauge == gauge and spec.d == wood_screws.screw(gauge, 40 * mm).d


@pytest.mark.parametrize("args", [(7,), (4.5 * mm,), ("#8",), (True,), (8, 40), (8, 0 * mm), (8, 40 * mm, "round")])
def test_a_screw_the_card_lacks_is_refused(args):
    with pytest.raises(CardError) as info:
        wood_screws.screw(*args)
    assert info.value.code == "unknown-spec"


def test_the_catalog_wood_screws(capsys):
    import aicad
    from aicad.catalog_search import lookup

    assert all(isinstance(s, WoodScrew) and s.kind == "wood_screw" for s in (WOOD_6, WOOD_8, WOOD_10, WOOD_12))
    assert aicad.WOOD_8 is WOOD_8 and aicad.WoodScrew is WoodScrew
    assert clearance(WOOD_8) == 11 / 64 * inch + Profile().fits["clearance"]
    assert [s.name for s in lookup("#8 wood screw")] == ["WOOD_8", "WOOD_8_PAN"]
    assert [s.name for s in lookup("8 pan")] == ["WOOD_8_PAN"] and len(lookup("wood screw")) == 8
    assert lookup("#2 wood screw") == [] and [s.name for s in lookup("#12 wood screw")] == ["WOOD_12", "WOOD_12_PAN"]
    assert not any(isinstance(s, WoodScrew) for s in lookup("#1"))  # not #10 and #12 by a digit inside them
    # D1: "nut" also finds the lead screw's flange nut (aicad.parts); no wood screw or insert is a nut; R1: and the
    # ball nuts (Task 2) and the T-nuts (Task 5)
    assert all(s.kind in ("bolt", "flange_nut", "ball_nut", "t-nut") for s in lookup("nut"))
    assert all(s.kind == "bolt" for s in lookup("bolt"))
    assert main(["catalog", "#8 wood screw"]) == 0
    out = capsys.readouterr().out.splitlines()
    assert out[0].startswith("wood_screw WOOD_8  gauge=8 head=countersunk d=4.1656mm root_d=2.8448mm")
    assert any(line.startswith('your own: MY_4MM = WoodScrew(name="MY_4MM"') for line in out)
    assert main(["catalog", "wood screw"]) == 0
    assert capsys.readouterr().out.splitlines()[-1] == "cards: wood_screws (aicad card wood_screws)"
    assert main(["catalog", "WOOD_12_PAN", "--json"]) == 0
    [item] = json.loads(capsys.readouterr().out)["items"]
    assert item["head"] == "pan" and "head_angle" not in item and item["clearance"]["normal"]["unit"] == "mm"


@pytest.mark.parametrize("args, message", [
    (dict(head="round"), "head must be one of countersunk, pan"),
    (dict(head_angle=None), "a countersunk head gives head_angle"),
    (dict(root_d=5 * mm), "root_d (5mm) must be less than d"),
    (dict(pilot_softwood=3.5 * mm), "pilot_softwood is over pilot_hardwood"),
    (dict(clearances={"snug": 4 * mm}), "clearances= takes a dict of fits"),
    (dict(clearances={"close": 4.2 * mm}), "with \"normal\" the shank hole"),
])
def test_a_wood_screw_of_your_own_is_checked(args, message):
    from aicad.catalog import CatalogError

    given = dict(name="MY_4MM", gauge=8, d=4 * mm, root_d=2.6 * mm, head="countersunk", head_d=8 * mm,
                 head_h=2.8 * mm, head_angle=90 * deg, pilot_softwood=2.5 * mm, pilot_hardwood=3 * mm,
                 clearances={"normal": 4.5 * mm}, source="the maker's drawing")
    WoodScrew(**given)
    with pytest.raises(TypeError):  # clearances are required: no silent fallback to a bolt's table
        WoodScrew(**{k: v for k, v in given.items() if k != "clearances"})
    with pytest.raises(CatalogError, match=message.replace("(", r"\(").replace(")", r"\)")):
        WoodScrew(**{**given, **args})


def test_the_rule_and_convention_text_is_the_specs_values():
    text = {r.id: r.text for r in wood_screws.WoodScrewSpec.rules}
    assert f"plus the project's clearance allowance and {SPEC.clear_margin}" in text["clearance"]
    metric = wood_screws.screw(4 * mm, 50 * mm)
    assert (f"a cone in the head's own band, {SPEC.angle_min.value:g} to {SPEC.angle_max} for a US flat head (a screw "
            f"by its gauge, ASME B18.6.3's head), {metric.angle_min.value:g} to {metric.angle_max} for a metric one (a "
            "screw by its diameter, ISO 15065's countersink)") in text["countersink"]
    assert f"at least {wood_screws.EMBED_DIAMETERS} shank diameters" in text["embedment"]
    conventions = {c.id: c.text for c in wood_screws.WoodScrewSpec.conventions}
    assert f"{SPEC.withdrawal_coef.value:g}G^2 D L newtons" in conventions["named"]


# --- discovery -----------------------------------------------------------------------------------------------------


def test_aicad_card_wood_screws_shows_the_specs_values_rules_and_conventions(capsys):
    assert main(["card", "wood_screws"]) == 0
    out = capsys.readouterr().out
    assert ("  follow: self.follows(wood_screws.screw(...), clearance_hole=<pattern>, pilot_hole=<pattern>, "
            "holding_piece=<part>, seat=<face, optional>)") in out.splitlines()
    assert "  example wood_screws #8 x 50.8mm countersunk" not in out  # the examples are 1.25in
    assert "  example wood_screws #8 x 31.75mm countersunk" in out.splitlines()
    assert "    embed_min = 29.1592mm  (USDA Forest Products Laboratory, Wood Handbook" in out
    for item in RULES + ["flush", "pilot-ends", "end-grain", "named"]:
        assert f"    {item}: " in out, item
    assert main(["card", "wood_screws", "--json"]) == 0
    card = json.loads(capsys.readouterr().out)["card"]
    assert [r["id"] for r in card["specs"][0]["rules"]] == RULES


def test_the_card_is_found_by_its_keywords(capsys):
    for query in ("wood screw", "#8 screw", "pilot hole", "ASME B18.6.1"):
        assert get_card("wood_screws") in find_cards(query), query
    assert spec_call(get_card("wood_screws")) == "wood_screws.screw(...)"
    assert "pilot hole" in wood_screws.WEAK_KEYWORDS


PART = '''"""A shelf held up with #8 wood screws."""
from aicad import Box, Part, mm


class Shelf(Part):
    def build(self):
        self.board = Box(400 * mm, 200 * mm, 19 * mm)
'''


def test_a_part_naming_wood_screws_gets_the_hint_and_a_bare_pilot_hole_does_not(tmp_path, capsys):
    root = tmp_path / "proj"
    (root / "parts").mkdir(parents=True)
    (root / "project.toml").write_text("")
    (root / "parts" / "shelf.py").write_text(PART)
    assert main(["build", str(root / "parts" / "shelf.py"), "--json"]) == 0
    reply = json.loads(capsys.readouterr().out)
    [hint] = [d for d in reply["diagnostics"] if d["code"] == "card-available"]
    assert hint["message"].startswith("parts/shelf.py:1 names wood screws: aicad has the card 'wood_screws'")
    (root / "parts" / "shelf.py").write_text(PART.replace("#8 wood screws", "a pilot hole"))
    assert main(["build", str(root / "parts" / "shelf.py"), "--json"]) == 0
    reply = json.loads(capsys.readouterr().out)
    assert [d for d in reply["diagnostics"] if d["code"] == "card-available"] == []
