"""The lint registry (spec §4.2, M2d §2): every lint aicad runs, with what
it measures and how to fix what it finds. `aicad help lints` prints
`lints_text()`, and the MCP server serves the same text as
`aicad://reference/lints`.

A lint is a small named check that warns (or informs) and never blocks;
`allow(code, reason, on=...)` accepts one. `aicad.kernel.lint` holds the
core's implementations, a process's kit its own; a meta-test holds this
registry equal to them and to the lint codes in `aicad.diagnostics.allowable()`.
The core's lints are declared here (`CORE`); a process's lints are its
kit's, declared on its `aicad.process.Process(lint_infos=...)` and merged in
by the kit's section (`aicad.kit.process_section`), their `origin` the kit's module
(`"kits.machining"`, where the core's is `"core"`). Read the registry, the
core's lints then each kit's in the kits' order, through `lints()`.

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass

from aicad.errors import AicadError
from aicad.kit import every_kit, ready
from aicad.core.named import Names
from aicad.process import processes

__all__ = ["CORE", "LintInfo", "lints", "lints_text", "processes_of"]


@dataclass(frozen=True)
class LintInfo:
    """One lint: its `code`, its `level` (`"warning"` or `"info"`), the
    processes whose parts get it (None: every process; a body lint's are
    the processes whose `lints` list it, read off the registry:
    `processes_of`; with `flag`, the name of a `aicad.process.Process`
    flag, the processes that set it: `load-across-layers`' `"extruded"`;
    `()` for one of these that no registered process may list: the
    printing lints with no fdm kit loaded get no process, not every one),
    what it `measures`, the `fix` its message suggests,
    and its `origin` (`"core"`, or the kit's module that brings it, set
    when the kit registers). `either`: its finding flags features that
    meet (a corner between two), so a scoped `allow(code, on=)` on any one
    of them covers it (`aicad.allows.covered`: the one allowed is the one
    left as it is); else `on` must hold every flag."""

    code: str
    level: str
    processes: tuple[str, ...] | None
    measures: str
    fix: str
    origin: str = "core"
    either: bool = False
    flag: str | None = None


def processes_of(info: LintInfo) -> tuple[str, ...] | None:
    """The process kinds whose parts get `info`'s lint: a body lint's, every process whose `lints` list it, in the
    registry's order (`hole-edge`'s: every process); a flagged lint's, every process that sets its `flag`
    (`load-across-layers`: the extruded ones), `()` where none does (its info's `processes`, `()`); any other lint's as
    its info states (None: every process)."""
    kinds = tuple(kind for kind, p in processes().items()
                  if info.code in p.lints or (info.flag is not None and getattr(p, info.flag)))
    return kinds or info.processes


CORE: dict[str, LintInfo] = {}  # the core's own lints, in the order declared
LINTS: dict[str, LintInfo] = Names("code")  # every lint: the core's, then each kit's (`aicad.kit.process_section` keeps it); `lints()`


def lints() -> dict:
    """code -> its `LintInfo`: the core's, then every loaded kit's processes'; one read by a code it lacks loads the kit that has it."""
    ready()
    return LINTS


def _core(info: LintInfo) -> None:
    """Declare one of the core's lints; a code declared twice is refused."""
    if info.code in CORE:
        raise AicadError(f"lint {info.code!r} is already declared", code="bad-diagnostic")
    CORE[info.code] = info
    LINTS[info.code] = info


for _info in (
    LintInfo(
        "thin-wall", "warning", (),  # the body lints of the processes that list them (`processes_of`): FDM's
        "two faces facing away from each other (outward normals within 30deg of opposite), material between them, closer "
        "than [fdm] min_wall (a resin part's [sla] min_wall): opposite flat faces, a pin, a tube's wall, a hole's sliver to an edge, a knife edge (0mm where two faces meet under 30deg)",
        "thicken the wall to at least min_wall, or allow it on the feature that makes it",
    ),
    LintInfo(
        "potential-overhang", "warning", (),
        "faces that face down more than [fdm] max_overhang from vertical along the print direction (a round "
        "top or a round underside on the plate up to max_round_top across is exempt)",
        "chamfer or cone the underside, use a teardrop or pointed top, or print the part another way up "
        "(print_direction = (0, 0, -1) on its class, or [fdm] print_direction for every part)",
    ),
    LintInfo(
        "exceeds-build-volume", "warning", (),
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
        "load-across-layers", "warning", (),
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
        flag="extruded",  # every process whose parts are extruded prints (`processes_of`): FDM's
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
    _core(_info)


_core(LintInfo(
    "hole-edge", "warning", None,  # a body lint of every process (`processes_of`)
    "per hole (a pattern's instance), each stage of each hole as cut (its bore's outline, a seat's widest circle), "
    "on 16 radial rays at a quarter and three quarters of the stage's depth: the material from the hole's side to "
    "where the ray leaves the body; under 0.1mm (a ray meeting no wall at the side: the hole opens through the edge) "
    "it breaks out, a warning on every process (a bought-in part's model too); and an info where a made part's "
    "(any process but none) clearance or tapped hole has its centre under 1.2·d from the edge (EN 1993-1-8 Table "
    "3.3's least edge distance, for steel plate: a pointer, not a rule); nut traps, belt clamps and panel cut-outs "
    "are not read. On a cnc, cast, fdm or sls part, a round hole through a plate that no Holes feature lists (cut "
    "by a Tool or Extrude(cut=True): a pivot tab's, a dropout's; flat and square to its axis at both mouths, at "
    "most 2·d thick) is an info where its centre lies under 1.2·d0 (its own diameter) from the plate's outline, the "
    "least distance round it at mid-depth (mech.stands_ok reads a pin's tab along its force). A finding flags the "
    "holes that fail and, a break-out, where it breaks out (the feature whose face the hole's side cuts through: a "
    "gallery, a pocket, the outline), one finding per hole and place; a drilling started in air or on a curved face "
    "is read from where it lies wholly in material",
    "move the hole in from the edge (a pattern placed for another outline?), or widen the part there; or "
    "allow('hole-edge', on=self.holes, reason=...) (a split bore's half, a channel open to the side; one hole: "
    "on=self.holes[3]; only where it opens into a gallery: on=self.holes, with_=self.gallery; a cut hole's: on= "
    "the Cut)"))

_core(LintInfo(
    "parts-overlap", "warning", None,
    "every pair of bodies in the tree, made or bought, as placed: those whose boxes overlap by more than 0.01mm on "
    "every axis (touching is fine), by boolean common, over 0.001mm³; a related pair (relate(), a joint's kind=, a "
    "screw found in its tapped hole, a threads_mate) less what its kind explains: a thread's cylinder over its "
    "engagement and its tap drill, a press fit's band about each shared round, all of a seal's or a kit kind's (a "
    "drawbore peg, a wedge, a cutter in its collet), the leftover named with the relation and the features that run "
    "past it; a Tool, a cable (cables_ok's clear), a belt against its wraps and clamps' parts, two toothed parts "
    "(their mesh is mech.meshes_ok' and turns'), and a pair a declared no_interference measures are left out",
    "move one part clear of the other (a placement measured from the wrong face?); where they meet by design, relate "
    "them: relate(a, b, \"press\", fit=\"H7/p6\") (a modelled press fit), a screw in its tapped hole of its own "
    "thread, or no_interference(a, b, allow=...), which takes the pair over; or allow('parts-overlap', on=self.x, "
    "with_=self.y, reason=...) in the assembly holding them (that pair only: a plug in its host; on=self.x alone "
    "accepts every overlap of x)"))


_core(LintInfo(
    "thread-engagement", "warning", None,
    "every thread relation of the build, declared or found (a screw, a plug, a spark plug, a stud's end, any part "
    "with a thread, coaxial in a tapped hole or a nut of its thread): in a tapped hole the engaged length at least "
    "1·d (Nord-Lock's least in steel, as screw_fits'), or the whole tapped thread where it is shorter; in a blind "
    "tapped hole the threaded end not running past the hole's thread (bottoming out on its floor or in the drill "
    "below a thread_length); in a nut its whole thread engaged and the screw's end a pitch past its far face (a cap "
    "nut's only the first); a pair a threads_mate measures is left to it",
    "run the thread deeper (a longer screw, the part seated further in) or tap the hole deeper; a thread that "
    "bottoms out shorter, or the hole drilled and tapped deeper; or allow('thread-engagement', on=self.x, "
    "reason=...) in the assembly holding them"))


_core(LintInfo(
    "rests-on-edge", "warning", None,
    "each part rests() placed, against each support's part: every contact point, and their middle, within 0.05mm "
    "of a real edge of the support's faces (not a seam, not where two of its faces meet smooth): it bears on a "
    "knife edge, not on the face",
    "start it over the face so it settles onto it, or widen the support; or allow('rests-on-edge', on=self.x, "
    "reason=...) in the assembly holding them where an edge contact is meant"))


_core(LintInfo(
    "load-path", "info", None,
    "a FlangeNut (the mech kit's) jointed by its flange port whose flange face looks down (its n within 45deg of the "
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
             "owns what it names (an assembly may name a direct child: on=self.shelf, the whole child); on= takes "
             "a list too (on=[self.lugs[0], self.lugs[3]]: every flag in one of them), and with_= names the other "
             "side of a two-sided finding (on=self.bosses, with_=self.jacket: a corner between them, flagging "
             "something in each and nothing else; on=self.plug, with_=self.host: that overlap only); a "
             "diagnostic's subject (in --json) names what it flags, as on= names it; a "
             "diagnostic's measured is the figure its decision used, and expected the limit it was held to",
             "Processes: fdm parts get the printing lints; sla parts thin-wall and the resin lints; cnc parts the CNC lints (Hubs' recommended line warns, "
             "its feasible line errs; [cnc] shop = \"self\", or a part's shop = \"self\", makes the recommended "
             "line the error line); cast parts the casting lints on the faces they cast (not machined() nor drilled); mould parts the moulding lints, each face against the piece of its mould that draws it (not cored() nor drilled); sls and none parts get only the lints for every process; min_wall() and "
             "max_overhang() with no argument read [fdm] min_wall and max_overhang whatever the process (an sla part's read [sla]'s), so for an "
             "sls part give the service's minimum wall: min_wall(t) in checks()", ""]
    every_kit()
    for info in lints().values():
        kinds = processes_of(info)
        names = "every process" if kinds is None else ", ".join(kinds) or "no process registered"
        origin = "" if info.origin == "core" else f"  ({info.origin})"
        lines += [f"{info.code}  {info.level}  {names}{origin}", f"  measures: {info.measures}",
                  f"  fix: {info.fix}"]
    return "\n".join(lines)
