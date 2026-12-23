"""The floor fan's stationary stand: five rated EPDM feet, moulded ABS base shroud over a cast grey-iron ballast
weight, powder-coated steel outer column with mounting flange and M4 control-pod bosses, moulded ABS control pod,
moulded ABS height-locking collar, and chromed steel telescoping inner tube."""
import math

from aicad import (
    Assembly, Box, Cylinder, Datum, Extrude, Fillet, Holes, Length, M4, M6, Part, Revolve, Sketch, deg, hole, mm,
    no_interference, polar, reach, screw_fits, check,
)
from aicad.parts import Foot

from lib.specs import (
    BASE_BOLT_R, BASE_COVER_H, BASE_COVER_OD, BASE_FOOT_COUNT, BASE_FOOT_H, BASE_FOOT_R, BASE_WEIGHT_H,
    DEFAULT_EXTENSION, FAN_FOOT, INNER_POLE_L, INNER_POLE_OD, INNER_POLE_WALL, INNER_STICKOUT_BASE,
    OUTER_FLANGE_R, OUTER_FLANGE_T, OUTER_POLE_H, OUTER_POLE_OD, OUTER_POLE_WALL,
)

BASE_COVER_R = BASE_COVER_OD / 2.0
POD_Z_LOCAL = 532.0          # mm above OuterPole base (world z = 565mm)
POD_BOSS_FACE_Y = -23.5      # mm from pole axis (6mm radial boss thickness outside ID=17.5 wall)
POD_SCREW_HALF = 42.0        # mm above/below pod centre (84mm pitch)
POD_T = 12.0                 # mm pod front-to-back thickness


class BaseWeight(Part):
    """Sand-cast grey-iron ballast plate hidden inside BaseCover; top hub and bottom faces machined flat."""

    process, material = "cast", "grey_iron"

    def build(self):
        self.axial = Datum.axial("+z")
        # 2deg draft on all cast walls; 3mm inside fillets; 6mm web, 12mm outer rim, 18mm central hub.
        d12 = 12.0 * math.tan(math.radians(2.0))
        d6 = 6.0 * math.tan(math.radians(2.0))
        profile = (
            Sketch.path(start=(0 * mm, 0 * mm))
            .line_to((165.0 * mm, 0 * mm), key="bottom")
            .line_to(((165.0 - d12) * mm, 12.0 * mm), key="rim_outer")
            .fillet(2.0 * mm)
            .line_to(((145.0 + d6) * mm, 12.0 * mm), key="rim_top")
            .fillet(2.0 * mm)
            .line_to((145.0 * mm, 6.0 * mm), key="rim_inner")
            .fillet(3.0 * mm)
            .line_to(((54.0 + 12.0 * math.tan(math.radians(2.0))) * mm, 6.0 * mm), key="web_top")
            .fillet(3.0 * mm)
            .line_to((54.0 * mm, BASE_WEIGHT_H * mm), key="hub_outer")
            .line_to((0 * mm, BASE_WEIGHT_H * mm), key="hub_top")
            .close()
        )
        self.body = Revolve(profile.on(self.axial))
        self.machined(self.body.side["bottom"], self.body.side["hub_top"])
        self.taps = Holes(hole.tapped(M6, thread_length=12 * mm), 15.0 * mm, at=polar(4, BASE_BOLT_R * mm, start=45 * deg)).through(
            self.body.side["hub_top"]
        )
        self.port("top", self.body.side["hub_top"])


class BaseCover(Part):
    """Injection-moulded ABS base shroud; 4mm top deck, smooth domed rim, drafted straight-draw inner cavity."""

    process, material = "mould", "abs"

    def build(self):
        self.axial = Datum.axial("+z")
        # Inner cavity wall drafts from R=170 (z=19) out to R=172 (z=0), pulling straight along -z with no undercut;
        # flat foot ring R=172..205 carries the five Ø24 EPDM feet at R=187.
        profile = (
            Sketch.path(start=(172.0 * mm, 0 * mm))
            .line_to((BASE_COVER_R * mm, 0 * mm), key="foot_ring")
            .line_to((198.0 * mm, 22.0 * mm), key="skirt_outer")
            .fillet(6.0 * mm)
            .line_to((58.0 * mm, BASE_COVER_H * mm), key="deck_slope")
            .line_to((0 * mm, BASE_COVER_H * mm), key="deck")
            .line_to((0 * mm, 21.0 * mm), key="weight_seat")
            .line_to((58.0 * mm, 21.0 * mm), key="ceiling_inner")
            .fillet(2.0 * mm)
            .line_to((170.0 * mm, 19.0 * mm), key="slope_inner")
            .fillet(3.0 * mm)
            .close()
        )
        self.body = Revolve(profile.on(self.axial))
        self.bolt_holes = Holes(
            hole.clearance(M6), at=polar(4, BASE_BOLT_R * mm, start=45 * deg)
        ).through(self.body.side["deck"])
        self.allow(
            "mould-core-pin",
            on=self.bolt_holes,
            reason="short 4mm through clearance holes (L/d=0.6) formed by standard straight core pins in the deck",
        )
        self.port("feet_seat", self.body.side["foot_ring"], load="up")
        self.port("pole_seat", self.body.side["deck"], load="down")


class OuterPole(Part):
    """Bought powder-coated steel column tube (Ø38x1.5) welded to Ø100x6 flange with two M4 control-pod bosses."""

    process, material = "none", "steel"

    def build(self):
        self.flange = Cylinder(OUTER_FLANGE_R * mm, OUTER_FLANGE_T * mm)
        self.tube = Cylinder((OUTER_POLE_OD / 2.0) * mm, OUTER_POLE_H * mm)
        self.bore = Extrude(
            Sketch.circle((OUTER_POLE_OD / 2.0 - OUTER_POLE_WALL) * mm).on(self.tube.top),
            (OUTER_POLE_H - OUTER_FLANGE_T) * mm,
            cut=True,
        )
        self.flange_holes = Holes(
            hole.clearance(M6), at=polar(4, BASE_BOLT_R * mm, start=45 * deg)
        ).through(self.flange.top)
        # Welded steel mounting bosses on front (-y) of tube for ControlPod (5.5mm tap depth in solid 6mm boss)
        self.boss_lo = Box(14 * mm, 6 * mm, 14 * mm).at(
            0 * mm, (POD_BOSS_FACE_Y + 3.0) * mm, (POD_Z_LOCAL - POD_SCREW_HALF - 7.0) * mm
        )
        self.boss_hi = Box(14 * mm, 6 * mm, 14 * mm).at(
            0 * mm, (POD_BOSS_FACE_Y + 3.0) * mm, (POD_Z_LOCAL + POD_SCREW_HALF - 7.0) * mm
        )
        self.pod_tap_lo = Holes(hole.tapped(M4), 5.5 * mm).through(self.boss_lo.front)
        self.pod_tap_hi = Holes(hole.tapped(M4), 5.5 * mm).through(self.boss_hi.front)
        self.port("base", self.flange.bottom, load="up")
        self.port("pod_seat", self.boss_hi.front)


class ControlPod(Part):
    """Moulded ABS front control pod (Off, 1, 2, 3, Osc tactile buttons), pulled straight along own +z (world -y)."""

    process, material = "mould", "abs"

    def build(self):
        self.body = Extrude(Sketch.slot(114 * mm, 34 * mm, along="v"), POD_T * mm, taper=2 * deg)
        self.front_round = Fillet(3.0 * mm, edges_of=self.body.end)
        self.buttons = []
        for i, v in enumerate((-26.0, -13.0, 0.0, 13.0, 26.0)):
            btn = self.add(
                f"button_{i}",
                Extrude(Sketch.circle(4.5 * mm).on(self.body.end, offset=(0 * mm, v * mm)), 2.5 * mm, taper=2 * deg),
            )
            self.add(f"button_top_{i}", Fillet(0.8 * mm, edges_of=btn.end))
            self.buttons.append(btn)
        # Mounting counterbores from front face (+z -> world -y) into OuterPole bosses
        self.screw_lo = Holes(hole.clearance(M4, seat="counterbore"), at=[(0 * mm, -POD_SCREW_HALF * mm)]).through(
            self.body.end
        )
        self.screw_hi = Holes(hole.clearance(M4, seat="counterbore"), at=[(0 * mm, POD_SCREW_HALF * mm)]).through(
            self.body.end
        )
        self.allow(
            "mould-inside-corner",
            on=self.buttons,
            with_=self.body,
            reason="buttons are separate floating caps inside recessed bezels in production; modelled fused for envelope",
        )
        self.allow(
            "mould-core-pin",
            on=[self.screw_lo, self.screw_hi],
            reason="counterbored M4 mounting holes formed by stepped opposing core pins (1deg polish draft in tool)",
        )
        self.port("back", self.body.start)


class HeightCollar(Part):
    """Moulded ABS height-locking collar sitting over the outer/inner pole junction."""

    process, material = "mould", "abs"

    def build(self):
        self.axial = Datum.axial("+z")
        # Lower bore (z=0..20) slips over Ø38 OuterPole (drafted to pull -z); upper bore (z=20..50) guides Ø28
        # InnerPole (drafted to pull +z).
        profile = (
            Sketch.path(start=(19.7 * mm, 0 * mm))
            .line_to((26.0 * mm, 0 * mm), key="bottom")
            .line_to((25.3 * mm, 24.0 * mm), key="grip_lower")
            .line_to((22.0 * mm, 27.0 * mm), key="step")
            .fillet(1.0 * mm)
            .line_to((20.8 * mm, 50.0 * mm), key="grip_upper")
            .line_to((14.8 * mm, 50.0 * mm), key="top")
            .line_to((14.2 * mm, 20.0 * mm), key="inner_bore")
            .line_to((19.15 * mm, 20.0 * mm), key="bore_ledge")
            .fillet(0.6 * mm)
            .close()
        )
        self.body = Revolve(profile.on(self.axial))
        self.port("bottom", self.body.side["bottom"])


class InnerPole(Part):
    """Bought chromed steel telescoping inner tube (Ø28x1.5, 520mm long)."""

    process, material = "none", "steel"

    def build(self):
        self.tube = Cylinder((INNER_POLE_OD / 2.0) * mm, INNER_POLE_L * mm)
        self.bore = Extrude(
            Sketch.circle((INNER_POLE_OD / 2.0 - INNER_POLE_WALL) * mm).on(self.tube.top),
            INNER_POLE_L * mm,
            cut=True,
        )
        self.port("top", self.tube.top)


class Stand(Assembly):
    """Stationary weighted floor stand with telescoping height column."""

    extension: Length = DEFAULT_EXTENSION * mm

    def build(self):
        self.feet = [
            self.add(
                f"foot_{i}",
                Foot(spec=FAN_FOOT).at(
                    BASE_FOOT_R * math.cos(math.radians(i * 360.0 / BASE_FOOT_COUNT)) * mm,
                    BASE_FOOT_R * math.sin(math.radians(i * 360.0 / BASE_FOOT_COUNT)) * mm,
                    BASE_FOOT_H * mm,
                ),
            )
            for i in range(BASE_FOOT_COUNT)
        ]
        self.base_cover = BaseCover().at(0 * mm, 0 * mm, BASE_FOOT_H * mm)
        self.base_weight = BaseWeight().at(0 * mm, 0 * mm, (BASE_FOOT_H + 3.0) * mm)
        pole_z0 = BASE_FOOT_H + BASE_COVER_H
        self.outer_pole = OuterPole().at(0 * mm, 0 * mm, pole_z0 * mm)
        self.control_pod = ControlPod().at(
            0 * mm, POD_BOSS_FACE_Y * mm, (pole_z0 + POD_Z_LOCAL) * mm, axis="-y"
        )
        self.collar = HeightCollar().at(0 * mm, 0 * mm, (pole_z0 + OUTER_POLE_H - 18.0) * mm)
        stickout = INNER_STICKOUT_BASE + self.extension.value
        inner_z0 = pole_z0 + OUTER_POLE_H - (INNER_POLE_L - stickout)
        self.inner_pole = InnerPole().at(0 * mm, 0 * mm, inner_z0 * mm)
        self.port("pole_top", self.inner_pole.top)

    def checks(self):
        yield no_interference(self.base_cover, self.base_weight)
        yield no_interference(self.outer_pole, self.base_cover)
        yield no_interference(self.outer_pole, self.base_weight)
        yield no_interference(self.outer_pole, self.control_pod)
        yield no_interference(self.outer_pole, self.collar)
        yield no_interference(self.inner_pole, self.outer_pole)
        yield no_interference(self.inner_pole, self.collar)
        yield screw_fits(M6, 20 * mm, through=self.outer_pole.flange_holes, into=self.base_weight.taps)
        yield screw_fits(M4, 12 * mm, through=self.control_pod.screw_lo, into=self.outer_pole.pod_tap_lo)
        yield screw_fits(M4, 12 * mm, through=self.control_pod.screw_hi, into=self.outer_pole.pod_tap_hi)
        yield reach(self.outer_pole.flange_holes)
        yield reach(self.control_pod.screw_lo)
        yield reach(self.control_pod.screw_hi)
        overlap = INNER_POLE_L - (INNER_STICKOUT_BASE + self.extension.value)
        yield check(
            f"inner pole engagement >= 4*OD ({4 * INNER_POLE_OD:.0f}mm; it is {overlap:.0f}mm)",
            overlap >= 4.0 * INNER_POLE_OD,
        )


__main_part__ = Stand
