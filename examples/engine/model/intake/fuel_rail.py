"""The fuel rail: bought with the injectors (a brazed steel assembly): a Ø20 tube along x (its 8mm bore fed at the
front end, closed at the rear), four cups along the injectors' axis (their 14mm bores the injectors' upper O-rings
seal in, each fed from the tube by a Ø4 drilling), and two lugs bolted down onto the manifold's posts. Returnless:
its pressure regulator is in the tank's pump module. In the engine's axes. Its port `inlet` (the front end's mouth,
n out of the fuel: -x)."""
from aicad import M6, Extrude, Holes, Part, Sketch, hole, mm
from model.dims import CYL_X
from model.frames import frame, pattern
from model.intake.dims import (
    CUP_BORE,
    CUP_D,
    CUP_DEPTH,
    CUP_FLOOR,
    CUP_MOUTH,
    POST_X,
    RAIL_BORE,
    RAIL_D,
    RAIL_S,
    RAIL_X,
    along,
    injector_axis,
    rail_axis_yz,
    tip,
)
from model.intake.manifold import LUG_DROP, LUG_T, POST_DY

FEED_D = 4.0
LUG = (20.0, 44.0)      # the lugs: along x, across y (from the tube's axis out past its bolt)


class FuelRail(Part):
    process = "none"
    material = "steel"

    def build(self):
        a = injector_axis()
        ry, rz = rail_axis_yz()
        self.tube = Extrude(Sketch.circle(RAIL_D / 2 * mm).on(frame(self, "tube_at", RAIL_X[0], ry, rz, "+x")),
                            (RAIL_X[1] - RAIL_X[0]) * mm)
        for i in range(len(CYL_X)):
            n = i + 1
            setattr(self, f"cup_{n}", Extrude(Sketch.circle(CUP_D / 2 * mm).on(
                frame(self, f"cup_at_{n}", *along(tip(i), a, CUP_MOUTH), a)), (RAIL_S - CUP_MOUTH) * mm))
        for k, x in enumerate(POST_X):
            setattr(self, f"lug_{k + 1}", Extrude(Sketch.rect(LUG[0] * mm, LUG[1] * mm).on(
                frame(self, f"lug_at_{k + 1}", x, ry, rz - LUG_DROP - LUG_T, "+z"),
                offset=(0 * mm, (LUG[1] / 2) * mm)), LUG_T * mm))
        self.bore = Holes(RAIL_BORE * mm, depth=(RAIL_X[1] - RAIL_X[0] - 5) * mm).through(
            frame(self, "inlet_at", RAIL_X[0], ry, rz, "-x"))
        for i in range(len(CYL_X)):
            n = i + 1
            setattr(self, f"cup_bore_{n}", Holes(CUP_BORE * mm, depth=CUP_DEPTH * mm).through(
                frame(self, f"cup_mouth_{n}", *along(tip(i), a, CUP_MOUTH), tuple(-c for c in a))))
            setattr(self, f"feed_{n}", Holes(FEED_D * mm, depth=(RAIL_S - CUP_FLOOR + 1) * mm).through(
                frame(self, f"feed_at_{n}", *along(tip(i), a, CUP_FLOOR), tuple(-c for c in a))))
        f, o = pattern(self, "bolt_holes_at", (0, 0, rz - LUG_DROP), "+z",
                       [(x, ry + POST_DY, rz - LUG_DROP) for x in POST_X])
        self.bolt_holes = Holes(hole.clearance(M6), at=o).through(f)
        self.port("inlet", self.inlet_at)

    @property
    def designation(self) -> str:
        return "fuel rail, 4 cups, returnless, brazed steel (bought with the injectors)"
