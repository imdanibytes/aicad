"""The small mains fixtures W4's tests share (not a test module): a fused inlet (`Inlet`: a 230V source behind its
fuse, its PE tab), an emergency stop (`Stop`: one NC pole), a momentary start button (`Start`), a contactor (`Coil`:
a main pole and a hold-in contact, both switched by its coil, double insulated), a mains supply (`Psu`: its input
current at rated load, a DC output, its FG), a DC load (`Motor`) and an earth stud (`Stud`). Every value here is the
fixture's own; the catalogue's parts are tested with their rows."""
from aicad import A, Assembly, Box, Datum, Part, Power, V, mm
from aicad.kits.wiring import Cable

from tests.w3_fixtures import BLOCK

FIXTURE = "aicad's W4 test fixture"


class _Box(Part):
    process = "none"
    material = "aluminium_6061"
    size = (40, 30, 20)

    def build(self):
        self.body = Box(*(v * mm for v in self.size))
        self.frames = {}

    def _port(self, name, x, power, hardware=BLOCK):
        f = Datum.frame(at=(x * mm, 0 * mm, 10 * mm), normal="+x" if x >= 0 else "-x")
        setattr(self, f"{name}_frame", f)
        self.port(name, f, hardware=hardware, power=power)


class Inlet(_Box):
    """A fused inlet: `line` a `volts` source behind its `fuse` (amps), keeping Littelfuse's 25%; `pe` its earth tab."""

    def __init__(self, volts=230 * V, fuse=6.3 * A, **params):
        super().__init__(**params)
        self.volts, self.fuse = volts, fuse

    def build(self):
        super().build()
        self._port("line", 20, Power.out(self.volts, self.fuse, ac=True, margin=0.25, source=FIXTURE))
        self._port("pe", -20, Power.earth("source", source=FIXTURE))


class Stop(_Box):
    """An emergency stop: one NC pole, `line` to `load`, rated `rating` (3A, AC-15 at 240V)."""

    positive_opening = True
    class_ii = True

    def __init__(self, rating=3 * A, **params):
        super().__init__(**params)
        self.rating = rating

    def build(self):
        super().build()
        self._port("line", -20, Power.into(None, feeds=("load",), share=1.0, ac=True, source=FIXTURE))
        self._port("load", 20, Power.out(None, self.rating, ac=True, passes="line", source=FIXTURE))


class Start(Stop):
    """A start button: one NO pole, momentary."""

    momentary = True
    positive_opening = False


class Coil(_Box):
    """A contactor: its main pole `l1` to `t1` and its hold-in `n13` to `n14`, both live while coil `a1` (230V, 0.04A,
    its window 195.5 to 253V: 0.85 to 1.1 of it) is fed."""

    class_ii = True

    def __init__(self, coil_window=(195.5 * V, 253 * V), **params):
        super().__init__(**params)
        self.coil_window = coil_window

    def build(self):
        super().build()
        self._port("l1", -20, Power.into(None, feeds=("t1",), share=1.0, ac=True, source=FIXTURE))
        self._port("t1", 20, Power.out(None, 16 * A, ac=True, passes="l1", coil="a1", source=FIXTURE))
        self._port("n13", -10, Power.into(None, feeds=("n14",), share=1.0, ac=True, source=FIXTURE))
        self._port("n14", 10, Power.out(None, 6 * A, ac=True, passes="n13", coil="a1", source=FIXTURE))
        self._port("a1", -5, Power.into(self.coil_window, amps=0.04 * A, ac=True, source=FIXTURE))


class Psu(_Box):
    """A mains supply: `ac_in` (90 to 264V, 6.8A at 115V and 3.4A at 230V at rated load), `dc_out` 48V 7.3A, `fg`
    its earth (`earthed=False` leaves it off: a class I part with no bond)."""

    def __init__(self, earthed=True, **params):
        super().__init__(**params)
        self.earthed = earthed

    def build(self):
        super().build()
        self._port("ac_in", -20, Power.into((90 * V, 264 * V), ac=True, ac_amps=((115 * V, 6.8 * A), (230 * V, 3.4 * A)),
                                            source=FIXTURE))
        self._port("dc_out", 20, Power.out(48 * V, 7.3 * A, source=FIXTURE))
        if self.earthed:
            self._port("fg", -10, Power.earth(source=FIXTURE))


class Motor(_Box):
    def build(self):
        super().build()
        self._port("dc_in", -20, Power.into(48 * V, amps=3 * A, source=FIXTURE))


class Spin(_Box):
    """A spindle on a governor's output: 4A at up to 100V."""

    def build(self):
        super().build()
        self._port("dc_in", -20, Power.into((12 * V, 100 * V), amps=4 * A, source=FIXTURE))


class Stud(_Box):
    """An earth stud: one bond many conductors land on."""

    def build(self):
        super().build()
        self._port("pe", 0, Power.earth(source=FIXTURE))


MAINS = "CF5_4G075"   # the fixtures' mains cable: 4G0.75, a green-yellow core
EARTH = "CF10_4G15C"  # an earth run: 4G1.5


class Mains(Assembly):
    """inlet -> stop -> (start | hold-in) -> coil; inlet -> contactor pole -> supply -> motor; the supply's FG and the
    inlet's PE on a stud. `latch=False` feeds the coil through the stop alone (no start, no hold-in); `button=
    False` leaves the start button out, the hold-in alone on the coil; `stop_on_coil=
    False` feeds the coil from the inlet, the stop nowhere on it; `earth` the earth cables' spec; `fg=False` the
    supply unbonded; `volts` the inlet's; `fuse` its fuse."""

    latch = True
    button = True
    stop_on_coil = True
    earth = EARTH
    fg = True
    volts = 230 * V
    fuse = 6.3 * A

    def build(self):
        self.inlet = Inlet(volts=self.volts, fuse=self.fuse).at(0 * mm, 0 * mm, 0 * mm)
        self.stop = Stop().at(100 * mm, 0 * mm, 0 * mm)
        self.k = Coil().at(200 * mm, 0 * mm, 0 * mm)
        self.psu = Psu(earthed=self.fg).at(300 * mm, 0 * mm, 0 * mm)
        self.motor = Motor().at(400 * mm, 0 * mm, 0 * mm)
        self.stud = Stud().at(0 * mm, 100 * mm, 0 * mm)
        self.w_stop = Cable(MAINS, ends=(self.inlet.line, self.stop.line))
        if self.latch:
            if self.button:
                self.start = Start().at(150 * mm, 100 * mm, 0 * mm)
                self.w_start = Cable(MAINS, ends=(self.stop.load, self.start.line))
                self.w_coil = Cable(MAINS, ends=(self.start.load, self.k.a1))
            self.w_hold = Cable(MAINS, ends=(self.stop.load, self.k.n13))
            self.w_coil2 = Cable(MAINS, ends=(self.k.n14, self.k.a1))
        elif self.stop_on_coil:
            self.w_coil = Cable(MAINS, ends=(self.stop.load, self.k.a1))
        else:
            self.w_coil = Cable(MAINS, ends=(self.inlet.line, self.k.a1))
        self.w_pole = Cable(MAINS, ends=(self.inlet.line, self.k.l1))
        self.w_psu = Cable(MAINS, ends=(self.k.t1, self.psu.ac_in))
        self.w_dc = Cable("CF9_4X05", ends=(self.psu.dc_out, self.motor.dc_in))
        self.e_in = Cable(self.earth, ends=(self.inlet.pe, self.stud.pe))
        if self.fg:
            self.e_psu = Cable(self.earth, ends=(self.stud.pe, self.psu.fg))


class Panel(Assembly):
    """The catalogue's mains parts wired as the router wires them: a Schurter KD inlet (`fuse`, at `mains`), the
    XB5AS8444 stop and the XB5AA31 start onto a Finder 22.34's coil, its third pole the hold-in, its first feeding an
    LRS-350-48 and its second the kit governor, each through an H05VV-F 3G1 cord whose green-yellow core runs from the
    earth stud to its earth (`pe=`); the inlet's PE to the stud on an H07V-K 2.5mm² green-yellow core. `cord` the
    cords' spec; `bonded=False` leaves the governor's core off."""

    fuse = "LF218_T10A"
    mains = 230 * V
    cord = "H05VV_F_3G1"
    bonded = True

    def build(self):
        from aicad.kits.devices import Contactor, EarthStud, IecInlet, MainsButton, PowerSupply, SpeedController

        self.inlet = IecInlet("SCHURTER_KD", fuse=self.fuse, mains=self.mains).at(0 * mm, 0 * mm, 0 * mm)
        self.stop = MainsButton("XB5AS8444", mains=self.mains).at(150 * mm, 0 * mm, 0 * mm)
        self.start = MainsButton("XB5AA31", mains=self.mains).at(250 * mm, 0 * mm, 0 * mm)
        self.k = Contactor("FINDER_22_34_230").at(400 * mm, 0 * mm, 0 * mm)
        self.stud = EarthStud().at(0 * mm, 200 * mm, 0 * mm)
        self.psu = PowerSupply("LRS-350-48").at(600 * mm, 0 * mm, 0 * mm)
        self.governor = SpeedController("KIT_GOVERNOR_500W").at(600 * mm, 300 * mm, 0 * mm)
        self.motor = Motor().at(900 * mm, 0 * mm, 0 * mm)
        core = "H07V_K_1"
        self.w_in = Cable(core, ends=(self.inlet.line, self.k.l1))
        self.w_jump = Cable(core, ends=(self.k.l1, self.k.l2))
        self.w_stop = Cable(core, ends=(self.k.l2, self.stop.line))
        self.w_start = Cable(core, ends=(self.stop.load, self.start.line))
        self.w_hold = Cable(core, ends=(self.stop.load, self.k.l3))
        self.w_coil = Cable(core, ends=(self.start.load, self.k.a1))
        self.w_coil2 = Cable(core, ends=(self.k.t3, self.k.a1))
        self.e_in = Cable("H07V_K_25_GNYE", ends=(self.inlet.pe, self.stud.pe))
        self.c_psu = Cable(self.cord, ends=(self.k.t1, self.psu.ac_in), pe=(self.stud.pe, self.psu.fg))
        gov_pe = dict(pe=(self.stud.pe, self.governor.pe)) if self.bonded else {}
        self.c_gov = Cable(self.cord, ends=(self.k.t2, self.governor.ac_in), **gov_pe)
        self.w_dc = Cable("CF9_4X05", ends=(self.psu.dc_out, self.motor.dc_in))
        self.spin = Spin().at(900 * mm, 300 * mm, 0 * mm)
        self.w_spin = Cable("CF10_4G15C", ends=(self.governor.spindle, self.spin.dc_in))
