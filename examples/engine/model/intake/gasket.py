"""The intake manifold's gasket: bought, 1mm (compressed) of elastomer-bonded fibre on a perforated steel core, cut
to the flange's outline with the four windows and the five bolts' holes. In the engine's axes, on the head's face."""
from aicad import M8, Extrude, Holes, Part, Sketch, hole, mm
from model.dims import CYL_X
from model.frames import frame, pattern
from model.head.dims import MANIFOLD_Y, manifold_bolts
from model.intake.dims import FLANGE_X, FLANGE_Z, GASKET_T, WINDOW, WINDOW_Z


class IntakeGasket(Part):
    process = "none"
    material = "gasket_fibre"

    def build(self):
        z0, z1 = FLANGE_Z
        at = frame(self, "face_at", 0, MANIFOLD_Y, 0, "+y")
        self.sheet = Extrude(Sketch.rect(2 * FLANGE_X * mm, (z1 - z0) * mm).on(at, offset=(0 * mm, (z0 + z1) / 2 * mm)),
                             GASKET_T * mm)
        top = frame(self, "top_at", 0, MANIFOLD_Y + GASKET_T, 0, "+y")
        for i, x in enumerate(CYL_X):
            setattr(self, f"window_{i + 1}", Extrude(Sketch.slot(WINDOW[0] * mm, WINDOW[1] * mm).on(
                top, offset=(-x * mm, WINDOW_Z * mm)), GASKET_T * mm, cut=True))
        f, o = pattern(self, "bolt_holes_at", (0, MANIFOLD_Y + GASKET_T, 0), "+y",
                       [(x, MANIFOLD_Y + GASKET_T, z) for x, z in manifold_bolts(1)])
        self.bolt_holes = Holes(hole.clearance(M8), at=o).through(f)

    @property
    def designation(self) -> str:
        return f"intake manifold gasket, {GASKET_T:g}mm elastomer-bonded fibre on a steel core"
