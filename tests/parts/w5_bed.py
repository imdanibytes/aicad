"""W5 Task 3's bed: small machines whose wiring `wiring_ok` holds pin by pin (`tests/parts/test_wiring.py`). Each
part is a box with frame ports carrying `Power` and `pins=` (aicad's W5 test bed, no catalogue row), each machine an
assembly with cables between them, built by a function whose keywords seed one fault:

- `drive()`: a 24V supply's +V/GND to a driver's +V/GND (a DC pair), the driver's motor block A+ A- B+ B- to a
  stepper's lead (`motor_wiring=` a declared landing: a swapped phase, a reversed winding; `feed_wiring=` a reversed
  feed);
- `step()`: a board's E S D G (5V logic, `volts=`) on a driver's opto P1 (PUL/DIR/ENA, 5V 7 to 16mA, "1k for +12V,
  2k for +24V"; `opto_level=None` unpublished; `strict=True` its ENA needed, a 3-core cable a core short), the
  board fed from the supply;
- `limit()`: a switch's C/NO/NC wired NC on a header's 5V/GND/IO;
- `mains()`: an inlet's L/N on a contactor's 1/L1, its 2/T1 on a supply's L/N (single cores: the inlet's N W4's
  single-line neutral, the supply's an ac load's);
- `analog()`: a board's single-ended PWM output on a converter's input (no `-` on either signal port: the return is
  each part's common), the converter fed from the board's supply or (`floating=True`) from a second supply;
- `two_outputs()`: two boards' S on one net, declared.
"""
from aicad import A, Assembly, Box, Datum, Part, Pin, Power, V, mm
from aicad.kits.wiring import Cable
from aicad.kits.wiring.cable_catalogue import CableSpec
from aicad.kits.wiring.device_sockets import Socket

FIX = "aicad's W5 test bed"
BLOCK = Socket("W5_BED_BLOCK", rating=16.0, volts=300.0, wire=(0.2, 2.5), takes=("ferrule",), pitch=5.08,
               ferrule_max=2.5, what="a bed's screw block", source=FIX)
ONE = CableSpec(name="W5_BED_ONE", od=3 * mm, cores=1, k_moving=7.5, k_fixed=4, mm2=0.5 * mm * mm, source=FIX)

DC = (Pin("+V", "+", source=FIX), Pin("GND", "-", source=FIX))
COILS = tuple(Pin(n, "coil", net=n, source=FIX) for n in ("A+", "A-", "B+", "B-"))
OPTO_SRC = "the bed's DM556T-like P1: 'Logic signal current 7 10 16 mA'; 1k for +12V, 2k for +24V"
ENA_SRC = "the bed's driver: ENA 'By default it is left UNCONNECTED (ENABLED)'"


def opto(level=(5 * V, (0.007 * A, 0.016 * A)), strict=False) -> tuple:
    out = []
    for sig, net in (("PUL", "step"), ("DIR", "dir"), ("ENA", "enable")):
        ok = sig == "ENA" and not strict
        out += [Pin(f"{sig}+", "in+", net=net, level=level, source=ENA_SRC if ok else OPTO_SRC, open_ok=ok),
                Pin(f"{sig}-", "in-", net=net, source=ENA_SRC if ok else OPTO_SRC, open_ok=ok)]
    return tuple(out)


def esdg(volts=5 * V, firmware=True) -> tuple:
    def fw(name):
        return name if firmware else None

    return (Pin("E", "out", net="enable", level=volts, firmware=fw("I2SO.0"), source=FIX),
            Pin("S", "out", net="step", level=volts, firmware=fw("I2SO.1"), source=FIX),
            Pin("D", "out", net="dir", level=volts, firmware=fw("I2SO.2"), source=FIX), Pin("G", "-", source=FIX))


def device(name, ports, x=0, **attrs):
    """A part `name` at `x` mm with frame ports `ports`: `[(port, Power or None, pins or None, isolated)]`."""

    def build(self):
        self.body = Box(20 * mm, 10 * mm, 5 * mm)
        for i, (pname, power, pins, isolated) in enumerate(ports):
            frame = Datum.frame(at=(10 * mm, (i - 2) * 2 * mm, 2.5 * mm), normal="+x")
            setattr(self, f"{pname}_frame", frame)
            self.port(pname, frame, power=power, hardware=BLOCK, isolated=isolated, **({"pins": pins} if pins else {}))

    return type(name, (Part,), {"build": build, "process": "none", "material": "aluminium_6061", **attrs})().at(
        x * mm, 0 * mm, 0 * mm)


def supply(x=0, name="Supply"):
    return device(name, [("dc_out", Power.out(24 * V, 10 * A, source=FIX), DC, False)], x)


def driver(x=200, *, opto_level=(5 * V, (0.007 * A, 0.016 * A)), strict=False):
    return device("Driver", [("dc_in", Power.into(24 * V, amps=2 * A, source=FIX), DC, False),
                             ("control", Power.signal("in", form="logic"), opto(opto_level, strict), True),
                             ("motor", Power.out(None, 4 * A, set_by="motor", source=FIX), COILS, False)], x)


def motor(x=400):
    return device("Motor", [("lead", Power.into(None, amps=2 * A, source=FIX), COILS, False)], x)


def board(x=100, *, volts=5 * V, name="Controller", firmware=True):
    return device(name, [("dc_in", Power.into(24 * V, amps=0.5 * A, source=FIX), DC, False),
                         ("x_step", Power.signal("out", volts=5 * V, form="logic"), esdg(volts, firmware), False),
                         ("pwm", Power.signal("out", volts=5 * V, form="logic"),
                          (Pin("IO32", "out", net="pwm", level=volts, firmware="gpio.32", source=FIX),), False),
                         ("limit", Power.signal("in", volts=3.3 * V, supply=5 * V),
                          (Pin("5V", "+", source=FIX), Pin("GND", "-", source=FIX),
                           Pin("IO36", "in", net="limit", level=(0 * V, 3.3 * V), firmware="gpio.36", source=FIX)),
                          False)], x)


def _machine(build):
    asm = type("Bed", (Assembly,), {"build": build})()
    asm.record()
    return asm


def drive(*, motor_wiring=None, feed_wiring=None):
    def build(self):
        self.psu = supply(0)
        self.drv = driver(200)
        self.mot = motor(400)
        self.feed = Cable("CF9_4X05", ends=(self.psu.dc_out, self.drv.dc_in),
                          **({"wiring": feed_wiring, "spare": (3, 4)} if feed_wiring else {}))
        self.motor_cable = Cable("CF9_4X05", ends=(self.drv.motor, self.mot.lead),
                                 **({"wiring": motor_wiring} if motor_wiring else {}))

    return _machine(build)


def step(*, volts=5 * V, opto_level=(5 * V, (0.007 * A, 0.016 * A)), strict=False, firmware=True):
    def build(self):
        self.psu = supply(0)
        self.board = board(100, volts=volts, firmware=firmware)
        self.drv = driver(200, opto_level=opto_level, strict=strict)
        self.board_feed = Cable("CF9_4X05", ends=(self.psu.dc_out, self.board.dc_in))
        self.drv_feed = Cable("CF9_4X05", ends=(self.psu.dc_out, self.drv.dc_in))
        self.x_step = Cable("CF9_3X014", ends=(self.board.x_step, self.drv.control))

    return _machine(build)


def limit(wiring="nc"):
    def build(self):
        self.psu = supply(0)
        self.board = board(100)
        self.sw = device("Switch", [("contacts", Power.signal("out", form="contact"),
                                     (Pin("C", "com", source=FIX), Pin("NO", "no", source=FIX),
                                      Pin("NC", "nc", source=FIX)), False)], 300, wiring=wiring)
        self.board_feed = Cable("CF9_4X05", ends=(self.psu.dc_out, self.board.dc_in))
        self.x_limit = Cable("CF9_3X014", ends=(self.sw.contacts, self.board.limit))

    return _machine(build)


def mains():
    def build(self):
        self.inlet = device("Inlet", [("line", Power.out(230 * V, 10 * A, ac=True, source=FIX),
                                       (Pin("L", "L", source=FIX), Pin("N", "N", source=FIX)), False)], 0)
        self.k = device("Contactor", [("l1", Power.into(None, feeds=("t1",), share=1.0, ac=True, source=FIX),
                                       (Pin("1/L1", "L", source=FIX),), False),
                                      ("t1", Power.out(None, 16 * A, ac=True, passes="l1", source=FIX),
                                       (Pin("2/T1", "L", source=FIX),), False)], 100)
        self.psu = device("Supply", [("ac_in", Power.into(230 * V, amps=1 * A, ac=True, source=FIX),
                                      (Pin("L", "L", source=FIX), Pin("N", "N", source=FIX)), False),
                                     ("dc_out", Power.out(24 * V, 10 * A, source=FIX), DC, True)], 200)
        self.w_in = Cable("H07V_K_1", ends=(self.inlet.line, self.k.l1))
        self.w_out = Cable("H07V_K_1", ends=(self.k.t1, self.psu.ac_in))

    return _machine(build)


def analog(*, floating=False):
    def build(self):
        self.psu = supply(0)
        self.psu2 = supply(0, name="Supply2")
        self.board = board(100)
        self.conv = device("Converter", [("dc_in", Power.into(24 * V, amps=0.1 * A, source=FIX), DC, False),
                                         ("pwm", Power.signal("in", form="logic"),
                                          (Pin("IN", "in", net="pwm", level=(0 * V, 5 * V), source=FIX),), False)],
                           300)
        self.board_feed = Cable("CF9_4X05", ends=(self.psu.dc_out, self.board.dc_in))
        self.conv_feed = Cable("CF9_4X05", ends=((self.psu2 if floating else self.psu).dc_out, self.conv.dc_in))
        self.pwm = Cable(ONE, ends=(self.board.pwm, self.conv.pwm))

    return _machine(build)


def two_outputs():
    def build(self):
        self.psu = supply(0)
        self.a = board(100, name="BoardA")
        self.b = board(300, name="BoardB")
        self.feed_a = Cable("CF9_4X05", ends=(self.psu.dc_out, self.a.dc_in))
        self.feed_b = Cable("CF9_4X05", ends=(self.psu.dc_out, self.b.dc_in))
        self.s = Cable("CF9_3X014", ends=(self.a.x_step, self.b.x_step), wiring={1: ("S", "S"), 2: ("G", "G")},
                       spare=(3,))

    return _machine(build)
