"""The lint registry (spec §4.2, M2d §2): every lint aicad runs, with what
it measures and how to fix what it finds. `aicad help lints` prints
`lints_text()`, and the MCP server serves the same text as
`aicad://reference/lints`.

A lint is a small named check that warns (or informs) and never blocks;
`allow(code, reason, on=...)` accepts one. `aicad.kernel.lint` holds the
implementations; a meta-test holds this registry equal to them and to the
lint codes in `aicad.diagnostics.ALLOWABLE`. `origin` is `"core"` or the
kit that contributed the lint (`"kits.wood"`): a kit adds a lint by
registering its `LintInfo` here (`register`) and its implementation in the
kernel. M2d's set comes from the core.

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass

from aicad.errors import AicadError
from aicad.process import processes

__all__ = ["EVERY", "LINTS", "LintInfo", "lints_text", "processes_of", "register"]


@dataclass(frozen=True)
class LintInfo:
    """One lint: its `code`, its `level` (`"warning"` or `"info"`), the
    processes whose parts get it (None: every process; `EVERY`: each
    process's own body lint, on every process the registry has, listed:
    `processes_of`), what it `measures`, the `fix` its message suggests,
    and its `origin`."""

    code: str
    level: str
    processes: tuple[str, ...] | None
    measures: str
    fix: str
    origin: str = "core"


_FDM = ("fdm",)
EVERY = ("*",)  # a body lint of every registered process (`processes_of` lists them)


def processes_of(info: LintInfo) -> tuple[str, ...] | None:
    """The process kinds whose parts get `info`'s lint (None: every process, not a body lint); `EVERY` read as every
    kind the registry has (`aicad.process.processes()`), in its order."""
    if info.processes == EVERY:
        return tuple(processes())
    return info.processes

LINTS: dict[str, LintInfo] = {}


def register(info: LintInfo) -> LintInfo:
    """Add `info` to `LINTS`; a code already registered is refused."""
    if info.code in LINTS:
        raise AicadError(f"lint {info.code!r} is already registered (by {LINTS[info.code].origin})",
                         code="bad-diagnostic")
    LINTS[info.code] = info
    return info


for _info in (
    LintInfo(
        "thin-wall", "warning", _FDM,
        "two flat faces with opposite normals, material between them, closer than [fdm] min_wall",
        "thicken the wall to at least min_wall, or allow it on the feature that makes it",
    ),
    LintInfo(
        "potential-overhang", "warning", _FDM,
        "faces that face down more than [fdm] max_overhang from vertical along the print direction (a round "
        "top or a round underside on the plate up to max_round_top across is exempt)",
        "chamfer or cone the underside, use a teardrop or pointed top, or print the part another way up "
        "(print_direction = (0, 0, -1) on its class, or [fdm] print_direction for every part)",
    ),
    LintInfo(
        "exceeds-build-volume", "warning", _FDM,
        "the body's box, as modelled, against [fdm] build_volume, axis by axis",
        "split the part, or model it in the orientation it is printed in",
    ),
    LintInfo(
        "unused-port", "info", None,
        "a port of a non-root part that no joint, placement, datum, gap check or follows() uses, that states no load= "
        "(a loaded port faces the world by intent: a wall face) and is not a hole pattern given hardware= (its "
        "screws bought in, listed for the bill of materials)",
        "joint something to it (a part placed with .on() uses no port of its own: joint() it by this port), or "
        "remove it",
    ),
    LintInfo(
        "port-obstructed", "warning", None,
        "a face port whose face has material of its own part standing on it: a 25 x 25 grid over the face's "
        "original outline (each instance or connected piece of the face on its own outline: a pattern's dado "
        "floors one by one), each point tested 1e-3mm either side of the face; covered cells that do not count: "
        "one band along one edge of each piece, at most a third of it deep (an upright along the face's edge, "
        "which a mating part butts against); when parts are joined to the port, those their footprint (their "
        "bodies seen along the face's normal, holes filled) sits over and clears (a lid's lip inside the case, "
        "a boss in the mate's locating hole), and, when their footprints cover at least half the face's bare area, "
        "every covered cell outside them (what they sit between: a battery's cradle walls): a face mostly held by "
        "jointed parts is read only under them, so a brace beside a short shelf is not read, and the share named "
        "is of what stands under them; when nothing is "
        "joined, each island of covered cells surrounded by bare face (a lip or boss inside the outline); fires "
        "when what counts covers at least max(1mm², 1% of "
        "the outline), naming the features that stand there (not the feature round the whole face: the Box a "
        "Shell hollowed) and the share of the face they stand on; measured is the area that counted, against "
        "that threshold",
        "put the port on the face nothing stands on (often the opposite face), or move what stands there to "
        "the other side; a joined part that cuts through it is named; another part standing on the face (a rail "
        "at a loaded shelf's edge, the jars on it) is never an obstruction: it is the mating side, and "
        "no_interference checks that the two do not overlap",
    ),
    LintInfo(
        "load-on-brace", "warning", None,
        "a loaded port: the angle θ between its load and the face's inward normal; fires at 10deg < θ "
        "< 80deg (the mating part bears on a slope, a brace's diagonal) or θ > 100deg (the load pulls the "
        "mating part off the face: it hangs from the fixings, the brace above it); a face port is read by its "
        "flat faces (a curved face is not read), a datum or frame port by the part's flat faces lying in its "
        "plane, else by its frame's n as the face's outward normal; faces facing several ways warn (the load "
        "cannot press square into them all); a load is read in its part's own axes, so a part mounted upside "
        "down is not re-checked unless its assembly restates the load on a forwarding port (in the assembly's "
        "axes)",
        "carry the load on a face it presses square into, with the brace below; a part modelled upside down "
        "gives its load in its own axes; to check how a part is mounted, give the forwarding port in its "
        "assembly a load= of its own",
    ),
    LintInfo(
        "load-across-layers", "warning", _FDM,
        "a loaded port of an fdm part whose load is within 45deg of its print direction (its class's "
        "print_direction, an ancestor's or [fdm] print_direction), unless it presses toward the bed and, under "
        "90% of a grid of points on the port's face (a 9 x 9 grid over its outline, refined until at least 81 "
        "points lie on the face itself: a ring rim's too), the part's material straight down ends at its lowest "
        "level (a column in compression), every air gap on the way bridged: both ways along one horizontal axis, "
        "a ray just under the gap's ceiling meets the part's material, the same ray just "
        "over the gap's floor does too (a side standing on the floor; what hangs from the ceiling, a jaw pad or an "
        "underside sloping to the tip, holds nothing), and just over the ceiling the ray crosses no air on the way "
        "without material straight above it (the wall beside a vent slot holds the layer over it; an arched or "
        "pointed top may rise over the ray, open sky may not); material anywhere above a gap still counts as "
        "holding it, so a ledge inside a closed box or a short arm under a joined upper arm is not read; a "
        "gap open to one side is a cantilever over air, even with material below it on the bed or a lip at its "
        "mouth (a C or clamp under its arm), and material standing beyond the ceiling's end (a fin past an arm's "
        "tip) holds nothing; a datum or frame port is read by the part's faces lying in its plane",
        "print the part on its side: give its class print_direction = (0, 1, 0) (an axis across the load, in "
        "its own axes), or [fdm] print_direction for every part",
    ),
    LintInfo(
        "load-unsupported", "warning", None,
        "a loaded face port of a part in an assembly that no other part bears on (their material in a 0.01mm "
        "slab over its faces, under 1mm²): when it is not a payload (a load pressing down into a face that faces "
        "up: jars, toys, a lid sat on), it warns when the face lies inside the assembly's outer extent along "
        "its normal (measured: how far), where no floor or wall reaches it, or when it lies at the outside but "
        "its load points down on a face that does not face up (a floor or wall holds a part up, never down); a "
        "payload warns when a part meant to rest on it stands clear (measured: the gap): one jointed or placed "
        "on the port, or another part's loaded face facing it, over it, the nearest material there, and closer "
        "than the payload part's own extent along the normal (a bracket arm lowered under its shelf, not a "
        "shelf a storey down)",
        "state the load where the parts touch (a box stands on its walls' bottom edges, a cabinet hangs on its "
        "cleat's bevel), or move the port to the face that bears",
    ),
    LintInfo(
        "load-unstated", "warning", None,
        "each joint of an assembly with a hardware hole-pattern port at an end (a board on its standoffs, a part "
        "screwed on by its pattern): whether either part states a load (a loaded face port, or a datum port read "
        "by the faces in its plane) on a face that touches the other (its material in a 0.01mm slab over the "
        "face, 1mm² or more); fires when neither does: the carried part's weight goes unstated",
        "state the load where they touch: the carried part's resting face loaded into it (a board's underside "
        "load=\"up\"), or the carrier's face under it (standoff tops load=\"down\"); or accept it from the "
        "assembly on either part: self.allow(\"load-unstated\", on=self.case, reason=...)",
    ),
    LintInfo(
        "opening-too-small", "warning", None,
        "each Tool with an approach in an assembly, swept out along it by the assembly's diagonal, against "
        "every other part but its host (after cuts): an overlap over max(1e-3mm³, the boolean noise floor), "
        "and where along the approach it starts and ends (measured: its length); and a connector's plug that "
        "cuts its opening but seats deeper than its tip's insertion length from the part's outer face, so the "
        "overmold must enter the wall (measured: how far), naming the overmold size cut and the typical range; "
        "and a socket's mouth deeper behind the outer face (or a counterboring plug's overmold front) than the "
        "connector's max_recess (USB_C: 1mm, typical) or the part's min_wall where larger (measured: the recess)",
        "cut the opening with the tool (Cut(self.case, by=self.plug)), through the whole wall, and bring the "
        "mouth within about 1mm of the outside: thin the wall from inside round the socket, or counterbore the "
        "outside (Plug(connector=USB_C, counterbore=USB_C.tip_length))",
    ),
    LintInfo(
        "internal-void", "warning", None,
        "each part an assembly cuts: the shells of its body after the cuts against its own body's before them; "
        "a new inner shell is a closed void no face reaches (a Tool wholly inside its target: a screw modelled "
        "inside a solid slab), named on the cut whose removed region holds it; measured is the voids' volume",
        "make the tool reach a face (a hole cut from the outside, a screw with its clearance hole), or allow it "
        "on the cut when the void is meant (a sealed cavity): self.allow(\"internal-void\", on=self.cut, reason=...)",
    ),
):
    register(_info)

_CNC = ("cnc",)
_DRILLED = ("cnc", "turn", "gear")  # the drilled-hole and wall lints: a turned part's holes and walls too

for _info in (  # R2 spec §6: the CNC lints from features (`aicad.kits.machining.kernel.cnc_lints`, `aicad.kits.machining.cnc_rules`)
    LintInfo(
        "cnc-hole-depth", "error", _DRILLED,
        "a drilled hole's depth below its seat over its nominal diameter (a tapped hole's thread's, not its tap "
        "drill's), per Holes feature (its worst hole): a blind hole's floor down its axis, a through hole's material "
        "beside its bore (one with none beside it is said as not read); 4 to 10 x an info (Hubs' typical; aicad's "
        "choice where the research warns past 4 x: a jobber drill goes 10 x D routinely, 4 x is the end mill's "
        "figure), past 10 x a warning, past 40 x an error (Hubs' feasible); [cnc] shop = \"self\" (or a part's shop "
        "= \"self\") errs past 4 x, Hubs' recommended",
        "a shallower hole, a larger diameter, or drill it from both faces; or allow('cnc-hole-depth', on=self.holes, "
        "reason=...) (an error fails the build until allowed)",
    ),
    LintInfo(
        "cnc-small-hole", "warning", _DRILLED,
        "a bore under Hubs' recommended 2.5mm (a tapped hole's tap drill); no feasible line is published (an error "
        "under shop \"self\")",
        "a larger hole, or allow('cnc-small-hole', on=self.holes, reason=...)",
    ),
    LintInfo(
        "cnc-tap-depth", "warning", _DRILLED,
        "a blind tapped hole drilled less than 0.5·D past its thread (Hubs), the thread its hole.tapped(..., "
        "thread_length=) or else the hole's whole depth (an error under shop \"self\")",
        "drill it 0.5·D past its thread, Holes(hole.tapped(M3, thread_length=8*mm), 9.5*mm, ...), or a shorter "
        "thread; or allow('cnc-tap-depth', on=self.taps, reason=...)",
    ),
    LintInfo(
        "cnc-thread", "info", _DRILLED,
        "a tapped thread under M6 (Hubs recommends M6 or larger; M1 feasible)",
        "an M6 where the part allows it, or a thread insert",
    ),
    # from the B-rep (`aicad.kernel.cnc_brep`), the setup directions the part's six local axes
    LintInfo(
        "cnc-inside-corner", "error", _CNC,
        "a concave edge along a setup axis between two faces parallel to it (sharp: an error, no cutter leaves r = 0 "
        "and no dog-bone relieves it), or a concave cylinder along an axis spanning under half a turn (its radius "
        "under a third of its height, Hubs, or under 1.25 x the [cnc] cutter's radius: a warning); a slot's end or a "
        "bore (half a turn or more) is the pocket-depth rule's, never a corner; an edge one of whose faces is reached "
        "along its own normal is a floor edge for that setup, not a corner, when the pocket there is within 4 x (the "
        "part then needs that setup: cnc-setups counts it), and so is a fillet beside such a floor (past 4 x the "
        "pocket-depth rule reads that floor instead); Holes faces never",
        "round it (a fillet, a rounded sketch corner), or where the cavity is too narrow for that radius round its end "
        "fully (a slot's end, Sketch.slot), or relieve it with a dog-bone; or allow('cnc-inside-corner', on=..., "
        "reason=...)",
    ),
    LintInfo(
        "cnc-pocket-depth", "warning", _CNC,
        "a floor facing a setup axis below the part's top, some of it reached along it: its depth over its pocket's "
        "narrowest width, read halfway between the floor and the next level up, the least of the double-normal "
        "chords across its walls, a concave cylinder's own diameter (a dog-bone, a slot's end) and the largest "
        "inscribed circle; the depth to the cavity's rim (the top of its own walls, those the floor reaches through its "
        "concave edges, and on through a step above narrower than a Ø16 holder centred over it, to what stops the "
        "holder: aicad's choice), never the part's top; a floor that is also a wall along another axis reaching it "
        "(a side-open slot's blind end) is read along the better one, each failing axis named (a run through the part "
        "counts only within 4 x its width); a round bottom's lowest line is its floor; an open cavity with "
        "no two walls facing is a step, not a pocket; a cut through the part is not read (a limitation: from both "
        "faces its reach halves, which can still be past 4 x); past 4 x (Hubs)",
        "a shallower pocket, or wider where it is narrowest; or allow('cnc-pocket-depth', on=..., reason=...)",
    ),
    LintInfo(
        "cnc-thin-wall", "error", _DRILLED,
        "the double-normal chords through material between faces, a tapped hole grown to its thread's major diameter; "
        "metal warns under 0.8mm and errs under 0.5mm, plastic (wood and MDF too, assumed) 1.5 and 1.0mm (Hubs)",
        "move the features apart or thicken what is between; or allow('cnc-thin-wall', on=..., reason=...)",
    ),
    LintInfo(
        "cnc-undercut", "error", _CNC,
        "a face no setup axis reaches: rays from it along each axis it does not face away from meet the part "
        "(Regli et al., DFMXpress); a slot open at both ends reads as reached along it",
        "open it to an axis, or allow('cnc-undercut', on=..., reason=...) naming the special cutter (a T-slot or "
        "dovetail cutter)",
    ),
    LintInfo(
        "cnc-setups", "info", _CNC,
        "the fewest setup axes that reach every reached face (an exact set cover of the six), and one of the axes "
        "each floor edge read as another setup's needs (the blind end of a side-open slot), past two (a design "
        "choice), naming what needs each setup: the features whose faces (or floor edges) it alone of them reaches",
        "move or open a face to an axis already used",
    ),
    LintInfo(
        "cnc-stock", "info", _CNC,
        "a metal part's box against Gleich C250's cast-plate grid (5 to 80mm; a block past it) and Hubs' 3mm "
        "blank allowance, its mass against its blank's",
        "a thickness on the grid saves facing",
    ),
    LintInfo(
        "cnc-acute-edge", "info", _CNC,
        "an edge whose material angle is under 45deg (a knife edge: a design choice), from its two faces' normals",
        "move the features apart, or break the edge",
    ),
):
    register(_info)

_CAST = ("cast",)

for _info in (  # the casting lints (`aicad.kits.cast.kernel.cast_lints`, `aicad.kits.cast.cast_rules`): the faces cast, not machined
    LintInfo(
        "cast-draft", "warning", _CAST,
        "a cast plane within [cast] draft (1deg, Engineers Edge's least) of the part's pull direction, or a cast "
        "cylinder or cone on an axis along it with less draft; faces machined() marks and Holes are not cast",
        "Draft(faces, 1*deg, neutral=...) on the faces the mould forms, or self.machined(...) on those machined after",
    ),
    LintInfo(
        "cast-undercut", "warning", _CAST,
        "a cast face a two-part mould drawn along the pull direction cannot form: rays from its samples, up the pull "
        "for a face facing up it, down for one facing down, either way for an upright one, meet the part (aicad's "
        "reading: no parting surface is modelled)",
        "open it to the pull direction, machine it, or allow('cast-undercut', on=..., reason=...) naming the core",
    ),
    LintInfo(
        "cast-thin-wall", "warning", _CAST,
        "a cast wall under [cast] min_wall (4mm; grey iron 3 to 6mm, Bowmanville Foundry), read by rays from each "
        "cast face into the material to the cast face facing back that they leave by (drafted walls too)",
        "thicken the wall, or allow('cast-thin-wall', on=..., reason=...) with the foundry's figure",
    ),
    LintInfo(
        "cast-inside-corner", "warning", _CAST,
        "a concave edge between two cast faces (sharp), or a concave fillet between them under half a turn whose "
        "radius is under [cast] fillet (3mm, aicad's choice: the sources ask for fillets proportional to the wall)",
        "Fillet(r, edges_between=(a, b)), or allow('cast-inside-corner', on=..., reason=...)",
    ),
    LintInfo(
        "cast-hole-tilt", "warning", _CAST,
        "a Holes feature on a cast part drilled a little off the part's axes (over 0.01deg, under 10deg): drilled "
        "through a drafted face, it takes the face's normal, the draft's angle off square",
        "drill it through a Datum.frame(at=..., normal=\"+x\") square to the axis, or allow('cast-hole-tilt', on=..., "
        "reason=...) where the tilt is meant",
    ),
):
    register(_info)

_MOULD = ("mould",)

for _info in (  # the moulding lints (`aicad.kits.mould.kernel.mould_lints`, `aicad.kits.mould.mould_rules`): each face against its piece
    LintInfo(
        "mould-draft", "warning", _MOULD,
        "a moulded face with less than [mould] draft (0.5deg, Protolabs' least for rubber) to the piece of the part's "
        "mould that draws it (a two-plate half, a tire's tread segment or side plate, a slide, a lifter: aicad.kits.mould.mould); "
        "faces cored() names, machined() faces and Holes (mould-core-pin's) are not read",
        "draft the face toward the piece's way out, or self.cored(...) on the faces a core forms",
    ),
    LintInfo(
        "mould-undercut", "warning", _MOULD,
        "a moulded face no piece of the part's mould can draw: at a sample it leans back from its piece's way out, "
        "or a ray from it along that way meets the part (with a parting surface, a face's half is the side of it it "
        "lies on); or a core pin across the pull that no mould_slide() draws",
        "open it to the piece's way out, self.mould_slide(..., toward=...) or self.mould_lifter(..., toward=...) on the faces a "
        "side action or lifter forms, self.cored(..., core=...) on a core's, or allow('mould-undercut', on=..., "
        "reason=...) naming the elastomer's give",
    ),
    LintInfo(
        "mould-thin-wall", "warning", _MOULD,
        "rays from each moulded face into the material, under [mould] min_wall (1mm, aicad's choice for rubber; "
        "Protolabs: 0.254mm in liquid silicone beside thicker sections)",
        "thicken the wall, or allow('mould-thin-wall', on=..., reason=...) with the moulder's figure",
    ),
    LintInfo(
        "mould-inside-corner", "warning", _MOULD,
        "a concave edge between two moulded faces (sharp), or a concave fillet between them under half a turn whose "
        "radius is under [mould] fillet (0.5mm, aicad's choice: Protolabs asks for fillets about the wall)",
        "round it (Fillet, or a fillet in the sketch), or allow('mould-inside-corner', on=..., reason=...)",
    ),
    LintInfo(
        "mould-boss-sink", "info", _MOULD,
        "each hole.pilot given wall= (a thread-forming screw's boss): the thinnest wall round its pilot against 60% "
        "of that nominal wall, over which the boss may sink the face behind it (typical; hardware spec §5)",
        "core the boss round the screw, thin it toward EJOT's least, stand it off the wall on ribs, or "
        "allow('mould-boss-sink', on=..., reason=...) where the face is hidden",
    ),
    LintInfo(
        "mould-core-pin", "warning", _MOULD,
        "a hole a core pin forms (a Holes hole not machined(), or another bore of a two-plate moulding) deeper than "
        "Envalior's figure (blind 3 x its diameter, 2 x under 5mm; through twice that), or a Holes hole's straight pin "
        "under [mould] draft",
        "shorten it or core it from both sides, draft it (an Extrude cut with taper=), self.machined(...) on a hole "
        "drilled after moulding, or allow('mould-core-pin', on=..., reason=...)",
    ),
    LintInfo(
        "mould-sink", "warning", _MOULD,
        "a rib or boss standing on a wall that runs on past it, thicker than [mould] sink (0.6, Fabcon) times the "
        "wall: the face opposite sinks; a boss whose pilot stops short of its root reads its whole width",
        "thin it to 0.6 x the wall (core a boss out round its screw), or allow('mould-sink', on=..., reason=...) where "
        "the face opposite is hidden",
    ),
    LintInfo(
        "mould-rib", "warning", _MOULD,
        "a Rib taller than 3 x the wall it stands on (hard to fill and to eject) or thinner than 0.4 x it (its tip may "
        "not fill), Fabcon's figures",
        "make it 0.5 to 0.6 x the wall thick and at most 3 x the wall tall, or allow('mould-rib', on=..., reason=...)",
    ),
):
    register(_info)

_TURN = ("turn", "gear")  # a gear's blank is turned

for _info in (  # the turning lints (`aicad.kits.machining.kernel.turn_lints`, `aicad.kits.machining.turn_rules`)
    LintInfo(
        "turn-stock", "info", _TURN,
        "the round bar a turned part is cut from: its diameter about its turn axis and its length, the next bar a "
        "stockist carries 2mm over the diameter, 5mm over the length, and the part's mass against its blank's",
        "turn it smaller to fit a smaller bar, or allow('turn-stock', reason=...) naming the stock",
    ),
    LintInfo(
        "turn-off-axis", "info", _TURN,
        "the faces a lathe does not turn about the part's turn axis: a plane not square to it, a cylinder, cone, sphere "
        "or torus off it, any other surface but a modelled Thread's (a cross hole, a flat, a keyway)",
        "allow('turn-off-axis', on=..., reason=...) naming the second setup (a drill press, a mill, live tooling)",
    ),
):
    register(_info)

_GEAR = ("gear",)

for _info in (  # the gear-cutting lints (`aicad.kits.machining.kernel.gear_lints`, `aicad.kits.machining.gear_rules`)
    LintInfo(
        "gear-runout", "error", _GEAR,
        "a shoulder wider than a toothed band's root closer along the axis to the teeth's end than the cutter needs: "
        "a hob's run-out, sqrt(h (D - h)) / cos(helix) for teeth h deep and a hob of outside diameter D (by module, "
        "typical, or the class's hob_d), or a shaper's over-travel (2.5mm + 0.5 module) into a relief groove",
        "move the shoulder off, turn it below the root there, shape the teeth (gear_method = \"shape\") over a relief "
        "groove, or allow('gear-runout', on=..., reason=...) naming how the teeth are cut",
    ),
    LintInfo(
        "gear-keyway", "warning", _GEAR,
        "a hub keyway (faces neither turned nor teeth that meet a bore on the axis) that does not run the bore's whole "
        "length or is not parallel to the axis: a broach can't cut it",
        "run it through the bore along the axis, slot it, or allow('gear-keyway', on=..., reason=...) naming how",
    ),
    LintInfo(
        "gear-teeth", "info", _GEAR,
        "each toothed band read off the body (faces a lathe does not turn, all round the axis on one stretch and "
        "ring): its method (gear_method, hob by default), module, teeth and helix (from the part's GearSpec where "
        "it has one), face width, root and tip, and the room its cutter needs past each end",
        "nothing: it says how the teeth are cut; a gear part with no teeth found is a turned part (process = "
        "\"turn\")",
    ),
):
    register(_info)

register(LintInfo(  # the winding lint (`aicad.kits.composite.kernel.wound_lints`)
    "wound-cut", "warning", ("wound",),
    "the faces of a filament-wound part that are not surfaces of revolution about its winding axis (its turn_axis, "
    "+z by default): a hole, a slot or a flat cut through the plies severs their fibres",
    "wind the opening in (a boss or an insert the fibres turn round), or allow('wound-cut', on=..., reason=...) "
    "naming why the cut fibres are carried (a doubler, a bonded patch)",
))

register(LintInfo(  # the tube lint (`aicad.kits.weld.kernel.tube_lints`, `aicad.kits.weld.tube_rules`)
    "tube-stock", "info", ("tube",),
    "the round tube a tube part is cut from: its OD and wall against the 4130 sizes a stockist lists (inch ODs in "
    "eighths, walls .028 to .120in), its cut length (the longest generator plus 3mm), each end square or coped, and "
    "its mass",
    "a listed OD and wall (or a butted set's profile), or allow('tube-stock', reason=...) naming the stock (a "
    "bought shell)",
))
register(LintInfo(  # the tube's bends on a rotary-draw bender (`aicad.kits.weld.kernel.tube_lints`, `aicad.kits.weld.tube_rules`)
    "tube-bend", "warning", ("tube",),
    "each bend of a bent tube: its D of bend (centreline radius over OD) against a shop's standard rotary-draw die "
    "(1.5 D; 3/4 D the tightest with special tooling), its wall factor (OD over wall) and the mandrel and wiper the "
    "two want (Tingley's chart, a rule of thumb), and its springback (a fully plastic section's elastic recovery: "
    "the overbend and the die to set); info unless too tight",
    "a larger bend=, or allow('tube-bend', reason=...) naming the bender and die that make it",
))

for _info in (  # the timber lints (`aicad.kits.framing.kernel.timber_lints`, the timber card, `aicad.kits.framing.framing_rules`)
    LintInfo(
        "timber-stock", "info", ("timber",),
        "the stock a timber member is sawn from: its section and grade (the timber card's spec), its cut length (its "
        "longest edge), each end square, angled or notched, and its mass",
        "nothing: it is the cut list's line; a member that is not a framing.Member names no stock",
    ),
    LintInfo(
        "timber-length", "warning", ("timber",),
        "a timber member longer than the longest length its stock is sold in (the timber card's stock lengths, less "
        "the cut list's end trim)",
        "split the member and splice it over a support, or allow('timber-length', reason=...) naming the longer stock",
    ),
):
    register(_info)

for _info in (  # the board lints (`aicad.kits.framing.kernel.board_lints`, `aicad.kits.framing.board_rules`, the timber card's sheets)
    LintInfo(
        "board-stock", "info", ("board",),
        "the sheet a board part is cut from: its product (the timber card's plywood or OSB, else its material), its "
        "thickness, its cut size (length along its grain by width), its cut-outs (a raked or shaped outline, "
        "openings) and its mass",
        "nothing: it is the sheet cut list's line (boards.md)",
    ),
    LintInfo(
        "board-size", "warning", ("board",),
        "a board part bigger than every sheet sold ([board] sheets, else its product's), turned across the sheet "
        "only where its grain lets it",
        "split it into pieces that meet over a member, or allow('board-size', reason=...) naming the larger sheet",
    ),
):
    register(_info)

_SHEET = ("sheet",)

for _info in (  # the sheet-metal lints (`aicad.kits.sheet.kernel.sheet_lints`, `aicad.kits.sheet.sheet_rules`): read off the flat pattern
    LintInfo(
        "sheet-unfold", "warning", _SHEET,
        "the part's flat pattern (aicad.kits.sheet.kernel.unfold): a body that does not unfold (a face neither a plane nor a "
        "bend on the walked side, two thicknesses, two bends with no flat between), or a flat that overlaps itself "
        "(two flanges laid onto one another)",
        "model the part as one sheet (an Extrude as thick as the sheet, Flange, Holes, cuts), inset a clashing flange "
        "(ends=) or make it a separate part",
    ),
    LintInfo(
        "sheet-size", "warning", _SHEET,
        "the flat pattern against [sheet] sheet_size (1250 x 2500mm) either way round, and each bend's length against "
        "[sheet] brake_length (1250mm)",
        "split the part, or set the shop's sheet and brake in [sheet]",
    ),
    LintInfo(
        "sheet-bend-radius", "warning", _SHEET,
        "each bend's inside radius against the material's least (aicad.kits.sheet.sheet_rules.MIN_RADIUS, in thicknesses: steel "
        "1t, aluminium 6061 2.5t; typical)",
        "a larger radius= on the Flange, or allow('sheet-bend-radius', on=..., reason=...) with the shop's tooling",
    ),
    LintInfo(
        "sheet-flange-length", "warning", _SHEET,
        "a Flange bent up to 90deg standing less than 4t from the outside of the sheet it bends from (a V-die of 8t; "
        "typical)",
        "a longer flange, or allow('sheet-flange-length', on=..., reason=...) with the shop's die",
    ),
    LintInfo(
        "sheet-hole-bend", "warning", _SHEET,
        "each hole or cut of the flat against each bend's zone: nearer than 2.5t + r it stretches as the sheet bends "
        "(typical)",
        "move it away from the bend, cut it across the bend as a relief, or allow('sheet-hole-bend', on=..., "
        "reason=...)",
    ),
    LintInfo(
        "sheet-hole-edge", "warning", _SHEET,
        "each hole or cut of the flat against the blank's edge (2t) and its own width (at least t, the least a "
        "punch makes; typical)",
        "move it in from the edge, widen it, or allow('sheet-hole-edge', on=..., reason=...) where it is lasered",
    ),
    LintInfo(
        "sheet-clinch", "warning", _SHEET,
        "each hole.clinch (a PEM self-clinching nut's or standoff's hole) of the flat: the sheet against the part's "
        "least thickness, the hole's centre against its least distance to the blank's edge and to each bend's zone "
        "(PennEngineering's tables; typical where none was read), and a stainless sheet (it wants the SP hardware)",
        "thicker sheet, a part for thinner sheet (TSO for SO), the hole moved in, or "
        "allow('sheet-clinch', on=..., reason=...) with the maker's figure",
    ),
    LintInfo(
        "sheet-bend-relief", "warning", _SHEET,
        "a Flange inset from an end of its edge (ends=) with no bend relief there (relief=: at least t wide, r + t "
        "deep; typical)",
        "relief= on the Flange, or allow('sheet-bend-relief', on=..., reason=...)",
    ),
    LintInfo(
        "sheet-louvre", "warning", _SHEET,
        "each louvre: its height against 5t, its distance from the blank's edge against 3t and from each bend's zone "
        "against 3t + r (typical)",
        "a lower or smaller louvre, moved in, or allow('sheet-louvre', on=..., reason=...)",
    ),
    LintInfo(
        "sheet-corner", "warning", _SHEET,
        "a Corner's gap between its two legs: under 0.1mm the second leg binds on the first as it is bent, over the "
        "thickness the corner is open (typical)",
        "gap= from 0.1mm to the thickness, or allow('sheet-corner', on=..., reason=...) for a corner welded shut",
    ),
    LintInfo(
        "sheet-hem", "warning", _SHEET,
        "a Hem's leg against 4t, and an open hem's gap against the thickness (typical)",
        "a longer leg, gap=0 (closed) or gap= the thickness, or allow('sheet-hem', on=..., reason=...)",
    ),
    LintInfo(
        "sheet-form", "warning", _SHEET,
        "each emboss's height (3t) and its distance from the blank's edge (3t) and a bend (3t + r), and each extruded "
        "hole's flanging ratio, its pre-pierced hole over its collar's mean diameter, against 0.65 (typical)",
        "a lower or smaller form, moved in, or allow('sheet-form', on=..., reason=...) with the shop's tool",
    ),
    LintInfo(
        "sheet-bend-order", "warning", _SHEET,
        "the bend order on a press brake (aicad.kits.sheet.kernel.bend_order): no order makes every bend with [sheet] tooling's "
        "punches (a straight punch and a gooseneck; typical sizes), each bend air bent with the part laid out in 3D "
        "from its flat, its legs against the punch, the ram, the die and the bed",
        "bend a leg the other way, shorten or move the leg in the way, add a punch to [sheet] tooling, make the part "
        "two parts, or allow('sheet-bend-order', on=..., reason=...) with the shop's tooling",
    ),
    LintInfo(
        "sheet-brake-force", "warning", _SHEET,
        "each bend's air-bending force (1.33 Rm L t² / V; typical) against [sheet] brake_force (400kN)",
        "split the bend, or set the shop's brake in [sheet] brake_force",
    ),
    LintInfo(
        "sheet-blank", "info", _SHEET,
        "the flat pattern: its size and area, how many a stock sheet holds (a plain grid), its bends up and down, "
        "its forms, a perforation's open area, the bend order found (its hits, the punches, the largest force), and "
        "the part's mass against its blank's",
        "nothing to fix: what the shop is sent (aicad export --format fab writes the flat as sheet/<part>.dxf)",
    ),
):
    register(_info)

_WOOD = ("wood",)

for _info in (  # the solid-wood lints (`aicad.kits.wood.kernel.wood_lints`, `aicad.kits.wood.wood_rules`)
    LintInfo(
        "wood-stock", "info", _WOOD,
        "the rough stock a wood part is dressed from: its finished thickness, width and length (the length along its "
        "grain), the thinnest hardwood quarter (4/4 to 16/4, NHLA) that dresses to its thickness, the boards it is "
        "glued up from, its board feet, and its seasonal movement across its width ([wood] rh, made)",
        "nothing to fix: what the shop buys (aicad export --format fab writes the cut list as wood.md)",
    ),
    LintInfo(
        "wood-blank", "warning", _WOOD,
        "a wood part no stock gives as one board: thicker than 16/4 dresses to (95mm), or wider than 200mm (a board "
        "that wide is scarce and cups) with boards = 1",
        "glue it up: set boards = n on the part (a top of n boards edge-glued), laminate a thick leg, or allow("
        "'wood-blank', reason=...) naming the stock",
    ),
    LintInfo(
        "wood-mixed", "info", _WOOD,
        "a glue-up whose boards are sawn differently (sawn = a tuple, one per board): each board's sawing and width, "
        "its width's movement (the sum of its boards'), and the step at each glue line over the year between "
        "neighbours whose thicknesses move differently",
        "nothing to fix: plane or sand the top flush after a season, or match the boards' sawings",
    ),
    LintInfo(
        "wood-grain", "warning", _WOOD,
        "a wood part whose declared grain runs across its length (its longest extent 3 times or more its extent "
        "along the grain): short grain, it snaps along the grain",
        "turn its grain along its length (grain = \"x\" for a part long in x), or allow('wood-grain', reason=...) "
        "where it is meant (a plug, a button whose tongue the grain runs through)",
    ),
    LintInfo(
        "wood-cup", "warning", _WOOD,
        "a flatsawn wood part whose boards (each width / boards wide) cup more than 1mm over the [wood] year "
        "(aicad.kits.wood.wood_rules.cup, a typical model: the bark face moves tangentially, the pith face partly radially; "
        "the cup goes as width^2 / thickness), and no wood.movement_ok check names it as its board (nothing holds it "
        "flat)",
        "glue it up from narrower boards (boards = n), saw it quarter or rift (sawn = \"quarter\"), or hold it flat "
        "(breadboard ends, buttons, battens) and check it with wood.movement_ok(part, held_by=[...])",
    ),
):
    register(_info)

_CUT = ("cut",)

for _info in (  # the profile-cutting lints (`aicad.kits.cut.kernel.cut_lints`, `aicad.kits.cut.cut_rules`): read off the plate's profile
    LintInfo(
        "cut-profile", "error", _CUT,
        "a cut part's faces against its plate (its largest face's plane and the face opposite): every face one of the "
        "two plate faces, or a wall square to them through the whole thickness; a pocket's floor, a step, a "
        "chamfer, a counterbore or a tilted wall can't be cut as a profile, nor a part that bends",
        "make it a profile (Extrude a sketch through the plate, cut holes through), machine it after (allow("
        "'cut-profile', on=..., reason=...) naming the second operation), or make it process = \"cnc\" or \"sheet\"",
    ),
    LintInfo(
        "cut-small-hole", "warning", _CUT,
        "each hole of a cut part's profile across its narrowest (a circle's diameter, a slot's width) against the "
        "least the [cut] method cuts round: a laser about the plate's thickness, a waterjet about 1mm, a plasma about "
        "1.5 times the thickness, and never under the kerf (typical)",
        "open the hole up, or drill it after cutting: allow('cut-small-hole', on=..., reason=...)",
    ),
    LintInfo(
        "cut-thickness", "warning", _CUT,
        "a cut part's plate thickness against the thickest the [cut] method cuts in its material (a fibre laser: mild "
        "steel 20mm, stainless 15mm, aluminium 12mm; a plasma: steel 25mm; a waterjet: 150mm; typical; [cut] "
        "thickest sets the shop's own)",
        "use thinner plate, another method ([cut] method = \"waterjet\" or \"plasma\"), or machine it (process = "
        "\"cnc\")",
    ),
    LintInfo(
        "cut-stock", "info", _CUT,
        "the plate a cut part is cut from: its material and thickness, the method and its kerf, the profile's blank "
        "size, its cut length (every outline and hole round) and its pierces (one per outline and hole), and its mass",
        "nothing: it is the cut list's line (cut.md)",
    ),
):
    register(_info)

_SEWN = ("sewn",)

for _info in (  # the sewn lints (`aicad.kits.sewn.kernel.sewn_lints`, `aicad.kits.sewn`): read off the panel's cut pattern
    LintInfo(
        "sewn-stock", "info", _SEWN,
        "the fabric a sewn panel is cut from: its material, thickness and weight per area, the roll's width ([sewn] "
        "roll_width), the panel's finished and cut size (each end's hem or sleeve and the side hems added), its cut "
        "area, its sleeves and the cut piece's mass; a sewn part not made by sewn.panel has no pattern to read",
        "nothing: it is the cutting list's line (sewn.md)",
    ),
    LintInfo(
        "sewn-width", "warning", _SEWN,
        "a sewn panel's cut piece against the roll it is cut from: its narrower side wider than the roll ([sewn] "
        "roll_width, 60in by default) can't be cut in one piece",
        "narrow the panel, buy a wider roll ([sewn] roll_width), or make it of two panels seamed together",
    ),
):
    register(_info)

register(LintInfo(
    "hole-edge", "warning", EVERY,  # every process
    "per Holes feature (its worst hole), each stage of each hole as cut (its bore's outline, a seat's widest circle), "
    "on 16 radial rays at a quarter and three quarters of the stage's depth: the material from the hole's side to "
    "where the ray leaves the body; under 0.1mm (a ray meeting no wall at the side: the hole opens through the edge) "
    "it breaks out, a warning on every process (a bought-in part's model too); and an info where a made part's "
    "(any process but none) clearance or tapped hole has its centre under 1.2·d from the edge (EN 1993-1-8 Table "
    "3.3's least edge distance, for steel plate: a pointer, not a rule); nut traps, belt clamps and panel cut-outs "
    "are not read. On a cnc, cast, fdm or sls part, a round hole through a plate that no Holes feature lists (cut "
    "by a Tool or Extrude(cut=True): a pivot tab's, a dropout's; flat and square to its axis at both mouths, at "
    "most 2·d thick) is an info where its centre lies under 1.2·d0 (its own diameter) from the plate's outline, the "
    "least distance round it at mid-depth (mech.stands_ok reads a pin's tab along its force)",
    "move the hole in from the edge (a pattern placed for another outline?), or widen the part there; or "
    "allow('hole-edge', on=self.holes, reason=...) (a split bore's half, a channel open to the side; a cut "
    "hole's: on= the Cut)"))

register(LintInfo(
    "parts-overlap", "warning", None,
    "every pair of bodies in the tree, made or bought, as placed: those whose boxes overlap by more than 0.01mm on "
    "every axis (touching is fine), by boolean common, over 0.001mm³; a Tool, a cable (cables_ok's clear), a belt "
    "against its wraps and clamps' parts, two toothed parts (their mesh is mech.meshes_ok' and turns'), a part jointed "
    "at a port its part lists in seats_inside (a spindle's collet nut), and a pair a declared no_interference or "
    "threads_mate measures are left out",
    "move one part clear of the other (a placement measured from the wrong face?); where they meet by design, check "
    "them: no_interference(a, b, allow=...) (a modelled press fit) or threads_mate, which take the pair over; or "
    "allow('parts-overlap', on=self.x, reason=...) in the assembly holding them"))

register(LintInfo(
    "rail-datum", "info", ("cnc",),
    "a cnc part's face an aicad.parts Rail stands on: skim it flat to 0.05mm per 200mm (Hiwin MG, Z0/ZF; halved for "
    "Z1 or two rails on one face)",
    "call the face a datum on the drawing and skim it after roughing"))

register(LintInfo(
    "load-path", "info", None,
    "a FlangeNut (aicad.parts) jointed by its flange port whose flange face looks down (its n within 45deg of the "
    "assembly's -z): the part it carries hangs from the nut's screws in tension",
    "put the flange under the carriage so the load bears on it: turn the nut over, its body up through the carriage",
    origin="kits.mech"))

def lints_text() -> str:
    """The registry as text (`aicad help lints`, `aicad://reference/lints`):
    per lint `code  level  processes`, then `measures: ...` and `fix:
    ...`, indented; no trailing newline."""
    lines = ["aicad lints: each warns (info for unused-port and load-path, and hole-edge's edge distance) and never blocks, but a CNC lint's error "
             "(R2), which fails the build like a failed check until allowed; accept one with "
             "self.allow(code, reason=..., on=feature, instance, face or port), in the build() of the part that "
             "owns what it names (an assembly may name a direct child: on=self.shelf, the whole child); a "
             "diagnostic's measured is the figure its decision used, and expected the limit it was held to",
             "Processes: fdm parts get the printing lints; cnc parts the CNC lints (Hubs' recommended line warns, "
             "its feasible line errs; [cnc] shop = \"self\", or a part's shop = \"self\", makes the recommended "
             "line the error line); cast parts the casting lints on the faces they cast (not machined() nor drilled); mould parts the moulding lints, each face against the piece of its mould that draws it (not cored() nor drilled); sls and none parts get only the lints for every process; min_wall() and "
             "max_overhang() with no argument read [fdm] min_wall and max_overhang whatever the process, so for an "
             "sls part give the service's minimum wall: min_wall(t) in checks()", ""]
    for info in LINTS.values():
        kinds = processes_of(info)
        processes = ", ".join(kinds) if kinds else "every process"
        origin = "" if info.origin == "core" else f"  ({info.origin})"
        lines += [f"{info.code}  {info.level}  {processes}{origin}", f"  measures: {info.measures}",
                  f"  fix: {info.fix}"]
    return "\n".join(lines)
