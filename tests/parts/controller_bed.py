"""The machine `tests/parts/test_controller.py` and `test_fuzz_controller.py` check `controller_ok` on (not a test
module): `tests/w3_trips_bed.Bed`'s slide (a carriage 0 to 100mm along +x, a D2HW_ROLLER over a dog past the high end,
its `trips`), a Tr8x2 lead screw and its nut moving it, a NEMA 23 and a DM556T on an MKS DLC32, the board's x step
output cabled to the driver's control and the switch's NC contacts to the board's x limit input. Each knob breaks one
link: `microsteps` (0: not set), `drives=False`, `trips=False`, `limit` (the board input the switch is cabled to),
`step` (the board output cabled to the driver), `speed`, `firmware`."""
from aicad import Length, deg, mm, s
from aicad.kits import mech
from aicad.kits.cnc import Board
from aicad.kits.devices import StepperDriver
from aicad.kits.wiring import Cable
from aicad.kits.cnc import controller_ok
from aicad.kits.mech import FlangeNut, LeadScrew, Nema
from aicad.kits.cnc.board_data import MKS_DLC32
from tests.w3_trips_bed import Checked

RAPID = dict(speed=100 * mm / s, accel=1000 * mm / s**2)


class Machine(Checked):
    microsteps = 8
    limit = "x_limit"
    step = "x_step"
    firmware = "grbl_esp32"
    with_drives = True
    speed: Length = 100 * mm  # a second's travel: the drives' speed is this per s

    def __init__(self, microsteps=8, limit="x_limit", step="x_step", firmware="grbl_esp32", drives=True,
                 trips=True, tool=True, **params):
        super().__init__(layout="dog", switch_name="D2HW_ROLLER", trips_kw=RAPID, with_trips=trips, **params)
        self.microsteps, self.limit, self.step, self.firmware, self.with_drives = (microsteps, limit, step, firmware,
                                                                                  drives)
        self.with_tool = tool  # False: no tool named, and none in the model

    def build(self):
        super().build()
        self.screw = LeadScrew("Tr8x2", 160 * mm).at(0 * mm, 40 * mm, 10 * mm, axis="+x")
        self.nut = FlangeNut("T8").at(20 * mm, 40 * mm, 10 * mm, axis="+x")
        self.motor = Nema(23, model="23HS22-2804S").at(300 * mm, 160 * mm, 60 * mm, 180 * deg)
        self.drv = StepperDriver("DM556T", **({"microsteps": self.microsteps} if self.microsteps else {})).at(
            500 * mm, 300 * mm, 0 * mm)
        self.board = Board(spec=MKS_DLC32).at(250 * mm, -22 * mm, 0 * mm)
        self.lead = Cable("CF9_4X05", ends=(self.motor.lead, self.drv.motor))
        self.step_cable = Cable("CF9_3X014", ends=(getattr(self.board, self.step), self.drv.control))
        self.limit_cable = Cable("CF9_3X014", ends=(self.sw.contacts, getattr(self.board, self.limit)))

    def checks(self):
        yield from super().checks()
        if self.with_drives:
            yield mech.drives_ok(self.motor, self.slide, via=mech.LeadScrewPair(self.screw, self.nut),
                              accel=1000 * mm / s**2, speed=self.speed.value * mm / s, supply=48)
        yield controller_ok(self, firmware=self.firmware, tool=self.carriage if self.with_tool else None)  # the tool rides the carriage
