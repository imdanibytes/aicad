"""A hot-air blower: a heating element in a printed duct with a fan behind it, hung from a printed arm, fed by a 24V
supply. Heat, air, current, plastic and strength meet in it. Each fault is one line changed.

By hand: 240W into 30 m3/h of air lifts it 240 / (1.16 x 1005 x 30/3600) = 24.7K; into 5 m3/h, 148K."""
from aicad import (A, Assembly, Box, Datum, Extrude, N, Part, Power, Sketch, V, W, min_wall, mm, no_interference)
from aicad.kits import thermal
from aicad.kits.structure import Load, Support, holds_ok
from aicad.kits.wiring import KF301_508, Cable, cables_ok, electrics_ok

__main_part__ = None

EXPECT = {
    "Blower": dict(ok=True, note="the sound one"),
    "NoAir": dict(ok=False, note="the inlet blocked to 5 m3/h: the air alone is 148K up, PETG softens at 70 C"),
    "ThinWire": dict(ok=False, code=("cable", "FAIL"), note="10A in a 0.14mm2 core rated 2A"),
    "SmallSupply": dict(ok=False, note="a 5A supply feeding 10A"),
    "WrongVolts": dict(ok=False, note="a 12V fan on 24V"),
    "TouchingCoil": dict(ok=False, note="the element rests on the PETG wall: 240W into plastic"),
    "WeakArm": dict(ok=False, note="60N on a 6x6 arm 150 out: 250MPa in a 47MPa plastic"),
    "HotArm": dict(ok=False, note="the arm holds cold, but it is bolted to a duct whose wall runs near its softening point"),
    "Reversed": dict(ok=False, note="the fan stands downstream of the element: its motor sits in the hot air"),
    "NoFan": dict(ok=False, note="the element is powered and the fan has no cable, but the check is still told 30 m3/h"),
}


class Supply(Part):
    process, material = "none", "aluminium_6061"
    amps = 15

    def build(self):
        self.body = Box(100 * mm, 60 * mm, 40 * mm)
        self.out_frame = Datum.frame(at=(50 * mm, 15 * mm, 20 * mm), normal="+x")
        self.port("dc_out", self.out_frame, hardware=KF301_508,
                  power=Power.out(24 * V, self.amps * A, source="the maker's sheet"))
        self.fan_frame = Datum.frame(at=(50 * mm, -15 * mm, 20 * mm), normal="+x")
        self.port("fan_out", self.fan_frame, hardware=KF301_508,
                  power=Power.out(24 * V, 1 * A, source="the maker's sheet"))


class Fan(Part):
    process, material = "none", "aluminium_6061"

    def build(self):
        self.body = Box(58 * mm, 58 * mm, 20 * mm)


class Element(Part):
    process, material = "none", "steel"
    emissivity = 0.8

    def build(self):
        self.body = Box(50 * mm, 50 * mm, 30 * mm)


class Block(Part):
    """The terminal block outside the duct that a load's own leads come out to."""

    process, material = "none", "pa66"
    volts, amps = (20, 28), 10

    def build(self):
        self.body = Box(10 * mm, 14 * mm, 12 * mm)
        self.in_frame = Datum.frame(at=(-5 * mm, 0 * mm, 6 * mm), normal="-x")
        self.port("dc_in", self.in_frame, hardware=KF301_508, power=Power.into(
            (self.volts[0] * V, self.volts[1] * V), amps=self.amps * A, source="the maker's sheet"))


class FanBlock(Block):
    amps = 0.4


class Duct(Part):
    """A square tube 60 inside, 3mm walls, 200 long, up z."""

    def build(self):
        self.outer = Box(66 * mm, 66 * mm, 200 * mm)
        self.bore = Extrude(Sketch.rect(60 * mm, 60 * mm).on(self.outer.top), 200 * mm, cut=True)
        self.port("side", self.outer.right)

    def checks(self):
        yield min_wall()


class Arm(Part):
    print_direction = (0, 1, 0)
    size = 20

    def build(self):
        s = self.size * mm
        self.bar = Box(150 * mm, s, s)
        self.port("root", self.bar.left)
        self.port("tip", self.bar.right)


class Blower(Assembly):
    flow, wire, arm, order = 30, "CF10_4G15C", Arm, (20, 120)
    supply_kind, fan_block, element_x = Supply, FanBlock, 0

    def build(self):
        self.duct = Duct()
        self.fan = Fan().at(0 * mm, 0 * mm, self.order[0] * mm)
        self.fan_end = self.fan_block().at(-38 * mm, 0 * mm, 30 * mm)
        self.element_end = Block().at(-38 * mm, 0 * mm, 130 * mm)
        self.element = Element().at(self.element_x * mm, 0 * mm, self.order[1] * mm)
        self.bracket = self.arm().at(108 * mm, 0 * mm, 90 * mm)
        self.supply = self.supply_kind().at(-250 * mm, 0 * mm, 0 * mm)
        self.feed = Cable(self.wire, ends=(self.supply.dc_out, self.element_end.dc_in))
        self.wire_fan()

    def wire_fan(self):
        self.fan_feed = Cable("CF9_4X05", ends=(self.supply.fan_out, self.fan_end.dc_in))

    def checks(self):
        yield no_interference(self.duct, self.fan)
        yield no_interference(self.duct, self.element)
        yield from cables_ok(self)
        yield from electrics_ok(self)
        yield thermal.source(self.element, 240 * W)
        yield thermal.source(self.fan, 3 * W)
        yield thermal.source(self.element_end, 0.3 * W)
        yield thermal.source(self.fan_end, 0.1 * W)
        air = thermal.enclosure((self.fan, self.element), walls=(self.duct,), flow=self.flow,
                                convection=thermal.convection(60, 40, 90))
        yield thermal.network(ambient=25, enclosure=air)
        yield thermal.temps_ok(self.duct, below=60)
        yield thermal.temps_ok(self.fan, below=70)
        yield holds_ok(self.bracket, loads=Load(self.bracket.tip, (0 * N, 0 * N, -60 * N)),
                       supports=Support(self.bracket.root))


class NoAir(Blower):
    flow = 5


class ThinWire(Blower):
    wire = "CF9_3X014"


class SmallSupply(Blower):
    class supply_kind(Supply):
        amps = 5


class WrongVolts(Blower):
    class fan_block(FanBlock):
        volts = (10, 14)


class TouchingCoil(Blower):
    element_x = -5


class ThinArm(Arm):
    size = 6


class WeakArm(Blower):
    arm = ThinArm


class HotArm(Blower):
    flow = 14


class Reversed(Blower):
    order = (150, 30)


class NoFan(Blower):
    def wire_fan(self):
        pass
