"""`aicad help screws` and `aicad help cutting` (R1 spec §5): a ball-screw drive's parts and checks, and the tool tip,
the cut and the travel a router's checks read; `aicad help cables` (W1 spec §8): a cable run, its checks, its cut and
its export. The numbers in the text are the parts' and the checks' own, each with its source
(`tests/test_r1_discovery.py` and `tests/test_w1_discovery.py` hold them to the code). Pure Python."""
import textwrap

from aicad.cables import catalogue as cable_data, path as cable_path
from aicad.cables import rules as cr
from aicad.parts import screw_data
from aicad.parts.data import _maker_holes


def _unit_holes() -> list[str]:
    """The support units' holes, each unit's from its own spec (T12-I1: the page said M6 for all four), the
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
    "    a 23HS22-2804S's 1.26N·m holding torque.",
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
    "  yield mech.drives_ok(self.motor, slide, via=pair, accel=1000*mm/s**2, speed=100*mm/s, supply=48, force=30*N)",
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
    "    cut.peak: the largest instant force (one flute in a slot π x F̄t), on one effective tooth when fz is under",
    "    twice the runout (runout=, else the spindle's own, else the R1 research's 30µm, assumed: Rubeo and",
    "    Schmitz); the cutter deflects with it, a frame with the mean: mech.tip_ok(..., load=30*N, cut=cut).",
    "  Design points: 10N finishing, 25 to 30N wood roughing with 1/4in tools, 50N aggressive (Sienci's stiffness",
    "    rating commentary, typical: aicad.kits.cnc.cutting.DESIGN_POINTS).",
    "  State it where it acts: drives(..., force=30*N) on each axis, or Load(self.cutter.tip, (0*N, 30*N, 0*N)).",
    "  How far the tip gives under it: mech.tip_ok(self.cutter.tip, self.spoil, load=cut, within=0.1*mm, by=[x, y,",
    "    z]), the cutter banded from a stepped rod to its whole stickout; Spindle(..., stiffness=) when measured (no",
    "    maker publishes it: left out, its break-even is printed): aicad help stiffness.",
    "    The cutter and its feed set the cutter's term: examples/router chose the Onsrud 63-620 (ONSRUD_63_620, one",
    "    flute, 32.8mm out of an ERM11) at fz=0.04*mm from tip_ok's own output. In its 2.5mm maple slot on the DC52's",
    "    listed 0.05mm of runout the #201 at that feed cuts on one effective tooth (26.1N mean, 81.9N peak), the",
    "    Onsrud at 8.69N and 27.3N; under 20µm of runout the #201's three flutes all cut (27.3N peak), level with",
    "    the Onsrud at the same feed rate, so the choice rests on the runout (the router's docstring, \"The cutter\").",
    "",
    "The travel and the area",
    "  mech.turns_ok(self, [x, y, z], allow=[(self.cutter, self.spoilboard, 2*mm)]): every pair along the motion it has",
    "    relative to the other. Each slide that moves a pair is swept in turn over its whole range, for two slides",
    "    as for three (not G2b's rectangle of lines). A box's slides are square to each other; two carriages on one",
    "    rail (slides along one axis) are swept along their motion relative to each other. The cutter may enter the",
    "    sacrificial board (a part, a pattern or a sub-assembly) up to 2mm along its tip; any other contact is a",
    "    collision (named).",
    "  mech.covers_ok(self.cutter.tip, self.spoilboard.top, by=[x, y, z]): the tip reaches the whole face over the",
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
    "  Extrusion(\"HFS5-2040\", length=400*mm): Misumi's T-slot, its catalog section in holds (J the warping solve",
    "    on its traced outline, labelled: Misumi publishes none; tip_ok bands it, aicad help stiffness);",
    "    ports slot_x0, slot_x1, slot_y0, slot_nx0, slot_nx1, slot_ny0 (a slot's mouth, numbered along its side; nx",
    "    and ny the -x and -y sides), bottom, top. Holes end_a and end_b: each module's bore tapped 15mm at each end",
    "    (a 2040's two, a 4040's four: screw_fits(M5, 20*mm, through=self.plate.holes, into=self.beam.end_a), the",
    "    plate's holes on the same centres).",
    "    TNut(\"HNTT5-5\") in a slot (joint(self.beam.slot_y0, self.nut.slot)), tapped to the slot's floor (6mm: a",
    "    longer screw bottoms out); Bracket(\"HBLFSN5\") (Misumi's 1176N allowable) in a corner; no maker gives a",
    "    bracket's stiffness, so tip_ok reads the joint table's row unless you measured it: Bracket(\"HBLFSN5\",",
    "    stiffness=...), its stiffness in its plane from a coupon in N·m a radian (stiffness=700*N*m, the table's",
    "    20-series centre; aicad help stiffness, the cheapest missing measurement).",
    "  A machined plate (process cnc) is exported for the shop: aicad export FILE --format step --each writes",
    "    out/machine/<part path>.step (the machining-parts skill).",
)


# W1: `aicad help cables`, its worked axis built by tests/test_w1_discovery.py
CABLE_EXAMPLE = '''from aicad import A, Assembly, Box, Datum, Length, Part, mm
from aicad.kits import mech
from aicad.parts import FERRULE_05, JST_VH, Cable, DragChain, Nema, cables_ok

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
    """The moving plate; a junction (a JST VH pair: it holds the chain cable's 0.5mm² cores, an XH does not) 150mm
    behind the chain's moving bracket, in line with it, on a hanger down from an arm off the plate: 5mm off the hanger
    (within JST_VH's 10mm), beside the cables' run."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(120 * mm, 80 * mm, 10 * mm).at(0 * mm, 0 * mm, 200 * mm)
        self.arm = Box(100 * mm, 10 * mm, 10 * mm).at(-110 * mm, -10 * mm, 200 * mm)
        self.hanger = Box(10 * mm, 10 * mm, 45 * mm).at(-150 * mm, -10 * mm, 155 * mm)
        self.join_frame = Datum.frame(at=(-150 * mm, 0 * mm, 160 * mm), normal="+x")
        self.port("join", self.join_frame, hardware=JST_VH)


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
        # its driver set to 1.5A: the stock lead's gauge is unpublished, rated 1.74A at 40°C on an assumed AWG 24;
        # with no current= it carries the 17HS19's 2A winding, and cables_ok warns cable-current
        self.motor_lead = Cable("LEAD_17HS19", ends=(self.motor.lead, self.carriage.join), current=1.5 * A)
        self.chain_cable = Cable("CF10_4X05C", ends=(self.carriage.join, self.base.terminal), via=[self.chain])

    def checks(self):
        yield mech.turns_ok(self, self.slide)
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
    "  self.clip = Clip(\"HT_MB4A\", on=self.frame, face=\"+z\", at=xyz(x=0*mm, y=0*mm), along=\"x\", fix=\"screw\")",
    "  self.z_cable = Cable(\"CF10_4X05C\", ends=(self.carriage.join, self.tray.z_motor), via=[self.chain, self.clip])",
    *_wrapped(
        "ends: two frame ports (Datum.frame: a point and the way the cable runs there): it leaves ends[0] along its n "
        "and arrives at ends[1] against its n (n points out of the terminal, toward the cable). A port's hardware= is "
        "the terminal there (JST_XH, FERRULE_05: aicad catalog terminal), its allowance in the cut; a motor's, a "
        "spindle's or a servo's own lead port takes none, and a port with no hardware= takes "
        f"{cable_data.PLAIN_END.value:g}mm (typical).", more="    "),
    *_wrapped(
        "via: clips (catalogue Clips, aicad help clips; or bare frame ports, n the way the cable runs: aicad passes "
        "each the way that turns it less) and the DragChains it rides, in order from ends[0]. Hold a cable with "
        "catalogue clips: each draws itself, cuts its mount and knows its height. A chain's own brackets "
        "(chain.moving, chain.fixed) are no end or clip: they roll with the chain. Ride it with via=[chain], and end "
        "the cable beside the bracket (a junction on the carriage, a terminal on the frame). A port at any depth, "
        "exported level by level (aicad help addressing): a waypoint behind a child that does not export it is "
        "bad-cable, naming the export to add.", more="    "),
    *_wrapped(
        "Each stop sits on its part (the seated rule): a catalogue clip holds the cable at its own height (H + D/2 "
        "over a base, a bore's centre), so it sits by construction; a bare clip's port is the cable's centre, d/2 off "
        "the face the cable is tied to, for aicad knows no clip there to lift it: the cable lies on the face (and up "
        f"to {cr.SEAT_CLIP.value:g}mm more, aicad's own); a terminal's port is where the "
        "cable enters it, within its allowance of the part it sits on; a junction's likewise. A board's terminals "
        "are ports of its tray: the board, jointed to the tray, counts as their part. The parts a stop sits on (its "
        "own and those jointed to it that the same motions move) are one rule for every check: turns never sweeps "
        "the stop's own spans against them and clear reads those spans against them less d/2 at that stop, so a "
        "terminal on its board's edge, its cable leaving along n, is clear in both. The cable's other spans are "
        "swept against them where they move apart (a carriage holding a junction that runs into the same cable's "
        "span along the base fails turns), and read by clear as built where they never do (a span lying along "
        "another clip's upright passes).", more="    "),
    *_wrapped(
        f"slack={cr.SLACK.value:g} ({cr.SLACK_TYPICAL.title}'s {100 * cr.SLACK.value:g}%, on its terminal and moving "
        "spans: a still span between two supports is taut, as FAA puts it, since 5% there sags past its 12.7mm), "
        "span= the most a still span may run between supports where you know better than IET's row (never past "
        "FAA's 610mm: aicad help clips), loop= a service loop (none by default: no standard gives one), length= a "
        "cable already cut, current= its current in amps (10.4*A: aicad's A) where no motor at its ends, or at a "
        "cable joined to it through a junction, gives them.", more="    "),
    *_wrapped(
        "over=[self.b] (or [(self.b, \"+z\")]) the cables it lies over where it crosses them: its straight is drawn "
        "humped round each there, on the side its axis already lies on (over it, or under it where it runs below), "
        "at its own bend radius, the top resting on the other's surface (od/2, or its sheath's D/2), and its "
        "length, mass, cut and every rule read the humped path. The side names the way it is lifted where the two "
        "axes meet, and only there; else aicad lifts it the way nearest +z, then +y, then +x, and says so. A "
        "span sheath's members are humped alike, over every member's over=. aicad never picks which lies over "
        "which: apart's failure proposes the over= to paste. Refused: itself, a cable twice, a cycle (a over b over "
        "a), a cable outside its assembly.", more="    "),
    "  The cables (aicad catalog cable): igus chainflex CF9, CF10, CF5, CF130.UL and LAPP's FD, each with its od, its",
    "    bend factors moving and fixed and its g/m; a stepper's stock lead (LEAD_17HS19, LEAD_23HS22: Nema(...,",
    "    lead=)). Your own: CableSpec(name=\"MY_CABLE\", od=6*mm, cores=4, k_moving=7.5, k_fixed=4, source=\"its",
    "    datasheet\"), or flex_rated=False for one with none (10·d, Kabelschlepp's figure).",
    "",
    "The path",
    *_wrapped(
        "Each free span (between two stops) is the shortest arc-line-arc at the cable's bend radius: k_fixed·d + d/2 "
        "on its centre line where no motion moves its ends apart, k_moving·d + d/2 where one does (it flexes every "
        "stroke): the maker's k·d read to the cable's inner surface (Nexans), D/2 a bundle's on a span cables share "
        "(aicad help clips). A span that can't turn "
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
    "carriage before the chain, shared with the chain cable's start (its terminal a JST VH pair), and run the chain",
    "cable from there (two cables that both start, or both end, at one port are bad-cable). A junction's n is the way",
    "the run goes on through it, lead to chain: the lead arrives along n and the chain cable leaves along it (a",
    "terminal's n points out toward its cable instead). Pointed back, the cable turns back there; the failing line",
    "says so first:",
    "  self.port(\"join\", Datum.frame(at=..., normal=\"+x\"), hardware=JST_VH)  # the chain is on +x of it",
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
    "the cables' ends, clips and chains (mech.Slide, mech.Swing, mech.Linkage, a sub-assembly's exported travel),",
    "every one, and every one carrying them, however deep: one left out is refused, naming it, and each is kept by a",
    "build() (self.slide = mech.Slide(...)): one made in checks() is refused. A waypoint a Follower or a Spin moves,",
    "or a Train that no kept Slide also moves, is refused too (cables_ok samples a Slide's travel, a Swing's turn and",
    "a Linkage's drive, over a range): end the cable on a part one of them moves, or on a still one, and list that.",
    "Every cable below the assembly and every chain carrying one, a check per rule:",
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
        "cable the length= to give), strain (cable-clamp), length (the cut, below), slack, current (every link the "
        "cable's current passes, W3: the conductor, each terminal and socket, cable-current or cable-fit; "
        "cables_ok(ambient=40); aicad help electrics), resistance (IEC 60228's class 5, unchecked) and life (igus' guaranteed strokes at "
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
        "The cut: L_cut = ceil10(L_free,max·(1 + s) + L_taut + L_chain + bracket to clamp + the straights through "
        "clips and lanes in shared ones + the ends' allowances + loops), L_free the terminal and moving spans, "
        "L_taut the still spans between supports (the cut list's free mm column holds both, its taut mm the second), "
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


# W2: `aicad help clips`, its worked run built by tests/test_w2_discovery.py
CLIP_EXAMPLE = '''from aicad import Assembly, Box, Datum, Part, mm, xyz
from aicad.parts import FERRULE_05, FERRULE_15, GX16, JST_VH, Cable, Clip, cables_ok

AXIS = 4.7 + 16.0 / 2  # the two cables' axis in an HT_MB4A: its height H + their bundle's D / 2 (aicad lays it there)


class Base(Part):
    """A 12mm 6061 plate: two junctions on a post at its +x end and two ferrules into a block at its -x end, 450mm
    apart, each port 5mm off its post and at the clip's axis height, so the run stays level. Each terminal holds its
    cable's core: the spindle's 1.5mm² on a GX16 plug and a 1.5mm² ferrule, the motor's 0.5mm² on a JST VH and a
    0.5mm² ferrule (a JST XH holds AWG 22 to 30 only: cable-fit)."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(600 * mm, 160 * mm, 12 * mm).at(0 * mm, 0 * mm, -12 * mm)
        self.post = Box(10 * mm, 40 * mm, 30 * mm).at(235 * mm, 0 * mm, 0 * mm)
        self.block = Box(10 * mm, 40 * mm, 30 * mm).at(-235 * mm, 0 * mm, 0 * mm)
        for i, y, j, t in ((0, -6, GX16, FERRULE_15), (1, 6, JST_VH, FERRULE_05)):
            setattr(self, f"j{i}_frame", Datum.frame(at=(225 * mm, y * mm, AXIS * mm), normal="-x"))
            self.port(f"j{i}", getattr(self, f"j{i}_frame"), hardware=j)
            setattr(self, f"t{i}_frame", Datum.frame(at=(-225 * mm, y * mm, AXIS * mm), normal="+x"))
            self.port(f"t{i}", getattr(self, f"t{i}_frame"), hardware=t)


class Run(Assembly):
    def build(self):
        self.base = Base()
        # without it each cable's one span runs 450mm, over the 250mm of IET's row: span fails
        self.mid = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=0 * mm, y=0 * mm), along="x", fix="screw")
        self.spindle = Cable("CF10_4G15C", ends=(self.base.j0, self.base.t0), via=[self.mid])
        self.motor = Cable("CF10_4X05C", ends=(self.base.j1, self.base.t1), via=[self.mid])

    def checks(self):
        yield from cables_ok(self, by=[])


__main_part__ = Run
'''


# What span prints for the worked run with one cable (tests/test_w2_discovery.py builds it and compares)
PROPOSAL = (
    "  fix: add a clip on base's +z face: self.spindle_c1 = Clip(\"HT_MB4A\", on=self.base, face=\"+z\",",
    "  at=xyz(x=0*mm, y=-6*mm), along=\"x\", fix=\"screw\"), then self.spindle_c1 in spindle's via after self.base.j0",
    "  (checked: its mount, the spans it makes, clear, its body clear of its neighbours).",
)


# What span prints, in both members' lines, for the worked run with its clip made two (self.mid at x 150mm, self.end at
# x -150mm, both cables via=[self.mid, self.end]): one clip for the span they share (the tests build it and compare)
PROPOSAL_SHARED = (
    "  fix: add one clip for the bundle spindle and motor share, on base's +z face: self.end_mid_c1 = Clip(\"HT_MB4A\",",
    "  on=self.base, face=\"+z\", at=xyz(x=0*mm, y=0*mm), along=\"x\", fix=\"screw\"), then self.end_mid_c1 in spindle's via",
    "  after self.mid and self.end_mid_c1 in motor's via after self.mid (checked: its mount, the spans it makes, clear,"
    " its",
    "  body clear of its neighbours). Every member's span line prints this fix: paste it once.",
)


def _rows(family: str) -> str:
    """The catalogue's rows of `family`, by name."""
    from aicad.cables.clip_catalogue import CLIPS

    return ", ".join(c.name for c in CLIPS.values() if c.family == family)


def _clips() -> tuple:
    """The page's lines: built on first use, so `aicad help` lists topics without importing the clip modules."""
    import math

    from aicad.cables import clip_rules as clr
    from aicad.cables.clip_catalogue import BEHIND_LENGTH, CLIPS, HT_157_04130, HT_T18R, HT_T50R
    from aicad.cables.crossing_path import CROSS_MIN

    behind = [c.behind[0].value for c in CLIPS.values() if c.family == "push"]
    pocket = (min(behind), max(behind))
    blind = clr.blind_walls()  # the walls a fir tree takes a blind hole in, not a pocket
    blind_row = min(blind, key=blind.get)
    blind_min = blind[blind_row]
    blind_text = ", ".join(f"over {w:g}mm for {n}" for n, w in blind.items())
    m = clr.mount_plan(HT_157_04130, None, None, "cnc", 12.0)
    printed = clr.mount_plan(CLIPS["HT_151_00229"], None, None, "fdm", 6.0, allowance=0.2)
    t50, t18 = clr.tie_slot(HT_T50R.width.value, HT_T50R.thickness.value), \
        clr.tie_slot(HT_T18R.width.value, HT_T18R.thickness.value)
    rows = ", ".join(f"{d:g}mm {h:g}/{v:g}" for d, h, v in clr.IET_ROWS)
    lead = ", ".join(f"under {u:g}mm {a:g}mm" for u, a in clr.LEAD_IN[:-1]) + f", else {clr.LEAD_IN[-1][1]:g}mm"
    return (
        "aicad clips: cable clips and their mounts (aicad.parts.Clip; aicad catalog clip, aicad catalog tie)",
        "",
        "A clip is a bought part declared in one line on its host's face: name its row, its host, the face, a point",
        "on it and the way the cable runs. aicad draws it, cuts its mount in the host by the host's process, picks its",
        "tie and lays the cable through it at its own height. Hold every cable with catalogue clips, never a part of",
        "your own with a port.",
        "  self.mid = Clip(\"HT_MB4A\", on=self.base, face=\"+z\", at=xyz(x=0*mm, y=0*mm), along=\"x\", fix=\"screw\")",
        "  self.spindle = Cable(\"CF10_4G15C\", ends=(self.base.j0, self.base.t0), via=[self.mid])",
        *_wrapped(
            "on: a direct child part of the assembly declaring the clip (its mount is a Cut of that part); a clip for "
            "a sub-assembly's part goes in its build(), exported (self.port(\"drop\", self.drop)). face: the host's "
            "planar face by its outward normal, in the host's axes (\"+z\", \"-y\"). at: a point in the host's axes "
            "(xyz(x=..., y=...), the one along the normal left out), or a frame port, projected onto the face. along: "
            "the axis the cable runs on, in the face's plane (\"x\", \"y\", \"z\" or a vector); the sense is "
            "whichever turns the cable less. tie: a tie-based row's tie (default its own, else the widest catalogue "
            "tie within its G). fix: a base's fixing, \"adhesive\" (an adhesive row's default), \"screw\" (through "
            "its fixing hole, the screw from aicad's clearance table) or \"both\" (taped and screwed: the screw then "
            "carries the load). Assigned as self.mid, a clip with a mount (a push, screw_base, p_clip or tie_slot "
            "row, or any row with fix=\"screw\" or fix=\"both\") registers it as mid_mount, a cut of its host. It moves with its host, has no mass and "
            "joins nothing in holds. A refusal is bad-clip, at the Clip line, naming the fix; at that line the host "
            "is not built yet, so a refusal there cannot check the row's mount (its wall, its engagement, its "
            "footprint on the face): the mount rule checks that when the model builds, and names the row that "
            "fits.", more="    "),
        "",
        "The families (aicad catalog clip; aicad catalog tie for the ties):",
        *(line for family, words in (
            ("push", " (a fir tree, an arrowhead, a push button into a hole)"),
            ("adhesive_base", " (a tie mount on tape, with a fixing hole)"),
            ("screw_base", " (a tie mount screwed through its hole, no tape)"),
            ("adhesive_clip", " (a one-piece clip on tape, no tie)"), ("p_clip", " (a P- or D-clip, screwed)"),
            ("edge", " (on a sheet's edge)"), ("t_slot", " (into an extrusion's slot)"))
          for line in _wrapped(f"{family}{words}: {_rows(family)}", more="    ")),
        "  tie_slot (two slots printed into the part, a tie through them): TIE_SLOT",
        "  Your own: ClipSpec(name=\"MY_BASE\", family=\"adhesive_base\", footprint=(20*mm, 20*mm), height=4*mm,",
        "    tie_max=4.8*mm, source=\"its datasheet\"): a field its family needs is refused if left out, naming it.",
        "",
        "Choosing a row: by the host and its fixing, then the bundle, then the catalogue.",
        *_wrapped(
            "1. The host's process and how the clip is fixed. A printed part: TIE_SLOT (slots printed in the face; the "
            "tie is all that is bought) or a push mount into a hole in it (a fir tree, HT_157_04130; in a wall "
            "thicker than its panel it prints a back pocket that warns, see the mount below). A machined part: "
            "HT_MB4A with fix=\"screw\" (tapped M3), or an adhesive base (HT_MB3A, HT_MB4A, HT_MB5A) on a flat clean "
            f"face under a light load. A sheet ({clr.SHEET_MAX.value:g}mm or under, sheet metal or thin plywood): a "
            "push mount whose panel window holds its thickness (aicad catalog clip NAME prints it), a screw base with "
            "fix=\"screw\" (a clearance hole and a nut behind), or an edge clip on its edge. Wood is a machined (cnc) "
            "part: the same rows, but no source tests 3M's adhesive on wood, so an adhesive base there warns "
            "clip-adhesive (surface) and a proposal never offers one: screw it (fix=\"screw\") or push a mount in. "
            "An extrusion: a T-slot clip. A sheet's edge: an edge clip. A cable that must be "
            "held, not rested: a one-piece clip or a P-clip.", indent="  ", more="    "),
        *_wrapped(
            "2. The bundle. The cables through the clip make one bundle of diameter D (below); D must lie in the row's "
            "window: a tie-based row takes any tie whose range holds it (HT_T50R 1.5 to 50mm, 4.6mm wide), a push "
            "mount its bundle_min to bundle_max, a one-piece clip its bundle_max. aicad catalog clip NAME prints "
            "each window (bundle_min, bundle_max, tie_max, hole, panel, edge, slot) and aicad catalog tie the ties' "
            "ranges.", indent="  ", more="    "),
        *_wrapped(
            "3. Declare the smallest row that fits and build: a row that does not fit is a refusal or a failure that "
            "names the rows that do (each already checked against the same host, bundle and fixing).",
            indent="  ", more="    "),
        "",
        "The mount, by the host's process (aicad decides it; you never state a hole):",
        *_wrapped(
            "push: a hole at its window's middle (+ the [fits] hole allowance printed), and where the wall is thicker "
            "than the anchor's panel a pocket from the back, leaving a web at the panel's maximum: "
            f"{HT_157_04130.name} on 12mm 6061 gets {m.words}; HT_151_00229 on a 6mm printed plate {printed.words}. A wall under the "
            "panel's minimum is refused. A fir tree takes a blind hole instead of the pocket in a wall deeper than its "
            f"panel's maximum plus the {BEHIND_LENGTH:g}mm behind it ({blind_text}); a snap-in row there is refused.",
            more="    "),
        *_wrapped(
            f"A back pocket roofs {pocket[0]:g} to {pocket[1]:g}mm across (the anchors' envelopes behind the panel), over "
            f"the {clr.BRIDGE_SPAN.value:g}mm a printed bridge spans (the fdm guide's, typical): a printed host thicker than "
            f"the panel warns potential-overhang on it until a fir tree's blind hole takes over ({blind_text}; every "
            "push row, fir trees too, gets the pocket below that), naming the clip's mount, the roof's span and the fixes: a fir "
            f"tree in a wall over {blind_min:g}mm ({blind_row}: it takes a blind hole, no pocket), a TIE_SLOT, or the "
            "host printed with that face up. To keep it: "
            "allow(\"potential-overhang\", on=self.mid_mount, reason=\"10.9mm bridge\"); on=self.mid, the clip, does "
            "not silence it.", more="    "),
        *_wrapped(
            "screw: tapped in aluminium (d - P, 2·d of thread where the wall gives it; less warns short-engagement, "
            f"Nord-Lock's 2·d), a clearance hole and a nut behind on sheet ({clr.SHEET_MAX.value:g}mm or under: one "
            "diameter of thread can't be held), a heat-set insert printed (FDM refuses threads under M5), a T-nut in a "
            "T-slot. The screws (each with its length, or length to suit where a blind hole stops it), nuts, T-nuts "
            "and inserts go in the cut list's buy block.", more="    "),
        *_wrapped(
            "adhesive: no feature; its footprint must lie on its face (3M: the tape \"will not flow to fill gaps\"). "
            f"tie_slot: printed only, two slots the tie plus {clr.SLOT_WIDE.value:g} x {clr.SLOT_HIGH.value:g}mm "
            f"({t18[0]:g} x {t18[1]:g}mm for HT_T18R, {t50[0]:g} x {t50[1]:g}mm for HT_T50R), a bundle's width apart, "
            f"a bridge at least {clr.BRIDGE_MIN.value:g}mm over the channel. t_slot and edge: no feature.",
            more="    "),
        "",
        "The cable's height and its path",
        *_wrapped(
            "A clip gives the cable its height: its cable port is the axis at its seat, H + D/2 over the face for a "
            "row the cable rests on (a base, a push mount, a tie slot: the tie draws it down), the bore's centre for "
            "one that holds it (a one-piece clip, a P-clip). The cable runs straight across the clip's width, so the "
            "seated rule holds by construction and a clip only lengthens the path. A bare clip (a Datum.frame port in "
            f"via) still works, but aicad knows no height for it: its port is d/2 off the face (the cable lying on it) "
            f"and up to {cr.SEAT_CLIP.value:g}mm more, which seated checks; a catalogue clip knows its own.",
            indent=""),
        *_wrapped(
            "Arcs on free spans are laid at R = k·d + D/2 on the centre line (the maker's radius to the cable's inner "
            "surface, Nexans' convention; a chain keeps igus's own): R49.5 for a 9mm cable at 5·d. Slack goes where "
            f"FAA puts it, on a cable's terminal spans and its moving spans ({100 * cr.SLACK.value:g}%); a still span "
            f"between two supports is taut, since {100 * cr.SLACK.value:g}% of 300mm sags "
            f"{cr.sag(300, 300 * cr.SLACK.value):.0f}mm against FAA's {cr.SAG_MAX.value:g}mm.", indent=""),
        "",
        *_wrapped(
            "Bundles: cables that run together share a clip (list it in each one's via). aicad sizes them as one "
            f"bundle, D by Glenair (9 + 7 + 7mm make {clr.bundle_d([9, 7, 7]):.1f}mm, 9 + 7mm "
            f"{clr.bundle_d([9, 7]):.1f}mm), on one axis; a span they share turns at the bundle's radius (k·d + D/2: "
            f"R{cr.free_radius(5, 9, clr.bundle_d([9, 7])):g} for the 9mm cable at 5·d in the 16mm bundle) and is "
            "swept at D/2, and each cable's cut carries its lane, up to (D - d)/2 off the axis at each shared clip "
            "and (D - d)/2 more per radian a shared span turns (the outside of the bend), so it is never short. A "
            "chain's slots are read, not guessed: the chain's stack line gives each cable's slot "
            "and where it leaves each bracket, and DragChain.slot(cable, end) is that place as a port, to set a clip "
            "in line with it "
            "(Clip(..., at=self.x.chain.slot(\"z_cable\"))); it is never a waypoint.", indent=""),
        "",
        *_wrapped(
            "Sheaths: where two or more of an assembly's cables pass one clip, or run straight from one clip to the "
            "next, aicad draws one sheath there, a body at the bundle's D (<clip>_sheath, <clip a>_<clip b>_sheath, "
            "registered as the cables are), and each member's own body leaves it out: a member breaks out of the "
            "sheath at its lane, side by side across the clip, (D - d)/2 off the axis, so two members are never drawn "
            "into one another as they leave. A sheath weighs its members' g/m, adds no BOM line, and is no unit of any "
            "other check (its members stand for it, swept at D/2 where they share a span).", indent=""),
        "",
        "The checks (in cables_ok, per clip, per sheath and per cable; each names its source and its fix):",
        *_wrapped(
            "fits: the bundle within the clip's window, or its tie's (over it fails naming the row that fits; over "
            f"{100 * clr.FIT_NEAR.value:g}% warns clip-fit; under {100 * clr.SNUG.value:g}% of a P-clip's opening "
            "warns: wrap tape). tie: the tie within the row's G and the bundle within the tie's range. mount: the "
            "screw's engagement, the footprint on its face, a printed face off the bed (clip-face) or a push mount's "
            f"hole across the print (clip-printed). adhesive: 3M's area rule ({clr.AREA_PER_KG.value:g}cm² per kg: "
            f"{clr.adhesive_capacity(19 * 19):.0f}g on a 19mm base, {clr.adhesive_capacity(28 * 28):.0f}g on 28mm), "
            "its adhesive's own temperature window, a surface no source tests (clip-adhesive). hold: the steady load "
            "against the tie's loop strength, as advice; an anchor's grip is refused (no maker publishes one). clear: "
            "the clip's body clear of every part but its host, every other clip and every cable it doesn't hold (a "
            f"cable within its radius less {cr.CONTACT.value:g}mm, as the cable's own clear reads it); it fails naming "
            "each it runs into and the least move that clears them, as the at= to paste: along the run first (the "
            "cable stays straight), then across its face, never one that leaves its cables' spans unable to turn or "
            f"over their limit, {clr.MOVE_MARGIN.value:g}mm past the boundary where that still clears.",
            more="    "),
        *_wrapped(
            f"span: each still span at most its IET row for its smallest member and its orientation ({rows}: d up to, "
            f"horizontal/vertical mm; a span steeper than {clr.STEEP.value:g}° is vertical), capped at FAA's "
            f"{clr.SPAN_CAP.value:g}mm; Cable(..., span=400*mm) states another limit, never past "
            f"{clr.SPAN_CAP.value:g}mm. lead_in: a cable's first clip at least NASA's distance from its terminal "
            f"({lead}; nearer warns cable-lead-in).", more="    "),
        *_wrapped(
            "apart: each cable's body clear of every other cable's and of every sheath it is not in, by more than "
            f"{cr.CONTACT.value:g}mm, each read less its first or last D at a stop they share (the fan-out); two "
            "cables that share no stop and meet fail (pass them through one clip, route one round the other, or "
            "let one lie over the other: over=), two bundle mates drawn through each other as they gather "
            "warn cable-apart (tie them sooner). crossing: each crossing with a cable it lies over laid (where, the "
            "angle, the lift, the hump's length 2(c + L) and the length it adds), as built and, on a span that moves "
            "relative to a cable it lies over, at the poses of its motions, as clear reads them (its length adds the "
            "most its humps add there); one on a "
            f"bend, under {math.degrees(CROSS_MIN.value):g}deg, over a clip or a chain, or without the straight its "
            "hump needs fails, naming both cables and the fix; a cable in over= never crossed warns "
            "cable-over-unused. A sheath's clear: its body at D/2 against every part that never moves "
            "apart from it and its clips' parts, as built and at the sampled poses; its members: who it holds. A "
            "bundle past its clip's window or its tie, or a sheath that runs into a part, also prints the two-way "
            "split that passes, as lines to paste: a second clip beside the first, and each moved cable's via=.",
            more="    "),
        "",
        *_wrapped(
            "Proposals: a span too long fails with the clips that fix it, each checked (its mount, the spans it makes "
            "within their limit and turnable, clear, and its body clear of every part, clip and cable beside it and of "
            "every clip and span the build offers before it, so pasting any of the printed fixes, or all of them, "
            "never makes two collide as built; a part another motion moves is turns' to sweep, and a pasted clip in "
            "its travel fails turns there: move the clip out of it) before it is offered, on a face of the "
            "assembly's own parts, an upward one first, as lines to paste; its row is the nearest clip's when that "
            "passes where the new one goes, else the smallest base that does, one its rules warn nothing for first "
            "(a row that warns says so in its line). The worked run below with one cable (take out its Clip line and "
            "its motor Cable line, drop via=[self.mid] from the spindle's, and set AXIS = 4.7 + 9.0 / 2) fails span "
            "with a message that begins:", indent=""),
        *PROPOSAL,
        *_wrapped(
            "and goes on with the reason (the span's length over its IET row). Paste the clip as printed, then list it "
            "in the via of each cable running beside it.", indent=""),
        *_wrapped(
            "A span two or more cables already share (the cables through both its end clips) gets one clip, sized for "
            "their bundle and named after its end clips, and every member's line prints the same text, naming every "
            "member's via. The worked run with its clip made two, self.mid at x=150*mm and self.end at x=-150*mm, "
            "both cables via=[self.mid, self.end], fails span for both cables with:", indent=""),
        *PROPOSAL_SHARED,
        *_wrapped(
            "Paste the clip once, then each via edit it names (never one clip for each cable: they would overlap).",
            indent=""),
        *_wrapped(
            "\"No clip offered for its span 0 ... at 225mm along it: <reason>\" says that no proposal could be "
            "checked at that place along the span, and why; the span's own failure follows in the same line. A span "
            "its cables share says \"No clip offered for ..., which a and b share: <reason>: share a clip by hand\" "
            "(the last reason below). Each reason, and what to do:", indent=""),
        *_wrapped(
            "\"no straight near 225mm along it\": the place falls in a bend (an arc of the cable). Route the cable straighter, or give "
            "span= with a reason.", indent="  - ", more="    "),
        *_wrapped(
            "\"no face under it within its clip's axis height and 2mm\": no face of the assembly's own parts lies "
            "under the cable close enough (a cable whose ends sit higher than any base's axis: the worked run's two "
            "cables with no clip, their ports at the bundle's height; a cable in a tall edge or T-slot clip, 13mm up "
            "and more, which does not mount on a flat plate; a span crossing an empty gap). Bring the span down to a "
            "clip's reach: route it along a face, move its ends down, or give it a stand-off, and span offers again; "
            "or declare a clip yourself, taking a row from Choosing a row.", indent="  - ", more="    "),
        *_wrapped(
            "A stand-off is a small block of your own: a Part placed under the span with .at() (or joint()ed to the "
            "base, so it moves with it), its top face a clip's axis height below the cable's axis (an HT_MB4A's "
            "height H plus the cable's radius: 9.2mm for a 9mm cable), as wide as the clip's footprint. Build again: "
            "span offers a clip on its +z face, for example Clip(\"HT_MB4A\", on=self.pad, face=\"+z\", ...).",
            indent="    "),
        *_wrapped(
            "\"the nearest of P under it is an edge (a slot's lip, or a corner)\": the cable runs over a slot's "
            "opening or past a part's corner. Put a clip on it by hand (a T-slot clip on its slot), or route it over a "
            "face.", indent="  - ", more="    "),
        *_wrapped(
            "\"the face under it is on P, whose clip C's via can't name\": a clip is declared in its host's assembly, "
            "and a cable's via names one there or in a sub-assembly below, exported. Declare the clip in P's assembly "
            "and export it (self.port(\"c\", self.c)), or move the face's part into the cable's assembly.",
            indent="  - ", more="    "),
        *_wrapped(
            "\"no face of P under it as a Clip line puts it\": the face found cannot be seated as a Clip line "
            "reads it (a slanted face with another further out along its normal). Declare a clip yourself on a face "
            "it can name.", indent="  - ", more="    "),
        *_wrapped(
            "\"no row mounts on P there (ROW: <fault>)\": the first row tried fails on that face, for its mount (it "
            "runs off the face, the footprint leaves it, its screw would engage under 1·d, its insert is deeper than "
            "the wall, no edge or T-slot it fits), its adhesive (clip-adhesive), its tie (it takes no catalogue tie) "
            "or its window (it doesn't hold the bundle). Pick another face, or declare a row from Choosing a row that "
            "passes there; aicad catalog clip NAME prints each window.", indent="  - ", more="    "),
        *_wrapped(
            f"\"no row's axis reaches the cable on P there within {clr.REACH.value:g}mm\": a face was found, but it "
            "lies further below the cable than any row's axis height plus that, or the straight there is shorter than "
            "any row is wide. Bring the span within a clip's reach (above), or declare a clip yourself.", indent="  - ", more="    "),
        *_wrapped(
            "\"its ROW on P would run into X (N mm³)\": a clip that would run into a part or a cable beside it is "
            f"tried along its span (every {clr.STEP.value:g}mm, up to a quarter of the spacing), then withheld, naming "
            "what is in the way. For a part: route the cable further from it, or declare a clip by hand where one "
            "clears it (cables_ok's clear on that clip says how far to move it). For a cable lying beside it: share "
            "one clip for both by hand (one Clip on a face under them, sized for their bundle, then that one clip in "
            "each one's via), or route them further apart. For a clip or a span another span line offers: route the "
            "cable further from it, or declare a clip by hand where one clears it.", indent="  - ", more="    "),
        *_wrapped(
            "\"a span it makes can't turn at R\", \"a span it makes is Nmm, still over Lmm\", \"its spans pass "
            "into P\", \"its spans would pass into X\": clips were found, but the spans they would make (checked "
            "as cables_ok reads them once pasted, at each place before it is taken, so a later place is tried "
            "first) fail. Move the cable, or declare the clips by hand where the spans between them turn, stay "
            "within their limit and keep clear.", indent="  - ", more="    "),
        *_wrapped(
            "\"share a clip by hand\" (a span two or more cables share, where no one clip can serve): one Clip on a "
            "face under it, sized for the bundle, declared where each of them can name it, then that one clip in each "
            "one's via between its ends (never one each).", indent="  - ", more="    "),
        "",
        *_wrapped(
            "The export: aicad export --format cables gives each cable's clips from end a, and the buy block lists the "
            "clips by row, the ties and the screws (a length under the head, or length to suit where a blind hole "
            "stops it), nuts, T-nuts and inserts their mounts take, each in its own unit, a footnote under it saying "
            "what each line is.", indent=""),
        "",
        *_wrapped(
            "Not measured yet (the research's cheapest missing measurement): how well a printed part holds a push "
            "mount or a tie. Print a 6.4mm hole over a 3mm web, and a tie slot, each way up (the hole along the "
            "layers and across them), then pull a fir tree (HT_157_04130) and a T50R out of each; until then aicad "
            "warns where a printed mount is pulled across its layers.", indent=""),
        "",
        "A worked run (aicad builds it in its tests):",
        *("  " + line if line else "" for line in CLIP_EXAMPLE.splitlines()),
    )


def clips_text() -> str:
    """`aicad help clips` (W2; no trailing newline)."""
    return "\n".join(_clips())
