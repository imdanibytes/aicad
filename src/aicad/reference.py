"""The features reference (spec §6): `aicad help features`, the MCP
resource `aicad://reference/features` and docs/guide/features.md.

Everything but the frame table is generated from the classes themselves,
so it cannot drift from the code: each feature's constructor signature,
its roles (`role_names()`, keyed sides spelled out) and its aliases
(`ALIASES`); each `Sketch` constructor's signature and edge keys; the
derived refs `aicad.paths` reads; the placement methods' signatures.
`DEFAULT_FRAMES` is the default-pose frame table (spec §3.3, §5.2), held
here as data; `tests/kernel/test_reference_frames.py` evaluates every row
and checks it against the geometry.

`features_text()` is the text form (the CLI prints it, the MCP resource
serves it); `features_markdown()` the section in docs/guide/features.md;
`frames_text()` the frame conventions (`aicad help frames`, M2c), whose rows come from
`DEFAULT_FRAMES`. All are deterministic.

Pure Python: never imports OCP or `aicad.kernel` (the MCP server serves it)."""
import inspect

from aicad.core.boolean import Cut, meeting
from aicad.core.datums import Datum
from aicad.core.features import (
    Box, Chamfer, Cylinder, Draft, Extrude, Fillet, HelicalSweep, Holes, Loft, Revolve, Shell, Split, Sweep, Wrap,
)
from aicad.core.flats import WrenchFlats
from aicad.core.freeform import Skin
from aicad.core.graph import Feature
from aicad.core.grow import Grow
from aicad.core.multibody import Combine, Knit, Offset, Surface, Thicken, Trim
from aicad.core.placement import AXIS_NAMES, Placeable, axis_frame
from aicad.core.sketch import Sketch
from aicad.core.units import Quantity, mm
from aicad.paths import _derived_roles
from aicad.step_file import StepFile
from aicad.thread.feature import Thread

# The core's public features, in the order the reference lists them (`tests/test_reference.py` checks
# that every feature `aicad` exports is here); a kit's follow (`kit_features`).
FEATURES: tuple[type[Feature], ...] = (Extrude, Box, Cylinder, Revolve, Loft, Sweep, Skin, HelicalSweep, Thread,
                                        Holes, Fillet, Chamfer, Shell, Split, Draft, Wrap, WrenchFlats, Grow,
                                        StepFile, Surface, Offset, Trim, Thicken, Knit, Combine)


def kit_features() -> tuple:
    """`(name, class)` of each feature a kit exports, as a part file writes it (`sheet.Flange`, `mould.Rib`): the
    kits' in their help's order (`aicad.help.kit_files.kits()`), each kit's in its `__all__`'s. Its note is the class's
    `REFERENCE`, if it has one."""
    from importlib import import_module

    from aicad.help.kit_files import kits

    out = []
    for h in kits():
        module = import_module(h.module)
        for name in module.__all__:
            obj = getattr(module, name)
            if isinstance(obj, type) and issubclass(obj, Feature):
                out.append((f"{h.prefix}.{name}", obj))
    return tuple(out)


def _features() -> list:
    """`(name, class, note)` of every feature the reference lists: the core's, then the kits'."""
    return [*((cls.__name__, cls, METHODS.get(cls)) for cls in FEATURES),
            *((name, cls, vars(cls).get("REFERENCE")) for name, cls in kit_features())]


# What a shorthand is (spec §3.4).
SHORTHANDS = {Box: "Extrude(Sketch.rect(dx, dy), dz)", Cylinder: "Extrude(Sketch.circle(r), h)"}

# The method that names each derived role, and its arguments.
DERIVED_METHODS = {"inner": "inner(ref)", "face": "between(a, b)", "below": "below(ref)", "above": "above(ref)"}

# Other methods a feature has, as the reference lists them.
METHODS = {
    Combine: ("tool: a feature made .apart() (x = Extrude(...).apart(): a body of its own beside the part's, which later "
              "features work on by naming its faces, or .within(x)); how=\"add\", \"cut\" (the tool taken away, its "
              "faces naming the walls it left) or \"common\" (what both hold); a body never combined is "
              "body-left-apart"),
    Surface: ("points: a grid of (x, y, z), or Surface.height(z, x=(x0, x1), y=(y0, y1)) with z(x, y); a body of no "
              "thickness, always apart, for Trim, Thicken and Knit"),
    Offset: ("the surface d off a face, d > 0 out of its body; always apart"),
    Trim: ("by: a surface right across the body; keep=\"below\" keeps the side its normal points away from"),
    Thicken: ("t thick on the surface's normal side, t < 0 the other"),
    Knit: ("surfaces that close, sewn into a solid within gap= (0.001mm); a gap is refused with the open edges counted"),
    StepFile: ("the solid of a STEP file in the project (its path from the root), first in build(): then cut, drill and "
               "round it, port its faces; in mm whatever the file's unit, on the file's own axes unless placed "
               ".at(x, y, z, turn=, axis=) or .on(ref) (once, never a pattern); solid=0 takes one of a file's several, "
               "solid=[0, 1] joins touching ones; top, bottom, front, back, left and right are the flat faces at its "
               "extent that way in the part's own axes, once placed; faces={\"pad\": (x, y, z)} names any other, "
               "faces[\"pad\"], by its centre as aicad query FILE \"faces(bracket)\" prints it or a point on it; "
               "shape only: checks that read features (hole depth and thread, screw_fits, drawing dimensions) see only "
               "what is added after it (info step-file); a file with no usable solid is bad-step-file"),
    Grow: ("a body grown from its brief in a plane (Datum.frame or a face): space a Sketch placed .at(u, v) it may "
           "fill; keep=[Grow.boss((u, v), sketch), Grow.ring((u, v), inner=, wall=, span=(a0, a1))] regions it must "
           "hold; avoid=[sketches] it stays out of; loads=[Grow.force(at, (fu, fv)), Grow.bearing(centre, r, total, "
           "toward=(du, dv)), Grow.pressure([p0, p1, ...], p)] or a list of such cases; supports=[Grow.fixed(at), "
           "Grow.guided(at, \"u\" or \"v\"), Grow.contact(at, \"+u\" ... \"-v\") (one-sided: a seat or "
           "register that only pushes)]; at is (u, v) or a port (its load= within 10deg of the force, else "
           "grow-load-direction); members laid out as a truss sized to margin= over the process's allowables "
           "(aicad.process.grow_rules_of), drawn form=\"soft\", \"boxy\" or \"smooth\" (None: soft) and swept "
           "thickness along the plane's n, its sides drafted by the process's taper; min_member= and round= override "
           "the process's; grown_ok checks it, each member's section read from the built body (holes and cuts "
           "after it included) and the frame re-solved, strength and buckling along each member's line; inspect "
           "shows its members and mass against its envelope's; never a pattern"),
    WrenchFlats: ("af: the width across flats, one of ISO 272's (or a size ISO 3318 makes a spanner for); flats=2 "
                  "(two opposite) or 6 (a hex); cut across the round about the placement's n (.on(face), .at(x, y, z), "
                  "unplaced the owner's origin along +z), length along +n, the first flat facing +u turned angle; an af "
                  "not under the diameter there, or leaving a flat under af/4, is refused with the sizes that fit; the "
                  "turning lint accepts it by itself (milled); the drawing calls out AF <af>; spanner(af) is its "
                  "open-end spanner, spanner_fits(flats) checks the flats take its jaw"),
    Extrude: ("taper > 0 narrows toward end; a taper that closes the section before depth is feature-failed; "
              "twist turns the section right-handed about n over depth (at most 360deg, an add, no taper): exact "
              "helicoid sides, a helical gear's teeth; end's frame turns with it, so .on(x.end) continues the section; "
              "herringbone=True turns it by twist over the first half and back over the second, one solid with no "
              "middle face (end unturned; each side[key] two faces, one per half); "
              "cut=True runs against its plane's n, into the face it sits on (from a datum: "
              "Datum.frame(at=(0*mm, -10*mm, 5*mm), normal=\"-y\") on a box's front cuts along +y, into the box); "
              "a sketch with no .on() lies on the part's origin (z=0, n +z) and cuts down; inspect says which way "
              "each cut runs; "
              "until=face (or [faces]) in place of depth runs it from its sketch to those faces of the body (a boss to "
              "a curved wall's inside, a cut to a floor), offset= moves them out of their material (negative: in), so "
              "Extrude(Sketch.text(\"12V\", 8*mm).on(inside), until=shell.end, offset=0.4*mm) stands 0.4mm proud of "
              "a curved face; its end is where the faces left it (no frame); a section the faces do not stop over its "
              "whole area is feature-failed, naming where it runs past; no twist with until; until=\"next\" on an "
              "add grows it to the faces its section meets first (a boss up to the wall above it); "
              "a cut with no depth goes through the material it starts in and stops where it first comes out (a hole "
              "in a box's rear panel leaves the front panel whole; info cut-stops-at-wall names what it left), "
              "until=\"all\" through everything on its axis; a blind depth that runs out of its wall into more "
              "material is the warning cut-second-wall, flagging the cut (a pattern's instance): allow it on= that; "
              "a tapered spline outline gets ruled sides (smooth) or a drafted sweep (with corners; no holes yet)"),
    Fillet: ("continuity=\"G2\" (curvature continuous, a moulding's or a casting's smooth rim) in place of the "
             "rolling ball's G1, whose curvature jumps 1/r at each edge: each round face between two kept faces is "
             "rebuilt as one B-spline blend; it must close its loop (a rim all round, edges_between=(body.end, "
             "body.side)), or ends on a flat third face (rebuilt round its end section); where three G2 rounds meet "
             "the corner patch is G1 to each (OCCT-470: the note blend-corner gives its curvature jump); smooth(a, b, "
             "\"G2\") checks it. A variable radius: r=(r0, r1) from each chain's start to its end, or [(t, r), ...] at "
             "fractions along it (a smooth law); r reads as the smallest"),
    Holes: (".through(face | [faces] | pattern.role): drill into one face, or each of several (a pattern); at: "
            "(u, v) offsets from the face centre, or poses (at=polar(4, 42.5*mm), a bolt circle from +u; "
            "polar(n, r, start=180*deg/n) turns it half a pitch, so the holes straddle the centre lines, as a "
            "flange's do; at=grid(...)); "
            "drilled against the face's n; with no depth through the material they start in, stopping where they "
            "first come out (info hole-stops-at-wall), until=\"all\" through everything; a depth that runs out of "
            "its wall into more material is the warning cut-second-wall on that hole's instance, and "
            "Holes(d, depth, until=\"all\") goes to the depth through every wall on the way, as meant (no warning); "
            "one face's holes are measured one at a time as holes[i] "
            "(bbox(flange.bolts[0]), flange.bolts[0].center)"
            "; a HoleSpec in place of the diameter (aicad help holes): the size the part's process builds, its depth "
            "(an insert's blind, else through), role seat (a counterbore or countersink), roles pocket and slot (a "
            "hole.nut_trap's hex and drop-in slot), a teardrop across a horizontal FDM axis (teardrop=False keeps it "
            "round), and its own checks"),
    Revolve: ("the axis is the line along u or v through the sketch origin shifted by offset; start, end only when "
              "angle < 360deg; the sketch lies on one side of the axis (touching allowed); an edge on the axis makes "
              "no face; turns right-handed about the axis; a full 360deg turn has no start or end: its faces are "
              "side[0..n], one per profile segment in drawing order (or the segment's key=), so a bun foot's flat "
              "bottom, drawn first, is side[0]"),
    Loft: ("sections: at least 2 placed sketches, in order; side[key] only when every section has the same keys "
           "(rect -> rect), else only side; a 2-section loft is ruled; features join the body in the order build() "
           "assigns them, so a loft that only touches the body through a later feature (two feet joined by the "
           "bin above them) comes after that feature; spline sections are interpolated through their points at "
           "parameters shared by all (OCCT-350), so a section can sit a little off the sketch's own spline (0.02mm "
           "on a 20mm ring spaced unevenly)"),
    Sweep: ("along: a Spine in the owner's axes: Spine.lines([p0, p1, ...], bend=r) (straight legs, each corner a "
            "tangent arc of centreline radius r: a bent tube) or Spine.spline([p0, ...], start_tangent=, "
            "end_tangent=, closed=False) (closed=True: a periodic ring, no start or end); the profile lies square to "
            "the spine at its start (v toward +z, or +y when the spine starts along z; up=(x, y, z) sets v), moves "
            ".at(u, v, turn=) in that plane, and is carried by the least rotation (no twist); sections=[(at, "
            "sketch), ...] changes the section along the way (at: a length along the spine; the same number of "
            "edges each: circle to ellipse); guide=<Spine> scales the profile about the spine to reach the rail "
            "(scale=\"uniform\", \"u\" or \"v\"); a profile reaching past a bend's radius is refused; "
            "side[key] when every section has the same keys; never a pattern"),
    Skin: ("rings: 2 or more closed rings in the owner's axes, in order, each a list of >= 3 points (x, y, z) or a "
           "closed Spine.spline; the first or last may be one point (a tip: the skin closes there); every ring but a "
           "tip has the same number of points, seams lined up; an end ring that is not a tip lies flat (capped); "
           "one smooth B-spline side through them (a loft through 3D curves). From numbers: "
           "Skin.radial(lambda t, s: r, height) (r a length at angle t rad, fraction s up; 0 at an end: a tip; a "
           "Fourier series in t is a fluted or lobed body), Skin.surface(lambda u, v: (x, y, z)) (u round 0..1, v "
           "along 0..1), Skin.blob([Skin.ball(c, r), Skin.capsule(a, b, r), Skin.ellipsoid(c, (rx, ry, rz))], "
           "smooth=k, axis=\"z\") (a smooth implicit union, sliced into star-shaped rings); around=, along= set "
           "the points per ring and rings; side, and start/end where capped; wall=t builds it hollow (no Shell: "
           "inner, the cavity's faces) and open=\"start\" or \"end\" leaves that cap off (rim, the flat ring "
           "between); cut=True removes it; never a pattern. Skin.network(rings, guides) skins a curve network: rings "
           "across (any point counts, a tip at either end) and >= 3 guides along, each crossing every ring, listed in "
           "the order they cross (the Gordon surface: it runs through every ring and guide; wall=, open=, cut= as "
           "Skin)"),
    HelicalSweep: ("profile: a Sketch in the axial half-plane (u the radius > 0, v along the axis; .at(u, v) moves it "
                   "there); placed .on(face) or .at(x, y, z, turn=): the axis is the frame's n through its origin, the "
                   "profile's half-plane at its +u; pitch per turn, right or left hand, starts copies; length along +n "
                   "(cut=True: along -n, into the body); clipped 0.01mm inside the body's material along the axis and "
                   "checked against the profile's Pappus volume and a fresh reading of its material (OCCT-043); never "
                   "a pattern"),
    Thread: ("spec: thread.metric(\"M10\") or thread.trapezoidal(\"Tr10x2\"); stands on the face it is placed .on() "
             "(or the owner's origin), length along +n: a core at the minor diameter and the tooth swept 0.01mm "
             "inside it; on FDM moved [fits] thread toward the axis, below M5 refused, M5 warned "
             "(printed-thread-small); bevel=True: 45deg lead-ins; never a pattern; threads_mate(screw.thread, "
             "nut.tapped) proves it mates (aicad help threads)"),
    Split: ("at: a datum, an origin or one planar face; above is the plane's n side; the body is unchanged; every "
            "face must cross the plane (no-effect names those it misses); below and above are every piece on that "
            "side, and a curved or non-convex face can give several"),
    Draft: ("neutral: a datum, an origin or one planar face; each planar face tilts about the line where it meets "
            "the neutral plane, set to angle from its normal (the pull direction); a positive angle narrows the part "
            "away from the neutral plane; a face the plane crosses is feature-failed: Split it there first; a curved "
            "side ruled along the pull (a spline outline's) is drafted as a ruled face between its rims' offsets, "
            "round a smooth loop, its caps planes square to the pull"),
    Wrap: ("onto: one face; the sketch, drawn unplaced, is laid by lengths along the face (x along its u, y along "
           "its v) from at=(x, y) (from the face's middle) and raised depth (cut=True: sunk); a Sketch.text glyph by "
           "glyph; taper leans the sides in (0 to 45deg); turn rotates the sketch first; a doubly curved face "
           "stretches it (info wrap-stretch says how far); top and side; off-face when it runs off the face"),
}

# Booleans between parts (spec M2d §1): recorded in an Assembly, between its direct children.
BOOLEANS_HEAD = ("Booleans between parts (in an Assembly's build(), between its direct children; the target's own "
                 "build() and cache entry never see the cut)")
CUT_ROLES = "faces (every face the cut made), cut_by[key] (one tool's: its name, as in front or posts[2])"
CUT_NOTE = ("by: a direct child part, a Tool, a part pattern (each instance), a meeting's region or a list of them, "
            "applied in order; the tools are unchanged; each tool is used after every cut applied to it; cuts on one target "
            "apply in the order recorded; a cycle is cut-cycle; a tool wholly inside its target warns internal-void; "
            "also a path on the target: box.side.cut_by[front]; .removed is the volume it removed")
TOOL_HEAD = 'Tool  (a part kind: class Plug(Tool), approach = "+x")'
TOOL_NOTE = ("a body that only cuts: no process, material or mass, no lints; export and render leave it out; fits "
             "and gap refuse it, no_interference checks its envelope; approach: the direction, in its own axes, it "
             "leaves its seat")


PLUG_HEAD = ("Plug(connector=USB_C, clearance=0.3mm, point=0mm, counterbore=0mm)  (aicad.kits.electronics; "
             "a Tool)")
PLUG_NOTE = ("a plug's clearance envelope: the tip (grown by clearance per side) from the tip face at its origin back "
             "along -z, the overmold behind it (grown by clearance too); point gives each box's top a 45deg roof; "
             "counterbore runs the overmold that far over the tip (USB_C.tip_length: up to the socket's mouth, "
             "a counterbore of the outside; point is at most half the tip's width plus its clearance, e.g. "
             "Plug(connector=USB_C, point=USB_C.tip_w/2 + 0.3*mm, counterbore=USB_C.tip_length)); its params "
             "read back in a check() (self.plug.counterbore, self.plug.clearance); "
             "port tip (n +z, into the socket: joint(self.pcb.usb, self.plug.tip)); approach -z, which the "
             "opening-too-small lint sweeps along")


MEETING_NOTE = ("where two direct children meet, from their own placed bodies: their overlap, or the faces they "
                "share (a contact); no geometry of its own; measure .volume, .area, .center, bbox(); rule(info) "
                "returning a string is bad-joinery")
REGIONS = (
    ("m (the meeting)", "the whole overlap: Cut(a, by=self.m); faces cut_by[m]"),
    ("m.slabs(count=None, *, pitch=None, along=None, odd=False)[i | a:b:c]",
     "slabs along the longest axis (or along; along=\"edge\" is a corner's edge), pitch the smallest extent, count "
     "round(L/pitch) (odd: the nearer odd count, at least 3); faces cut_by[m.slabs]"),
    ("m.half(toward=part)", "the half of a corner's overlap next to toward's rest, split on the diagonal (a mitre); "
     "faces cut_by[m.half]"),
    ("m.edge_frame(end=0, inset=0mm)", "a frame to place a child .on(): where b rests on an edge of a, flush with "
     "one of a's faces: on the joint line at that face, at the edge's middle or inset from its -1 or 1 end; n out "
     "of the face, v toward b (wood.butt_hinge's hinges)"),
)
REGION_NOTE = ("Cut(..., clearance=c) grows a box-shaped region by c on every face; a contact cannot cut")
KIT_HEAD = ("Kits (aicad.kits.wood; assign in an Assembly: self.fl = wood.finger_joint(self.front, self.left, "
            "reason=...) registers fl_meeting, fl_front, fl_left; refusals are bad-joinery with the fix; t, a board's "
            "thickness, is its smallest own extent, and a depth is read along it: a piece lower than it is thick "
            "(a 9mm rim of 12mm stock) can be refused as cut through: cut it with a Tool)")
KIT_FUNCTIONS = (
    ("wood.finger_joint(a, b, *, fingers=None, clearance=0mm, reason=None)",
     "a box corner: odd slabs about a board thick, up the corner's edge; needs a square corner overlap and at least "
     "3 fingers; clearance is the gap per flank"),
    ("wood.rebate(a, b, *, reason=None)", "a step on one edge of a, as deep as b overlaps it (typical t/2, at most "
     "2/3 of a's thickness)"),
    ("wood.dado(a, b, *, reason=None)", "a shelf housed across a side, not at its end (typical t/3, at most t/2)"),
    ("wood.groove(a, b, *, clearance=0mm, reason=None)", "a bottom or panel in a wall (typical t/3, at most t/2); "
     "clearance is the gap per face"),
    ("wood.mitre(a, b, *, reason=None)", "a corner split on its diagonal; members equal across the corner"),
    ("wood.butt(a, b, *, reason=None)", "boards that touch, the end over at least half its area; nothing is cut (the "
     "choice, named)"),
    ("wood.butt_hinge(back, lid, *, length=50mm, leaf=12mm, thickness=1.5mm, knuckle=4mm, count=2, inset=None, "
     "reason=None)", "butt hinges for a lid on the back's top edge, flush with its outside face: places count "
     "ButtHinge parts (h_hinge_0, ...) set in one length from each end, and cuts their mortises in the back's edge "
     "and the lid's underside (h_back, h_lid), open through the back's outside face; the knuckle its radius behind "
     "it; a leaf wider than the edge is refused; the knuckles stand behind the back, so bbox() of the box counts "
     "them (measure the boards for the box's own size); where a hinge sits: bbox(box.h_hinge_0), and inspect "
     "box.h shows the inset it used"),
    ("wood.rebate_depth(t), wood.dado_depth(t), wood.groove_depth(t)", "the typical depths: t/2, t/3, t/3"),
)


def _boolean_lines() -> list[str]:
    return [BOOLEANS_HEAD, f"  {_signature(Cut.__init__, 'Cut')}", f"    roles  {CUT_ROLES}", f"    {CUT_NOTE}",
            f"  {TOOL_HEAD}", f"    {TOOL_NOTE}", f"  {PLUG_HEAD}", f"    {PLUG_NOTE}",
            f"  {_signature(meeting, 'meeting')}", f"    {MEETING_NOTE}",
            *(f"    {name}  {note}" for name, note in REGIONS), f"    {REGION_NOTE}",
            KIT_HEAD, *(f"  {name}  {note}" for name, note in KIT_FUNCTIONS)]


# Idioms (friction 25, 35, 38, 96): the loops and variations the practice runs asked for.
IDIOMS = (
    ("datums in a loop (a datum is never made inline in .on())",
     "self.levels = Datum.offsets(self.origin, [10*mm, 20*mm, 30*mm]); "
     "for i, h in enumerate(self.HEIGHTS): self.add(f\"shelf_{i}\", Box(w, d, t).on(self.levels[i]))"),
    ("features that differ in size, one per key",
     "for i, size in enumerate(self.SIZES): self.add(f\"pocket_{i}\", Extrude(Sketch.polygon(6, "
     "across_flats=size).at(i * pitch, 0*mm), depth, cut=True)); self.add(name, node) assigns and returns it"),
    ("one instance of a pattern differs",
     "a subclass for the odd one: class Divider(Rail): notch = True, placed on its own beside the pattern "
     "(self.rails = Rail().at_each(...); self.divider = Divider().at(...))"),
    ("a feature at a height on a side wall",
     "give the point in the part's own axes: a vent h above the part's base is .on(self.body.front, "
     "offset=xyz(x=0*mm, z=h)), on a shell's inner face too (.on(self.cavity.inner(self.body.front), "
     "offset=xyz(x=0*mm, z=h))); inspect shows the (u, v) it resolved to; or place it on a level: "
     "self.vent_level = Datum.offset(self.origin, h)"),
    ("a flat end of a full Revolve (360deg has no start or end)",
     "its faces are side[0..n], one per profile segment in drawing order (or the key= given): a bun foot whose profile "
     "starts with the flat bottom has it as self.foot.side[0]"),
)


# Sample arguments: a feature or sketch built only to read its roles or keys.
_SAMPLES = {
    Box: (1 * mm, 1 * mm, 1 * mm), Cylinder: (1 * mm, 1 * mm),
    "rect": ((1 * mm, 1 * mm), {}), "circle": ((1 * mm,), {}), "slot": ((2 * mm, 1 * mm), {}),
    "polygon": ((6,), {"across_flats": 1 * mm}), "d_shape": ((2 * mm, 1.5 * mm), {}),
}

# Keys the samples cannot say in general.
_KEY_NOTES = {
    "slot": ("+u, -u, +v, -v (the round ends ±u, the flats ±v); length is end to end and runs along u; "
             "along=\"v\" turns it, its ends then ±v: Sketch.slot(length=14*mm, width=5*mm, along=\"v\")"),
    "circle": "none (its one side is side); centred on the sketch origin: move it with .at(x, y) or .on(ref, "
              "offset=(u, v)), e.g. Sketch.circle(3*mm).at(10*mm, 5*mm)",
    "polygon": "0 … n-1 (edge 0 faces +u, counterclockwise); with points=, 0 … k-1 (edge i from point i), or each point's name with points={name: (u, v)}",
    "ellipse": ("none (its one side is side); du across along u, dv along v, centred on the sketch origin: "
                "Sketch.ellipse(32*mm, 22*mm), a Sweep's or Loft's oval section"),
    "spline": ("none (its one side is side): one closed periodic spline through the points, smooth all round "
               "(no corner where it closes), e.g. Sketch.spline([(0, 0), (20*mm, 4*mm), (24*mm, 18*mm), "
               "(2*mm, 14*mm)]); Sketch.polar(lambda t: r) and Sketch.fourier(r0, cos={n: a}, sin={n: b}) are "
               "splines through a radius formula's points (a lobed knob, a cam, a star)"),
    "polar": ("none (its one side is side): a closed spline through r(t) at `samples` angles t (radians, from +u "
              "toward +v), r a length above 0: Sketch.polar(lambda t: (20 + 3 * math.cos(5 * t)) * mm), a "
              "five-lobed knob"),
    "fourier": ("none (its one side is side): Sketch.polar of r0 + the cosine and sine harmonics given, dicts of "
                "harmonic (1 or more) to amplitude: Sketch.fourier(30*mm, cos={3: 4*mm}, sin={5: 1.5*mm})"),
    "stroke": ("right0 … and left0 … (the sides of segment i, on that hand walking from the first point to the "
               "last), cap0 (the end at the first point), cap1 (at the last): an open polyline drawn width wide, square "
               "ends, mitred corners (none turning over 150deg); a Rib's footprint: mould.Rib(Sketch.stroke([(0*mm, 0*mm), "
               "(40*mm, 0*mm)], 1.5*mm).on(floor), until=wall, taper=1*deg)"),
    "text": ("none: Sketch.text(\"AICAD\", 8*mm, font=\"sans-bold\") (fonts sans-bold, sans, serif, mono: DejaVu) is "
             "one face a glyph, centred on the sketch origin and reading along +u, for an Extrude only (raised, "
             "sunk with cut=True, or until= a face); roles start, end, side; no taper (OCCT cannot draft a font's "
             "outline: OCCT-200)"),
    "path": ("each segment's key=, else its index 0 … k-1 in the order drawn; fillet[i]; mirror[<key>] for a "
             "mirrored copy (an end square to the mirror line, or an arc centred on it, is merged with its image "
             "and keeps its key). Steps: .line_to(p), .arc_to(p, radius=r, ccw=True), .arc_to(p, through=q) or "
             ".arc_to(p, center=c) (turns counterclockwise by default, whatever the sweep, so it can be the "
             "long way round: pass ccw=False when the arc you want runs clockwise about c; radius= always takes "
             "the short arc, ccw= picks its side), "
             ".tangent_arc_to(p), .fillet(r), .spline_through(points, start_tangent=None, end_tangent=None, "
             "key=) (a smooth curve through at least 2 points; tangents are (u, v) plain numbers; a spline is "
             'one smooth face; no fillet next to it), then .close(fillet=None) or .mirror("v"); points relative '
             "to the sketch origin"),
}

# The default-pose frame table (spec §3.3, §5.2): (feature, role, n, u, v), for a feature on its
# part's origin, no .on(). A datum's role is "—". `tests/kernel/test_reference_frames.py` checks
# every row against evaluated geometry.
DEFAULT_FRAMES: tuple[tuple[str, str, str, str, str], ...] = (
    ("origin", "—", "+z", "+x", "+y"),
    ("Datum.offset(origin, h)", "—", "+z", "+x", "+y"),
    ('Datum.frame(normal="+y")', "—", "+y", "-x", "+z"),
    ('Datum.axial("+z")', "—", "-y", "+x", "+z"),
    ('Datum.axial("-z")', "—", "+y", "+x", "-z"),
    ('Datum.axial("+x")', "—", "-z", "+y", "+x"),
    ('Datum.axial("-x")', "—", "+z", "+y", "-x"),
    ('Datum.axial("+y")', "—", "+z", "+x", "+y"),
    ('Datum.axial("-y")', "—", "-z", "+x", "-y"),
    ("Extrude(Sketch.rect)", "start", "-z", "-x", "+y"),
    ("Extrude(Sketch.rect)", "end", "+z", "+x", "+y"),
    ("Extrude(Sketch.rect)", "side[+u]", "+x", "+y", "+z"),
    ("Extrude(Sketch.rect)", "side[-u]", "-x", "-y", "+z"),
    ("Extrude(Sketch.rect)", "side[+v]", "+y", "-x", "+z"),
    ("Extrude(Sketch.rect)", "side[-v]", "-y", "+x", "+z"),
    ("Extrude(Sketch.circle)", "start", "-z", "-x", "+y"),
    ("Extrude(Sketch.circle)", "end", "+z", "+x", "+y"),
    ("Box", "top", "+z", "+x", "+y"),
    ("Box", "bottom", "-z", "-x", "+y"),
    ("Box", "front", "-y", "+x", "+z"),
    ("Box", "back", "+y", "-x", "+z"),
    ("Box", "right", "+x", "+y", "+z"),
    ("Box", "left", "-x", "-y", "+z"),
    ("Cylinder", "top", "+z", "+x", "+y"),
    ("Cylinder", "bottom", "-z", "-x", "+y"),
    ("Shell", "inner(top)", "-z", "-x", "+y"),
    ("Shell", "inner(bottom)", "+z", "+x", "+y"),
    ("Shell", "inner(front)", "+y", "-x", "+z"),
    ("Shell", "inner(back)", "-y", "+x", "+z"),
    ("Shell", "inner(right)", "-x", "-y", "+z"),
    ("Shell", "inner(left)", "+x", "+y", "+z"),
    ("Extrude(cut=True) on a Box's top", "end", "+z", "+x", "+y"),
    ('Revolve(profile on +u, axis v, 90deg) on Datum.frame(normal="-y")', "start", "-y", "+x", "+z"),
    ('Revolve(profile on +u, axis v, 90deg) on Datum.frame(normal="-y")', "end", "-x", "-y", "+z"),
    ("Loft(rect, rect above)", "start", "-z", "-x", "+y"),
    ("Loft(rect, rect above)", "end", "+z", "+x", "+y"),
)

_FRAME_HEAD = ("feature", "role", "n", "u", "v")


# --- reading the classes ------------------------------------------------------------------------------


def _value(value) -> str:
    """A default as code writes it: `0*deg`, `None`, `"+z"`, `(0*mm, 0*mm, 0*mm)`."""
    if isinstance(value, Quantity):
        return f"{value.value:g}*{'mm' if value.dim == 'length' else 'deg'}"
    if isinstance(value, str):
        return f'"{value}"'
    if isinstance(value, tuple):
        return "(" + ", ".join(_value(v) for v in value) + ")"
    return repr(value)


def _signature(function, name: str) -> str:
    """`name(a, b=1*mm, *, c=None)`, from `function`'s own signature (its
    `self` or `cls` left out)."""
    params, starred = [], False
    for p in inspect.signature(function).parameters.values():
        if p.name in ("self", "cls"):
            continue
        if p.kind is p.KEYWORD_ONLY and not starred:
            params.append("*")
            starred = True
        if p.kind is p.VAR_POSITIONAL:
            starred = True
            params.append(f"*{p.name}")
            continue
        params.append(p.name if p.default is p.empty else f"{p.name}={_value(p.default)}")
    return f"{name}({', '.join(params)})"


def _sample(cls: type[Feature]) -> Feature:
    """A throwaway instance, to read its instance roles."""
    return cls(*_SAMPLES[cls])


def _roles(cls: type[Feature]) -> list[str]:
    """A feature's roles: canonical, keyed sides spelled out where the
    sketch is fixed (a Box), `side[key]` where it is not (an Extrude)."""
    if cls in _SAMPLES:
        return _sample(cls).role_names()
    return [f"{r}[key]" if r == "side" and issubclass(cls, (Extrude, Revolve, Loft, Sweep)) else r for r in cls.ROLES]


def _aliases(cls: type[Feature]) -> list[tuple[str, str]]:
    """`[(alias, canonical)]` in the class's declared order, identities left out."""
    if not getattr(cls, "ALIASES", None):
        return []
    aliases = _sample(cls).aliases()
    return [(name, aliases[name]) for name in cls.ROLES if name in aliases]


def _derived(cls: type[Feature]) -> list[str]:
    """`inner(ref) -> inner[<face>]`: each derived role's method and path form."""
    out = []
    for role, count in _derived_roles(cls.__new__(cls)).items():
        out.append(f"{DERIVED_METHODS[role]} -> {role}[{', '.join(['<face>'] * count)}]")
    return out


def _sketches() -> list[tuple[str, str, str]]:
    """`(name, signature, keys text)` of each public `Sketch` constructor."""
    out = []
    for name, value in vars(Sketch).items():
        if not isinstance(value, classmethod) or name.startswith("_"):
            continue
        text = _KEY_NOTES.get(name)
        if text is None:
            args, kwargs = _SAMPLES[name]
            keys = getattr(Sketch, name)(*args, **kwargs).keys
            text = ", ".join(map(str, keys)) if keys else "none (its one side is side)"
        out.append((name, _signature(getattr(Sketch, name), f"Sketch.{name}"), text))
    return out


def _datums() -> list[str]:
    return [_signature(getattr(Datum, name), f"Datum.{name}") for name in ("offset", "offsets", "frame", "axial")]


def _placement() -> list[str]:
    return [_signature(getattr(Placeable, name), f".{name}") for name in ("on", "at", "at_each")]


# --- the text form ------------------------------------------------------------------------------------


def _frame_rows() -> list[str]:
    widths = [max(len(row[i]) for row in (_FRAME_HEAD, *DEFAULT_FRAMES)) for i in range(5)]
    return ["  " + "  ".join(cell.ljust(w) for cell, w in zip(row, widths)).rstrip()
            for row in (_FRAME_HEAD, *DEFAULT_FRAMES)]


def features_text() -> str:
    """The reference as text (`aicad help features`,
    `aicad://reference/features`): no trailing newline."""
    lines = ["aicad features: arguments, roles (paths: part.feature.role), aliases, sketch keys and frames", "",
             "Features"]
    for name, cls, note in _features():
        head = _signature(cls.__init__, name)
        lines.append(f"  {head}" + (f"  = {SHORTHANDS[cls]}" if cls in SHORTHANDS else ""))
        lines.append(f"    roles  {', '.join(_roles(cls))}")
        aliases = _aliases(cls)
        if aliases:
            lines.append(f"    aliases  {', '.join(f'{a} -> {c}' for a, c in aliases)}")
        lines += [f"    derived  {d}" for d in _derived(cls)]
        if note:
            lines.append(f"    {note}")
    lines += [
        "  every feature: .face(direction) is its one role facing +x ... -z or (x, y, z) in the part's axes "
        "(within 45deg); a pattern's [i] is one instance, .role every instance's",
        "",
        *_boolean_lines(),
        "",
        "Datums (a frame, no faces; paths: part.levels[i], part.origin)",
        *(f"  {d}" for d in _datums()),
        "",
        "Sketches (keys name the side each edge sweeps: side[key])",
        *(f"  {sig}\n    keys  {keys}" for _, sig, keys in _sketches()),
        "",
        "Placement (a sketch, a Box or Cylinder, a child part)",
        *(f"  {p}" for p in _placement()),
        "",
        "Idioms",
        *(f"  {what}: {how}" for what, how in IDIOMS),
        "",
        "Default-pose frames (on the part's origin, no .on())",
        *_frame_rows(),
    ]
    return "\n".join(lines)


# A worked joint (friction 60, 68, 85, 90, 96), checked by tests/test_friction.py.
JOINT_WORKED = (
    "  worked: a base Box(100, 50, 10) with port top (its top: n +z, u +x, v +y, origin (0, 0, 10)) and a lid "
    "Box(40, 20, 4) modelled lip-up, port seat on its top; joint(self.base.top, self.lid.seat, offset=(10*mm, "
    "5*mm, 0*mm)):",
    "    offset is (u, v, n) in a's frame, all three given: the seat's centre lands 10mm along the base top's u and "
    "5mm along its v, at (10, 5, 10); the third value lifts it off the face along n",
    "    b's frame is laid against a's: n opposed, v along v, u reversed, so b turns about the shared v: the lid "
    "lands upside down, its top at z=10 facing -z and its right (+x) face at x=-10 facing -x; measure which face "
    "is where (aicad measure lid.body.right.center) before naming one in a gap()",
    "    a point on a face from its edge: give it in the part's own axes, offset=xyz(x=..., z=h); by hand, a "
    "face's frame is at its centre, so a place e from the -u edge of a face W wide is offset u = e - W/2, except on "
    "a Shell's inner face (its frame is the outer face's, moved the wall in: level with the outer face's centre, "
    "not its own)",
    "    a pattern's [i] counts in the part's own axes: turned or turned over, [0] may sit at the other end in the "
    "world (aicad measure box.back.slots[0].center says where)",
    "  gap(a, b) and distance(a, b) read the nearest distance between the two faces as placed, whichever way "
    "they face (two outward faces of two walls give the distance between the walls); on a grooved or cut face "
    "the nearest point may be a lip of the groove: port the face you mean (the groove's floor) and check that",
)


# --- the frames reference -----------------------------------------------------------------------------


def _axial_rows() -> list[str]:
    """The `Datum.axial` table (axis, u, v, n), read from its
    `DEFAULT_FRAMES` rows, which the kernel tests pin."""
    rows = [("axis", "u", "v", "n")]
    for feature, _, n, u, v in DEFAULT_FRAMES:
        if feature.startswith('Datum.axial("'):
            rows.append((feature[len('Datum.axial("'):-2], u, v, n))
    widths = [max(len(row[i]) for row in rows) for i in range(4)]
    return ["    " + "  ".join(cell.ljust(w) for cell, w in zip(row, widths)).rstrip() for row in rows]


def _axis_rows() -> list[str]:
    """The `.at(..., axis=)` table (G2b): where the part's own +x, +y and +z
    go for each named axis, computed from `axis_frame`."""
    names = {v: k for k, v in AXIS_NAMES.items()}
    rows = [("axis", "the part's +x", "+y", "+z")]
    for axis in ("+x", "-x", "+y", "-y", "+z", "-z"):
        rows.append((axis, *(names[tuple(round(c) + 0.0 for c in d)] for d in axis_frame(axis))))
    return [f"    {a:<7}{x:<16}{y:<7}{z}" for a, x, y, z in rows]


# The `.at(..., axis=)` example, the assembly tests/core/test_at_axis.py builds (G2b spec §9.2).
AXIS_EXAMPLE = (
    '  self.rod = Rod(8*mm, length=100*mm).at(0*mm, 0*mm, 20*mm, axis="+y")       # y 0 to 100mm',
    '  self.motor = Nema(17).at(60*mm, 0*mm, 30*mm, axis="+y")                     # shaft toward +y, body behind it',
    '  self.servo = Servo("SG90").at(-60*mm, 0*mm, 30*mm, axis="+y", turn=90*deg)  # shaft toward +y',
)


def frames_text() -> str:
    """The frame conventions in one place (`aicad help frames`,
    `aicad://reference/frames`): directions, face frames, placement,
    datums and the default-pose frames; no trailing newline. Every frame row
    comes from `DEFAULT_FRAMES` (its `Datum.axial` rows too)."""
    offset, _, frame, axial = _datums()
    return "\n".join([
        "aicad frames: how u, v and n are chosen", "",
        "Where a face's (u, v) starts",
        "  a face's frame is at the centroid of the face's area: offset=(0, 0) is that point, not the middle of the "
        "part or of the outline. On a rectangle it is the middle; on any other face it is not",
        "  a Shell's inner(face) is the exception: its frame is the outer face's frame moved the wall in along n, so "
        "on a box H tall opened at the top, inner(front)'s origin is at z = H/2, the outer face's centre, not the "
        "middle of the inner face (which starts at the floor, a wall up); xyz avoids the question",
        "  e.g. an L-shaped plate of 100 x 60mm with arms 20mm wide: its end face's centroid is (38.6, 18.6)mm, "
        "11.4mm each way from the bounding box's middle (50, 30); a notch, one rounded corner or a hole off to one "
        "side shifts it the same way, so .on(plate.body.end, offset=(40*mm, 10*mm)) lands 40mm and 10mm from there, "
        "not from the corner",
        "  so for a feature at a place on such a face: measure the face's centre first (aicad measure "
        "plate.body.end.center) and offset from it, or put a Datum.frame(at=(x, y, z), normal=\"+z\") at the "
        "point you know (a corner, the outline's middle) and place .on() that, "
        "or give the point in the part's own axes: .on(face, offset=xyz(x=6.2*mm, y=-11.55*mm)); inspect shows "
        "the (u, v) it resolved to",
        "",
        "Directions",
        '  "+x" ... "-z" are the node\'s own axes (a part\'s or an assembly\'s); a general direction is (x, y, z) '
        "in them",
        "",
        "Face frames",
        "  n is the outward normal; v is the node's +z projected onto the face, or +y when n is along z; u = v x n, "
        "to your right as you face the face",
        "  a role names the face in the feature's placed orientation: a Box hung under a shelf has its top facing "
        "down",
        "",
        "Placement",
        "  .on(ref, offset=(u, v), lift, turn): the placed thing's +x, +y, +z land on ref's u, v, n (co-directed); "
        "turn is right-handed about n (counterclockwise seen from the n side)",
        "  .at(x, y, z, turn) is .on(self.origin, offset=(x, y), lift=z, turn=turn); .at(pose) takes one "
        "Pose(u, v, n, turn), on a sketch, a feature or a child part alike",
        "  joint(a, b): the two ports' frames face each other (n opposed), offset and turn in a's frame",
        *JOINT_WORKED,
        "",
        "Laying a part along an axis",
        '  .at(x, y, z, axis="+y") lays the part\'s own +z along +y ("+x" ... "-z", or a direction (x, y, z)); its +x '
        "goes to",
        "  the first of +x, +y, +z that is not parallel to the axis (for a direction, made square to it); turn= "
        "turns it about the axis, right-handed, from there",
        "  near ±x that choice jumps: a direction just off +x takes +x made square to it, which can lie anywhere "
        'around the axis (where "+x" itself takes +y); name the axis, or check the part\'s +x, when a computed '
        "direction may land near ±x",
        *_axis_rows(),
        *AXIS_EXAMPLE,
        "",
        "Datums",
        f"  {offset}: plane's frame moved h along its n; u and v as plane's",
        f"  {frame}: origin at (u, v, n) in ref's frame (the owner's origin by default); n along normal in the "
        "node's axes; u and v by the face-frame rule (v is the node's +z projected onto the plane, or +y when n is "
        "along z; u = v x n); then turned turn about n, right-handed",
        "  \"along z\" means within about 26deg of it (|n_z| > 0.9): a normal tilting past that turns u and v by up to "
        "180deg. For a tilted or computed normal (a blade, a propeller root) name the frame's up yourself: up=\"+y\" "
        "makes v that direction, square to n, at every tilt",
        f"  {axial}: the plane through an axis, origin at (x, y, z): v along axis, u radial, n = u x v; turn turns "
        "it right-handed about v",
        *_axial_rows(),
        '  Revolve(sketch.on(Datum.axial("+z"))) turns the sketch about the z axis (axis="v", the default)',
        "",
        "Default-pose frames (on the part's origin, no .on())",
        *_frame_rows(),
    ])


# --- the docs/guide section ---------------------------------------------------------------------------


def _code(text: str) -> str:
    return f"`{text}`" if text else ""


def features_markdown() -> str:
    """The "Features" section of docs/guide/features.md (between
    `<!-- features:start -->` and `<!-- features:end -->`), ending in a newline."""
    lines = [
        "## Features", "",
        "<!-- generated by aicad.reference.features_markdown(), the same as `aicad help features`; "
        "tests/test_reference.py checks it -->", "",
        "| feature | roles | aliases |", "|---|---|---|",
    ]
    for name, cls, _ in _features():
        head = _signature(cls.__init__, name)
        roles = ", ".join(_code(r) for r in _roles(cls))
        roles += "".join(f"; `{d.split(' -> ')[1]}` from `{d.split(' -> ')[0]}`" for d in _derived(cls))
        aliases = ", ".join(f"`{a}` = `{c}`" for a, c in _aliases(cls))
        lines.append(f"| `{head}` | {roles} | {aliases} |")
    lines += [
        "", "`edges_of=` and a shell's `openings` take a face, a whole feature, or a list of them: "
        "`Shell([self.body.top, self.body.bottom], 2 * mm)` is open at both ends.",
        "", "Every feature also has `.face(direction)`, its one role facing `+x` ... `-z` or `(x, y, z)` in the "
        "part's axes (within 45deg); a pattern's `[i]` is one instance, and a role on the pattern is every "
        "instance's.", "",
        f"{BOOLEANS_HEAD}:", "",
        "| boolean | roles | notes |", "|---|---|---|",
        f"| `{_signature(Cut.__init__, 'Cut')}` | {CUT_ROLES} | {CUT_NOTE} |",
        f"| `{TOOL_HEAD.split('  ')[0]}` (a part kind) | | {TOOL_NOTE} |",
        f"| `{_signature(meeting, 'meeting')}` | | {MEETING_NOTE} |",
        *(f"| `{name}` (a region) | | {note} |" for name, note in REGIONS), "", f"{REGION_NOTE}.", "",
        f"{KIT_HEAD}:", "", "| kit call | notes |", "|---|---|",
        *(f"| `{name}` | {note} |" for name, note in KIT_FUNCTIONS), "",
        "| datum (a frame, no faces) |", "|---|", *(f"| `{d}` |" for d in _datums()), "",
        "| sketch | keys (`side[key]`) |", "|---|---|", *(f"| `{sig}` | {keys} |" for _, sig, keys in _sketches()),
        "", "Placement of a sketch, a `Box` or `Cylinder`, or a child part: "
        + ", ".join(f"`{p}`" for p in _placement()) + ".", "",
        "| idiom | how |", "|---|---|", *(f"| {what} | `{how}` |" for what, how in IDIOMS), "",
        "Default-pose frames (on the part's origin, no `.on()`):", "",
        "| " + " | ".join(_FRAME_HEAD) + " |", "|---|---|---|---|---|",
        *("| " + " | ".join(_code(c) if c != "—" else c for c in row) + " |" for row in DEFAULT_FRAMES), "",
    ]
    return "\n".join(lines)
