"""The block: its casting, the five main caps and their ten bolts, the ten main bearing shells and the two thrust
washers on main 3 (they stay with the block: the crank turns in them), the core plugs, the gallery's plugs and the
oil pressure switch, and the head's dowels. The slider-crank linkage's ground (`parts/engine.py`). In the engine's
axes."""
from aicad import M10, Assembly, deg, mm, screw_fits
from aicad.kits import mech
from aicad.parts import (
    DowelPin,
    Screw,
    ScrewPlug,
    SealingRing,
    screw_plug,
    sealing_ring,
)
from model.block.block_casting import BlockCasting, surface_y
from model.block.core_plug import CorePlug
from model.block.dims import (
    CAP_BOLT,
    CAP_BOLT_Y,
    CAP_H,
    CORE_PLUG_X,
    CORE_PLUG_Z,
    DOWEL,
    DOWEL_HOLE,
    DOWEL_LEN,
    DOWELS,
    GALLERY_PLUG,
    GALLERY_Y,
    GALLERY_Z,
    RISER_PLUG,
    RISER_Z,
    RISERS,
    SWITCH_FACE,
    SWITCH_X,
    cap_width,
    cap_x,
)
from model.block.main_cap import MainCap
from model.block.oil_pressure_switch import OilPressureSwitch
from model.dims import (
    BLOCK_REAR,
    BULKHEAD_W,
    DECK_Z,
    MAIN_D,
    MAIN_SHELL_W,
    MAIN_WALL,
    MAIN_X,
    THRUST_MAIN,
)

# the main shells: trimetal, the upper (in the block) grooved with an oil hole, the lower (in the cap) plain; walls
# graded 0.013 to 0.016 under nominal (the oil clearance in the band at the journals' and bores' IT4)
UPPER = mech.BearingShellSpec(MAIN_D * mm, MAIN_SHELL_W * mm, MAIN_WALL * mm, wall_tol=(-0.013 * mm, -0.016 * mm),
                              lining="cupb24sn4", groove=4 * mm, oil_hole=5 * mm)
LOWER = UPPER.plain()
# the thrust washers either side of main 3's bulkhead: half rings in the block's half, 2.45mm (0/-0.03)
THRUST = mech.ThrustSpec(54 * mm, 84 * mm, 2.45 * mm, thickness_tol=(0 * mm, -0.03 * mm), lining="cupb24sn4")


class Block(Assembly):
    def build(self):
        self.casting = BlockCasting()
        self.caps = [MainCap(width=cap_width(i) * mm).at(cap_x(i) * mm, 0 * mm, 0 * mm) for i in range(len(MAIN_X))]
        self.cap_bolts = [Screw("ISO 4017 M10", length=CAP_BOLT * mm).at(cap_x(i) * mm, s * CAP_BOLT_Y * mm,
                                                                           -CAP_H * mm)
                          for i in range(len(MAIN_X)) for s in (1, -1)]
        x0 = [m - MAIN_SHELL_W / 2 for m in MAIN_X]
        self.upper_shells = [mech.BearingShell(UPPER).at(x * mm, 0 * mm, 0 * mm, axis="+x") for x in x0]
        self.lower_shells = [mech.BearingShell(LOWER).at(x * mm, 0 * mm, 0 * mm, turn=180 * deg, axis="+x") for x in x0]
        face = BULKHEAD_W / 2
        m = MAIN_X[THRUST_MAIN]
        self.thrust_front = mech.ThrustWasher(THRUST).at((m - face) * mm, 0 * mm, 0 * mm, turn=180 * deg, axis="-x")
        self.thrust_rear = mech.ThrustWasher(THRUST).at((m + face) * mm, 0 * mm, 0 * mm, axis="+x")
        y = surface_y(CORE_PLUG_Z)
        self.core_plugs = [CorePlug().at(x * mm, -(y - 1.5) * mm, CORE_PLUG_Z * mm, axis="+y") for x in CORE_PLUG_X]
        plug = screw_plug(GALLERY_PLUG)
        ring = sealing_ring(plug.ring)
        s = ring.s.value
        # (the gallery's front mouth is the oil pump housing's: it feeds the gallery there, model/lubrication)
        self.gallery_ring_rear = SealingRing(ring.name).at((BLOCK_REAR + s) * mm, GALLERY_Y * mm, GALLERY_Z * mm,
                                                            axis="-x")
        self.gallery_plug_rear = ScrewPlug(plug.name).at((BLOCK_REAR + s) * mm, GALLERY_Y * mm, GALLERY_Z * mm,
                                                          axis="-x")
        rplug = screw_plug(RISER_PLUG)
        rring = sealing_ring(rplug.ring)
        rs = rring.s.value
        self.riser_rings = [SealingRing(rring.name).at(x * mm, (SWITCH_FACE - rs) * mm, RISER_Z * mm, axis="+y")
                            for x, _ in RISERS]
        self.riser_plugs = [ScrewPlug(rplug.name).at(x * mm, (SWITCH_FACE - rs) * mm, RISER_Z * mm, axis="+y")
                            for x, _ in RISERS]
        self.switch = OilPressureSwitch().at(SWITCH_X * mm, SWITCH_FACE * mm, GALLERY_Z * mm, axis="-y")
        self.dowels = [DowelPin(DOWEL, length=DOWEL_LEN * mm).at(x * mm, y * mm, (DECK_Z - DOWEL_HOLE) * mm)
                       for x, y in DOWELS]
        # (the riser plugs overlap nothing: no allow for them, #60.5)
        for part in (*self.cap_bolts, self.switch):
            self.allow("parts-overlap", on=part, with_=self.casting, reason="a thread drawn at its major diameter in "
                       "its tapped hole (the tap drill's bore): the cap bolts' engagement is screw_fits'")
        self.port("deck", self.casting.deck)
        self.port("casting", self.casting)  # the engine's checks reach its head bolts' tapped holes

    def checks(self):
        for i, cap in enumerate(self.caps):
            yield screw_fits(M10, CAP_BOLT * mm, through=cap.bolts, into=getattr(self.casting, f"cap_taps_{i + 1}"))
