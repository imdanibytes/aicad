"""Option 2 for the battery box: the lid held by two cantilever hooks at one end, not by detents along the long walls.

Not in parts/: its strain check fails, so `aicad test` would. Compared with the chosen design:
`aicad compare parts/battery_box.py --option "hooks options/battery_box_hooks.py"`.

Each hook is a 10 x 1.6mm arm standing 8.5mm up from the lid's inside face (the lid prints plate down, so the arm
stands upright in the print), with a 45deg tooth near its tip that catches a groove in the case's end wall. The arm
flexes about a horizontal axis: its strain runs up the arm, across the layers. The deflection is the same as the
detent's, 0.35mm; the arm is a short cantilever, 8.5mm, against the detent's 70mm beam, and the arm cannot be longer:
the cells lie 0.3mm from the side walls, and an arm on a long wall would run into them below 14mm."""
from aicad import Datum, Box, Extrude, check, mm
from parts.battery_box import (BUMP, GROOVE_D, GROOVE_HALF, H, LID_T, LIP_W, WALL, BatteryBox, Case, Lid, sizes, tri)

HOOK_W = 10 * mm
ARM = 8.5 * mm  # above the lid's inside face
TOOTH_AT = ARM - 1.2 * mm  # the tooth's middle above it


class HookLid(Lid):
    detent = False

    def build(self):
        super().build()
        lc, wi, length, width = sizes(self.cradle)
        pitch = self.cradle + 1.2 * mm
        lx = length - 2 * WALL - 2 * self.lip_gap
        x = -(lx / 2 - LIP_W / 2)  # on the lid's -x end: the lid turns over about y, so it lands on the +x end
        for k, y in enumerate((-pitch, pitch)):
            self.add(f"hook_{k}", Box(LIP_W, HOOK_W, ARM).on(self.plate.top, offset=(x, y)))
            # the tooth drawn on a plane square to y: u is -x, v +z; outward (-x) is +u
            self.add(f"tooth_plane_{k}", Datum.frame(at=(0 * mm, y - HOOK_W / 2, 0 * mm), normal="+y"))
            zt = LID_T + TOOTH_AT
            self.add(f"tooth_{k}", Extrude(
                tri([(lx / 2, zt - BUMP), (lx / 2 + BUMP, zt), (lx / 2, zt + BUMP)]).on(getattr(self, f"tooth_plane_{k}")),
                HOOK_W))


class HookCase(Case):
    detent = False

    def build(self):
        super().build()
        lc, wi, length, width = sizes(self.cradle)
        pitch = self.cradle + 1.2 * mm
        xw = length / 2 - WALL  # the +x end wall's inside face
        zg = H - TOOTH_AT
        for k, y in enumerate((-pitch, pitch)):
            # a cut goes against n (-y): along +y; u is +x, v +z
            self.add(f"catch_plane_{k}", Datum.frame(at=(0 * mm, y - HOOK_W / 2 - 0.5 * mm, 0 * mm), normal="-y"))
            self.add(f"catch_{k}", Extrude(
                tri([(xw - 0.2 * mm, zg - GROOVE_HALF - 0.2 * mm), (xw + GROOVE_D, zg),
                     (xw - 0.2 * mm, zg + GROOVE_HALF + 0.2 * mm)]).on(getattr(self, f"catch_plane_{k}")),
                HOOK_W + 1 * mm, cut=True))


class HookBox(BatteryBox):
    case_cls = HookCase
    lid_cls = HookLid

    def snap_checks(self):
        deflection = BUMP - self.lid.lip_gap
        strain = 1.5 * (LIP_W / ARM) * (deflection / ARM)  # a cantilever: 1.5 t y / L^2
        yield check("the hook's root strain, 1.5 t y / L^2, is under 0.4%: PLA's 0.8% halved, for a beam that flexes "
                    "across the layers (typical)", strain < 0.004)


__main_part__ = HookBox
