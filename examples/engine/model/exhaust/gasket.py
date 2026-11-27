"""The exhaust manifold's gasket: bought, multi-layer stainless steel (three layers, the outer two beaded), 1mm
compressed, cut to the flange's outline with the four windows and the five studs' holes. In the engine's axes, on the
head's exhaust face."""
from aicad import M8, Extrude, Holes, Part, Sketch, hole, mm
from model.dims import CYL_X
from model.exhaust.dims import FLANGE_X, FLANGE_Z, GASKET_T, MOUTH_Z, WINDOW
from model.frames import frame, pattern
from model.head.dims import MANIFOLD_Y, manifold_bolts


class ExhaustGasket(Part):
    process = "none"
    material = "stainless_316"

    def build(self):
        z0, z1 = FLANGE_Z
        self.sheet = Extrude(Sketch.rect(2 * FLANGE_X * mm, (z1 - z0) * mm).on(
            frame(self, "face_at", 0, -MANIFOLD_Y, 0, "-y"), offset=(0 * mm, (z0 + z1) / 2 * mm)), GASKET_T * mm)
        top = frame(self, "top_at", 0, -(MANIFOLD_Y + GASKET_T), 0, "-y")
        for i, x in enumerate(CYL_X):
            setattr(self, f"window_{i + 1}", Extrude(Sketch.slot(WINDOW[0] * mm, WINDOW[1] * mm).on(
                top, offset=(x * mm, MOUTH_Z * mm)), GASKET_T * mm, cut=True))
        f, o = pattern(self, "stud_holes_at", (0, -(MANIFOLD_Y + GASKET_T), 0), "-y",
                       [(x, -(MANIFOLD_Y + GASKET_T), z) for x, z in manifold_bolts(-1)])
        self.stud_holes = Holes(hole.clearance(M8), at=o).through(f)

    @property
    def designation(self) -> str:
        return f"exhaust manifold gasket, multi-layer stainless steel (3 layers), {GASKET_T:g}mm compressed"
