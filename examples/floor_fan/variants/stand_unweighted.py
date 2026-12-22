"""Comparison option: all-ABS unweighted stand (BaseWeight replaced by an ABS deck plate) to quantify the mass,
centre-of-gravity, and tip-stability benefit of the cast-iron ballast in aicad compare."""
import math

from aicad import (
    Assembly, Datum, Holes, Length, M6, Part, Revolve, Sketch, deg, hole, mm, no_interference, polar, screw_fits,
)
from aicad.parts import Foot

from lib.specs import (
    BASE_BOLT_R, BASE_COVER_H, BASE_FOOT_COUNT, BASE_FOOT_H, BASE_FOOT_R, DEFAULT_EXTENSION, FAN_FOOT,
    INNER_POLE_L, INNER_STICKOUT_BASE, OUTER_POLE_H,
)
from lib.stand import BaseCover, ControlPod, HeightCollar, InnerPole, OuterPole, POD_BOSS_FACE_Y, POD_Z_LOCAL


class AbsBasePlate(Part):
    """Moulded ABS substitute plate occupying BaseWeight's mounting space (no iron ballast), drafted 1.5deg."""

    process, material = "mould", "abs"

    def build(self):
        self.axial = Datum.axial("+z")
        # 18mm tall, 1.5deg draft on outer wall (54.0 -> 53.5mm) so it pulls straight out +z
        profile = (
            Sketch.path(start=(0 * mm, 0 * mm))
            .line_to((54.0 * mm, 0 * mm), key="bottom")
            .line_to((53.5 * mm, 18.0 * mm), key="side")
            .line_to((0 * mm, 18.0 * mm), key="top")
            .close()
        )
        self.body = Revolve(profile.on(self.axial))
        self.taps = Holes(
            hole.pilot(M6, kind="machine"), 16.0 * mm, at=polar(4, BASE_BOLT_R * mm, start=45 * deg)
        ).through(self.body.side["top"])
        self.allow(
            "mould-core-pin",
            on=self.taps,
            reason="M6 pilot holes formed by straight core pins",
        )


class UnweightedStand(Assembly):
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
        self.base_plate = AbsBasePlate().at(0 * mm, 0 * mm, (BASE_FOOT_H + 3.0) * mm)
        pole_z0 = BASE_FOOT_H + BASE_COVER_H
        self.outer_pole = OuterPole().at(0 * mm, 0 * mm, pole_z0 * mm)
        self.control_pod = ControlPod().at(
            0 * mm, POD_BOSS_FACE_Y * mm, (pole_z0 + POD_Z_LOCAL) * mm, axis="-y"
        )
        self.collar = HeightCollar().at(0 * mm, 0 * mm, (pole_z0 + OUTER_POLE_H - 18.0) * mm)
        stickout = INNER_STICKOUT_BASE + self.extension.value
        inner_z0 = pole_z0 + OUTER_POLE_H - (INNER_POLE_L - stickout)
        self.inner_pole = InnerPole().at(0 * mm, 0 * mm, inner_z0 * mm)

    def checks(self):
        yield no_interference(self.base_cover, self.base_plate)
        yield no_interference(self.outer_pole, self.base_cover)
        yield no_interference(self.inner_pole, self.outer_pole)
        # M6x25 engages 15mm in the 16mm ABS pilot hole (exceeding the 2*d = 12mm minimum in plastic)
        yield screw_fits(M6, 25 * mm, through=self.outer_pole.flange_holes, into=self.base_plate.taps)


__main_part__ = UnweightedStand
