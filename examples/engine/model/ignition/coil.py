"""The ignition coil: a bought pencil (coil-on-plug) coil (`COIL_SOURCE`), drawn as its envelope about its own z: the
plug's terminal's top at z 0, its boot down over the insulator, its tube up the plug well and the cam cover's chimney
to its head on the cover's roof (`coil_reach()`), the head with its connector, and an ear off the head's +y side
bolted down into the cover's boss. Ports `boot` (the boot's mouth, n down: -z) and `ear_top` (the ear's top, +z)."""
from aicad import M6, Box, Datum, Holes, Part, Revolve, Sketch, hole, mm
from model.ignition.dims import (
    BOOT_BORE,
    BOOT_OVER,
    COIL_HEAD,
    COIL_SOURCE,
    COIL_TUBE_D,
    CONNECTOR,
    EAR_T,
    EAR_W,
    EAR_Y,
    coil_reach,
)


class Coil(Part):
    process = "none"
    material = "pa66"
    bought_source = COIL_SOURCE

    def build(self):
        reach = coil_reach()
        r, b = COIL_TUBE_D / 2, BOOT_BORE / 2
        path = (Sketch.path(start=(b * mm, -BOOT_OVER * mm)).line_to((r * mm, -BOOT_OVER * mm))
                .line_to((r * mm, reach * mm)).line_to((0 * mm, reach * mm)).line_to((0 * mm, 0 * mm))
                .line_to((b * mm, 0 * mm)).close())
        self.xz = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-y")
        self.tube = Revolve(path.on(self.xz))
        hx, hy, hz = COIL_HEAD
        self.head = Box(hx * mm, hy * mm, hz * mm).at(0 * mm, 0 * mm, reach * mm)
        y0 = hy / 2 - 1.0
        y1 = EAR_Y + EAR_W / 2
        self.ear = Box(EAR_W * mm, (y1 - y0) * mm, EAR_T * mm).at(0 * mm, (y0 + y1) / 2 * mm, reach * mm)
        cx, cy, cz = CONNECTOR
        self.connector = Box(cx * mm, cy * mm, cz * mm).at(0 * mm, 0 * mm, (reach + hz - 1.0) * mm)
        self.ear_at = Datum.frame(at=(0 * mm, EAR_Y * mm, (reach + EAR_T) * mm), normal="+z")
        self.bolt_hole = Holes(hole.clearance(M6)).through(self.ear_at)
        self.boot_at = Datum.frame(at=(0 * mm, 0 * mm, -BOOT_OVER * mm), normal="-z")
        self.port("boot", self.boot_at)
        self.port("ear_top", self.ear_at)

    @property
    def designation(self) -> str:
        return "ignition coil, pencil (coil-on-plug) type, 1.6 litre class"
