"""cables_ok's seated and clear rules (W1 fix batch 3): nothing else checks a cable that doesn't move against a part
that doesn't move (`turns` pairs only parts that move apart), so a clip floating 40mm off its part, or a still cable
through the frame, passed every check (Task 9b, concern 1).

- seated: every end, clip and junction lies on its part (or a part jointed to it that moves with it: a board on its
  tray): a clip's port, the cable's centre, within d/2 and aicad's 1mm of it; a terminal's within its allowance (the
  cable runs that far on into it); a part's own exit on it.
- clear: each free span, as built, reaches no more than 0.01mm into a part that never moves apart from it, nor into
  the parts its stops sit on away from those stops (touching, lying on a face, passes).

The rig: a CF9_4X05 (5.5mm, R27.5 still) from a junction 5mm off an upright's face down to a clip on a base plate
and along the base to a ferrule's terminal; nothing moves."""
import pytest

from aicad import Assembly, Box, Datum, Length, Part, build, deg, joint, mm
from aicad.kits import mech
from aicad.kits.wiring import FERRULE_05, JST_VH, JST_XH, Cable, cables_ok
from aicad.kits.mech import Nema
from tests.helpers import swept_in_full

build = swept_in_full(build)  # check levels: these tests mean the certified sweep

R = 2.75  # the CF9_4X05's radius


class Base(Part):
    """400 x 200 x 10, its top at z 0; a clip `c` at x 0 (`clip_z` its centre over the top, n -x) and a ferrule's
    terminal `t` at x -150 (`t_z` over the top, n +x: the cable arrives against it)."""

    process = "none"
    material = "aluminium_6061"
    clip_z = R
    clip_y = 0.0
    t_z = R

    def build(self):
        self.body = Box(400 * mm, 200 * mm, 10 * mm).at(0 * mm, 0 * mm, -10 * mm)
        self.c_frame = Datum.frame(at=(0 * mm, self.clip_y * mm, self.clip_z * mm), normal="-x")
        self.port("c", self.c_frame)
        self.t_frame = Datum.frame(at=(-150 * mm, 0 * mm, self.t_z * mm), normal="+x")
        self.port("t", self.t_frame, hardware=FERRULE_05)


class Upright(Part):
    """10 x 100 x 150 standing on the base at x 100 to 110; a junction `j` 5mm off its -x face, 100mm up, n -x."""

    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(10 * mm, 100 * mm, 150 * mm).at(105 * mm, 0 * mm, 0 * mm)
        self.j_frame = Datum.frame(at=(95 * mm, 0 * mm, 100 * mm), normal="-x")
        self.port("j", self.j_frame, hardware=JST_VH)


class Block(Part):
    """A 20 x 40 x 30 block standing on the base at `x` (on the cable's way along it at x -75)."""

    process = "none"
    material = "aluminium_6061"
    x: Length = -75 * mm

    def build(self):
        self.body = Box(20 * mm, 40 * mm, 30 * mm).at(self.x, 0 * mm, 0 * mm)


class Rig(Assembly):
    base_kind = Base
    block = False
    moving_block = False

    pos: Length = 0 * mm

    def build(self):
        self.base = self.base_kind()
        self.upright = Upright()
        if self.block or self.moving_block:
            self.obstacle = Block()
        if self.moving_block:  # it moves across the cable: a pair turns sweeps, not clear
            self.slide = mech.Slide(self.obstacle, along="+y", range=(-60 * mm, 60 * mm), at=self.pos)
        self.cable = Cable("CF9_4X05", ends=(self.upright.j, self.base.t), via=[self.base.c])

    def checks(self):
        yield from cables_ok(self, by=[])


def _rules(rig) -> dict:
    result = build(rig)
    assert not [d for d in result.diagnostics if d.level == "error"], [d.message for d in result.diagnostics]
    return {c.name.removeprefix("cables_ok(").replace("): ", ":"): c for c in result.checks}


def _rig(**attrs):
    base = type("Base", (Base,), {k: v for k, v in attrs.items() if k in ("clip_z", "clip_y", "t_z")})
    return type("Rig", (Rig,), {"base_kind": base, **{k: v for k, v in attrs.items() if k in ("block",
                                                                                                "moving_block")}})()


@pytest.fixture(scope="module")
def rules():
    return _rules(_rig())


def test_every_rule_passes_on_a_cable_laid_on_its_parts(rules):
    """The clip on the base's face (its centre d/2 over it), the junction 5mm off the upright (in its JST_VH's 10mm),
    the terminal d/2 over the base: seated; the run along the base lies on it: clear."""
    assert all(c.passed and c.warns is None for c in rules.values()), \
        {k: c.message for k, c in rules.items() if not c.passed or c.warns}
    seated = rules["cable:seated"].message
    assert "base.c 2.8mm off base: a clip, d/2 2.8mm and up to 1mm more (aicad's own seat)" in seated, seated
    assert "upright.j 5mm off upright: within JST_VH's 10mm allowance" in seated, seated


def test_a_clip_40mm_off_its_part_fails_seated_naming_the_gap_and_the_fix():
    seated = _rules(_rig(clip_z=R + 40))["cable:seated"]
    assert not seated.passed and "clip base.c is 42.8mm off base: put its port on the face the cable lies on " \
        "(d/2 = 2.8mm off it, within 1mm more" in seated.message, seated.message


def test_a_terminal_past_its_allowance_off_its_part_fails_seated():
    """The FERRULE_05's 11mm (Phoenix's strip length): a port 30mm over the base is no terminal on it."""
    seated = _rules(_rig(t_z=30.0))["cable:seated"]
    assert not seated.passed and "end base.t (FERRULE_05) is 30mm off base" in seated.message and \
        "within its 11mm allowance" in seated.message, seated.message


def test_a_still_cable_through_a_still_part_fails_clear():
    clear = _rules(_rig(block=True))["cable:clear"]
    assert not clear.passed and "its span 1 (base.c to base.t) passes into obstacle" in clear.message and \
        "add a clip (a port in via=) to route round it" in clear.message, clear.message
    assert "mm³" in clear.message and clear.location is not None


class NearTerminal(Rig):
    """The still block 40mm from the terminal (x -110) on the run's way along the base."""

    def build(self):
        super().build()
        self.obstacle = Block(x=-110 * mm)


def test_clear_names_the_stop_nearest_the_overlap_to_move():
    """W1 fix batch 4 (the after-probe's smaller frictions): the span to route with a clip, or the stop of it
    nearest the overlap to move, base.t."""
    clear = _rules(NearTerminal())["cable:clear"]
    assert not clear.passed and "add a clip (a port in via=) to route round it, or move base.t, the stop of it " \
        "nearest the overlap" in clear.message, clear.message


def test_a_cable_passing_through_its_clips_part_away_from_the_clip_fails_clear():
    """The terminal under the base (10mm off its underside, in the ferrule's 11mm: seated): the run dives through
    the base it is clipped to."""
    rules = _rules(_rig(t_z=-20.0))
    assert rules["cable:seated"].passed, rules["cable:seated"].message
    clear = rules["cable:clear"]
    assert not clear.passed and "its span 1 (base.c to base.t) passes into base, the part base.c and base.t sit on, " \
        "away from those stops" in clear.message, clear.message


def test_a_part_moving_across_a_still_cable_is_turns_not_clear():
    """Moving pairs stay with turns: the block a slide moves sits on the cable as built, and clear leaves it out."""
    clear = _rules(_rig(moving_block=True))["cable:clear"]
    assert clear.passed, clear.message


# --- a terminal on the board its tray carries: on a part jointed to its own ------------------------------------


class Tray(Part):
    """A 60 x 60 x 6 tray on the base at x -150, a `seat` on its top; a ferrule's terminal `t` 18mm over its top, 4mm
    off the +x face of the 30 x 30 x 20 block a joint seats there (Decision 18: a board's terminals are its tray's
    ports)."""

    process = "none"
    material = "petg"

    def build(self):
        self.body = Box(60 * mm, 60 * mm, 6 * mm)
        self.seat_frame = Datum.frame(at=(0 * mm, 0 * mm, 6 * mm), normal="+z")
        self.port("seat", self.seat_frame)
        self.t_frame = Datum.frame(at=(19 * mm, 0 * mm, 24 * mm), normal="+x")
        self.port("t", self.t_frame, hardware=FERRULE_05)


class Riser(Part):
    process = "none"
    material = "petg"

    def build(self):
        self.body = Box(30 * mm, 30 * mm, 20 * mm)
        self.under_frame = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
        self.port("under", self.under_frame)


class Boarded(Assembly):
    jointed = True

    def build(self):
        self.base = Base()
        self.upright = Upright()
        self.tray = Tray().at(-150 * mm, 0 * mm, 0 * mm)
        self.board = Riser()
        if self.jointed:
            joint(self.tray.seat, self.board.under)
        else:
            self.board.at(-150 * mm, 0 * mm, 6 * mm)
        self.cable = Cable("CF9_4X05", ends=(self.upright.j, self.tray.t), via=[self.base.c])

    def checks(self):
        yield from cables_ok(self, by=[])


def test_a_terminal_on_a_part_jointed_to_its_own_is_seated():
    rules = _rules(Boarded())
    seated = rules["cable:seated"]
    assert seated.passed and "tray.t 4mm off board, jointed to tray: within FERRULE_05's 11mm allowance" in \
        seated.message, seated.message
    assert rules["cable:clear"].passed, rules["cable:clear"].message


class Ghost(Part):
    """No body: a port `under` jointed onto a tray's seat and a ferrule's terminal `t` 40mm over it."""

    process = "none"
    material = "petg"

    def build(self):
        self.under_frame = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
        self.port("under", self.under_frame)
        self.t_frame = Datum.frame(at=(0 * mm, 0 * mm, 40 * mm), normal="+x")
        self.port("t", self.t_frame, hardware=FERRULE_05)


class Haunted(Assembly):
    def build(self):
        self.base = Base()
        self.upright = Upright()
        self.tray = Tray().at(-150 * mm, 0 * mm, 0 * mm)
        self.ghost = Ghost()
        joint(self.tray.seat, self.ghost.under)
        self.cable = Cable("CF9_4X05", ends=(self.upright.j, self.ghost.t), via=[self.base.c])

    def checks(self):
        yield from cables_ok(self, by=[])


def test_a_stop_on_a_part_with_no_body_beyond_its_jointed_parts_reach_says_so():
    """W1 fix batch 4 (final review m4): a terminal on a body-less part jointed to a tray, 40mm over the tray: seats
    leaves the body-less part out, and the line raised a stray StopIteration ("the kernel failed to measure")."""
    seated = _rules(Haunted())["cable:seated"]
    assert not seated.passed and "end ghost.t (FERRULE_05)'s part ghost has no body to sit on, and tray, jointed to " \
        "it, is 40mm off: put the port on a part with a body, within its 11mm allowance of it" in seated.message, \
        seated.message


def test_the_same_part_placed_without_a_joint_is_not_its_seat():
    seated = _rules(type("Placed", (Boarded,), {"jointed": False})())["cable:seated"]
    assert not seated.passed and "end tray.t (FERRULE_05) is 18mm off tray" in seated.message, seated.message


# --- a motor's own exit: on its part, the cable leaving its face -----------------------------------------------


def _lead_at():
    """A NEMA 17-40's lead port in its own frame (the connector keep-out's face, n -y)."""
    from aicad.kernel.evaluate import port_frame

    motor = Nema(17, 40 * mm, lead="LEAD_17HS19")
    return tuple(port_frame(build(motor).built, motor.lead).origin)


class Post(Part):
    """A 20 x 20 post on the base with a terminal `j` 5mm off its +y face, at `z`, n +y (toward the lead, which
    arrives against it)."""

    process = "none"
    material = "aluminium_6061"
    z: Length = 20 * mm

    def build(self):
        self.body = Box(20 * mm, 20 * mm, 60 * mm).at(0 * mm, 0 * mm, 0 * mm)
        self.j_frame = Datum.frame(at=(0 * mm, 15 * mm, self.z), normal="+y")
        self.port("j", self.j_frame, hardware=JST_XH)


class Motored(Assembly):
    lead_at = (0.0, 0.0, 0.0)  # the motor's lead port in its own frame (`_lead_at`, read before the build)

    def build(self):
        x, y, z = self.lead_at
        self.base = Base()
        self.motor = Nema(17, 40 * mm, lead="LEAD_17HS19").at(0 * mm, (150 - y) * mm, 60 * mm)
        self.post = Post(z=(60 + z) * mm).at(0 * mm, -20 * mm, 0 * mm)
        self.lead = Cable("LEAD_17HS19", ends=(self.motor.lead, self.post.j))

    def checks(self):
        yield from cables_ok(self, by=[])


def test_a_lead_leaving_its_motors_face_is_seated_and_clear():
    """The exit lies on the motor (the lead's end face on the connector's): its contact is the stop's own."""
    rules = _rules(type("Motored", (Motored,), {"lead_at": _lead_at()})())
    assert rules["lead:seated"].passed and "motor.lead on motor (its own exit)" in rules["lead:seated"].message, \
        rules["lead:seated"].message
    assert rules["lead:clear"].passed, rules["lead:clear"].message


# --- cable-probe b's stuck point 6: a lead leaving the side Nema(lead_at=) names -------------------------------------

LEAD_OUT = 42.3 / 2 + 7  # a NEMA 17's lead port off its axis: half its flange square and the connector's 7mm proud
LEAD_SIDE = {"-y": (0, -1), "+y": (0, 1), "+x": (1, 0), "-x": (-1, 0)}
LEAD_AGAINST = {"-y": "+y", "+y": "-y", "+x": "-x", "-x": "+x"}


class LeadStand(Part):
    """A 20 x 20 x 60 post 155mm past a NEMA 17-40's lead port on `side`, a terminal `j` 5mm off its face toward the
    motor at the port's height (z -34.5), n back toward the motor (the lead arrives against it)."""

    process = "none"
    material = "aluminium_6061"
    side = "-y"

    def build(self):
        u, v = LEAD_SIDE[self.side]
        post, j = LEAD_OUT + 165, LEAD_OUT + 150
        self.body = Box(20 * mm, 20 * mm, 60 * mm).at(u * post * mm, v * post * mm, -64.5 * mm)
        self.j_frame = Datum.frame(at=(u * j * mm, v * j * mm, -34.5 * mm), normal=LEAD_AGAINST[self.side])
        self.port("j", self.j_frame, hardware=JST_XH)


class Sided(Assembly):
    """A NEMA 17-40 with its stock lead, unplaced, its lead leaving `side` (lead_at=; None: not given, the drawing's
    -y), a Cable from its lead port straight out 150mm to a stand's terminal on `stand` (default the same side)."""

    side = None
    stand = None

    def build(self):
        self.motor = Nema(17, 40 * mm, lead="LEAD_17HS19", lead_at=self.side)
        self.post = type("LeadStand", (LeadStand,), {"side": self.stand or self.side or "-y"})()
        self.lead = Cable("LEAD_17HS19", ends=(self.motor.lead, self.post.j))

    def checks(self):
        yield from cables_ok(self, by=[])


@pytest.mark.parametrize("side", list(LEAD_SIDE))
def test_a_lead_leaving_the_side_lead_at_names_runs_straight_to_its_terminal(side):
    """Each of the four sides: the lead leaves its motor there (seated on it, its own exit), runs straight out 150mm
    to the terminal across from it (it turns nowhere, clear of the motor) and 10mm on into its JST XH: 160mm needed
    of its 1000mm stock."""
    rules = _rules(type("Sided", (Sided,), {"side": side})())
    assert rules["lead:seated"].passed and "motor.lead on motor (its own exit)" in rules["lead:seated"].message, \
        rules["lead:seated"].message
    for rule in ("clear", "turn", "reaches"):
        assert rules[f"lead:{rule}"].passed, (rule, rules[f"lead:{rule}"].message)
    assert "160mm needed of LEAD_17HS19's 1000mm" in rules["lead:reaches"].message, rules["lead:reaches"].message


def _needed(message: str) -> float:
    """The run a reaches line needs: "... 160mm needed of ..." -> 160."""
    return float(message.split(" needed of ", 1)[0].rsplit(" ", 1)[1].removesuffix("mm"))


def test_a_lead_left_on_the_drawings_side_must_turn_to_a_terminal_on_another():
    """The probe's stuck point: the stand on +x and the lead on the drawing's -y, the lead must turn round the motor's
    corner to it, a longer run than the 160mm straight out of lead_at="+x"."""
    rules = _rules(type("Sided", (Sided,), {"stand": "+x"})())
    assert _needed(rules["lead:reaches"].message) > 160 + 20, rules["lead:reaches"].message


# --- turns names as re-solved only the cables its slide bends (Task 9 review, minor 5) -------------------------


class Benched(Base):
    """The base with a port `k` 50mm behind the carriage's place, d/2 over the base, n +x (the cable bent by X arrives
    against it)."""

    def build(self):
        super().build()
        self.k_frame = Datum.frame(at=(-100 * mm, 60 * mm, R * mm), normal="+x")
        self.port("k", self.k_frame)


class Carriage(Part):
    """A block X moves, a port `k` under it, n -z (its cable leaves down)."""

    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(20 * mm, 20 * mm, 10 * mm).at(0 * mm, 0 * mm, 0 * mm)
        self.k_frame = Datum.frame(at=(0 * mm, 0 * mm, -2 * mm), normal="-z")
        self.port("k", self.k_frame)


class TwoSlides(Assembly):
    """The still cable (`lying`) along the base, a cable X bends (`bent`) from a carriage to the base, and a table Y
    moves, away from both: the still cable is in pairs with what X moves, but X bends only `bent`."""

    def build(self):
        self.base = Benched()
        self.upright = Upright()
        self.carriage = Carriage().at(-50 * mm, 60 * mm, 80 * mm)
        self.table = Block(x=50 * mm).at(0 * mm, -70 * mm, 20 * mm)
        self.x = mech.Slide(self.carriage, along="+x", range=(-10 * mm, 10 * mm), at=0 * mm)
        self.y = mech.Slide(self.table, along="+y", range=(-20 * mm, 20 * mm), at=0 * mm)
        self.lying = Cable("CF9_4X05", ends=(self.upright.j, self.base.t), via=[self.base.c])
        self.bent = Cable("CF9_4X05", ends=(self.carriage.k, self.base.k))

    def checks(self):
        yield mech.turns_ok(self, [self.x, self.y])


def test_the_line_along_a_slide_names_only_the_cables_it_bends():
    [turns] = build(TwoSlides()).checks
    assert turns.passed and "(bent re-solved at every step)" in turns.message, turns.message
    assert "lying" not in turns.message, turns.message


# --- a span whose ends move apart, against the parts its own stops sit on (W1 fix batch 4, final review I1) ------


class Wall(Part):
    """20 x 260 x 100, placed at x -10..10, y -200..60: a terminal `a` and a clip on its +x face, each d/2 (3.5mm on a
    CF10_4X05C) off it, n +y."""

    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(20 * mm, 260 * mm, 100 * mm)
        self.a_frame = Datum.frame(at=(13.5 * mm, -80 * mm, 50 * mm), normal="+y")
        self.port("a", self.a_frame)
        self.clip_frame = Datum.frame(at=(13.5 * mm, 70 * mm, 50 * mm), normal="+y")
        self.port("clip", self.clip_frame)


class Sled(Part):
    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(40 * mm, 20 * mm, 20 * mm)
        self.end_frame = Datum.frame(at=(0 * mm, -10 * mm, 10 * mm), normal="-y")
        self.port("end", self.end_frame)


class WallBench(Assembly):
    """The final review's I1 model: the cable leaves its clip along the wall's face toward a sled X moves; past the
    wall's far side (x under 0) its first arc off the clip turns back into the wall."""

    pos: Length = 0 * mm
    lo = -150

    def build(self):
        self.wall = Wall().at(0 * mm, -70 * mm, 0 * mm)
        self.sled = Sled().at(13.5 * mm + self.pos, 210 * mm, 40 * mm)
        self.slide = mech.Slide(self.sled, along="+x", range=(self.lo * mm, 150 * mm), at=self.pos)
        self.cable = Cable("CF10_4X05C", ends=(self.wall.a, self.sled.end), via=[self.wall.clip])

    def checks(self):
        yield mech.turns_ok(self, self.slide)
        yield from cables_ok(self, by=[self.slide])


def _clear_of(model):
    return next(c for c in build(model).checks if c.name == "cables_ok(cable): clear")


def test_a_span_whose_ends_move_apart_is_read_against_its_clips_part_at_every_sampled_pose():
    """Final review I1: as built (x 0) the span runs straight along the wall's face, and turns leaves the clip's part
    out, so every check passed while at x -150 to -50 the cable ran 1,255 to 1,677mm³ into the wall. clear reads the
    span against its stops' parts at each pose it is sampled at, trimmed d/2 at the stop on that part."""
    clear = _clear_of(WallBench())
    assert not clear.passed, clear.message
    assert "its span 1 (wall.clip to sled.end) passes into wall, the part wall.clip sits on, away from that stop" in \
        clear.message, clear.message
    assert "at -o pos=" in clear.message and "mm³ into it" in clear.message, clear.message
    assert clear.location is not None


def test_the_same_span_kept_off_the_wall_passes_clear_read_at_its_poses():
    """The control: the sled kept on the wall's near side (x 0 to 150), the span never turns into the wall."""
    clear = _clear_of(type("Near", (WallBench,), {"lo": 0})())
    assert clear.passed, clear.message
    assert "151 sampled poses" in clear.message, clear.message


class PivotWall(Wall):
    """The wall, turning about a vertical axis through its clip."""

    def build(self):
        super().build()
        self.pivot_frame = Datum.frame(at=(13.5 * mm, 70 * mm, 50 * mm), normal="+z")
        self.port("pivot", self.pivot_frame)


class Stand(Part):
    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(40 * mm, 20 * mm, 20 * mm)
        self.end_frame = Datum.frame(at=(0 * mm, -10 * mm, 10 * mm), normal="-y")
        self.port("end", self.end_frame)


class SwingBench(Assembly):
    """The final review's I1 model on a swing: the wall turns ±40deg about its clip and the cable runs on to a still
    post; turned clockwise, the span's first arc off the clip turns back into the wall."""

    def build(self):
        self.wall = PivotWall().at(0 * mm, -70 * mm, 0 * mm)
        self.post = Stand().at(13.5 * mm, 210 * mm, 40 * mm)
        self.swing = mech.Swing(self.wall, about=self.wall.pivot, range=(-40 * deg, 40 * deg), at=0 * deg)
        self.cable = Cable("CF10_4X05C", ends=(self.wall.a, self.post.end), via=[self.wall.clip])

    def checks(self):
        yield from cables_ok(self, by=[self.swing])


def test_a_span_a_swing_turns_into_its_clips_part_names_the_swings_range():
    """W1 fix batch 5 (the fix-batch-4 re-review's minor 3): the fix named a slide's range for a swing too."""
    clear = _clear_of(SwingBench())
    assert not clear.passed and "passes into wall, the part wall.clip sits on" in clear.message, clear.message
    assert "keep the motion off that side (Swing range=)" in clear.message, clear.message


@pytest.mark.parametrize("count", [9, 10, 12])
def test_the_clear_grid_of_many_motions_is_thinned_to_its_corners_and_ends(count):
    """W1 fix batch 5 (the fix-batch-4 re-review's minor 2): `_clear_grid` thinned each axis down to 2 points while
    the grid held over 1,000 poses, so ten motions moving a span's ends apart (2^10 = 1,024 corners) never returned.
    Past its corners it takes 1,000 of them spread evenly, each motion's two ends among them (and the worst and the
    shortest pose)."""
    import threading
    from types import SimpleNamespace

    import numpy as np

    from aicad.kits.wiring.kernel import measured as cable_checks
    from aicad.kits.wiring.path import Motion

    decl = SimpleNamespace(motions=[Motion(-10.0, 10.0, 0.0)] * count)
    s = SimpleNamespace(motions=tuple(range(count)), steps=(1.0,) * count, worst_at=(10.0,) * count,
                        shortest_at=(0.5,) * count)
    out = []
    worker = threading.Thread(target=lambda: out.append(cable_checks._clear_grid(decl, s)), daemon=True)
    worker.start()
    worker.join(30)
    assert out, f"_clear_grid did not return for {count} motions"
    grid, whole = out[0]
    assert not whole and len(grid) <= cable_checks.CLEAR_POSES + 2, len(grid)
    for j in range(count):  # each motion's two ends are read
        assert {-10.0, 10.0} <= set(np.round(grid[:, j], 9)), j
    assert any(np.allclose(p, 0.5) for p in grid)  # the shortest pose, off the grid


# --- a terminal on its board's edge: one rule for the parts a stop sits on (W1 fix batch 5, cable-probe b) --------


class EdgeTray(Part):
    """A 60 x 60 x 6 tray, a `seat` on its top for a 30 x 30 x 20 board; a ferrule's terminal `t` exactly on the
    board's +x face (x 15), 10mm up it, n +x: the cable leaves the board's edge along n."""

    process = "none"
    material = "petg"

    def build(self):
        self.body = Box(60 * mm, 60 * mm, 6 * mm)
        self.seat_frame = Datum.frame(at=(0 * mm, 0 * mm, 6 * mm), normal="+z")
        self.port("seat", self.seat_frame)
        self.t_frame = Datum.frame(at=(15 * mm, 0 * mm, 16 * mm), normal="+x")
        self.port("t", self.t_frame, hardware=FERRULE_05)


class Puck(Part):
    """A 40 x 40 x 20 block X moves, a junction `end` on its -x face, n -x."""

    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(40 * mm, 40 * mm, 20 * mm)
        self.end_frame = Datum.frame(at=(-20 * mm, 0 * mm, 10 * mm), normal="-x")
        self.port("end", self.end_frame, hardware=JST_VH)


class EdgeBench(Assembly):
    """Cable-probe b's stuck point 4: a board on its tray (jointed), the tray's terminal on the board's edge, its
    cable leaving along n to a puck X moves along the same line."""

    def build(self):
        self.tray = EdgeTray()
        self.board = Riser()
        joint(self.tray.seat, self.board.under)
        self.puck = Puck().at(200 * mm, 0 * mm, 6 * mm)
        self.slide = mech.Slide(self.puck, along="+x", range=(-50 * mm, 50 * mm), at=0 * mm)
        self.cable = Cable("CF9_4X05", ends=(self.tray.t, self.puck.end))

    def checks(self):
        yield mech.turns_ok(self, self.slide)
        yield from cables_ok(self, by=[self.slide])


def test_a_terminal_on_its_boards_edge_is_clear_in_turns_as_in_cables_ok():
    """Cable-probe b, stuck point 4: a terminal port exactly on its board's edge passed cables_ok (seated: the board,
    jointed to its tray, is the terminal's part; clear: read less its first d/2 there), but turns swept the cable
    against the board and failed "cable and board touch or overlap". One rule for the parts a stop sits on
    (`parts.cable_checks.sits_on`: its own part and those jointed to it that the same motions move): turns leaves
    them all out, and clear reads the cable against them, so the board's edge is clear in both."""
    checks = {c.name: c for c in build(EdgeBench()).checks}
    turns = next(c for n, c in checks.items() if n.startswith("turns"))
    assert checks["cables_ok(cable): seated"].passed and "tray.t 0mm off board, jointed to tray" in \
        checks["cables_ok(cable): seated"].message, checks["cables_ok(cable): seated"].message
    assert checks["cables_ok(cable): clear"].passed, checks["cables_ok(cable): clear"].message
    assert turns.passed, turns.message
