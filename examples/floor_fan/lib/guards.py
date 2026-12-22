"""The two formed-wire guards (chromed steel wire, bought made) and the continuous front-sliding ABS bezel trim band
that covers their rim seam. Own +z is the way the fan blows; the origin is the motor housing's front face on the fan's
axis, so the guards and rim bezel share a frame. The rear guard's centre plate screws to MotorMount's front bulkhead;
the front guard carries the centre badge plate."""
import math

from aicad import Cylinder, Datum, Extrude, Holes, M4, Part, Revolve, Sketch, deg, hole, mm, polar

WIRE_W = 2.8       # mm: 2.8x2.8mm formed steel wire cross-section (pure analytic planes/cylinders for lean meshing)
RIM_R = 212.0      # mm: rim ring centreline radius (R=210.6..213.4, clears GuardRim skirt R=214.1 by 0.7mm)
SPOKE_RIM_R = 209.6  # mm: spoke vertical leg centreline (R=208.2..211.0, overlaps rim rings 0.4mm, clears lip 1.195mm)
SPOKES = 16        # radial spokes per dish; concentric rings close the radial spacing


def _point_on(path, rho, z_off=0.0):
    """(rho, z + z_off) on the straight polyline `path` [(rho, z), ...] where it first reaches radius `rho`."""
    for (r0, z0), (r1, z1) in zip(path, path[1:]):
        if min(r0, r1) <= rho <= max(r0, r1) and r1 != r0:
            return rho, z0 + (z1 - z0) * (rho - r0) / (r1 - r0) + z_off
    raise ValueError(rho)


class Guard(Part):
    """A dished formed-wire guard: `SPOKE_PROFILE` returns the radial spoke cross-section sketch in (r, z), `RINGS`
    holds the square-section rings' (rho, z) mm (offset 2mm outside the spokes for welded overlap), and
    `PLATE` is the centre plate (r, z0, z1) mm."""

    process, material = "none", "steel"
    RINGS: list = []
    PLATE = (40.0, 0.0, 3.0)

    @classmethod
    def _spoke_profile(cls) -> Sketch:
        raise NotImplementedError

    def build(self):
        r, z0, z1 = self.PLATE
        self.plate = Cylinder(r * mm, (z1 - z0) * mm).at(0 * mm, 0 * mm, z0 * mm)
        self.section = Datum.axial("+z")
        prof = self._spoke_profile()
        for k in range(SPOKES):
            t = 2 * math.pi * k / SPOKES
            nx, ny = math.sin(t), -math.cos(t)
            # normal=(sin t, -cos t, 0) gives +u=(cos t, sin t, 0) radial outward and +v=(0, 0, 1) axial +z
            f = Datum.frame(at=(-0.5 * WIRE_W * nx * mm, -0.5 * WIRE_W * ny * mm, 0 * mm), normal=(nx, ny, 0.0))
            self.add(f"spoke_frame_{k}", f)
            self.add(f"spoke_{k}", Extrude(prof.on(f), WIRE_W * mm))
        for i, (rho, z) in enumerate(self.RINGS):
            self.add(
                f"ring_{i}",
                Revolve(
                    Sketch.rect(WIRE_W * mm, WIRE_W * mm).on(self.section, offset=(rho * mm, z * mm)),
                    offset=-rho * mm,
                ),
            )
        self.axis_frame = Datum.frame(normal="+z")
        self.port("axis", self.axis_frame)


# Rotor is placed 6mm in front of bulkhead face (z=0 here); blades sweep z = +14..+52mm.
REAR_PATH = [(37.0, 1.5), (155.0, 1.5), (SPOKE_RIM_R, 12.0), (SPOKE_RIM_R, 37.0)]
FRONT_PATH = [(39.0, 77.5), (145.0, 71.0), (SPOKE_RIM_R, 56.0), (SPOKE_RIM_R, 41.0)]


class RearGuard(Guard):
    RINGS = [
        _point_on(REAR_PATH, 70.0, -2.0),
        _point_on(REAR_PATH, 105.0, -2.0),
        _point_on(REAR_PATH, 140.0, -2.0),
        _point_on(REAR_PATH, 178.0, -2.0),
        (RIM_R, 22.0),
        (RIM_R, 37.0),
    ]
    PLATE = (40.0, 0.0, 3.0)

    @classmethod
    def _spoke_profile(cls) -> Sketch:
        # z = 0.1..2.9 at the centre plate stays strictly inside plate (z = 0..3.0) with uniform 2.8mm wire thickness
        return (
            Sketch.path(start=(37.0 * mm, 0.1 * mm))
            .line_to((155.0 * mm, 0.1 * mm))
            .fillet(14.0 * mm)
            .line_to((211.0 * mm, 10.6 * mm))
            .fillet(14.0 * mm)
            .line_to((211.0 * mm, 37.0 * mm))
            .line_to((208.2 * mm, 37.0 * mm))
            .line_to((208.2 * mm, 13.4 * mm))
            .fillet(11.0 * mm)
            .line_to((154.5 * mm, 2.9 * mm))
            .fillet(11.0 * mm)
            .line_to((37.0 * mm, 2.9 * mm))
            .close()
        )

    def build(self):
        super().build()
        # Ø16 shaft clearance hole and three M4 clearance holes on a Ø60 circle, clear of the 42x42mm motor body
        self.shaft_hole = Holes(16 * mm).through(self.plate.top)
        self.screws = Holes(hole.clearance(M4), at=polar(3, 30 * mm, start=90 * deg)).through(self.plate.top)
        self.port("seat", self.plate.bottom)


class FrontGuard(Guard):
    RINGS = [
        _point_on(FRONT_PATH, 68.0, 2.0),
        _point_on(FRONT_PATH, 102.0, 2.0),
        _point_on(FRONT_PATH, 136.0, 2.0),
        _point_on(FRONT_PATH, 170.0, 2.0),
        _point_on(FRONT_PATH, 196.0, 2.0),
        (RIM_R, 41.0),
    ]
    PLATE = (42.0, 76.0, 79.0)

    @classmethod
    def _spoke_profile(cls) -> Sketch:
        # z = 76.1..78.9 at the centre plate stays strictly inside plate (z = 76..79) with uniform 2.8mm wire thickness
        return (
            Sketch.path(start=(39.0 * mm, 76.1 * mm))
            .line_to((145.0 * mm, 69.6 * mm))
            .fillet(11.0 * mm)
            .line_to((208.2 * mm, 54.6 * mm))
            .fillet(11.0 * mm)
            .line_to((208.2 * mm, 41.0 * mm))
            .line_to((211.0 * mm, 41.0 * mm))
            .line_to((211.0 * mm, 57.4 * mm))
            .fillet(14.0 * mm)
            .line_to((145.5 * mm, 72.4 * mm))
            .fillet(14.0 * mm)
            .line_to((39.0 * mm, 78.9 * mm))
            .close()
        )


class GuardRim(Part):
    """Continuous 360deg ABS front bezel trim band covering the guard rim seam, retained by spring clips."""

    process, material = "none", "abs"

    def build(self):
        self.axial = Datum.axial("+z")
        # Outer skirt (R=214.1..218.0, z=34.5..43.0) clears both rim rings (R<=213.4) by 0.7mm (> SLIDE 0.5mm);
        # front lip (R=212.2..218.0, z=43.0..44.5) retains FrontGuard's rim ring (z<=42.4) while clearing
        # FrontGuard's spokes (R<=211.005) by 1.195mm, so GuardRim slides straight off along +z.
        profile = (
            Sketch.path(start=(214.1 * mm, 34.5 * mm))
            .line_to((218.0 * mm, 34.5 * mm))
            .line_to((218.0 * mm, 44.5 * mm))
            .line_to((212.2 * mm, 44.5 * mm))
            .line_to((212.2 * mm, 43.0 * mm))
            .line_to((214.1 * mm, 43.0 * mm))
            .close()
        )
        self.band = Revolve(profile.on(self.axial))
        self.axis_frame = Datum.frame(normal="+z")
        self.port("axis", self.axis_frame)
