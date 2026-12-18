"""The oil pump: a gerotor in a cast aluminium housing on the block's front face, round the crank's seal journal.

`OilPumpHousing`: EN AC-42100 (A356) die cast, its pattern drawn forward (-x); its back face, front face, foot and the
rotors' cavity machined; the kidney ports, the drillings between them, the filter's boss and the block's gallery, and
the plugs' and the bolts' holes drilled (model/lubrication/dims.py has the oil's path through it). `PumpPlate`: the
cavity's back wall, a 5mm steel plate between the housing and the block, carrying the gallery's O-ring (a face gland).
`InnerRotor` (on the crank's flats: a child of the crank) and `OuterRotor` (sintered steel, in the cavity's bore):
the gerotor (`model/lubrication/gerotor.py`). All in the engine's axes but the inner rotor, in the crank's."""
import math

from aicad import (
    M8,
    Angle,
    Datum,
    Draft,
    Extrude,
    Fillet,
    Holes,
    Part,
    Revolve,
    Sketch,
    deg,
    hole,
    mm,
    thread,
)
from aicad.kits import fluid
from model.crank.dims import NOSE_SEAL_D, PUMP_FLATS, SEAL_D
from model.dims import BLOCK_FRONT, SUMP_Z
from model.frames import auto, axial, frame, pattern
from model.lubrication.dims import (
    CAVITY_BACK,
    CAVITY_FRONT,
    ECC,
    FILTER_THREAD,
    FILTER_Y,
    FILTER_Z,
    FRONT_BOLT_X,
    GALLERY_MOUTH,
    GEN_R,
    GROOVE,
    HOUSING_BACK,
    HOUSING_BOLTS,
    HOUSING_FRONT,
    INLET,
    KIDNEY_D,
    KIDNEY_FRONT,
    LEDGE,
    NIPPLE_IN,
    OUTER_D,
    OUTLET,
    OUTLINE,
    PICKUP_Y,
    PORT_D,
    PORT_X,
    RETURN_D,
    RETURN_X,
    ROLLER_R,
    ROTOR_W,
    SIDE_PLUG,
    SIDE_Y,
    SUMP_BOLT_Y,
    SUMP_FRONT_BOLTS,
    TOP_PLUG,
    TOP_Z,
)
from model.lubrication.gerotor import OUTER_LOBES, inner_profile, outer_lobes
from model.timing.cover import LOWER_POSTS

GALLERY_GLAND = fluid.Gland(fluid.oring(20 * mm, 2.5 * mm), "face", 24.5 * mm)  # round the gallery's mouth
PICKUP_GLAND = fluid.Gland(fluid.oring(15.5 * mm, 2 * mm), "face", 19 * mm)   # the pickup's flange
PICKUP_BOLTS = (-19.0, 19.0)    # the pickup flange's two M6 either side of its port, along y
DRAFT = 1.5             # the die's draft on the housing's cast sides (deg)
FILLET = 3.0            # the cast inside corners' fillets
CONCAVE = (2, 5, 6, 9)  # OUTLINE's inside corners (each between its sides k - 1 and k)



def outline_sketch():
    return Sketch.polygon(points=[(y * mm, z * mm) for y, z in OUTLINE])


class OilPumpHousing(Part):
    process = "cast"
    material = "aluminium_a356"
    pull_direction = (-1, 0, 0)

    def build(self):
        front = auto(self, HOUSING_FRONT, 0, 0, "+x")
        self.body = Extrude(outline_sketch().on(front), (HOUSING_BACK - HOUSING_FRONT) * mm)
        # the ledge forward under the belt, where the sump's front flange bolts on
        lx, lz = LEDGE
        self.ledge = Extrude(Sketch.rect(156 * mm, (lz - SUMP_Z) * mm).on(  # y -70 to 86: clear of the filter, and
            auto(self, lx, 0, 0, "+x"), offset=(8 * mm, ((lz + SUMP_Z) / 2) * mm)), (HOUSING_FRONT - lx) * mm)  # in
        # from the body's side
        # the die's draft: the cast sides narrow forward from the back face (the ledge's from the front face); the
        # foot (the sump's face) is machined flat
        self.draft = Draft([self.body.side[k] for k in range(len(OUTLINE) - 1)], DRAFT * deg, neutral=self.body.end)
        self.ledge_draft = Draft([self.ledge.side["+u"], self.ledge.side["-u"], self.ledge.side["+v"]], DRAFT * deg,
                                 neutral=frame(self, "front_plane", HOUSING_FRONT, 0, 0, "+x"))
        for k in CONCAVE:
            setattr(self, f"corner_{k}", Fillet(FILLET * mm, edges_between=(self.body.side[k - 1], self.body.side[k])))
        # the rotors' cavity, machined into the back face about the outer rotor's centre; the crank's bore
        self.cavity = Holes(OUTER_D * mm, depth=ROTOR_W * mm).through(auto(self, HOUSING_BACK, 0, ECC, "+x"))
        self.crank_bore = Holes(SEAL_D * mm).through(auto(self, HOUSING_FRONT, 0, 0, "-x"))  # the front seal's
        # the kidney ports in the cavity's front wall, and the drillings that meet them
        self.inlet_port = Holes(KIDNEY_D * mm, depth=(CAVITY_FRONT - KIDNEY_FRONT) * mm).through(
            auto(self, CAVITY_FRONT, INLET[0], INLET[1], "+x"))
        self.outlet_port = Holes(KIDNEY_D * mm, depth=(CAVITY_FRONT - KIDNEY_FRONT) * mm).through(
            auto(self, CAVITY_FRONT, OUTLET[0], OUTLET[1], "+x"))
        self.inlet = Holes(PORT_D * mm).through(auto(self, PORT_X, PICKUP_Y, SUMP_Z, "-z"))
        side = thread.metric(SIDE_PLUG.split()[-1])
        frame(self, "outlet_at", PORT_X, SIDE_Y, OUTLET[1], "-y")
        self.outlet = Holes(PORT_D * mm).through(self.outlet_at)
        self.outlet_tap = Holes(hole.tapped(side), depth=14 * mm).through(self.outlet_at)
        # the spin-on filter's boss: the feed from the outlet's drilling into the groove's top, the groove, the
        # nipple's thread, and the return from its bore to the return's cross drilling
        self.feed = Holes(PORT_D * mm).through(auto(self, HOUSING_FRONT, FILTER_Y, OUTLET[1], "-x"))
        filter_at = auto(self, HOUSING_FRONT, FILTER_Y, FILTER_Z, "-x")
        self.groove = Holes(2 * GROOVE[1] * mm, depth=3 * mm).through(filter_at)
        self.groove_core = Extrude(Sketch.circle(GROOVE[0] * mm).on(auto(self, HOUSING_FRONT, 0, 0, "+x"),
                                                                      offset=(FILTER_Y * mm, FILTER_Z * mm)), 3 * mm)
        self.nipple_tap = Holes(hole.tapped(thread.unified(FILTER_THREAD), thread_length=NIPPLE_IN * mm),
                                depth=(NIPPLE_IN + 2) * mm).through(filter_at)  # the nipple's whole 18mm threaded
        self.return_ = Holes(RETURN_D * mm, depth=(RETURN_X - HOUSING_FRONT + RETURN_D / 2) * mm).through(filter_at)
        gy, gz = GALLERY_MOUTH
        frame(self, "return_at", RETURN_X, SIDE_Y, FILTER_Z, "-y")
        # until="all": from its plugged mouth to its depth through the return's drilling on to the riser, as meant
        self.return_cross = Holes(RETURN_D * mm, depth=(gy - SIDE_Y + RETURN_D / 2) * mm,
                                  until="all").through(self.return_at)
        self.return_tap = Holes(hole.tapped(side), depth=14 * mm).through(self.return_at)
        frame(self, "riser_at", RETURN_X, gy, TOP_Z, "+z")
        self.riser = Holes(RETURN_D * mm, depth=(TOP_Z - FILTER_Z + RETURN_D / 2) * mm).through(self.riser_at)
        self.riser_tap = Holes(hole.tapped(thread.metric(TOP_PLUG.split()[-1])), depth=12 * mm).through(self.riser_at)
        self.gallery_link = Holes(RETURN_D * mm, depth=(HOUSING_BACK - RETURN_X + RETURN_D / 2) * mm).through(auto(self, HOUSING_BACK, gy, gz, "+x"))
        # the bolts: through to the block; the pickup's flange's and the sump's into the foot
        bolt_holes_at_f, bolt_holes_at_o = pattern(self, "bolt_holes_at", (HOUSING_FRONT, 0, 0), "-x",
            [(HOUSING_FRONT, y, z) for y, z in HOUSING_BOLTS])
        self.bolt_holes = Holes(hole.clearance(M8), at=bolt_holes_at_o).through(bolt_holes_at_f)
        m6 = thread.metric("M6")
        pickup_taps_at_f, pickup_taps_at_o = pattern(self, "pickup_taps_at", (0, 0, SUMP_Z), "-z",
            [(PORT_X, PICKUP_Y + dy, SUMP_Z) for dy in PICKUP_BOLTS])
        self.pickup_taps = Holes(hole.tapped(m6, thread_length=15 * mm), depth=18 * mm, at=pickup_taps_at_o).through(pickup_taps_at_f)
        sump_taps_at_f, sump_taps_at_o = pattern(self, "sump_taps_at", (0, 0, SUMP_Z), "-z",
            [(-206.0, s * SUMP_BOLT_Y, SUMP_Z) for s in (1, -1)] + [(FRONT_BOLT_X, y, SUMP_Z) for y in SUMP_FRONT_BOLTS])
        self.sump_taps = Holes(hole.tapped(m6), depth=12 * mm, at=sump_taps_at_o).through(sump_taps_at_f)
        cover_taps_at_f, cover_taps_at_o = pattern(self, "cover_taps_at", (HOUSING_FRONT, 0, 0), "-x",
            [(HOUSING_FRONT, y, z) for y, z in LOWER_POSTS[1:]])
        self.cover_taps = Holes(hole.tapped(m6, thread_length=12 * mm), depth=15 * mm, at=cover_taps_at_o).through(cover_taps_at_f)
        self.machined(self.body.start, self.body.end, self.ledge.start, self.ledge.side["-v"],
                      self.body.side[len(OUTLINE) - 1], self.groove_core.side, self.groove_core.end)
        # the outer rotor's axis, the cavity's: what it turns about (the engine's tied `mech.Swing`)
        self.port("rotor_axis", frame(self, "rotor_at", HOUSING_BACK, 0, ECC, "+x"))
        self.allow("hole-edge", on=self.cavity, reason="the crank's bore and the kidney ports open into the rotors' "
                   "cavity by design")
        for name in ("inlet_port", "outlet_port", "inlet", "outlet", "feed", "groove", "return_", "return_cross",
                     "riser", "gallery_link", "nipple_tap"):
            self.allow("hole-edge", on=getattr(self, name), reason="the oil's drillings meet each other and the "
                       "ports by design")

    @property
    def designation(self) -> str:
        return "oil pump housing, EN AC-42100 die cast"


class PumpPlate(Part):
    """The pump's back plate: 5mm steel, the housing's outline, between the housing and the block's front face; the
    crank's bore, the gallery's hole with its O-ring's face groove on the block's side, the housing's bolts."""

    process = "cut"
    material = "steel"

    def build(self):
        self.plate = Extrude(outline_sketch().on(auto(self, HOUSING_BACK, 0, 0, "+x")), (BLOCK_FRONT - HOUSING_BACK) * mm)
        self.crank_bore = Holes(NOSE_SEAL_D * mm).through(auto(self, BLOCK_FRONT, 0, 0, "+x"))
        gy, gz = GALLERY_MOUTH
        self.gallery_hole = Holes(RETURN_D * mm).through(auto(self, BLOCK_FRONT, gy, gz, "+x"))
        self.gland = Revolve(GALLERY_GLAND.section(0 * mm).on(axial(self, '+x', BLOCK_FRONT, gy, gz)), cut=True)
        self.allow("cut-profile", on=self.gland, reason="the O-ring's face groove is milled after the plate is cut")
        bolt_holes_at_f, bolt_holes_at_o = pattern(self, "bolt_holes_at", (BLOCK_FRONT, 0, 0), "+x",
            [(BLOCK_FRONT, y, z) for y, z in HOUSING_BOLTS])
        self.bolt_holes = Holes(hole.clearance(M8), at=bolt_holes_at_o).through(bolt_holes_at_f)

    @property
    def designation(self) -> str:
        return "oil pump back plate, 5mm DC01"


class OuterRotor(Part):
    """The gerotor's outer rotor: sintered steel, nine lobes (its bore's circles), turning in the cavity's bore about
    a centre ECC above the crank's, `turn` from where it stands at crank 0 (the engine turns it 8/9 of the crank,
    `gerotor.RATIO`: a tied `mech.Swing`)."""

    process = "none"
    material = "steel"
    turn: Angle = 0 * deg

    def build(self):
        at = auto(self, CAVITY_FRONT, 0, 0, "+x")
        self.ring = Extrude(Sketch.circle(OUTER_D / 2 * mm).on(at, offset=(0 * mm, ECC * mm)), ROTOR_W * mm)
        self.bore = Extrude(Sketch.circle(GEN_R * mm).on(auto(self, CAVITY_BACK, 0, 0, "+x"), offset=(0 * mm, ECC * mm)),
                            ROTOR_W * mm, cut=True)
        for k, (y, z) in enumerate(outer_lobes(math.radians(self.turn.value))):
            setattr(self, f"lobe_{k}", Extrude(Sketch.circle(ROLLER_R * mm).on(at, offset=(y * mm, z * mm)),
                                               ROTOR_W * mm))

    @property
    def designation(self) -> str:
        return f"gerotor outer rotor, {OUTER_LOBES} lobes, Ø{OUTER_D:g} x {ROTOR_W:g}"


FLAT_FILL = (3.0, 20.0)  # the inner rotor's flats' fill, across (from the flat out) and along the flat


class InnerRotor(Part):
    """The gerotor's inner rotor: sintered steel, eight lobes, on the crank's seal journal's two flats (its bore the
    journal's circle less the flats). Built in the crank's axes (its own x, y the engine's y, z; z the engine's x)."""

    process = "none"
    material = "steel"

    def build(self):
        self.plane_at = at = Datum.frame(at=(0 * mm, 0 * mm, CAVITY_FRONT * mm), normal="+z")
        self.body = Extrude(Sketch.spline([(y * mm, z * mm) for y, z in inner_profile()]).on(at), ROTOR_W * mm)
        self.back_at = Datum.frame(at=(0 * mm, 0 * mm, CAVITY_BACK * mm), normal="+z")
        self.bore = Extrude(Sketch.circle(NOSE_SEAL_D / 2 * mm).on(self.back_at), ROTOR_W * mm, cut=True)
        # each flat fills the bore's segment past it (u PUMP_FLATS/2 to the bore's NOSE_SEAL_D/2, |v| under 8.5) and
        # fuses into the body just past the bore: its corners stay well inside the lobes' valleys (r 22.4 against
        # 27.9; a rect the bore's height across stood 0.67mm out of the four valleys near 45deg, into the outer
        # rotor's lobes as they turn through them)
        for s, name in ((1, "flat_a"), (-1, "flat_b")):
            setattr(self, name, Extrude(Sketch.rect(FLAT_FILL[0] * mm, FLAT_FILL[1] * mm).on(
                at, offset=(s * (PUMP_FLATS + FLAT_FILL[0]) / 2 * mm, 0 * mm)), ROTOR_W * mm))

    @property
    def designation(self) -> str:
        return f"gerotor inner rotor, 8 lobes, {ROTOR_W:g} wide"
