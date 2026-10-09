"""A motorised linear slide, printed in PETG: a NEMA 17 turns a worm, the worm turns a 30-tooth wheel (30:1), a
24-tooth pinion on the wheel's axle drives a rack screwed to a carriage that rides a dovetail rail 150mm, and an M10
thumb screw into a printed nut clamps it. Everything is placed by `slide` (0 to 150mm): the carriage, the rack, and,
through the 30:1 ratio, the worm and the wheel, so `-o slide=75mm` shows any position.

Intake (given: PETG, 0.4mm nozzle, NEMA 17 with a 5mm D-shaft, worm about 30:1, rack and pinion, at least 150mm of
travel, M10 printed thumb screw and nut, 608 bearings or plain bushings, show it meshes and travels; assumed:
module 1.5mm, 20deg, hand loads, no torque rating, a 250 x 210mm bed).
Options: bearings (608: 22mm pocket needs a hub and bridge wider than the 20mm space under the pinion) or plain: plain,
the cluster turning on a fixed 8mm steel rod. Worm on the motor's shaft (chosen) or on its own bearings with a coupling:
the shaft carries it, the worm's neck reaching past the shaft's 24mm so the thread sits in the wheel's plane.
Layout: gear axles are vertical (the gears print flat), the worm's axis is the horizontal y line at x = 29.5 over
the floor, the motor on the housing's -y plate; the rack passes over the wheel through notches in the housing's walls
and lies on the carriage's top; at slide = 0 the carriage is next to the housing and the rack's tail (115mm) stands out the
back; it retracts into the 150mm of travel as the carriage leaves, so the slide is about 4.2 times as long as it is
tall.

Phases (slide = 0, wheel turn 6deg, worm turn 0): a thread of the worm centres on the wheel's mid-plane at the contact,
where the wheel has a tooth space; the pinion has a space on +y where the rack's tooth centre is; the rack's tooth at
x = 0 enters it. slide moves the carriage -x; wheel turn = 6deg + slide / pinion radius; worm turn = -30 x that."""
import math

from aicad import (Angle, Assembly, Datum, Length, deg, gap, mm, no_interference, screw_fits, check, M3, M3_FLAT)
from parts import dims as D
from parts.gears import Cluster, Rack, Worm
from parts.hardware import Axle, Motor17, Shaft5D
from parts.housing import Housing, Lid, MotorPlate
from parts.slide_parts import Carriage, Nut, Rail, ThumbScrew, P as THREAD_P


class Slide(Assembly):
    slide: Length = 0 * mm  # the carriage's travel from the housing, 0 to 150mm

    def build(self):
        s = self.slide.value
        wheel_turn = 6.0 + math.degrees(s / D.PINION_R)  # degrees, counterclockwise about +z
        worm_turn = -30.0 * math.degrees(s / D.PINION_R)  # about the worm's axis (+y)
        self.housing = Housing()
        self.plate = MotorPlate()
        self.lid = Lid()
        self.axle = Axle().at(0 * mm, 0 * mm, D.AXLE_Z0 * mm)
        self.cluster = Cluster().at(0 * mm, 0 * mm, D.WHEEL_Z0 * mm, turn=wheel_turn * deg)
        self.motor_frame = Datum.frame(at=(D.CENTRE * mm, D.PLATE_Y0 * mm, D.WORM_Z * mm), normal="+y")
        self.worm_frame = Datum.frame(at=(D.CENTRE * mm, D.WORM_Y0 * mm, D.WORM_Z * mm), normal="+y")
        self.motor = Motor17().on(self.motor_frame)
        self.shaft = Shaft5D().on(self.motor_frame, turn=worm_turn * deg)
        self.worm = Worm().on(self.worm_frame, turn=worm_turn * deg)
        carriage_x = D.CARR_REAR0 - s
        self.rail = Rail()
        self.carriage = Carriage().at(carriage_x * mm, 0 * mm, 0 * mm)
        self.rack = Rack().at((D.RACK_X0 - s) * mm, 0 * mm, D.PINION_Z0 * mm)
        nut_x = carriage_x + Carriage.NUT_X
        nut_z0 = D.Z_HEAD + 0.6 + 0.5  # the nut against the pocket's roof: pocket 8.5 tall, nut 8
        screw_turn = 360.0 * (D.Z_HEAD - nut_z0 + THREAD_P / 2) / THREAD_P  # its thread meets the nut's void
        self.nut = Nut().at(nut_x * mm, D.RAIL_Y * mm, nut_z0 * mm)
        self.thumb = ThumbScrew().at(nut_x * mm, D.RAIL_Y * mm, D.Z_HEAD * mm, turn=screw_turn * deg)

    def checks(self):
        # the gears mesh: wheel and worm, pinion and rack, each with a small flank gap
        yield no_interference(self.cluster, self.worm)
        yield no_interference(self.cluster, self.rack)
        yield no_interference(self.worm, self.shaft)
        yield no_interference(self.shaft, self.motor)
        yield no_interference(self.cluster, self.axle)
        # the travel: 0 to 150mm, the carriage's front stops short of the rail's end at the far end
        yield check("slide is within the 150mm of travel", 0 * mm <= self.slide <= D.STROKE * mm)
        yield gap(self.carriage.front, self.rail.far_end, at_least=3 * mm,
                  name="the carriage stays on the rail, at least 3mm from its far end, at this slide")
        # fasteners: M3 countersunk x 10 into inserts (the rail dock; the lid on its four posts; the plate on its post)
        yield screw_fits(M3_FLAT, 10 * mm, through=self.housing.dock, into=self.rail.inserts)
        for i in range(4):
            yield screw_fits(M3_FLAT, 10 * mm, through=getattr(self.lid, f"screw_{i}"), into=getattr(self.housing, f"insert_{i}"))
        yield screw_fits(M3, 12 * mm, through=self.rack.screws, into=self.carriage.rack_inserts)
        yield screw_fits(M3_FLAT, 10 * mm, through=self.plate.fix, into=self.housing.plate_inserts)
        # nothing else touches
        for a, b in (("cluster", "housing"), ("cluster", "lid"), ("cluster", "plate"), ("worm", "housing"), ("worm", "plate"),
                     ("worm", "lid"), ("worm", "rack"), ("worm", "motor"), ("rack", "housing"), ("rack", "lid"),
                     ("rack", "plate"), ("motor", "housing"), ("motor", "plate"), ("axle", "housing"), ("axle", "lid"),
                     ("lid", "housing"), ("plate", "housing"), ("rail", "housing"), ("carriage", "housing"),
                     ("carriage", "rail"), ("rack", "carriage"), ("rack", "rail"), ("nut", "carriage"), ("nut", "thumb"),
                     ("thumb", "carriage"), ("thumb", "rail"), ("thumb", "rack"), ("lid", "plate"), ("shaft", "plate")):
            yield no_interference(getattr(self, a), getattr(self, b))


__main_part__ = Slide
