"""`aicad help screws` and `aicad help cutting` (R1 spec §5): a ball-screw drive's parts and checks, and the tool tip,
the cut and the travel a router's checks read. The numbers in the text are the parts' and the checks' own, each with
its source (`tests/test_r1_discovery.py` holds them to the code). Pure Python."""
import textwrap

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
    "    end, `position` from mid-stroke as built. turns re-solves it at every step: the moving end goes with the",
    "    carriage, the bend at half its speed. Its lower run may rest on its tray (tray=); anything else it meets",
    "    fails.",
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


def screws_text() -> str:
    """`aicad help screws` (no trailing newline)."""
    return "\n".join(_SCREWS)


def cutting_text() -> str:
    """`aicad help cutting` (no trailing newline)."""
    return "\n".join(_CUTTING)
