"""`aicad help screws` and `aicad help cutting` (R1 spec §5): a ball-screw drive's parts and checks, and the tool tip,
the cut and the travel a router's checks read; `aicad help cables` (W1 spec §8): a cable run, its checks, its cut and
its export. The numbers in the text are the parts' and the checks' own, each with its source
(`tests/test_r1_discovery.py` and `tests/test_w1_discovery.py` hold them to the code). Pure Python."""
import textwrap

from aicad.parts import cable_data, cable_path
from aicad.parts import cable_rules as cr
from aicad.parts import screw_data
from aicad.parts.data import _maker_holes


def _unit_holes() -> list[str]:
    """The support units' holes, each unit's from its own spec (batch 7, T12-I1: the page said M6 for all four), the
    units with the same hole together: `BK10 and BF10 an M6 (hole.clearance(M6, ...))`, wrapped as the page is."""
    made: dict = {}
    for name in ("BK10", "BF10", "FK10", "FF10"):
        spec = screw_data.END_SUPPORTS[name]
        hole = _maker_holes(spec.screw, spec.hole_d, (spec.cbore_d, spec.cbore_h))
        made.setdefault((spec.screw.name, str(hole)), []).append(name)
    said = [f"{' and '.join(names)} an {screw} ({hole})" for (screw, hole), names in made.items()]
    text = ("Each takes its own screw, in the maker's counterbored hole: " + ", ".join(said[:-1]) + ", " + said[-1]
            + ". Ports base, axis, shoulder, screws, Holes holes.")
    return textwrap.wrap(text, 116, initial_indent="    ", subsequent_indent="    ", break_on_hyphens=False)


_SCREWS = (
    "aicad screws: ball and lead screw drives (aicad.parts, aicad.kits.mech)",
    "",
    "The parts (each value sourced: aicad catalog sfu1204, aicad catalog bk10)",
    "  BallScrew(\"SFU1204\", length=450*mm): a rolled SFU (SFU1204, SFU1605, SFU1610, SFU2005: TBI's table, Hiwin's pitch",
    "    and root diameters, the lower published rating where makers differ), along +z from its floating end's tip. Its",
    "    ends are machined for the support units it names (BK10/BF10 on a 1204; fixed=\"FK10\", floating=\"FF10\", or",
    "    floating=None for a plain far end; journal=36*mm for a TBI or Hiwin clone's BK10). Ports bottom, float_shoulder,",
    "    shoulder, motor_tip, centre.",
    "  BallNut(\"SFU1204\"): DIN 69051 form B, six holes for its screw (Ø4.5: an M4 on a 1204); ports flange (its flange",
    "    under the table, the body through it: joint(self.table.nut_seat, self.nut.flange)) and screws, Holes holes.",
    "  EndSupport(\"BK10\"), (\"BF10\"), (\"FK10\"), (\"FF10\"): THK's units, a BK or FK fixed, a BF or FF supported. A block",
    "    unit's bore runs along +y at centre_h (22mm), a flange unit's along +z.",
    *_unit_holes(),
    "    joint(self.bk.shoulder, self.screw.shoulder) and joint(self.screw.float_shoulder, self.bf.shoulder).",
    "  Coupler(6.35*mm, 8*mm, kind=\"slit\"): Misumi's clamping slit (or \"oldham\", \"jaw\"), its rated torque and",
    "    stiffness; the 25mm class (2N·m) unless od=20*mm (1N·m). A hobby helical coupler is rated 1N·m (typical): under",
    "    a 23HS22-2804S's 1.2N·m holding torque.",
    "  Nema(23, model=\"23HS22-2804S\"): a NEMA 23 by model (23HS22-2804S, 23HS30-2804S, PKP268D28AA, PKP268D28M-L with",
    "    its brake, M-2222-3.0, M-2231-3.0). drives needs a model, or torque= and inertia= from your datasheet",
    "    (Nema(23, torque=..., inertia=...): the lower of Novanta's curves, typical); a plain Nema(23) has no torque.",
    "    Pull-out curves at 24, 45 and 75V: Novanta's for the two M- models (read by eye, about ±10%), their closest",
    "    twin's for the others (typical). Its flange holes take M4 (Ø5.0 ±0.25 clears no M5). Nema(...,",
    "    brake=1.5*N*m) a brake from your datasheet.",
    "",
    "The drive",
    "  from aicad.kits import mech  (a kit: not in from aicad import ...)",
    "  pair = mech.BallScrewPair(self.screw, self.nut, supports=(self.bk, self.bf), coupler=self.coupler)",
    "  yield mech.drives(self.motor, slide, via=pair, accel=1000*mm/s**2, speed=100*mm/s, supply=48, force=30*N)",
    "  It gives four results: drives(motor), drives(motor): speed, : thrust and : holding. The torque is the pull-out",
    "  at the highest curve at or under the supply (48V reads 45V's), past 1200rpm as 1/speed to 2400rpm. A ball screw",
    "  needs its supports: the speed result fails without them, naming supports=. The screw, nut, supports and coupler",
    "  may be a sub-assembly's exports (self.x.screw).",
    "  supply=48: the driver's supply in volts, a plain number. A NEMA 23 needs it (a supply under its 24V curve reads",
    "    none); a NEMA 17's curve is MOONS' 24V.",
    "  force=: an external force on the slide, a force (all of it along the slide) or a Load (its component along it):",
    "    the cut you design to (aicad help cutting). counter=: a counterbalance's lift along the slide (a gas strut,",
    "    a spring); a level slide has no weight to counter, so counter= there is refused.",
    "  speed: the screw's rpm against its critical speed (THK eq. 7, 0.8 in it, the supports' end fixity: BK fixed, BF",
    "    supported; over the span between them) and the DN limit of a rolled screw (TBI: Dm·n ≤ 50,000): an SFU1204",
    "    over a 450mm span fixed-supported 7,233rpm, its DN limit 4,082rpm. Over either fails.",
    "  thrust: the peak thrust against buckling (THK eq. 5, the fixed support to the farthest nut position) and the",
    "    root's yield: over fails; a stalled motor's thrust (2π·T·η1/l) against the fixed support's axial rating and",
    "    its holding torque against the coupler's rating warns stall-thrust (2.26N·m into a BK10: 3.2kN, over its",
    "    3.1kN: a driver current limit, a smaller motor, a larger screw and its unit: an SFU1605 on a BK12).",
    "  holding: an axis off level must hold when unpowered. A brake of at least twice the back-driving torque holds",
    "    it. So does the guides' friction, when its weight along the slide less counter= (either way) is within the",
    "    friction drives reads for the guides. So does a self-locking lead screw. Else it warns backdrives.",
    "    It falls: add a brake (Nema(..., brake=), or a braked model), or set counter= to its weight along the slide",
    "    where the guides' friction leaves a band to set it in. With no friction along the guides, or a band finer",
    "    than the weight's three figures, only a brake is named. A counterbalance over the weight by more than that",
    "    friction rises. A ball screw back-drives: η2 0.90 on a 1204; 3.5kg on it, about 20mN·m.",
    "  accuracy is reported, not checked: up to 0.05mm of play in a rolled 1204's nut and ±50µm per 300mm of lead",
    "    error (C7): firmware removes the play, not the lead error.",
    "  A lead screw (mech.LeadScrewPair(..., supports=, coupler=)) gives the same four; its supports are optional.",
)

_CUTTING = (
    "aicad cutting: the tool tip, the cut, the travel and the stance of a router (aicad.parts, aicad.kits.mech)",
    "",
    "The head and the tip",
    "  Spindle(\"DC52_500W\", nose=45*mm): a 52mm DC spindle (VFD65_1500W, VFD80_2200W; the routers MAKITA_RT0701C,",
    "    DEWALT_DWP611, KRESS_800), its clamp band at z = 0, its body up, its nose down to the collet nut's face. No",
    "    maker but Kress publishes the nose: it is a parameter, measure yours (a Spindle without it is refused, naming",
    "    it). Ports clamp, nut, top.",
    "  EndMill(\"C3D_201\", collet=\"ERM11\"): a cutter in its collet: its tip stands its stickout out of the nut's face",
    "    (overall length less what the collet holds: 45.5mm for a #201 in an ER11 or the DC52's ERM11). The head's nut",
    "    decides the collet: ERM11 on a DC52, ER11 on a VFD65, ER20 on a VFD80, a router's own (ROUTER_1_4,",
    "    ROUTER_8MM: Bosch's 20mm least insertion unless insert= says how deep). An 8mm shank in an ER11 is refused,",
    "    naming the collets and cutters that fit. joint(self.spindle.nut, self.cutter.nut) refuses a collet the head",
    "    does not take (an ER20 on a DC52), naming those it does; the cutter's tip port is where the cutting force",
    "    acts. In holds a cutter is a rod of 0.8 x its diameter (Mitsubishi Materials).",
    "",
    "The cut: aicad estimates it, you state the force you design to (no default)",
    "  from aicad.parts import EndMill, cutting_force",
    "  cut = cutting_force(\"hardwood\", EndMill(\"C3D_201\"), fz=0.04*mm, ap=3*mm, ae=6.35*mm)",
    "  F̄t = kc·ap·ae·fz·z/(π·D) (Sandvik): kc by Kienzle for aluminium_6061 (kc1.1 350N/mm², at a 1mm chip, x",
    "    hm^-0.25 at the cut's mean chip hm: a thinner chip, a larger kc, which print(cut) shows; ±35%), by unit power",
    "    for hardwood, plywood, oak, pmma and polycarbonate (273N/mm², ±40%; the plastics assumed), softwood, pine and",
    "    mdf (91), hdpe (150, assumed); kc=300*N/mm**2 is your own. cut.ft (31N here), cut.feed (0.5·(π/4)·F̄t),",
    "    cut.across ((π/4)·F̄t), cut.axial (0.3·F̄t); print(cut) for the working, the source and the spread; spindle=",
    "    and rpm= add its power cap, F̄t ≤ P/vc (P at its top speed; below it its torque is held, P·n/n_max: derived).",
    "    A bad rpm, a depth over the flutes, a width over the cutter's or a kc under 0 is refused, naming the fix.",
    "  Design points: 10N finishing, 25 to 30N wood roughing with 1/4in tools, 50N aggressive (Sienci's stiffness",
    "    rating commentary, typical: aicad.parts.cutting.DESIGN_POINTS).",
    "  State it where it acts: drives(..., force=30*N) on each axis, or Load(self.cutter.tip, (0*N, 30*N, 0*N)).",
    "",
    "The travel and the area",
    "  mech.turns(self, [x, y, z], allow=[(self.cutter, self.spoilboard, 2*mm)]): every pair along the motion it has",
    "    relative to the other. Each slide that moves a pair is swept in turn over its whole range, for two slides",
    "    as for three (not G2b's rectangle of lines). A box's slides are square to each other; two carriages on one",
    "    rail (slides along one axis) are swept along their motion relative to each other. The cutter may enter the",
    "    sacrificial board (a part, a pattern or a sub-assembly) up to 2mm along its tip; any other contact is a",
    "    collision (named).",
    "  mech.covers(self.cutter.tip, self.spoilboard.top, by=[x, y, z]): the tip reaches the whole face over the",
    "    slides' ranges, or names the shortfall on each side and the slide to lengthen. by= takes every slide that",
    "    moves the tip toward the face: a router's Z brings it down to the board, and a tip that never gets to the",
    "    face's plane fails, naming the Z range that does, or the slide to add to by= (with by=[x, y] alone, the Z).",
    "    A rectangle of two corners (xyz(...), xyz(...)) does for a sheet, on=self.table when it moves; its corners",
    "    are read where the parts are built, so on a table built at a parameter's position give them from it,",
    "    xyz(x=-150*mm, y=self.y_pos - 150*mm, z=...), or the area leaves the table when it is built elsewhere",
    "    (examples/router).",
    "  Slide(..., chains=[self.chain]): a DragChain(\"IGUS_08_20_R38\", stroke=300*mm, position=..., tray=self.beam)",
    "    (L = S/2 + K, whole links) is drawn whole: its lower run from its fixed end (its origin, the run's underside,",
    "    the runs along its +x) to its bend at chain.bend(position), the bend, and its upper run back to its moving",
    "    end, `position` from mid-stroke as built. A chain laid end for end (.at(..., turn=180*deg), its runs along",
    "    the slide's -x) takes reverse=True: position= is then the slide's position as is (position=self.pos).",
    "    turns re-solves it at every step: the moving end goes with the carriage, the bend at half its speed. Its",
    "    lower run may rest on its tray (tray=); anything else it meets fails. The cables it carries are Cables",
    "    through it (via=[self.chain]): aicad help cables.",
    "    Its mounts: the part holding a bracket (a riser under the moving one, carried with the carriage) is",
    "    jointed to the bracket's port (joint(self.chain.moving, self.riser.seat)), or touches the bracket's end",
    "    (within 1mm of the chain's section at the port) as built and moves with it. turns proves a mount clear of",
    "    the chain's whole sweep past its bracket once; one that reaches under or over a run, or that the bracket",
    "    does not carry, is swept as any part (a part held 0.01mm off the chain costs a rebuild of it at every",
    "    bisection). A cable or belt is never a mount, though it touch a bracket: it bends (re-solved at every",
    "    step, it moves with no bracket), so it is always swept.",
    "",
    "The stance",
    "  Foot(\"SORBOTHANE_150_70\") (6.35 to 13.6kg each), Foot(\"NEWPORT_M_SA2_FT_70\") (8 to 12kg, an M6 stud): rated",
    "    feet. yield feet_ok(self): the machine's weight over its feet, each foot's share against its window (over",
    "    fails, under warns foot-load); a Bumpon has no rating and is refused. A stud is no hole, so screw_fits and",
    "    reach do not check it: tap the part it holds for it (hole.tapped(M6)).",
    "",
    "The frame",
    "  Extrusion(\"HFS5-2040\", length=400*mm): Misumi's T-slot, its catalog section in holds (J labelled typical);",
    "    ports slot_x0, slot_x1, slot_y0, slot_nx0, slot_nx1, slot_ny0 (a slot's mouth, numbered along its side; nx",
    "    and ny the -x and -y sides), bottom, top. Holes end_a and end_b: each module's bore tapped 15mm at each end",
    "    (a 2040's two, a 4040's four: screw_fits(M5, 20*mm, through=self.plate.holes, into=self.beam.end_a), the",
    "    plate's holes on the same centres).",
    "    TNut(\"HNTT5-5\") in a slot (joint(self.beam.slot_y0, self.nut.slot)), tapped to the slot's floor (6mm: a",
    "    longer screw bottoms out); Bracket(\"HBLFSN5\") (Misumi's 1176N allowable) in a corner.",
    "  A machined plate (process cnc) is exported for the shop: aicad export FILE --format step --each writes",
    "    out/machine/<part path>.step (the machining-parts skill).",
)


# W1: `aicad help cables`, its worked axis built by tests/test_w1_discovery.py
CABLE_EXAMPLE = '''from aicad import Assembly, Box, Datum, Length, Part, mm
from aicad.kits import mech
from aicad.parts import FERRULE_05, JST_XH, Cable, DragChain, Nema, cables_ok

H = 2 * 38 + 19.3 / 2  # IGUS_08_20_R38's moving bracket over its tray: 2·R + its link's height / 2


class Base(Part):
    """The frame under the axis: the chain's tray; a ferrule into the controller's terminal block, 150mm behind the
    chain, its port 5mm off the block (a terminal sits on its part: within its allowance, FERRULE_05's 11mm)."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(700 * mm, 300 * mm, 20 * mm).at(0 * mm, 0 * mm, -20 * mm)
        self.block = Box(10 * mm, 20 * mm, 40 * mm).at(-160 * mm, 0 * mm, 0 * mm)
        self.terminal_frame = Datum.frame(at=(-150 * mm, 0 * mm, 30 * mm), normal="+x")
        self.port("terminal", self.terminal_frame, hardware=FERRULE_05)


class Carriage(Part):
    """The moving plate; a junction (a JST XH pair) 150mm behind the chain's moving bracket, in line with it, on a
    hanger down from an arm off the plate: 5mm off the hanger (within JST_XH's 10mm), beside the cables' run."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(120 * mm, 80 * mm, 10 * mm).at(0 * mm, 0 * mm, 200 * mm)
        self.arm = Box(100 * mm, 10 * mm, 10 * mm).at(-110 * mm, -10 * mm, 200 * mm)
        self.hanger = Box(10 * mm, 10 * mm, 45 * mm).at(-150 * mm, -10 * mm, 155 * mm)
        self.join_frame = Datum.frame(at=(-150 * mm, 0 * mm, 160 * mm), normal="+x")
        self.port("join", self.join_frame, hardware=JST_XH)


class Axis(Assembly):
    pos: Length = 0 * mm

    def build(self):
        self.base = Base()
        self.chain = DragChain("IGUS_08_20_R38", stroke=300 * mm, position=self.pos, tray=self.base)
        self.carriage = Carriage().at(self.pos, 0 * mm, (H - 160) * mm)
        # the motor rides the carriage; its lead leaves (-y) 100mm behind the junction and 100mm to its side (28.15
        # and 34.5: the lead port's offset from the motor's origin: aicad inspect parts/axis.py motor.lead)
        self.motor = Nema(17, lead="LEAD_17HS19").at(self.pos - 250 * mm, 128.15 * mm, (H + 34.5) * mm)
        self.slide = mech.Slide(self.carriage, along="+x", range=(-150 * mm, 150 * mm), at=self.pos,
                                chains=[self.chain], carried=[self.motor])
        self.motor_lead = Cable("LEAD_17HS19", ends=(self.motor.lead, self.carriage.join))
        self.chain_cable = Cable("CF10_4X05C", ends=(self.carriage.join, self.base.terminal), via=[self.chain])

    def checks(self):
        yield mech.turns(self, self.slide)
        yield from cables_ok(self, by=[self.slide])


__main_part__ = Axis
'''


def _wrapped(text: str, indent: str = "  ", more: str | None = None) -> list[str]:
    """`text` wrapped to the page's width, each line indented (`more` for the lines after the first)."""
    return textwrap.wrap(text, 118, initial_indent=indent, subsequent_indent=indent if more is None else more,
                         break_on_hyphens=False, break_long_words=False)


def _bands() -> str:
    """A-620's bands as the cut list gives them (`cable_rules.band`): each to its length, and the share beyond."""
    return ", ".join(f"+{plus:g} to {upto:g}mm" for upto, plus in cr.BANDS) + f", +{100 * cr.BEYOND:g}% beyond"


# the research's run: 550mm of free span, a 500mm chain, a JST_XH at one end and a FERRULE_05 at the other: (1100, 1098.5)
_ENDS = (cable_data.JST_XH.allowance.value, cable_data.FERRULE_05.allowance.value)
_EXAMPLE_CUT = cr.cut(550, cr.SLACK.value, 500, 0, sum(_ENDS), 0)
_CABLES = (
    "aicad cables: cable runs (aicad.parts.Cable, cables_ok; aicad export --format cables)",
    "",
    "A cable is declared, not drawn: name its ends and what it runs through, in order; aicad solves its path once the",
    "assembly is placed and at every pose a sweep moves it to, and builds its body (a child part, process none).",
    "  self.z_cable = Cable(\"CF10_4X05C\", ends=(self.carriage.join, self.tray.z_motor), via=[self.chain, self.frame.clip])",
    *_wrapped(
        "ends: two frame ports (Datum.frame: a point and the way the cable runs there): it leaves ends[0] along its n "
        "and arrives at ends[1] against its n (n points out of the terminal, toward the cable). A port's hardware= is "
        "the terminal there (JST_XH, FERRULE_05: aicad catalog terminal), its allowance in the cut; a motor's, a "
        "spindle's or a servo's own lead port takes none, and a port with no hardware= takes "
        f"{cable_data.PLAIN_END.value:g}mm (typical).", more="    "),
    "  via: clips (frame ports, n the way the cable runs: aicad passes each the way that turns it less) and the",
    "    DragChains it rides, in order from ends[0]. A chain's own brackets (chain.moving, chain.fixed) are no end or",
    "    clip: they roll with the chain. Ride it with via=[chain], and end the cable beside the bracket (a junction on",
    "    the carriage, a terminal on the frame). A port at any depth, exported level by level (aicad help addressing):",
    "    a waypoint behind a child that does not export it is bad-cable, naming the export to add.",
    *_wrapped(
        "Each stop sits on its part (the seated rule): a clip's port is the cable's centre, d/2 off the face the "
        f"cable is tied to (and up to {cr.SEAT_CLIP.value:g}mm more, aicad's own); a terminal's port is where the "
        "cable enters it, within its allowance of the part it sits on; a junction's likewise. A board's terminals "
        "are ports of its tray: the board, jointed to the tray, counts as their part. The parts a stop sits on (its "
        "own and those jointed to it that the same motions move) are one rule for every check: turns never sweeps "
        "the stop's own spans against them and clear reads those spans against them less d/2 at that stop, so a "
        "terminal on its board's edge, its cable leaving along n, is clear in both. The cable's other spans are "
        "swept against them where they move apart (a carriage holding a junction that runs into the same cable's "
        "span along the base fails turns), and read by clear as built where they never do (a span lying along "
        "another clip's upright passes).", more="    "),
    f"  slack={cr.SLACK.value:g} ({cr.SLACK_TYPICAL.title}'s {100 * cr.SLACK.value:g}%, on free spans only), "
    "loop= a service loop (none by",
    "    default: no standard gives one), length= a cable already cut, current= its current in amps (10.4*A: aicad's",
    "    A) where no motor at its ends, or at a cable joined to it through a junction, gives them.",
    "  The cables (aicad catalog cable): igus chainflex CF9, CF10, CF5, CF130.UL and LAPP's FD, each with its od, its",
    "    bend factors moving and fixed and its g/m; a stepper's stock lead (LEAD_17HS19, LEAD_23HS22: Nema(...,",
    "    lead=)). Your own: CableSpec(name=\"MY_CABLE\", od=6*mm, cores=4, k_moving=7.5, k_fixed=4, source=\"its",
    "    datasheet\"), or flex_rated=False for one with none (10·d, Kabelschlepp's figure).",
    "",
    "The path",
    *_wrapped(
        "Each free span (between two stops) is the shortest arc-line-arc at the cable's bend radius: k_fixed·d where "
        "no motion moves its ends apart, k_moving·d where one does (it flexes every stroke). A span that can't turn "
        "there is the turn rule's error, naming the span, the pose and the room it needs (a stock lead's 10·d is "
        "aicad's choice, so its turn only warns, cable-turn). Such a span has no length, for aicad never counts its "
        "chord: length fails on it, and reaches for a stock lead or a cable with length=, whatever is allowed. In a "
        "chain the cable is the chain's own length on its neutral line, at its slot in igus' layout (the heaviest at "
        "the walls). A chain is drawn as an open channel but swept and measured as R1's closed envelope (turns, "
        "no_interference, reach)."),
    *_wrapped(
        "Never short: a span's length moves no faster than its ends while it turns the same way, so every motion "
        "sampled at 1mm with half a step added per motion is never under the true worst. Where a span may flip the "
        "way it turns between two samples (its length jumps there, or a pose is too tight to turn at), the step is "
        f"refined down to {cable_path.FINE.value:g}mm (aicad's own sampling, as the 1mm is), so only a jump or a "
        "tight pose narrower than that, or one inside a box of several motions' cell crossing none of its edges, can "
        "be missed. Off a plane where a span's way of turning ends is read to first order (how fast its straight "
        "and its arcs' turns change), taken at half: a tight pose narrower than a step can still be missed where they "
        f"change faster than twice that. Past {cable_path.REFINE_MAX:,} refining solves on a span the refinement "
        f"stops wider, and past {cable_path.MAX_POSES:,} poses every step widens together: the length line gives the "
        "step reached and the bound. Drawn taut: the slack line says how much a span gains at its shortest."),
    "",
    "Junctions: a stock lead is not chain-rated (a lead through a chain is bad-cable). End it at a port on the",
    "carriage before the chain, shared with the chain cable's start (its terminal a JST XH pair), and run the chain",
    "cable from there. A junction's n is the way the run goes on through it (two cables that both start, or both",
    "end, at one port are bad-cable):",
    "  self.z_lead = Cable(\"LEAD_23HS22\", ends=(self.motor.lead, self.carriage.join))",
    "  self.z_cable = Cable(\"CF10_4X05C\", ends=(self.carriage.join, self.tray.z_motor), via=[self.chain])",
    "A motor's lead leaves one side (-y in its own axes): Nema(..., lead_at=\"+x\") puts it on another of the four,",
    "as turning the motor on its square of screws does, so the junction can go where the route wants it.",
    "",
    "Clamps: a chain clamps its cables at both brackets (igus' integrated clamp, the default). DragChain(...,",
    f"clamps=(fixed, moving)) takes a frame port for an external clamp (within {cr.CLAMP_MAX.value:g}·d of the "
    "bracket, else the warning",
    "cable-clamp) or None: the moving end's removed fails, the fixed end's warns.",
    "",
    "The checks: yield from cables_ok(self, by=[x, y, z]) in the assembly's checks(). by= lists the motions that move",
    "the cables' ends, clips and chains (mech.Slide, mech.Swing, a sub-assembly's exported travel), every one: one",
    "left out is refused, naming it, and each is kept by a build() (self.slide = mech.Slide(...)): one made in",
    "checks() is refused. A waypoint a Follower moves, or a Train that no kept Slide also moves, is refused too",
    "(cables_ok samples a Slide's travel and a Swing's turn): end the cable on a part a Slide or a Swing moves, or on",
    "a still one, and list that. Every cable below the assembly and every chain carrying one, a check per rule:",
    *_wrapped(
        "each cable: bend (the chain's R at least k_moving·d, else the smallest catalogue chain that bends at it), "
        "turn, seated (every stop on its part, above), clear (each free span, as built, no more than "
        f"{cr.CONTACT.value:g}mm, aicad's own, into a part that never moves apart from it, nor into the parts its "
        "stops sit on away from those stops, and a span whose ends move apart against its stops' parts at each pose "
        "of its sampled grid and its worst and shortest too (not between them; at most 1,000 spread over a larger "
        "grid): a cable lying on a face "
        "passes, one through the frame fails, naming the overlap: add a clip; the other parts that move apart from "
        "it, another stop's part among them, are turns'; a free span against its own chain is read by neither), "
        "rated (cable-unrated), reaches (a "
        "stock lead or length=: if short, a junction nearer the motor and an extension Cable, or for a length= "
        "cable the length= to give), strain (cable-clamp), length (the cut, below), slack, current (a terminal's "
        "rating: cable-current), resistance (IEC 60228's class 5, unchecked) and life (igus' guaranteed strokes at "
        "the k used).", more="    "),
    *_wrapped(
        f"each chain: slot (d + max({cr.CLEAR_FACTOR.value:g}·d, {cr.CLEAR_FLOOR.value:g}mm) at most its inner "
        "height), width (the slots and separators within its inner width: chain-separator warns, with the bound it "
        f"passes up to, while the separator's thickness is unpublished; a bound under {cr.SEPARATOR_FLOOR.value:g}mm, "
        "aicad's own floor, is a slot overflow and fails: a wider chain, or DragChain(..., separator=)), stack (no "
        f"second row), fill (chain-fill over {100 * cr.FILL_MAX.value:g}% a compartment), narrow (chain-narrow), "
        "mass.", more="    "),
    "  A warning is allowed by its code, in build(): self.allow(\"chain-separator\", reason=\"...\").",
    "",
    *_wrapped(
        "The cut: L_cut = ceil10(L_free,max·(1 + s) + L_chain + bracket to clamp + the ends' allowances + loops), "
        f"never rounded down, with IPC/WHMA-A-620's band ({_bands()}, all -0).", indent=""),
    f"The research's run (550mm of free span at its worst, a 500mm chain, a JST_XH's {_ENDS[0]:g} and a FERRULE_05's "
    f"{_ENDS[1]:g}):",
    f"  550 x {1 + cr.SLACK.value:g} + 500 + {sum(_ENDS):g} = {_EXAMPLE_CUT[1]:g}, cut {_EXAMPLE_CUT[0]:g}mm "
    f"+{cr.band(_EXAMPLE_CUT[0]):g}/-0",
    "A stock lead, or a cable given length=, is not cut: its reaches line compares its run with its length.",
    "",
    "The export: aicad export parts/machine.py --format cables writes out/cables/<root>.cuts.tsv (a row per cable",
    "with each term and its provenance, the clamp marks from end a, the metres to buy, each chain's layout) and",
    "<root>.harness.yml (a WireViz harness; aicad runs wireviz on it when it is on PATH: pipx install wireviz). It",
    "reads cables_ok's records, so a failing cables_ok writes nothing (export-blocked). --no-checks skips the checks",
    "for stl, 3mf and step (a large model's checks are most of its build).",
    *_wrapped(
        "A harness connector has its terminal's pins where the terminal gives them (HARWIN_254: 4), else one per "
        "core used, said in its notes: JST_XH and the like come in many sizes, so give a 3-pin one as "
        "hardware=replace(JST_XH, pins=3) (from dataclasses import replace). A cable lands the cores both its ends "
        "take, pin i to wire i: a 4-core cable on a 3-pin housing has its 4th core cut back, said on the cable.",
        indent=""),
    "",
    "A worked axis (aicad builds it in its tests):",
    *("  " + line if line else "" for line in CABLE_EXAMPLE.splitlines()),
)


def screws_text() -> str:
    """`aicad help screws` (no trailing newline)."""
    return "\n".join(_SCREWS)


def cutting_text() -> str:
    """`aicad help cutting` (no trailing newline)."""
    return "\n".join(_CUTTING)


def cables_text() -> str:
    """`aicad help cables` (W1; no trailing newline)."""
    return "\n".join(_CABLES)
