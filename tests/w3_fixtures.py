"""The small electrical fixtures W3 Tasks 5 to 7 share (not a test module): a 24V source on a screw block (`Src`), a
load on one (`Load`, `through=True` for one a run goes on from), a chopper driver's stand-in (`Pass`: its `dc_in`
draws 0.67 of its `motor` output's current), a junction (`Junction`), a motor on a driver through a junction
(`motor_on`), and a W1 run with no power anywhere (`w1_motor_to_tray`). Every value here is the fixture's own; the
catalogue's parts are tested with their rows."""
from aicad import A, Assembly, Box, Datum, Part, Power, V, mm
from aicad.kits.wiring import Cable
from aicad.kits.mech import Nema
from aicad.kits.wiring.cable_catalogue import FERRULE_05, JST_XH, terminal
from aicad.kits.wiring.device_sockets import Socket

FIXTURE = "aicad's W3 test fixture"

# a 5.08mm screw block of the fixtures' own: any number of poles (the conductors' count is Task 6's, on its own
# fixtures), ferrules to 2.5mm²
BLOCK = Socket("FIX_BLOCK_508", rating=16.0, volts=300.0, wire=(0.2, 2.5), takes=("ferrule",), pitch=5.08,
               ferrule_max=2.5, what="a fixture's screw block", source=FIXTURE)
# the same block, two conductors to a pole: a run in and a run on (`Load(through=True)`)
THROUGH = Socket("FIX_BLOCK_508_2", rating=16.0, volts=300.0, wire=(0.2, 2.5), takes=("ferrule",), pitch=5.08,
                 per_pole=2, ferrule_max=2.5, what="a fixture's screw block, two conductors a pole", source=FIXTURE)
GECKO = ("Gecko Drive, step motor basics: a chopper driver's supply current is at most 0.67 of its phase current "
         "(the fixture's figure)")


class Src(Part):
    """A 24V, 10A source (`Src(volts=48*V, amps=7.3*A)`): its `dc_out` on a screw block at +x."""

    process = "none"
    material = "aluminium_6061"

    def __init__(self, volts=24 * V, amps=10 * A, **params):
        super().__init__(**params)
        self.volts, self.amps = volts, amps

    def build(self):
        self.body = Box(60 * mm, 40 * mm, 20 * mm)
        self.out_frame = Datum.frame(at=(30 * mm, 0 * mm, 10 * mm), normal="+x")
        self.port("dc_out", self.out_frame, hardware=BLOCK,
                  power=Power.out(self.volts, self.amps, source=FIXTURE))


class Load(Part):
    """A load on a screw block at -x (`Load(amps=2*A)`, or `watts=`): `through=True` takes a run in and a run on at its
    one `dc_in` (a daisy chain); `volts` its window (24V); `block` a catalogue socket in place of the fixture's (whose
    rating is the fixture's own, so `rated` lists it: not its maker's)."""

    process = "none"
    material = "aluminium_6061"

    def __init__(self, amps=None, *, watts=None, volts=24 * V, through=False, block=None, basis=None, **params):
        super().__init__(**params)
        self.amps, self.watts, self.volts, self.through, self.block = amps, watts, volts, through, block
        self.basis = basis  # W3 fix batch 16: its draw's basis (None: declared)

    def build(self):
        self.body = Box(40 * mm, 30 * mm, 20 * mm)
        self.in_frame = Datum.frame(at=(-20 * mm, 0 * mm, 10 * mm), normal="-x")
        self.port("dc_in", self.in_frame, hardware=self.block or (THROUGH if self.through else BLOCK),
                  power=Power.into(self.volts, amps=self.amps, watts=self.watts, source=FIXTURE, basis=self.basis))


class Pass(Part):
    """A chopper driver's stand-in: `dc_in` (20 to 50V, `share=0.67` of its `motor`'s current, Gecko's) and `motor`
    (`Power.out(None, 5.6*A, set_by="motor")`), both on one screw block on its -y side."""

    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(118 * mm, 75 * mm, 34 * mm)
        self.dc_frame = Datum.frame(at=(20 * mm, -37.5 * mm, 17 * mm), normal="-y")
        self.motor_frame = Datum.frame(at=(40 * mm, -37.5 * mm, 17 * mm), normal="-y")
        self.port("dc_in", self.dc_frame, hardware=BLOCK,
                  power=Power.into((20 * V, 50 * V), feeds=("motor",), share=0.67, source=GECKO))
        self.port("motor", self.motor_frame, hardware=BLOCK,
                  power=Power.out(None, 5.6 * A, set_by="motor", source=FIXTURE))


class Junction(Part):
    """A junction block: its `j` port's hardware the terminal both cables are crimped with (`Junction(JST_VH)`), its
    n the way the run goes on (+x)."""

    process = "none"
    material = "aluminium_6061"

    def __init__(self, term=JST_XH, **params):
        super().__init__(**params)
        self.term = term

    def build(self):
        self.body = Box(30 * mm, 20 * mm, 10 * mm)
        self.j_frame = Datum.frame(at=(15 * mm, 0 * mm, 5 * mm), normal="+x")
        self.port("j", self.j_frame, hardware=self.term)


class Tray(Part):
    """A tray with a ferrule terminal (`t`, W1's form: no power)."""

    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(100 * mm, 60 * mm, 10 * mm)
        self.t_frame = Datum.frame(at=(-50 * mm, 0 * mm, 5 * mm), normal="-x")
        self.port("t", self.t_frame, hardware=FERRULE_05)


LEAD_AT = (0.0, -35.2, -50.5)  # a 23HS22's lead port in its own frame (W1 Task 2: the connector keep-out's face)


class MotorOn(Assembly):
    """A NEMA 23 (23HS22, 2.8A) whose stock lead runs to a junction, a chain cable from there to a driver's `motor`, the
    driver's `dc_in` fed from a `Src`: `motor`, `lead`, `join`, `motor_cable`, `driver`, `src`, `feed`."""

    driver_cls = Pass
    lead_spec = "LEAD_23HS22"
    junction = "JST_VH"
    chain_spec = "CF9_4X05"
    feed_spec = "CF9_4X05"

    def build(self):
        self.join = Junction(terminal(self.junction))
        # the lead leaves 100mm behind the junction and 100mm to its side, at its height, heading away (-y)
        self.motor = Nema(23, model="23HS22-2804S").at((-100 - LEAD_AT[0] + 15) * mm, (100 - LEAD_AT[1]) * mm,
                                                       (5 - LEAD_AT[2]) * mm)
        self.driver = self.driver_cls().at(300 * mm, 150 * mm, 0 * mm)
        self.src = Src().at(300 * mm, 400 * mm, 0 * mm)
        self.lead = Cable(self.lead_spec, ends=(self.motor.lead, self.join.j))
        self.motor_cable = Cable(self.chain_spec, ends=(self.join.j, self.driver.motor))
        self.feed = Cable(self.feed_spec, ends=(self.src.dc_out, self.driver.dc_in))


def motor_on(driver_cls=Pass, lead="LEAD_23HS22", junction="JST_VH") -> MotorOn:
    """A `MotorOn` with its driver class, its motor's lead and its junction's terminal (a catalogue name)."""
    return type("MotorOn", (MotorOn,), {"driver_cls": driver_cls, "lead_spec": lead, "junction": junction})()


class MotorToTray(Assembly):
    """W1's run: a NEMA 23's lead to a JST_XH junction, a CF10_4X05C on to a ferrule on a tray; no source anywhere."""

    def build(self):
        self.join = Junction(JST_XH)
        self.motor = Nema(23, model="23HS22-2804S").at((-100 - LEAD_AT[0] + 15) * mm, (100 - LEAD_AT[1]) * mm,
                                                       (5 - LEAD_AT[2]) * mm)
        self.tray = Tray().at(300 * mm, 0 * mm, 0 * mm)
        self.lead = Cable("LEAD_23HS22", ends=(self.motor.lead, self.join.j))
        self.cable = Cable("CF10_4X05C", ends=(self.join.j, self.tray.t))


def w1_motor_to_tray() -> MotorToTray:
    return MotorToTray()


# --- W3 Task 9: a small bay for the outputs' tests ---------------------------------------------------------------------

from aicad import deg, s  # noqa: E402
from aicad.kits.cnc import MKS_DLC32, Board  # noqa: E402
from aicad.kits.devices import PowerSupply, StepperDriver  # noqa: E402
from aicad.kits.wiring import cables_ok, electrics_ok  # noqa: E402
from tests.w3_trips_bed import Checked  # noqa: E402


BOARD_AT = (250 * mm, -22 * mm, 0 * mm)
PSU24_AT = (354 * mm, -180 * mm, 0 * mm)
RAPID = dict(speed=100 * mm / s, accel=1000 * mm / s**2)  # an axis at 100mm/s: d = 5.0mm (a dog with a flat)
LEAD = "CF9_4X05"  # the motors' run to their drivers: a 4 x 0.5mm² cable, ferruled by its core


class Bay(Checked):
    """`tests/w3_trips_bed.Bed` (a slide, a carriage and a D2HW long-hinge switch, `adjusted=True`, with its `trips`)
    and, 300mm off it, an electronics shelf: an LRS-350-48, two DM556Ts (20 to 50V: a DM556's 45V ceiling is under
    the rail) fed from it, and two NEMA 23s (23HS22) whose stock leads run to a JST_VH junction each and on to their
    driver's `motor` block (`MotorOn`'s layout, shifted). Every part and rating is the catalogue's."""

    ambient = 40  # the bay's air, °C (`Bay.ambient = 60` in a subclass)

    def __init__(self, layout="dog", switch_name="D2HW_ROLLER", trips_kw=None, **params):
        super().__init__(layout=layout, switch_name=switch_name,
                         trips_kw=RAPID if trips_kw is None else trips_kw, **params)

    def build(self):
        super().build()
        self.psu = PowerSupply("LRS-350-48").at(670 * mm, 75 * mm, 0 * mm, -90 * deg)  # its block at y 182.5, to +y
        for i in (0, 1):
            x = 500 + 300 * i
            drv = StepperDriver("DM556T").at(x * mm, 300 * mm, 0 * mm)  # P2 on its -y side, motor at x + 40
            mot = Nema(23, model="23HS22-2804S").at((x + 40) * mm, (162.5 - 35.2) * mm, (5 + 50.5) * mm, 180 * deg)
            setattr(self, f"drv{i}", drv)
            setattr(self, f"mot{i}", mot)
            setattr(self, f"lead{i}", Cable(LEAD, ends=(mot.lead, drv.motor)))
            setattr(self, f"feed{i}", Cable("CF9_4X05", ends=(self.psu.dc_out, drv.dc_in)))

        # the switch's NC contacts to the DLC32's X- input, the board on its own 24V supply
        self.board = Board(spec=MKS_DLC32).at(*BOARD_AT)
        self.psu24 = PowerSupply("LRS-50-24").at(*PSU24_AT)
        self.limit = Cable("CF9_3X014", ends=(self.sw.contacts, self.board.x_limit))
        self.feed24 = Cable("CF9_4X05", ends=(self.psu24.dc_out, self.board.dc_in))

    def checks(self):
        yield from super().checks()
        yield from cables_ok(self)
        yield from electrics_ok(self, ambient=self.ambient)
