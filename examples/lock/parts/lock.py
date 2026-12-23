"""The whiffletree lock: a pick-resistant cylinder lock whose tumblers average the key's cuts, clamped before they are
tested by a spring, behind a plug that is a clutch: aicad's lock example.

Intake:
- Purpose: a lock a picker cannot open by feel (given: "a new type of unpickable lock", "something never made
  before"). No keyed lock is unpickable in the absolute (given, Daniel 2026-12-03): the aim is that every try tells a
  picker exactly one bit, opened or not, so the only way in without the key is to try keys blind.
- Form: a 25mm plug in a 34mm housing, 58mm long, turned by a flat key 1.9mm thick; a tailpiece behind it throws the
  bolt (assumed: a euro-profile-sized cylinder's room, not its profile).
- Code: six cuts, eight depths 0.5mm apart, neighbouring cuts at most four steps apart (MACS 4, assumed: keeps a
  beam's tilt under 25deg); the true key `KEY` is aicad's pick, every neighbour pair within MACS.
- Process: the housing and the plug brass, turned and then EDM cut inside; the key, followers, beams, fence,
  clamp and shoes hardened stainless, wire-EDM cut (`process = "wire"`), the beams' pins pressed ground dowels; the
  plug's keyway, cavity and pockets, the housing's reliefs and the tailpiece's notch are blind, so no wire passes
  them: they are die-sunk (assumed; aicad has no die-sinking EDM, so the lints of the shop's cutter are allowed there).
- Springs are bought and drawn as no body: each is a `buy` row, its rate and travel named.
- Reviewed by another model (Gemini, via Daniel, 2026-12-03); what it found and what changed: the follower's tip was
  1.8mm wide on a 2mm land, 0.1mm from riding a flank under any axial key play (now 1.2mm, checked against 0.15mm of
  play); the clamp was one rigid bar, so the longest centre pin took the whole stack's force (now six shoes on their
  own springs, checked for even force); the tailpiece's rest 25deg ahead of the plug's is a lost-motion coupling
  held by the bolt's spring against a stop, now said, the stop still not drawn. aicad caught none of the three:
  issues #86 (contacts under play), #87 (load sharing across a rigid member), #84 (what holds a part at rest).

How picking works, and what this lock does about each channel (the principle; the checks below are its evidence):
1. Binding order. A pin lock's tumblers are loaded by the picker's tension one at a time, the worst-made first, so
   each can be felt and set in turn. Here the plug is a clutch: it turns free of the tailpiece until the fence's lug
   drops into the tailpiece's notch, so a tension wrench's torque goes into the plug's own stop and reaches no
   tumbler (`tension reaches no tumbler`; -o cut_3=2mm -o turn=115deg builds a wrong key turned to the stop, the
   tailpiece left at rest and every part clear).
2. Feeling a gate. Even untensioned, a tumbler that a sidebar presses on drags, and one sitting at its gate does not.
   Here the first 11.4deg of turn clamps every beam onto the cavity's wall (the clamp's pusher leaves its relief),
   and only past 15.4deg does the fence's pusher leave its own and press the fence in through a light spring: by the
   time anything tests a gate, nothing can move, and the fence's share of a clamped beam's hold (about 4%) is under
   what a hand can tell apart (`the clamp closes before the fence moves`, `the fence's drag hides under the clamp's`).
   Nothing unclamps until the plug is back under 11.4deg, where the fence is already out.
3. One cut, one tumbler. Even blind, a lock whose tumblers each read one cut can be worked one position at a time.
   Here no tumbler reads one cut: each beam rests on two neighbouring followers (the first on a fixed ledge and the
   first follower) and its centre pin, the gate, stands at the average of the two (a whiffletree), so moving one
   follower moves two gates.
4. The fence's force. A sidebar driven by the picker's own torque presses harder the harder they turn, which feeds
   impressioning and over-lifting. Here the fence is pushed by a 0.15N/mm spring through its pusher, whatever the
   torque (`the fence's force`).

Options considered:
1. The whiffletree lock (chosen): averaging beams, a clamp, a spring-limited fence and a clutch plug. Each try is a
   bit; the beams make the code a mix of the cuts, not a list of them.
2. A clamp-then-check pin lock: plain pin stacks, clamped before a spring fence tests them. It closes channels 1, 2
   and 4 but not 3, and pin stacks can be decoded by sight; the beams cost nothing more to make.
3. A failed-try counter: a ratchet stepped by each blocked fence that locks the plug after five tries until the true
   key resets it. It caps brute force, but a stranger with five wrong keys locks the owner out until they come with
   theirs, and it adds a mechanism aicad cannot yet time (issue #83). Left for a later pass.

The mechanism (mm, the plug's axes: z the lock's axis, the key in along -z from the front face at z 0; x toward the
beams; y toward the fence): the key's top edge has six lands 2mm wide at z -11.5 to -44 (6.5 apart), with 45deg flanks;
each land carries a follower (a 1.9 x 3 x 5mm slider) up through the web; each follower's pad carries the end pins of
two beams 0.9mm either side of its middle, so a beam spans 4.7mm pin to pin. The beams' centre pins (Ø1.5) run in slots
through both walls of the cavity: toward +y they meet the fence (a 2mm bar with a Ø1.7 hole at each true gate), toward
-y the clamp: a spine driven by its pusher and six shoes, one a beam, each on its own spring. The fence and the clamp
sit in pockets in the plug, each pushed by a pusher rod whose outer end rides the housing's bore and drops into a relief
there at rest: the clamp's relief ends 8deg past its pusher and the fence's 20deg, each with an 8deg ramp. At 25deg the
fence's lug, out the back of the plug, meets the tailpiece's notch: dropped, it drives the tailpiece on to 115deg; held
out, it passes 0.16mm clear over the hub.

What aicad checks: every part clear of every other at the pose (`no_interference`; turn the plug with -o turn=..., try
another key with -o cut_1=...); the true key's gates each within its hole's clearance and every other key the keyway
takes blocked, with the margin the nearest wrong key leaves (`only the true key opens`: `mech.every_ok` over `KEYS`, a
`mech.Space` of every cut under MACS; at the heavy level the true key and the three nearest wrong ones built with the
fence pushed home, `ForcedPlug`, and read for overlap); a tolerance budget for both (`tolerance budget`); the beams on
their pads and their centre pins in their slots at every key (`beams clear at every key`, each a `mech.every_ok` too);
the followers and beams placed by contact (`rests()`: each follower dropped on its land, each beam a rocker on its two
pads), their end pins on their pads at the key built read from the contacts (`beams on their pads`) and the gates as
rested where the code reads them; the clamp closing before the fence moves, each pusher's leading corner turned with
the plug (`plug_turn`, a `mech.Swing`) past its relief's ramp (`mech.event`, `mech.before_ok`); the tension path; the
fence's force and its drag; the keyspace (103,462 keys) and a brute-force estimate. Where aicad falls short, worked
round by hand: the pushers riding the reliefs (a cam cut in a bore, not solved: each pusher, and the clamp and fence
it drives, placed at two states from the angles `events()` gives, which the events read from the turn agree with,
issue #95), the tension path (one clearance, issue #84) and the tolerance stack (summed by hand, #85, and held to
the margins the code leaves over every key).

What it does not check: the tailpiece's rest stop, the plug's stop and its retainer (drawn as the housing's counterbore
and the tailpiece's disc only); the springs as bodies; attack by drilling, by the back of the door, or by copying a key;
the ramps' wear.

What still opens it: (a) brute force, one try at a time, no faster than a robot can set six followers and turn
(`brute force`); (b) a copy of the key, from a photo or an impression of the key itself; (c) destructive entry; (d)
a picker who can measure the clamp's hold to better than 4% while also moving a clamped beam through it, which this
model says a hand cannot.
"""
import math
from itertools import pairwise

from aicad import (
    Angle,
    Assembly,
    Cylinder,
    Datum,
    Extrude,
    Part,
    SignedLength,
    Sketch,
    buy,
    check,
    deg,
    mm,
    no_interference,
    rest_points,
    rests,
)
from aicad.kits import mech

# ---- the code ---------------------------------------------------------------------------------------------------
STEP = 0.5  # a key cut's depth step, mm
DEPTHS = 8  # cut depths 0..7
MACS = 4  # the most two neighbouring cuts may differ, in steps
KEY = (2, 6, 3, 7, 4, 1)  # the lock's code: the true key's cuts, 0 shallow .. 7 deep
LEDGE_D = 3.5  # the fixed ledge stands where a follower over a cut 3.5 steps deep would put its pad

# ---- the plug's section, mm, in the plug's axes ------------------------------------------------------------------
R_PLUG = 12.5  # the plug's radius
R_BORE = 12.55  # the housing's bore
TOP = -3.0  # an uncut key's top edge (x)
KEY_T = 1.9  # the key blade's thickness (y)
SLOT = 1.0  # the keyway's, followers' and beams' slot: y within +-SLOT
WEB = (-2.8, -2.0)  # the web between the keyway and the beams' cavity (x): the followers' guides
FOL_LEN = 5.0  # a follower's length: its pad stands FOL_LEN above the land it rides
FOL_W = 3.0  # a follower's width along z
TIP_W, TIP_H = 1.2, 0.8  # its tip: 0.4mm inside a land's edge each side, so it stays on the land, off the flanks,
# under the key's axial play (Gemini's review, 2026-12-03: 1.8mm wide left 0.1mm)
KEY_PLAY = 0.15  # the key's axial play in the plug, +- (assumed: its shoulder against the plug's face, worn)
LAND = 1.0  # half a land's width (z); the flanks rise at 45deg
PIN_R = 0.8  # a beam's end pins' radius
GAP = 0.9  # an end pin's offset from its pad's middle (two beams' pins share a pad)
PITCH = 6.5  # the followers' pitch along z
Z_LEDGE = -5.0
Z_FOL = [-11.5 - PITCH * i for i in range(6)]
SUPPORTS = [Z_LEDGE] + Z_FOL
CENTRES = [(SUPPORTS[i] + SUPPORTS[i + 1]) / 2 for i in range(6)]
HALF = PITCH / 2 - GAP  # half a beam's span, end pin to end pin: 2.35
CPIN_R = 0.75  # a beam's centre pin: the tumbler's gate
CPIN_Y = 3.0  # it reaches y +-3.0 from the beam's middle
BEAM_T = 1.6  # a beam's thickness (y)
WALL = (1.0, 1.8)  # the cavity's side walls (|y|), slotted for the centre pins
HOLE_R = 0.85  # the fence's holes: 0.1mm radial clearance on the centre pins
FIT = HOLE_R - CPIN_R  # how far off its hole a centre pin may stand and still pass
FENCE_T = 2.0
FENCE_OUT, FENCE_IN = 3.4, 2.0  # the fence's inner face (y): held out, and dropped
FENCE_X = (-2.5, 4.5)
FENCE_Z = (-46.0, -3.0)
POCKET = 0.02  # the fence's and the clamp's clearance in their pockets (x; the fence's front end in z)
LUG_X, LUG_Z = (-1.0, 1.0), (-53.5, -46.0)  # the fence's lug, out the back of the plug into the tailpiece's hub
SPINE = (-5.0, -4.2)  # the clamp's spine (y), closed: the pusher bears on its back
SHOE = (-3.6, -2.8)  # a clamp shoe (y), closed: one a beam, each on its own spring from the spine
SHOE_W = 5.0  # a shoe's width along z
CLAMP_OUT, CLAMP_IN = SHOE[1] - 0.4, SHOE[1]  # a shoe's face toward the pins (y), open and closed
CLAMP_SHIFT = 0.2  # closed, it pushes the beams 0.2mm toward +y, flat onto the cavity's wall
PUSH_R = 1.0  # the pushers: rods along y at x 0, z PUSH_Z
PUSH_Z = -24.0
FENCE_RELIEF, CLAMP_RELIEF = 2.0, 0.8  # how deep the housing's bore is relieved for each pusher: its travel
PUSH_IN = 12.45  # a pusher's outer end (|y|) riding the bore
FENCE_PUSH_GAP = 2.6  # the sensing spring's room between the fence and its pusher at rest: its free length
CLAMP_AT, FENCE_AT = 8.0, 20.0  # the angles (deg) past each pusher's rest where its relief's floor ends
RAMP = 8.0  # each relief's ramp back to the bore (deg)
PUSH_HALF = math.degrees(math.asin(PUSH_R / R_PLUG))  # a pusher's half-width seen from the axis (deg)
DROP = 25.0  # the turn where the fence has dropped (when it can) and its lug meets the tailpiece's notch: the
# tailpiece rests here, 25deg ahead of the plug's rest (a lost-motion coupling), held by the bolt's return spring
# against a stop in the housing (not drawn)
TURN_MAX = 115.0  # the plug's stop
HUB_R = 3.2  # the tailpiece's hub, under the lug

# ---- springs and forces (assumed: a light sensing spring, a stiff disc-spring stack) ---------------------------------
FENCE_RATE = 0.15  # N/mm, the fence's sensing spring
SHOE_RATE = 16.7  # N/mm, each clamp shoe's spring
SHOE_TOL = 0.01  # how much a shoe's travel varies (mm): a centre pin's length and a shoe's thickness, each +-0.005
MU = 0.15  # steel on steel, lightly oiled (typical: 0.1 to 0.2)
FORCE_JND = 0.07  # the least change in a held force a hand tells apart, ~7% (Jones 1989, Pang, Tan & Durlach 1991;
# recalled, unread)
TRY_S = 5.0  # seconds a picking rig needs to set six followers and turn once (assumed: a robot, not a hand)

# ---- tolerances, mm, each +- (assumed: wire EDM and ground pins) -------------------------------------------------
TOL = {"key land": 0.010, "follower length": 0.005, "beam pins' line": 0.005, "centre pin's slot (z)": 0.005,
       "fence hole": 0.010, "fence in its pocket": POCKET}
STACK = sum(TOL.values())  # mm: the worst case of them all at once, which every centre pin's margin must cover


def land(d):
    """The top (x) of a land cut d steps deep."""
    return TOP - STEP * d


LEDGE_X = land(LEDGE_D) + FOL_LEN  # the ledge's face (x): where a follower's pad over a cut LEDGE_D deep stands
PIN_LINES = (land(DEPTHS - 1) + FOL_LEN + PIN_R, land(0) + FOL_LEN + PIN_R)  # an end pin's centre (x) over the
# deepest and the shallowest cut: how far a centre pin runs in its slots


def gates(cuts):
    """The centre pins' heights (x) for a key's cuts (steps, any real): the code, as the lock is designed. Each beam
    rests on two pads (the ledge and follower 1 for beam 1), each pad FOL_LEN over its land, each end pin PIN_R over
    its pad, and its centre pin stands half way along the line through its end pins: their average. The fence's holes
    are cut here and every key is read here; the assembly places the followers and beams by contact (`rests()`), and
    `the rested gates stand where the code reads them` checks the two agree at the key built."""
    return [(a + b) / 2 + PIN_R for a, b in pairwise(pads(cuts))]


def pads(cuts) -> list:
    """The pads' heights (x) a key's beams rest on, the ledge's face first: each FOL_LEN over its land (the code)."""
    return [LEDGE_X] + [land(d) + FOL_LEN for d in cuts]


def tilts(cuts) -> float:
    """The steepest beam's tilt (deg) for a key's cuts, from the code: its end pins' heights over its span 2·HALF."""
    return max(math.degrees(math.asin(abs(a - b) / (2 * HALF))) for a, b in pairwise(pads(cuts)))


TRUE_GATES = gates(KEY)


def opens_by(cuts) -> float:
    """How far (mm) a key's worst centre pin stands inside its hole's clearance: 0 or more, the fence can drop; under
    0, the pin is that far over its hole's edge and the fence is blocked."""
    return FIT - max(abs(g - t) for g, t in zip(gates(cuts), TRUE_GATES))


def opens(cuts):
    """Whether every centre pin stands within its hole's clearance, so the fence can drop."""
    return opens_by(cuts) >= -1e-9


def macs(config) -> bool:
    """Whether a key's neighbouring cuts are each within MACS steps: the keyway's rule."""
    return all(abs(a - b) <= MACS for a, b in pairwise(config.values()))


# every cut key the keyway takes: DEPTHS depths a cut, neighbours within MACS (each a dict cut_1..cut_6 of steps)
KEYS = mech.Space(params={f"cut_{i + 1}": range(DEPTHS) for i in range(6)}, where=macs)
BLOCKED = 0.1  # mm: the least a wrong key's worst centre pin must stand past its hole's edge


def key_cuts(config) -> tuple:
    """A configuration of KEYS as a key's cuts (steps), in order."""
    return tuple(config.values())


def opens_margin(config):
    """`opens_by` for a configuration of KEYS, a length: the true key's pins' clearance in their holes, or how far a
    wrong key's worst pin stands past its hole's edge (negative)."""
    return opens_by(key_cuts(config)) * mm


def pads_margin(config):
    """How far inside a follower's pad (from its edge) a beam's end pin's contact stays at this key: the contact
    moves in from GAP as its beam tilts."""
    tilt = tilts(key_cuts(config))
    return (FOL_W / 2 - (GAP + HALF * (1 - math.cos(math.radians(tilt))))) * mm


def slots_margin(config):
    """How far a key's centre pins stay inside their slots' run (PIN_LINES, 0.1mm spare each end)."""
    g = gates(key_cuts(config))
    return min(min(g) - (PIN_LINES[0] - 0.1), (PIN_LINES[1] + 0.1) - max(g)) * mm


def forced_plug(config):
    """The plug turned past the fence's event with this key in and the fence pushed home whatever its gates: the
    geometry the code's verdict is read on (a wrong key's beams then stand in the fence's holes' way)."""
    return ForcedPlug(turn=60 * deg, **{k: v * STEP * mm for k, v in config.items()})


def key_profile(cuts):
    """The key blade's top edge, (z, x) points from the tip to the shoulder: lands 2mm wide, 45deg flanks, uncut
    TOP between."""
    def edge(z):
        return min([TOP] + [land(d) + max(0.0, abs(z - zc) - LAND) for d, zc in zip(cuts, Z_FOL)])
    zs = {-47.0, 4.0}
    for d, zc in zip(cuts, Z_FOL):
        zs |= {zc - LAND, zc + LAND, zc - LAND - (TOP - land(d)), zc + LAND + (TOP - land(d))}
    for (d1, z1), (d2, z2) in zip(zip(cuts, Z_FOL), zip(cuts[1:], Z_FOL[1:])):
        zs.add((land(d1) - land(d2) + z1 + z2) / 2)
    pts = [(z, edge(z)) for z in sorted(zs) if -47.0 <= z <= 4.0]
    keep = [pts[0]]
    for a, b in pairwise(pts[1:]):
        (z0, x0), (z1, x1) = keep[-1], a
        if abs((x1 - x0) * (b[0] - z1) - (b[1] - x1) * (z1 - z0)) > 1e-9:
            keep.append(a)
    keep.append(pts[-1])
    return keep


def ccw(points):
    """Points (mm floats) listed counterclockwise, as Sketch.polygon takes them, made Quantities."""
    area = sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(points, points[1:] + points[:1]))
    return [(x * mm, y * mm) for x, y in (points if area > 0 else points[::-1])]


def box(x0, x1, y0, y1, z0, z1, cut=False):
    """A box from (x0, y0, z0) to (x1, y1, z1), mm; a cut starts at z1 and runs down."""
    sk = Sketch.rect((x1 - x0) * mm, (y1 - y0) * mm).at((x0 + x1) / 2 * mm, (y0 + y1) / 2 * mm,
                                                       (z1 if cut else z0) * mm)
    return Extrude(sk, (z1 - z0) * mm, cut=cut)


def rod_y(part, name, x, z, r, y0, y1, cut=False):
    """Give `part` a round rod (or hole) `name` along y from y0 to y1 at (x, z), mm, on its own frame `name`_at."""
    frame = Datum.frame(at=(x * mm, (y1 if cut else y0) * mm, z * mm), normal="+y")
    setattr(part, f"{name}_at", frame)
    setattr(part, name, Extrude(Sketch.circle(r * mm).on(frame), (y1 - y0) * mm, cut=cut))


SUNK = "die-sunk by an electrode: blind, so no wire passes it (aicad has no die-sinking EDM process)"
WIRE_R = "the 0.15mm radius a 0.25mm wire leaves"


class Plug(Part):
    """The plug: a brass cylinder, turned, then die-sunk inside: the keyway, the followers' guides through the
    web, the beams' cavity over the ledge, the centre pins' slots through both walls, the fence's and the clamp's
    pockets (open to the back, where the fence and the clamp go in) and the pushers' bores."""

    def build(self):
        self.body = Cylinder(R_PLUG * mm, 50 * mm).at(0 * mm, 0 * mm, -50 * mm)
        self.flange = Cylinder(14 * mm, 1.5 * mm)
        self.keyway = box(-10.0, WEB[0], -SLOT, SLOT, -48.0, 1.5, cut=True)
        self.cavity = box(WEB[1], 6.5, -SLOT, SLOT, -46.5, -6.4, cut=True)
        self.over_ledge = box(LEDGE_X, 6.5, -SLOT, SLOT, -6.4, -4.0, cut=True)
        self.above_ledge = box(1.2, 6.5, -SLOT, SLOT, -4.0, -2.5, cut=True)
        for i, z in enumerate(Z_FOL):  # the followers' guides through the web
            setattr(self, f"guide_{i}", box(WEB[0], WEB[1], -SLOT, SLOT, z - FOL_W / 2 - 0.05, z + FOL_W / 2 + 0.05,
                                            cut=True))
        lo, hi = PIN_LINES[0] - CPIN_R - 0.1, PIN_LINES[1] + CPIN_R + 0.1
        for i, c in enumerate(CENTRES):  # the centre pins' slots through each wall: they locate each beam in z
            setattr(self, f"slot_f{i}", box(lo, hi, WALL[0], WALL[1], c - CPIN_R - 0.005, c + CPIN_R + 0.005,
                                            cut=True))
            setattr(self, f"slot_c{i}", box(lo, hi, -WALL[1], -WALL[0], c - CPIN_R - 0.005, c + CPIN_R + 0.005,
                                            cut=True))
        self.fence_pocket = box(FENCE_X[0] - POCKET, FENCE_X[1] + POCKET, WALL[1], 6.0, -50.0, FENCE_Z[1] + POCKET,
                                cut=True)
        self.clamp_pocket = box(FENCE_X[0] - 0.2, FENCE_X[1] + 0.2, -6.0, -WALL[1], -50.0, -2.5, cut=True)
        rod_y(self, "fence_bore", 0, PUSH_Z, PUSH_R + 0.05, 5.0, 13.0, cut=True)
        rod_y(self, "clamp_bore", 0, PUSH_Z, PUSH_R + 0.05, -13.0, -5.0, cut=True)
        # where each pusher's leading corner (its flat end bears on it, turning +z) meets the plug's surface: the
        # point whose turn through the housing's reliefs times the clamp and the fence (`Lock.channel_checks`)
        edge = math.sqrt(R_PLUG ** 2 - PUSH_R ** 2)
        self.clamp_edge_at = Datum.frame(at=(PUSH_R * mm, -edge * mm, PUSH_Z * mm), normal="-y")
        self.fence_edge_at = Datum.frame(at=(-PUSH_R * mm, edge * mm, PUSH_Z * mm), normal="+y")
        self.port("clamp_edge", self.clamp_edge_at)
        self.port("fence_edge", self.fence_edge_at)
        for code in ("cnc-undercut", "cnc-inside-corner", "cnc-pocket-depth"):
            self.allow(code, reason=f"its inside is {SUNK}")


def cut_steps(part):
    """A key's cuts in steps, from its six Length params."""
    return tuple(getattr(part, f"cut_{i + 1}").value / STEP for i in range(6))


class Key(Part):
    """A key: a 1.9mm hardened stainless blank, wire-EDM cut: its top edge cut at six lands, `cut_1` (nearest the
    bow) to `cut_6` deep, and a round bow with a ring hole."""

    process = "wire"
    material = "stainless_316"
    cut_1: SignedLength = KEY[0] * STEP * mm
    cut_2: SignedLength = KEY[1] * STEP * mm
    cut_3: SignedLength = KEY[2] * STEP * mm
    cut_4: SignedLength = KEY[3] * STEP * mm
    cut_5: SignedLength = KEY[4] * STEP * mm
    cut_6: SignedLength = KEY[5] * STEP * mm

    def build(self):
        self.blank_at = frame = Datum.frame(at=(0 * mm, -KEY_T / 2 * mm, 0 * mm), normal="+y")  # u = -x, v = +z
        pts = [(-x, z) for z, x in key_profile(cut_steps(self))] + [(9.5, 4.0), (9.5, -46.0), (8.5, -47.0)]
        self.blade = Extrude(Sketch.polygon(points=ccw(pts)).on(frame), KEY_T * mm)
        self.bow = Extrude(Sketch.circle(11 * mm).on(frame, offset=(6.25 * mm, 13.0 * mm)), KEY_T * mm)
        self.ring_at = Datum.frame(at=(-6.25 * mm, KEY_T / 2 * mm, 17.0 * mm), normal="+y")
        self.ring = Extrude(Sketch.circle(3.5 * mm).on(self.ring_at), KEY_T * mm, cut=True)
        self.allow("wire-corner", reason=f"a land's ends keep {WIRE_R}: a follower's tip stands 0.4mm inside them")


class Follower(Part):
    """A follower: a hardened stainless slider riding a land on its narrow tip, its pad carrying two beams' end
    pins. Its origin is its pad's middle."""

    process = "wire"
    material = "stainless_316"

    def build(self):
        self.body = box(TIP_H - FOL_LEN, 0, -KEY_T / 2, KEY_T / 2, -FOL_W / 2, FOL_W / 2)
        self.tip = box(-FOL_LEN, TIP_H - FOL_LEN, -KEY_T / 2, KEY_T / 2, -TIP_W / 2, TIP_W / 2)
        self.allow("wire-corner", reason=f"beside its tip's root stays {WIRE_R}; no key's land reaches it")


BEAM_PROFILE = [(-HALF, -0.5), (-1.0, -0.5), (-0.8, -1.0), (0.8, -1.0), (1.0, -0.5), (HALF, -0.5), (HALF, 0.5),
                (1.2, 2.0), (-1.2, 2.0), (-HALF, 0.5)]  # (u along the beam, v up from its pins' line), mm


class Beam(Part):
    """A whiffletree beam: a hardened stainless rocker plate with a ground pin pressed in at each end (resting on two
    pads) and a centre pin on the same line between them, so the centre pin stands at the average of its pads.
    Own axes: x up from the pins' line, y along the beam, z its thickness: the assembly lays it with axis="+y" and
    turns it by its tilt."""

    process = "wire"
    material = "stainless_316"

    def build(self):
        pts = [(v, -u) for u, v in BEAM_PROFILE]  # own x = v, own y = -u (laid along "+y", own y is the plug's -z)
        self.plate = Extrude(Sketch.polygon(points=ccw(pts)).at(0 * mm, 0 * mm, -BEAM_T / 2 * mm), BEAM_T * mm)
        self.end_a = Cylinder(PIN_R * mm, BEAM_T * mm).at(0 * mm, -HALF * mm, -BEAM_T / 2 * mm)
        self.end_b = Cylinder(PIN_R * mm, BEAM_T * mm).at(0 * mm, HALF * mm, -BEAM_T / 2 * mm)
        self.gate = Cylinder(CPIN_R * mm, 2 * CPIN_Y * mm).at(0 * mm, 0 * mm, -CPIN_Y * mm)
        self.allow("wire-path", on=self.gate, reason="a ground dowel, pressed into the plate the wire cuts")
        self.allow("wire-corner", reason=f"the plate's hollows keep {WIRE_R}; nothing seats in them")


class Fence(Part):
    """The fence: a hardened bar beside the beams with a hole at each true gate, pushed toward them by a light
    spring; its lug, out the back of the plug, meets the tailpiece's notch only when every hole has taken its pin.
    Built in the plug's axes, dropped."""

    process = "wire"
    material = "stainless_316"

    def build(self):
        self.bar = box(FENCE_X[0], FENCE_X[1], FENCE_IN, FENCE_IN + FENCE_T, FENCE_Z[0], FENCE_Z[1])
        self.lug = box(LUG_X[0], LUG_X[1], FENCE_IN, FENCE_IN + FENCE_T, LUG_Z[0], FENCE_Z[0])
        for i, (x, z) in enumerate(zip(TRUE_GATES, CENTRES)):
            rod_y(self, f"hole_{i}", x, z, HOLE_R, FENCE_IN, FENCE_IN + FENCE_T, cut=True)
        self.allow("wire-corner", reason=f"its lug's root keeps {WIRE_R}, clear of the tailpiece's notch")


class Clamp(Part):
    """The clamp's spine beside the beams on the other side: its pusher drives it 0.8mm in, and it presses each
    beam's shoe through that shoe's own spring. Built in the plug's axes, closed. (A single rigid bar, as first drawn,
    put the stack's whole force on the longest centre pin: Gemini's review, 2026-12-03.)"""

    process = "wire"
    material = "stainless_316"

    def build(self):
        self.bar = box(FENCE_X[0], FENCE_X[1], SPINE[0], SPINE[1], FENCE_Z[0], FENCE_Z[1])


class ClampShoe(Part):
    """A clamp shoe: a hardened block on its own spring from the spine, pressing one beam's centre pin flat onto the
    cavity's far wall, so each beam is clamped by its own spring whatever the others' pins measure. Built closed, its
    origin at its beam's z."""

    process = "wire"
    material = "stainless_316"

    def build(self):
        self.block = box(FENCE_X[0], FENCE_X[1], SHOE[0], SHOE[1], -SHOE_W / 2, SHOE_W / 2)


class FencePusher(Part):
    """The fence's pusher: a rod in a bore in the plug, its outer end riding the housing's bore; it loads the fence
    through the sensing spring between them; its own z along the plug's +y, from its inner end."""

    process = "turn"
    material = "stainless_316"

    def build(self):
        self.rod = Cylinder(PUSH_R * mm, 6.45 * mm)


class ClampPusher(Part):
    """The clamp's pusher, as the fence's on the other side (its own z along the plug's -y), driving the clamp's
    spine."""

    process = "turn"
    material = "stainless_316"

    def build(self):
        self.rod = Cylinder(PUSH_R * mm, (PUSH_IN - 5.0) * mm)


def events():
    """The turns (deg) where the clamp is closed, where the fence's pusher starts to move, and where it is fully in, by
    which the plug's build places the pushers (the bore cam is not solved, issue #95; `the clamp closes before the
    fence moves` reads the first two from the turn itself, `mech.event`):
    a pusher's flat end bears on its leading corner, which reaches the foot of its relief's ramp at the relief's end
    less the pusher's half-width, and the bore at the ramp's top."""
    return (CLAMP_AT + RAMP - PUSH_HALF, FENCE_AT - PUSH_HALF, FENCE_AT + RAMP - PUSH_HALF)


class PlugAssembly(Assembly):
    """The plug and what turns with it, in the plug's axes, at `turn`: the key in (its cuts `cut_1`..`cut_6`), the
    followers on its lands, the beams on the followers; the clamp closed past its event, the fence pushed past its,
    dropped into its gates if they all line up, else stopped on the centre pins."""

    turn: Angle = 0 * deg
    cut_1: SignedLength = KEY[0] * STEP * mm
    cut_2: SignedLength = KEY[1] * STEP * mm
    cut_3: SignedLength = KEY[2] * STEP * mm
    cut_4: SignedLength = KEY[3] * STEP * mm
    cut_5: SignedLength = KEY[4] * STEP * mm
    cut_6: SignedLength = KEY[5] * STEP * mm
    forced = False  # the fence pushed home into its gates whatever the key (`ForcedPlug`: the code's heavy proof)

    def build(self):
        t = self.turn.value
        cuts = cut_steps(self)
        closed_at, _, pushed_at = events()
        clamped, pushed = t >= closed_at, t >= pushed_at
        self.plug = Plug()
        self.key = Key(**{f"cut_{i + 1}": getattr(self, f"cut_{i + 1}") for i in range(6)})
        # each follower dropped onto its land; each beam, a rocker about its centre pin, onto its two pads (the
        # ledge's face for the first): each starts clear over an uncut key, and rests() settles it by contact
        self.followers = [Follower().at((TOP + FOL_LEN + 1.0) * mm, 0 * mm, z * mm) for z in Z_FOL]
        for f in self.followers:
            rests(f, on=[self.key], along="-x")
        shift = CLAMP_SHIFT if clamped else 0.0
        self.beams = [Beam().at((PIN_LINES[1] + 1.0) * mm, shift * mm, z * mm, axis="+y") for z in CENTRES]
        for i, b in enumerate(self.beams):
            first = self.plug.over_ledge.face("+x") if i == 0 else self.followers[i - 1].body.face("+x")
            rests(b, on=[[first], [self.followers[i].body.face("+x")]], along="-x", tilt="+z")
        stop = CPIN_Y + shift  # a blocked fence stops on the centre pins' ends
        fence_y = (0.0 if self.forced or opens(cuts) else stop - FENCE_IN) if pushed else FENCE_OUT - FENCE_IN
        self.fence = Fence().at(0 * mm, fence_y * mm, 0 * mm)
        self.clamp = Clamp().at(0 * mm, (0.0 if clamped else -CLAMP_RELIEF) * mm, 0 * mm)
        self.shoes = [ClampShoe().at(0 * mm, (0.0 if clamped else CLAMP_OUT - CLAMP_IN) * mm, c * mm)
                      for c in CENTRES]
        self.fence_pusher = FencePusher().at(0 * mm, (PUSH_IN - 6.45 + (0.0 if pushed else FENCE_RELIEF)) * mm,
                                             PUSH_Z * mm, axis="+y")
        self.clamp_pusher = ClampPusher().at(0 * mm, -(5.0 + (0.0 if clamped else CLAMP_RELIEF)) * mm, PUSH_Z * mm,
                                             axis="-y")
        self.dropped = pushed and opens(cuts)
        self.port("clamp_edge", self.plug.clamp_edge)
        self.port("fence_edge", self.plug.fence_edge)

    def checks(self):
        yield from self.rest_checks()
        loose = [self.key, self.fence, self.clamp, self.fence_pusher, self.clamp_pusher, *self.shoes]
        for i, f in enumerate(self.followers):
            yield no_interference(self.plug, f, name=f"follower {i + 1} in the plug")
            yield no_interference(self.key, f, name=f"follower {i + 1} on the key")
            for g in self.followers[i + 1:]:
                yield no_interference(f, g)
        for i, b in enumerate(self.beams):
            yield no_interference(self.plug, b, name=f"beam {i + 1} in the plug")
            for other in loose + self.followers + self.beams[i + 1:]:
                yield no_interference(b, other)
        for i, a in enumerate(loose):
            yield no_interference(self.plug, a)
            for b in loose[i + 1:]:
                yield no_interference(a, b)


    def rest_checks(self):
        """The beams as rested, read from their contacts (`rest_points`): each end pin on its pad (the ledge's face for
        beam 1's first), and each centre pin, half way between its end pins' centres (each PIN_R over its contact),
        where the code reads it (`gates`)."""
        t = math.radians(self.turn.value)  # the contacts are world points: back into the plug's axes

        def plug_x(p):
            return p[0].value * math.cos(t) + p[1].value * math.sin(t)

        cuts = cut_steps(self)
        off, where, drift = 0.0, None, 0.0
        for i, (b, code) in enumerate(zip(self.beams, gates(cuts))):
            sides = [(self.plug, (-6.4, -4.0)) if i == 0 else (self.followers[i - 1], None), (self.followers[i], None)]
            centres = []
            for support, span in sides:
                points = rest_points(b, on=support)
                z = sum(p[2].value for p in points) / len(points)
                if span is None:  # a follower's pad: its middle at the follower's z
                    middle = Z_FOL[self.followers.index(support)]
                    o = abs(z - middle)
                else:  # the ledge's face
                    o = 0.0 if span[0] <= z <= span[1] else math.inf
                if o > off:
                    off, where = o, f"beam {i + 1} on {support.path}"
                centres.append(sum(plug_x(p) for p in points) / len(points) + PIN_R)
            drift = max(drift, abs(sum(centres) / 2 - code))
        yield check("beams on their pads", off <= FOL_W / 2, measured=off * mm,
                    expected=f"<= {FOL_W / 2}mm off a pad's middle, each end pin's contact as rested at this key (the "
                             f"worst {where})")
        yield check("the rested gates stand where the code reads them", drift <= 1e-3, measured=drift * mm,
                    expected="<= 0.001mm between each centre pin as rested and its height in gates(), the code")


class ForcedPlug(PlugAssembly):
    """The plug with its fence pushed home into its gates whatever the key: `forced_plug`'s, the geometry the code's
    verdict is read on at the heavy level (`only the true key opens`)."""

    forced = True


class Housing(Part):
    """The housing: a brass cylinder, turned, with the plug's bore, a counterbore for its flange, and a relief in the
    bore round each pusher's rest, ramped at its end (die-sunk)."""

    process = "turn"

    def build(self):
        self.body = Cylinder(17 * mm, 59.5 * mm).at(0 * mm, 0 * mm, -58 * mm)
        self.bore = Extrude(Sketch.circle(R_BORE * mm).at(0 * mm, 0 * mm, 1.5 * mm), 60 * mm, cut=True)
        self.counterbore = Extrude(Sketch.circle(14.1 * mm).at(0 * mm, 0 * mm, 1.5 * mm), 1.5 * mm, cut=True)
        self.fence_relief, (fence_foot, _) = relief(90.0, FENCE_AT, R_BORE + FENCE_RELIEF)
        self.clamp_relief, (_, clamp_top) = relief(-90.0, CLAMP_AT, R_BORE + CLAMP_RELIEF)
        # where the plug's events are read (`Lock.channel_checks`): the half-plane through the axis at the fence
        # relief's ramp foot (its pusher starts in) and at the clamp relief's ramp top (its pusher is home), each
        # normal toward +turn
        self.fence_ramp_foot_at = ramp_datum(fence_foot)
        self.clamp_ramp_top_at = ramp_datum(clamp_top)
        self.port("fence_ramp_foot", self.fence_ramp_foot_at)
        self.port("clamp_ramp_top", self.clamp_ramp_top_at)
        self.allow("turn-off-axis", reason=f"the reliefs in its bore are {SUNK}")
        self.axis_at = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        self.port("axis", self.axis_at)


def relief(at, end, r, back=6.0):
    """A pocket in the housing's bore round a pusher resting at angle `at` (deg): radius r from `back` degrees behind
    it to `end` past it, then a ramp back to the bore over RAMP degrees; over the pushers' z. `(cut, (foot, top))`:
    the cut and its ramp's foot and top (deg about the axis)."""
    pts = []
    a0, a1 = at - back - PUSH_HALF, at + end
    n = 12
    for k in range(n + 1):
        a = math.radians(a0 + (a1 - a0) * k / n)
        pts.append((r * math.cos(a), r * math.sin(a)))
    a2 = math.radians(a1 + RAMP)
    pts.append((R_BORE * math.cos(a2), R_BORE * math.sin(a2)))
    for k in range(n, -1, -1):
        a = math.radians(a0 + (a1 + RAMP - a0) * k / n)
        pts.append((12.0 * math.cos(a), 12.0 * math.sin(a)))
    sk = Sketch.polygon(points=ccw(pts)).at(0 * mm, 0 * mm, (PUSH_Z + 2.0) * mm)
    return Extrude(sk, 4.0 * mm, cut=True), (a1, a1 + RAMP)


def ramp_datum(angle):
    """The half-plane through the axis at `angle` (deg) as a frame on the bore at the pushers' z, its normal toward
    +turn: what a pusher's leading corner reaches as the plug turns it there."""
    a = math.radians(angle)
    return Datum.frame(at=(R_BORE * math.cos(a) * mm, R_BORE * math.sin(a) * mm, PUSH_Z * mm),
                       normal=(-math.sin(a), math.cos(a), 0.0))


class Tailpiece(Part):
    """The tailpiece: a hub behind the plug with the notch the fence's lug drops into, a disc, and the arm that throws
    the bolt. Its notch faces +y in its own axes."""

    material = "stainless_316"

    def build(self):
        self.hub = Cylinder(HUB_R * mm, 3.5 * mm).at(0 * mm, 0 * mm, -54.0 * mm)
        self.notch = box(LUG_X[0] - 0.15, LUG_X[1] + 0.15, FENCE_IN - 0.1, HUB_R + 0.1, -53.6, -50.5, cut=True)
        self.disc = Cylinder(12.0 * mm, 5.0 * mm).at(0 * mm, 0 * mm, -59.0 * mm)
        self.arm = box(0.0, 25.0, -2.0, 2.0, -64.0, -59.0)
        self.allow("cnc-inside-corner", reason=f"the notch is {SUNK}")


class Lock(Assembly):
    """The whiffletree lock: the housing, the plug turned `turn` (0 to 115deg) with a key cut `cut_1`..`cut_6` deep
    in it (the true key by default), and the tailpiece, driven by the plug only once the fence has dropped."""

    turn: Angle = 0 * deg
    cut_1: SignedLength = KEY[0] * STEP * mm
    cut_2: SignedLength = KEY[1] * STEP * mm
    cut_3: SignedLength = KEY[2] * STEP * mm
    cut_4: SignedLength = KEY[3] * STEP * mm
    cut_5: SignedLength = KEY[4] * STEP * mm
    cut_6: SignedLength = KEY[5] * STEP * mm

    def build(self):
        t = self.turn.value
        self.housing = Housing()
        cuts = {f"cut_{i + 1}": getattr(self, f"cut_{i + 1}") for i in range(6)}
        self.inner = PlugAssembly(turn=self.turn, **cuts).at(0 * mm, 0 * mm, 0 * mm, turn=self.turn)
        driven = opens(cut_steps(self)) and t >= DROP
        self.tail = Tailpiece().at(0 * mm, 0 * mm, 0 * mm, turn=(t if driven else DROP) * deg)
        # the plug's turn, as the one motion it is: what the events read (its pushers ride the housing's reliefs, a
        # cam in a bore aicad does not solve: they are placed by hand at each state, `events()`)
        self.plug_turn = mech.Swing(self.inner, about=self.housing.axis, range=(0 * deg, TURN_MAX * deg), at=self.turn)

    def checks(self):
        yield no_interference(self.housing, self.inner)
        yield no_interference(self.inner, self.tail)
        yield no_interference(self.housing, self.tail)
        yield from self.code_checks()
        yield from self.channel_checks()
        yield from self.springs()

    def code_checks(self):
        """The code over every key (KEYS, `mech.every_ok`): only the true key opens, every wrong key blocked by at least
        BLOCKED (the nearest one's margin named), and at heavy the true key and the nearest wrong ones built with the
        fence pushed home, read for overlap; the tolerance budget against those margins; the beams on their pads and
        in their slots at every key; the keyspace and brute force."""
        # every wrong key blocked by BLOCKED at least, and the true key's pins clear of their holes' edges by the
        # whole tolerance stack
        yield mech.every_ok("only the true key opens", KEYS, opens_margin, expect="one", margin=BLOCKED * mm,
                            clear=STACK * mm, what="key", heavy=forced_plug)
        # the budget against the margins the code leaves, read over every key: the true key's clearance, and the
        # nearest wrong key's distance past its hole's edge
        code = KEYS.scan(opens_margin)
        fit, nearest = code.least[0][0], -code.closest[0][0]
        stack = ", ".join(f"{k} {v}" for k, v in TOL.items())
        yield check("tolerance budget: the true key opens", STACK <= fit, measured=STACK * mm,
                    expected=f"<= {fit:.3g}mm, the true key's pins' clearance in their holes (worst case: {stack})")
        yield check("tolerance budget: one step off is blocked", STACK < nearest, measured=STACK * mm,
                    expected=f"< {nearest:.3g}mm, the nearest wrong key's pin past its hole's edge, over every key "
                             f"(only the true key opens)")
        margin = LAND - TIP_W / 2 - KEY_PLAY
        yield check("follower tips stay on their lands under the key's play", margin >= 0.1, measured=margin * mm,
                    expected=f">= 0.1mm from a flank's foot with the key {KEY_PLAY}mm off either way")
        shoulder = TIP_H - (FOL_W / 2 + KEY_PLAY - LAND)  # the 45deg flank's height under a follower's shoulder
        yield check("follower shoulders clear the flanks under the key's play", shoulder >= 0.1,
                    measured=shoulder * mm, expected=">= 0.1mm")
        # the code's, over every key (#82): the rested "beams on their pads" reads this key's
        yield mech.every_ok("beams clear at every key: on their pads", KEYS, pads_margin, expect="all", margin=0 * mm,
                            what="key")
        yield check("beams clear at every key: neighbours' pins", 2 * GAP - 2 * PIN_R > 0,
                    measured=(2 * GAP - 2 * PIN_R) * mm, expected="> 0, the least (level beams: tilting parts them)")
        yield mech.every_ok("beams clear at every key: centre pins in their slots", KEYS, slots_margin, expect="all",
                            margin=0 * mm, what="key")
        n = len(KEYS)
        hours = n / 2 * TRY_S / 3600
        yield check("brute force: keyspace", n >= 100_000, measured=n, expected=">= 100,000 keys")
        yield check("brute force: a robot's mean time to open", hours >= 24, measured=f"{hours:.0f}h",
                    expected=f">= 24h at {TRY_S:.0f}s a try, half the keyspace")

    def channel_checks(self):
        """The picker's channels: the clamp closes before the fence moves (each pusher's leading corner turned with the
        plug past its relief, `mech.event`); the tension path; the fence's drag."""
        # the clamp is home when its pusher's corner tops its relief's ramp; the fence starts in when its pusher's
        # corner leaves its relief's floor: each where the housing's relief puts it (`relief`, its ports)
        clamp = mech.event("the clamp closes", self.plug_turn, self.inner.clamp_edge,
                           reaches=self.housing.clamp_ramp_top)
        fence = mech.event("the fence moves", self.plug_turn, self.inner.fence_edge,
                           reaches=self.housing.fence_ramp_foot)
        yield mech.before_ok(clamp, fence, name="the clamp closes before the fence moves")
        x = max(abs(v) for v in LUG_X)
        clear = (CPIN_Y + CLAMP_SHIFT) - math.sqrt(HUB_R ** 2 - x ** 2)
        yield check("tension reaches no tumbler: a held-out lug clears the hub", clear > 0.05, measured=clear * mm,
                    expected="> 0.05mm: the plug's torque goes to its stop, not through the fence")

    def springs(self):
        """The springs' forces, from their rates and travels; the fence's drag against the clamp's hold."""
        squeeze = CLAMP_RELIEF - (CLAMP_IN - CLAMP_OUT)  # a shoe's spring, by the spine's travel past its shoe's
        least, most = SHOE_RATE * (squeeze - SHOE_TOL), SHOE_RATE * (squeeze + SHOE_TOL)
        clamp = 6 * SHOE_RATE * squeeze
        blocked = FENCE_PUSH_GAP - (PUSH_IN - 6.45 - (CPIN_Y + CLAMP_SHIFT + FENCE_T))
        fence = FENCE_RATE * blocked
        hold = 2 * MU * least  # the least-clamped beam, held by friction at both its faces
        yield check("each beam clamped by its own spring", least >= 0.9 * most, measured=f"{least:.2f} to {most:.2f}N",
                    expected=f">= 90% of the most, over +-{SHOE_TOL}mm of pin and shoe")
        drag = 2 * MU * fence  # what the fence adds to one beam it bears on
        yield check("the fence's force (whatever the torque)", fence <= 0.5, measured=f"{fence:.2f}N",
                    expected="<= 0.5N: a 0.15N/mm spring compressed by the pusher's spare travel")
        yield check("the fence's drag hides under the clamp's hold", drag / hold < FORCE_JND,
                    measured=f"{100 * drag / hold:.1f}%", expected=f"< {100 * FORCE_JND:.0f}% (a hand's least "
                    f"noticeable change), a beam held {hold:.1f}N")
        ramp = math.atan(CLAMP_RELIEF / (R_BORE * math.radians(RAMP)))
        torque = clamp * math.tan(ramp) * R_BORE / 1000
        yield check("the key's turning torque to close the clamp", torque <= 0.5, measured=f"{torque:.2f}N·m",
                    expected="<= 0.5N·m (a car key's, typical)")
        yield buy("compression spring 0.15N/mm, 4mm free, Ø1.8 (stainless)", 1, why="the fence's sensing spring")
        yield buy("compression spring 0.05N/mm, Ø1.5 (stainless)", 1, why="the fence's return spring, out at rest")
        yield buy("compression spring 16.7N/mm, 1mm free, Ø2 (stainless)", 6, why="each clamp shoe's, from the spine")
        yield buy("compression spring 0.2N/mm, Ø1.5 (stainless)", 6, why="each follower held down on the key")
        yield buy("leaf spring comb, 6 fingers, 0.05mm stainless", 1, why="the beams held down on their pads")


__main_part__ = Lock
