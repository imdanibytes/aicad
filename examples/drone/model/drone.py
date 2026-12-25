"""The whole drone, wired."""
from aicad import A, Assembly, Sim, V, build_order, check, connect, deg, given, limit, mass, mm, reach
from aicad.kits import circuit, mech
from aicad.kits.wiring import Cable, cables_ok, electrics_ok, wiring_ok
from aicad.parts import Nut, Screw
from model.airframe.canopy import HIGH, Canopy
from model.airframe.plates import CAMERA_SCREWS, CANOPY_SCREWS, BottomPlate, TopPlate, on_arms
from model.arm import Arm
from model.avionics.camera_head import CameraHead
from model.avionics.gps import Gps
from model.avionics.receiver import Receiver
from model.avionics.stack import Stack
from model.avionics.video_unit import VideoUnit
from model.dims import CLAMP_SCREWS, GAP, LOADED, PAD, PLATE_TOP, VIDEO, WEIGHT
from model.power.battery import Battery
from model.power.battery_pad import BatteryPad
from model.power.capacitor import Capacitor
from model.power.leads import BATTERY_LEAD, MOTOR_LEAD, VIDEO_LEAD, signal
from model.power.strap import BatteryStrap
from model.propulsion.specs import AMPS_LIMIT, FLAT_AMPS_LOW

ARMS = {"front_left": (45, True), "back_left": (135, False), "back_right": (225, True), "front_right": (315, False)}


class Drone(Assembly):
    """x forward, y to its left, z up; z 0 is the arms' centre line."""

    motor_leads = 0.816 * AMPS_LIMIT  # in each of a motor's three wires, two of which carry its current at a time

    def build(self):
        self.bottom = BottomPlate()
        for name, (way, clockwise) in ARMS.items():
            setattr(self, name, Arm(clockwise=clockwise).at(0 * mm, 0 * mm, 0 * mm, way * deg))
        self.top = TopPlate()
        for i, (x, y) in enumerate(on_arms(CLAMP_SCREWS)):
            setattr(self, f"arm_screw{i}", Screw("ISO 4762 M3", length=40 * mm).at(x * mm, y * mm, -PLATE_TOP * mm))
            setattr(self, f"arm_nut{i}", Nut("ISO 7040 M3").at(x * mm, y * mm, PLATE_TOP * mm))

        self.pad = BatteryPad().at(0 * mm, 0 * mm, -(PLATE_TOP + PAD) * mm)
        self.battery = Battery().at(0 * mm, 0 * mm, -(PLATE_TOP + PAD) * mm)
        self.front_strap = BatteryStrap().at(11 * mm, 0 * mm, 0 * mm)
        self.back_strap = BatteryStrap().at(-11 * mm, 0 * mm, 0 * mm)
        self.store = Capacitor().at(-44 * mm, -10 * mm, (-GAP / 2 + 6.25) * mm, axis="+y")

        self.head = CameraHead()
        for i, (x, y) in enumerate(CAMERA_SCREWS):
            setattr(self, f"camera_screw{i}", Screw("ISO 4762 M3", length=10 * mm).at(x * mm, y * mm, -PLATE_TOP * mm))
            setattr(self, f"camera_nut{i}", Nut("ISO 7040 M3").at(x * mm, y * mm, (3 - GAP / 2) * mm))
        self.video = VideoUnit().at(0 * mm, 0 * mm, GAP / 2 * mm, 45 * deg)
        r = VIDEO * 2**0.5
        for i, (x, y) in enumerate(((r, 0), (0, r), (-r, 0), (0, -r))):
            setattr(self, f"video_screw{i}", Screw("ISO 4762 M2", length=5 * mm).at(x * mm, y * mm, PLATE_TOP * mm, axis="-z"))
        self.stack = Stack().at(0 * mm, 0 * mm, PLATE_TOP * mm)
        self.canopy = Canopy()
        for i, (x, y) in enumerate(CANOPY_SCREWS):
            setattr(self, f"canopy_screw{i}", Screw("ISO 10642 M3", length=8 * mm).at(x * mm, y * mm, (PLATE_TOP + 3) * mm, axis="-z"))
            setattr(self, f"canopy_nut{i}", Nut("ISO 4032 M3").at(x * mm, y * mm, GAP / 2 * mm, axis="-z"))
        self.gps = Gps().at(-9 * mm, 0 * mm, (PLATE_TOP + HIGH) * mm)
        self.receiver = Receiver().at(-2 * mm, 3 * mm, (PLATE_TOP + HIGH - 2) * mm, axis="-z")

        self.wires()
        self.allow("cable-lead-in", reason="the video unit's: two thin wires, 40mm in all, that bend once over the plate's edge")
        self.powered()
        self.held_to()

    def wires(self):
        for name in ARMS:
            arm = getattr(self, name)
            setattr(self, f"{name}_lead", Cable(MOTOR_LEAD, ends=(arm.lead, getattr(self.stack, name)), slack=0.03,
                                                via=[arm.mount_tie, arm.leg_tie, arm.tube_tie], current=self.motor_leads))
        self.battery_lead = Cable(BATTERY_LEAD, ends=(self.battery.lead, self.stack.battery), via=[self.canopy.tie])
        self.gps_lead = Cable(signal(6, 2.8), ends=(self.stack.gps, self.gps.lead))
        self.receiver_lead = Cable(signal(4, 2.4), ends=(self.stack.receiver, self.receiver.lead))
        self.video_lead = Cable(VIDEO_LEAD, ends=(self.stack.video, self.video.power), via=[self.top.lead_edge])
        self.camera_lead = Cable(signal(1, 2.8), ends=(self.video.camera, self.head.lead), current=0.1 * A)

    def powered(self):
        """The circuit: the battery through its lead to the controllers' board, and from there to each motor."""
        esc = self.stack.esc
        cells, line = self.battery.cells, circuit.Lead(of=self.battery_lead)
        self.line, self.ground = line, circuit.Ground()
        connect(cells.plus, line.a)
        connect(line.b, self.store.store.a, esc.own.plus, self.stack.fc.own.plus, *(getattr(esc, f"{n}_path").a for n in ARMS))
        motors = [getattr(self, n).motor.takes for n in ARMS]
        for name, takes in zip(ARMS, motors):
            connect(getattr(esc, f"{name}_path").b, takes.plus)
        connect(cells.minus, self.store.store.b, esc.own.minus, self.stack.fc.own.minus, self.ground.pin, *(m.minus for m in motors))

    def held_to(self):
        """What the circuit must hold, flat out."""
        motors = [getattr(self, n).motor.takes for n in ARMS]
        limit(self.store.store, "peak_volts", at_most=35 * V)
        limit(self.line, "peak_amps", at_most=60 * A)  # the battery's XT60, for a short time
        for takes in motors:
            limit(takes.plus, "voltage", at_least=LOADED[0], at_most=LOADED[1], during="flat out")

    def sims(self):
        motors = [getattr(self, n).motor.takes for n in ARMS]
        yield Sim("all flat out, full battery", *(given(m, draw=AMPS_LIMIT) for m in motors), doing="flat out")
        yield Sim("one flat out, full battery", given(motors[0], draw=AMPS_LIMIT), doing="flat out")
        yield Sim("all flat out, nearly flat battery", given(self.battery.cells, emf=14.4 * V),
                  *(given(m, draw=FLAT_AMPS_LOW) for m in motors), doing="flat out")

    def checks(self):
        weighs = mass(self)
        yield check(f"weighs {weighs.value:.0f}g, no more than its propellers were worked out for", weighs <= WEIGHT)
        for name in ARMS:
            yield mech.turns_ok(self, getattr(self, name).spin)
        yield from cables_ok(self, ambient=40)
        yield from electrics_ok(self, ambient=40)
        yield from wiring_ok(self)
        yield reach(self.bottom.arm_screws, without=[self.battery, self.pad], desk=False)  # slid out of the slack straps
        yield build_order(self, base=self.bottom)


__main_part__ = Drone
