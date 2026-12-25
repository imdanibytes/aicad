"""An engine mount bracket (grown bodies spec §7 proof 3): from the block's boss on its side to the car's rubber
isolator, its body grown from the brief (`model/mounts/dims.py`: the car, the bay's free space, the loads), the same
brief in three processes and forms, to show the process and the form shaping the body:

- `MountBracket`: sand cast, aluminium EN AC-42100 T6, form "soft" (drafted along x from the parting plane at the
  bracket's back face, inside corners at the [cast] fillet, members no thinner than its 4mm wall): the one the engine
  carries (`parts/engine.py`). Flanged, the cast process's default (grown bodies spec §5d): rims 8mm wide at the full
  60mm round a drafted pocket in each face down to a centred 5mm web (sized), 413g against 493g drawn flat.
- `MilledMountBracket`: milled from 6061-T6 plate, form "boxy" (members at 0, 45 and 90deg, pockets through, inside
  corners at the cutter's radius, no draft).
- `PrintedMountBracket`: FDM printed in PA (dry), flat on the bed (layers in the bracket's plane), form "smooth"
  (compound curves, members tapered with their force), no member under 2mm (four 0.5mm lines: fdm's 0.8mm
  wall is the least that prints, not what carries). A comparison only: a nylon bracket beside an engine's sump
  would creep at its 80-100C; its allowables are read at room temperature.

In its own axes, the origin on the crank's axis at the mount's x: the plane at x -thickness/2, u along y, v along z;
the body swept 60mm along x (the boss's width; the milled variant 40). Interfaces kept solid: the foot (u 104 to 124, v -45 to 0) on the boss's milled face,
its two M10s through it along y; the pad (u 175 to 205, 12mm thick) on the isolator's top plate at v -70, the
isolator's M10 stud up through it. Kept empty (avoid): a room behind the foot, open upward, for the bolts' heads and
a spanner onto them (its floor curving tangent off the foot's face, so no inside corner meets it), and the pad's
width over it, open upward, for the stud's nut. Held at the foot by one-sided contacts: the boss's face pushing out (+u) at its
two edges, the bolts' heads pushing in (-u); across the joint (v) by its friction under the two bolts' clamp
(`Grow.guided(at, "u")`: two M10 8.8 at about 25kN each, at 0.15, hold 7.5kN against at most 1.8kN). Loads at the
pad's underside, each a case (dims). Machined (cast): the foot's and the pad's faces; the rest as cast."""
from aicad import M10, Datum, Holes, Length, N, Part, Sketch, hole, mm, xyz
from aicad.kits.grown import Grow
from model.mounts.dims import (
    BOLT_Z,
    BUMP,
    FOOT,
    FOOT_Z,
    ISOLATOR_Y,
    ISOLATOR_Z,
    LATERAL,
    PAD,
    PAD_T,
    ROLL_TRANSFER,
    SHARE,
    SPACE,
    THICKNESS,
    TORQUE_SHARE,
)

MARGIN = 3  # the engine's strength margin (`model/bottom_end.py`)
HEAD_ROOM = 26.0  # behind the foot, kept clear for the M10s' heads (16 across flats, 18.5 across corners: inside the
                  # foot's 45mm with their washers) and a spanner onto them
ROOM_R = 8.0      # the head room's rounded corners: the milled variant's cutter radius at 24mm deep (a third of it)
SPACE_TOP = max(v for _, v in SPACE)


def _head_room(f1, z0) -> Sketch:
    """Behind the foot, open upward: the bolts' heads and a spanner onto them from above. Its foot of the room curves
    tangent off the foot's face (centred on the foot's bottom corner's level) to its floor ROOM_R under it, so the
    body under the heads meets the foot's face with no inside corner; its far bottom corner is rounded."""
    top = SPACE_TOP + 5
    return (Sketch.path((f1 * mm, top * mm)).line_to((f1 * mm, z0 * mm))
            .arc_to(((f1 + ROOM_R) * mm, (z0 - ROOM_R) * mm), center=((f1 + ROOM_R) * mm, z0 * mm))
            .line_to(((f1 + HEAD_ROOM) * mm, (z0 - ROOM_R) * mm)).fillet(ROOM_R * mm)
            .line_to(((f1 + HEAD_ROOM) * mm, top * mm)).close())


def _nut_room() -> Sketch:
    """Over the pad, its width, open upward: the stud's nut and a spanner onto it from above."""
    p0, p1 = PAD
    v0, top = ISOLATOR_Z + PAD_T, SPACE_TOP + 5
    return Sketch.polygon(points=[(p0 * mm, v0 * mm), (p1 * mm, v0 * mm), (p1 * mm, top * mm), (p0 * mm, top * mm)])


def _cases(at) -> list:
    """The brief's load cases at the pad (dims): bump; the torque reaction both ways over 1g; cornering both ways,
    with the roll's load transfer: this (+y) bracket the outer mount when the engine is thrown outward (+y, the
    isolator pushing it back in, -u, and carrying the transfer), the inner when thrown inward."""
    lateral = LATERAL * SHARE
    return [[Grow.force(at, (0 * N, BUMP * SHARE * N))],
            [Grow.force(at, (0 * N, (SHARE + TORQUE_SHARE) * N))],
            [Grow.force(at, (0 * N, (SHARE - TORQUE_SHARE) * N))],
            [Grow.force(at, (-lateral * N, (SHARE + ROLL_TRANSFER) * N))],
            [Grow.force(at, (lateral * N, (SHARE - ROLL_TRANSFER) * N))]]


class MountBracket(Part):
    process = "cast"
    material = "aluminium_a356"
    pull_direction = (1, 0, 0)  # the pattern draws out along x: the profile is the bracket's section
    form = "soft"
    min_member = None  # the process's
    thickness: Length = THICKNESS * mm

    def build(self):
        t = self.thickness
        f0, f1 = FOOT
        z0, z1 = FOOT_Z
        p0, p1 = PAD
        self.plane = Datum.frame(at=(-t / 2, 0 * mm, 0 * mm), normal="+x")
        foot = Grow.boss(((f0 + f1) / 2 * mm, (z0 + z1) / 2 * mm), Sketch.rect((f1 - f0) * mm, (z1 - z0) * mm))
        pad = Grow.boss(((p0 + p1) / 2 * mm, (ISOLATOR_Z + PAD_T / 2) * mm), Sketch.rect((p1 - p0) * mm, PAD_T * mm))
        self.body = Grow(
            self.plane, thickness=t,
            space=Sketch.polygon(points=[(u * mm, v * mm) for u, v in SPACE]),
            keep=[foot, pad],
            avoid=[_head_room(f1, z0), _nut_room()],
            loads=_cases((ISOLATOR_Y * mm, ISOLATOR_Z * mm)),
            supports=[*(Grow.contact((f1 * mm, z * mm), "-u") for z in BOLT_Z),
                      *(Grow.contact((f0 * mm, z * mm), "+u") for z in FOOT_Z),
                      Grow.guided((f0 * mm, (z0 + z1) / 2 * mm), "u")],
            form=self.form, margin=MARGIN, min_member=self.min_member and self.min_member * mm)
        # each hole's datum 1mm off its face, the hole starting where it meets material, and run 1mm past the far face:
        # the printed variant's outline leaves the keeps' faces up to 5e-5mm off the brief's lines, and a hole from
        # one line to the other left a skin that thin
        self.seat_at = Datum.frame(at=(0 * mm, (f1 + 1) * mm, (z0 + z1) / 2 * mm), normal="+y")
        self.bolts = Holes(hole.clearance(M10), depth=(f1 - f0 + 1) * mm,
                           at=[xyz(x=0 * mm, z=z * mm) for z in BOLT_Z]).through(self.seat_at)
        self.stud_at = Datum.frame(at=(0 * mm, ISOLATOR_Y * mm, (ISOLATOR_Z - 1) * mm), normal="-z")
        self.stud = Holes(hole.clearance(M10), depth=(PAD_T + 1) * mm).through(self.stud_at)
        self.finish()

    def finish(self):
        """The cast bracket's machined faces: the foot's and the pad's."""
        self.machined(self.body.keep[0], self.body.keep[1])


class MilledMountBracket(MountBracket):
    process = "cnc"
    material = "aluminium_6061"
    form = "boxy"
    thickness: Length = 40 * mm  # the plate: 6061's allowable meets margin 3 at 40 (plane stress 3.3), where the cast
    #                              A356 needs 60; and the cutter reaches the corners a third of 40 deep

    def finish(self):
        """Milled all over: nothing more to mark."""


class PrintedMountBracket(MountBracket):
    process = "fdm"
    material = "pa"
    form = "smooth"
    min_member = 2.0  # mm: four 0.5mm lines, a nylon member that carries (fdm's 0.8mm wall is the least that prints)
    print_direction = (1, 0, 0)  # flat on the bed: the layers in the bracket's plane

    def finish(self):
        """Printed as it is: nothing machined."""


__main_part__ = MountBracket
