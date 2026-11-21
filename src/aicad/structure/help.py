"""`aicad help structure` (E1 spec §7; MCP aicad://reference/structure): loads, supports, paths and members, the
bounds, validity and "needs FEA", allowables and their factors, joints, seams, the limits, and a worked tower-and-base
example (`STRUCTURE_EXAMPLE`, built by tests/test_e1_discovery.py). Pure Python."""

STRUCTURE_EXAMPLE = '''\
from aicad import (M3, M3_HEATSET, Assembly, Box, Datum, Holes, Load, N, Part, Support, hole, holds_ok, mm,
                   screw_fits, xyz)


class Base(Part):
    """A 160 x 60 x 10mm PETG base, printed flat: two M3 inserts for the tower's foot; held at its left end."""

    process = "fdm"
    material = "petg"

    def build(self):
        self.plate = Box(160 * mm, 60 * mm, 10 * mm)
        self.inserts = Holes(hole.insert(M3_HEATSET), at=[xyz(x=x, y=0 * mm) for x in (20 * mm, 60 * mm)]
                             ).through(self.plate.top)
        self.end_frame = Datum.frame(at=(-80 * mm, 0 * mm, 5 * mm), normal="-x")
        self.port("end", self.end_frame)


class Tower(Part):
    """A 20 x 20mm PETG column 80mm tall on a 60 x 20 x 6mm foot, printed on its side (print_direction +y) so it
    bends in its layers; the foot's two M3 20mm either side of the column; a port at its top."""

    process = "fdm"
    material = "petg"
    print_direction = (0, 1, 0)

    def build(self):
        self.foot = Box(60 * mm, 20 * mm, 6 * mm)
        self.column = Box(20 * mm, 20 * mm, 80 * mm).at(0 * mm, 0 * mm, 6 * mm)
        self.foot_top = Datum.offset(self.origin, 6 * mm)
        self.screws = Holes(hole.clearance(M3), at=[xyz(x=x, y=0 * mm) for x in (-20 * mm, 20 * mm)]
                            ).through(self.foot_top)
        self.top_frame = Datum.frame(at=(10 * mm, 0 * mm, 80 * mm), normal="+x")
        self.port("top", self.top_frame)


class Stand(Assembly):
    """The tower on the base's right half, pushed sideways at its top (a hand: 10N, short)."""

    def build(self):
        self.base = Base()
        self.tower = Tower().at(40 * mm, 0 * mm, 10 * mm)

    def checks(self):
        yield screw_fits(M3, 12 * mm, through=self.tower.screws, into=self.base.inserts, load=20 * N,
                         kind="short")
        yield holds_ok(self.tower, self.base, loads=Load(self.tower.top, (-10 * N, 0 * N, 0 * N), kind="short"),
                    supports=Support(self.base.end, "fixed"), deflection=3 * mm)'''


def structure_text() -> str:
    """The page."""
    from aicad.structure import data as d

    petg = d.material("petg")
    along = d.allowable(petg, True, "sustained").value.value
    across = d.allowable(petg, False, "sustained").value.value
    warm = d.temperature_factor(petg, d.STEPPER_TEMP).value
    return "\n".join([
        "Frame strength for printed machines: holds_ok() checks that the parts on a load path hold their loads, as a",
        "frame of beams, not FEA. Every number it uses is sourced or labelled (aicad help materials has the table).",
        "",
        "holds_ok(*path, loads=None, supports=None, deflection=None)",
        "  path: the parts the load runs through, in order (child parts, a part pattern, an fdm.split): a motor's",
        "  tower, the base, the idler's tower. A part off the path that a load acts on (a motor, a pulley) carries",
        "  it to the path through what joins them; a load that reaches no path part (it stands on feet off the",
        "  path: to the floor) is said in the message, not dropped.",
        "  loads (default: all the model's): each mech.Belt's span tension (Belt(..., tension=), else Gates'",
        "  general, 44.5N for a 6mm GT2), \"weight\" (each part's mass at its centre of mass), each mech.drives_ok",
        "  check's peak force (m·a + friction, the band's mass counted; off level, the weight along it, all of it: a",
        "  counter= relieves the screw, not the frame; its force= along it), and your own Load(port, force, moment=,",
        "  kind=\"sustained\" or \"short\"): a pen pressing, a hand pushing. Type no force the model already has.",
        "  supports (default: the Foot parts under the path, then the parts off it standing on feet, else every part",
        "  off it that joins it): Support(self.base.end, \"fixed\" or \"pinned\"), Support(self.desk) (a part off",
        "  the path that holds it), Support(self.base, \"feet\"). A part off the path holds it where they join, per",
        "  screw group: \"fixed\" rigid with the joints rigid and as a joint's pinned freedom with them pinned (a",
        "  row of screws free to turn about its line, one screw every way, a spread pattern rigid), \"pinned\" that",
        "  freedom in both bounds; its screw groups are rated from their reactions as joints are (a part with no",
        "  strength data, a plywood board: what it would rate is said, not rated). A belt's pulls balance: a case",
        "  of one belt alone is held against rigid motion only, unless you give supports=, which then hold every",
        "  case (a tower screwed down to a board).",
        "  deflection: a limit on how far the loads move (a belt's case: how far its wraps close).",
        "",
        "What it builds",
        "  Each path part is sliced along one of its own axes (the one nearest the line between its farthest",
        "  attach points) at about 10 stations and every step of its shape; each slice's area, second moments and",
        "  torsion constant come from the real solid, less the infill: shell plus core, [fdm] walls x nozzle round",
        "  an infill core at [fdm] infill (its modulus share, Krawulski). The torsion constant J is the slice's own",
        "  warping-function solve (R3: sectionproperties, by finite elements, with its warping constant and shear",
        "  centre) but for a plain rectangle (Roark's) and a circle or an annulus (πd⁴/32), both exact; the slice's",
        "  class (solid, open, closed, round) still names it, and its rule (Roark's equivalent rectangle, the open",
        "  wall's ½∮t³/3, Bredt's closed cell) is only the fallback where the solve fails, labelled with why. A drawn",
        "  T-slot reads its own section's solve. Solves are kept in a store outside the project ($AICAD_CACHE_DIR,",
        "  else the user cache), so a section is solved once per machine. A part becomes beams: a portal's legs are",
        "  two members meeting at its plate. Screws through one contact patch are a joint; a contact bears one way",
        "  at its patch's corners; a rod pressed in a bore holds across its axis; a bare joint() is rigid. Each",
        "  case is solved twice (Timoshenko beams, direct stiffness).",
        "",
        "The bounds",
        "  Printed joints' stiffness is unpublished, so each case is solved with the joints rigid and with them",
        "  pinned (a row of screws free to turn about its line, one screw every way; a spread pattern stays",
        "  rigid). A member, a joint, a contact or a fold that fails in either bound fails the check, naming the",
        "  bound. Where only the pinned bound is a mechanism, or passes deflection=, it passes with fixity-decides:",
        "  stiffen the joint (more screws, a wider pattern, a rib) or the frame. A mechanism with rigid joints",
        "  fails structure-unsolved, naming the free motion (a part free to move along an axis, or to turn about",
        "  one) and what it found: the path's members and the axis each was sliced along, the joints it recognised",
        "  (screw groups whose holes line up), the contacts and press fits, the supports; and the fix (screw the",
        "  free part to a neighbour, or hold it). A deflection limit fails only with rigid joints.",
        "",
        "Validity: where the beam model stops",
        "  L/d over 5 is a beam; 2 to 5 approximate (Timoshenko); under 2 \"not a beam: needs FEA\" (needs-fea).",
        "  Within one section depth of a joint or a contact (Saint-Venant) a stress is not a beam's: the joint",
        "  check covers it. At a load's node, a support's face and each beam's ends it reads M·c/I on the section.",
        "  A section whose stiffness steps over 1.5x between stations is an unrecognised notch (needs-fea). A",
        "  rotation (its size) over 0.1 rad or a member bent past 10% of its length, or a plate past half its",
        "  thickness, is outside small-deflection theory: it fails \"folds\" (its linear figure",
        "  only says how far outside), naming where the frame turns most.",
        "  A member in compression is a strut: Euler's or Johnson's load (MechaniCalc; K 1.0 held near both ends,",
        "  else 2.1) over the safety factor.",
        "",
        "Allowables",
        "  sigma_allow = sigma_XY x k_orient x k_infill x k_temp / SF (the research's composed allowable):",
        "  k_orient 1 along the layers; across them the lower of 0.5 (bond tests 0.3-0.55) and the datasheet's",
        "  Z share; 0.3 for ABS/ASA (printed without an enclosure). k_infill 1 (holds reads stresses at the walls",
        "  of the shell-plus-core section). k_temp 1 to HDT - 30C, 0 at HDT - 5C: service_temp = 50 on a part's",
        "  class, else 50C touching a stepper, else 25C; printed-near-heat within 20C of HDT (PLA next to a motor",
        f"  is a known failure; PETG there keeps x{warm:.2g}: ABS or ASA). SF 2.5 short, 4 sustained: design",
        "  choices, [fdm] safety overrides. Each member's stress is von Mises over its section's edge, Kt 3 at a",
        "  hole's edge, judged along or across its part's print_direction.",
        f"  PETG, sustained: {along:.3g}MPa along the layers, {across:.3g}MPa across.",
        "",
        "Joints",
        "  Each screw group carries what crosses it (its screws and its patch's bearing), shared: the pull evenly, a",
        "  moment prying about its patch's far edge, a lap's moment as the couple across its plies (its shear), the",
        "  twist about the centroid. Each screw is rated,",
        "  each capacity / SF: pull-out (M3 insert 1.17kN in PETG, 1.4kN in PLA; direct screw 1.16-1.39kN; nut",
        "  trap 1.63kN, 0.84kN side-loaded: CNC Kitchen; inserts in ABS/ASA PEM's moulded x0.7; x a week's creep",
        "  when sustained, PETG 0.8, PLA 0.9), the head's bearing (sigma_c x its area: solid within the walls round",
        "  its hole, on infill beyond; a countersunk head's cone by its projected area; x creep when sustained),",
        "  slip (mu against steel x the clamp: the least of T/(K·d) at the torque cap (K 0.3), the pull-out and",
        "  the head's bearing, x creep, less the pull) else the shank's bearing on the plies; pull and shear",
        "  together (P/Pa)² + (V/Va)² ≤ 1 (design choice). The torque cap is reported (M3: insert 1.5N·m, 0.8 in",
        "  ABS/ASA; direct screw 0.5; nut trap 1; M4 x2.5). A nut trap's wall over its nut is named, not rated.",
        "  A tab whose screws stand outside the part's section bends 6·T·e/(w·t²), T its screws' pull: the net pull",
        "  shared, plus the prying of the moment that lifts its side (a tower pushed over lifts the tab on the far",
        "  side of its column); a moment pressing its own tip down unloads its root. Along or across its layers: the",
        "  classic printed failure.",
        "  screw_fits(..., load=, shear=, kind=) rates a screw group the same way (kind= without a load refused); a",
        "  screw whose tip stands out of a through nut trap's far face warns screw-protrudes, naming a length that",
        "  ends inside (or, for a trap drilled from that face, a deeper pocket: hole.nut_trap(M3, depth=)); one",
        "  whose tip runs into another part fails. A press fit, a joint() alone, or a size with no data (an M2",
        "  insert) is capacity-unknown.",
        "",
        "Extrusions, T-nuts and feet (R1)",
        "  An aicad.parts.Extrusion on a path is its catalog section (Misumi's A, Ix and Iy; J, which Misumi does",
        "  not publish, the warping solve on its traced outline, labelled: R3), never a slice, at EN AW-6063 T5",
        "  (Hydro's E, G and yield). A T-nut in its slot, placed by joint(self.beam.slot_y0, self.nut.slot) or",
        "  .at(), joins its profile: capacity-unknown (Misumi",
        "  rates a bracket with its screws and nuts, not a nut's hold alone). A screw between two metal parts (a",
        "  bracket into a T-nut, a BK10 on a plate) is capacity-unknown: the ratings above are the plastic's.",
        "  Put a frame's T-nuts and brackets on its path: off it they join nothing, and holds fails naming them.",
        "  feet_ok(self) puts the machine's weight on its rated feet (aicad help cutting).",
        "",
        "Guides, drives and springs (R2)",
        "  A carriage on its rail (aicad.parts' Rail and Carriage) is a spring between the carriage and the rail, no",
        "  longer a contact: radial at Hiwin's rigidity for its preload class (Carriage(preload=\"Z0\"), Z1, ZF or",
        "  \"unbranded\"), lateral 0.7x it and reverse-radial 0.7x (0.5 to 1.0, other makers), the radial row, roll",
        "  k̄·r² and pitch k̄·L²/12 at their mean k̄ (0.75 to 1.0x), yaw k_lat·L²/12; free along",
        "  the rail, where the drive holds it. A mech.BallScrewPair in the model is a spring along its slide between",
        "  the nut's holder and the fixed support's (the shaft A·E/a, the nut, the support, the coupler reflected",
        "  through the lead, in series). Each spring sits at its band's stiff end with the joints rigid, its soft",
        "  end with them pinned. Each block is rated against its C0 (Hiwin's static safety 3.0, the equivalent-load",
        "  method), each drive's force along it against its fixed support's permissible axial load (THK); a block",
        "  carrying more across its rail than THK's 2.8 x its preload P0 warns preload-exceeded (P0 by series and",
        "  class, each range at its top: MGN Z1 0.02·C; HG Z0 0.02·C, ZA 0.07·C, ZB 0.1·C; an MGN's Z0 and",
        "  \"unbranded\" state none and never warn): it runs toward its clearance curve, THK's 4.5x softer,",
        "  which no reading carries.",
        "  A slide whose drive is not in the model is free along its rails: a load along them is a free motion. A",
        "  load that reaches no ground on the path but where it comes in (the spares holding it at its own node)",
        "  warns load-not-carried, never a 0mm pass. A load carried to the path through a screwed part keeps its",
        "  moment (the least wrench over its screw groups); through anything else it is shared equally (E1's).",
        "  Plates: holds rates a plate as its beam, sliced. tip_ok reads a flat plate on its loop as one Ritz plate",
        "  superelement instead (R3: a Super, one multi-node stiffness over the places the loop holds it, its band",
        "  how its screw patches grip), and a plate its gate refuses (an angle, a rib, a printed part) by R2's band",
        "  (x0.284 to x2 in its plane, x3 out of it, as factors on its bending compliance, for a section at least",
        "  5x as wide as deep and shorter than 3x its width), saying \"not a superelement\" and why: aicad help",
        "  stiffness, as for a spread pattern's stiffness and a face-to-face joint's opening.",
        "  ill-conditioned (holds and tip_ok, any frame): aicad refuses rather than guess. Two forms, one",
        "  code: it can't tell a free motion from a soft one (on its kinematic reference the frame's softest motions",
        "  sit under 1e-13 of its stiffest with no 1000x gap to set the free ones apart: a modelling error to look",
        "  for); or the frame is too soft to read (its stiffness's estimated condition over 1e13: a wire-thin member,",
        "  its deflection rounding). Each names the members it bends: hold the motion (a drive, a joint, a support)",
        "  if it is meant to be still, or give the slenderest of those members a stiffer section or a shorter span.",
        "  A load drives a free motion when its work on it is over 1e-6 of itself: a mechanism; else it is left be.",
        "",
        "Seams (fdm.split)",
        "  A half-lap seam is a joint whose lever is its plies' spacing: in the pinned bound the seam's moment is a",
        "  couple across its plies (the probe's 10mm base: 12.1N·m becomes 2.34kN over a lever of 5.19mm, 780N for",
        "  each of three M3; the lever read from the shoulder's edge, so the couple a lower bound); in the rigid",
        "  bound the lap grips its plies and the moment pries its screws. Its capacity is the screws' and the",
        "  shoulders' bearing only: no seam test data exists (aicad help fdm).",
        "",
        "belt_ok's frame rule",
        "  The belt's tension alone on the parts that close its loop (a holds of it in the same checks(), with its",
        "  supports, else the parts between its wraps): the belt slackens by the frame's give (sum F·delta / T); the",
        "  tensioner must take that up, else it reaches only take-up / (slack/T + L/EA), a linear estimate whose",
        "  turn is read against small-deflection theory. Failing with rigid joints fails; only pinned,",
        "  fixity-decides; with no tensioner, belt-tensioner past Gates' T_min·L/EA. Stiffen the frame between the",
        "  wraps: a path at the belt's height (the rods bearing on both towers), ribs.",
        "",
        "Limits",
        "  No FEA, plates beyond Roark's, buckling beyond Euler/Johnson struts, dynamics, resonance or fatigue (but",
        "  a welded tube frame's nominal stress ranges: below); creep",
        "  only as a week's clamp loss. One slicing axis per part: an L's other leg is no beam of its own. Cases are",
        "  solved separately, not summed (contacts make them non-additive). A path part's allowables are its",
        f"  material's, whatever its process: the printed ones ({', '.join(d.printed())}) and the metals",
        f"  ({', '.join(d.metals())}), at their typical yield (aicad help materials; an",
        "  aicad.parts extrusion is aluminium_6063's), so a machined aluminium_6061 plate is rated. Wood, plywood",
        "  and the other materials have none: a path part with no strength data fails the check, naming it: leave",
        "  it off the path (a plywood board is a Support). Feet and supports hold both ways: tipping or lifting off",
        "  a foot is not checked. The screws of the default supports (a part standing on feet, every part joining",
        "  the path) are not rated: give Support(<part>) to rate them.",
        "",
        "Welded tube frames (aicad.structure.space_frame; the weld kit's weld.frame_checks)",
        "  A frame of round tubes welded rigidly, a space frame of Timoshenko beams on the same solver: each tube's",
        "  stresses read at its ends, a branch's at its weld's toe (the run's radius in). weld.frame_checks(self,",
        "  holds=[weld.Hold(...)], cases={name: [weld.FrameLoad(...)]}, fatigue=[weld.Cycles((a, b), n)],",
        "  stiffness=[weld.Stiffness(case, at=)]): each case's tubes against yield, each stress range against a",
        "  fillet weld's FAT 71 (EN 1993-1-9, slope 3) at a welded end and the tube's S-N line elsewhere, a point's",
        "  stiffness; weld.pedalling(bb, axle) is ISO 4210-6's pedalling test (the bicycle). Nominal stresses: no",
        "  joint's flexibility or hot-spot factor.",
        "",
        "Sliding joints",
        "  A rod in a slide bore, or a linear bearing on its rod, is a sliding joint: it holds force across the rod",
        "  (and, joints rigid, moment), nothing along it or about it; each bore on a rod is its own (two bosses hold",
        "  its moment as a couple). A linear bearing (no stiffness data) stays off the path: it joins the part it is",
        "  pressed in (or sits in a snug pocket of) to the rod it rides. Its force and moment are rated as an edge",
        "  load, |F| + 6|M|/L: an LM8UU against THK's 265N dynamic load; another bearing's capacity is unknown; a",
        "  printed bore by its bearing (its sigma_c x d x length / SF). Along its rods a carriage is held only by its",
        "  drive: check its weight's path with loads=\"weight\" and the belt loop with loads=<the belt>; a push or a",
        "  drive's peak along them is a free motion (mech.drives_ok sizes it). A part off the path that joins it by a",
        "  sliding joint holds it across the rod only. A press fit holds force across its rod, no moment: with",
        "  joints rigid a pressed rod end acts as a pin while a slide end takes moment; read the pinned bound there.",
        "",
        "Example: a tower on a base, pushed at its top",
        *("  " + line if line else "" for line in STRUCTURE_EXAMPLE.strip().splitlines()),
        "",
        "  holds passes: 2 parts, 1 joints, the worst member at x0.0567 of its allowable, the top moving 1.71mm in",
        "  both bounds (the tower's L/d 4.3: approximate); screw_fits: each screw at x0.0249 of its capacity, its",
        "  head's bearing governing.",
    ])
