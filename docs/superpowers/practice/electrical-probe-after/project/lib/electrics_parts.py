"""The electrical probe's own parts: the spindle's speed controller with its terminals named, and the controller board
with its supply draw stated.

`SpeedController("PWM_10_50V_40A")` has no `hardware=` on its ports (the catalogue names no socket for it), so a
cable's ferrules there are "not checked". `Pwm40` is the same box with its two terminals a `Socket` of this
project's: its 40A rating is the board's own (the listing's), the screw terminal's is not published, so it is a
declaration (aicad's `rated` lists it, not the maker's)."""
from dataclasses import replace

from aicad import *
from aicad.parts import MKS_DLC32, Socket, SpeedController
from aicad.parts.elec import _sized

PWM_TERMINAL = Socket("PWM_40A_TERMINAL", rating=40.0, volts=50.0, wire=(1.0, 6.0), takes=("ferrule",), poles=2,
                      what="the generic 10 to 50V PWM board's two big screw terminals (+/- in, +/- out), taken at the "
                           "board's own 40A: the terminal block's rating is not published",
                      source="a declaration: the 40A is the board's listing's, assumed for each terminal; the block "
                             "is not named by any seller")


OUT_V = 48 * V   # the supply it is fed from (LRS-600-48): the most a chopper gives


class Pwm40(SpeedController):
    """`SpeedController("PWM_10_50V_40A")` with its input and output terminals `PWM_TERMINAL` (see the module)."""

    def build(self):
        s = self.spec
        L, W, H = _sized(self, "size", "size=(145, 91, 41)")
        self.body = Box(L, W, H)
        self.port("mount", self.body.bottom)
        where = s.origin.title if s.origin is not None else (s.source or "your ControllerSpec")
        placed = "; its terminals' place on the face assumed (the catalogue's box terminals)"
        window = (s.volts_in[0] * V, s.volts_in[1] * V)
        self.in_frame = Datum.frame(at=(-L / 2, -W / 4, H / 2), normal="-x")
        self.spindle_frame = Datum.frame(at=(-L / 2, 0 * mm, H / 2), normal="-x")
        self.port("dc_in", self.in_frame, hardware=PWM_TERMINAL,
                  power=Power.into(window, feeds=("spindle",), share=1.0,
                                   source=f"{where}; share 1.0 assumed: a PWM board draws at most its load's "
                                          f"current{placed}"))
        self.port("spindle", self.spindle_frame, hardware=PWM_TERMINAL,
                  power=Power.out(OUT_V, s.amps * A,
                                  source=f"{where}: {s.volts_out[0]:g} to {s.volts_out[1]:g}V, {s.amps:g}A; a PWM "
                                         f"board chops its input, so its output tops out at the 48V supply's, not "
                                         f"the board's 50V ceiling (worked out, declared here){placed}"))


# the board's draw is not published (the catalogue leaves it out of the sum): 1A at 24V is this project's assumption
_PORTS = tuple(replace(p, power=Power.into((12 * V, 24 * V), amps=1.0 * A,
                                           source="assumed 1A: the DLC32's draw is not published (its README: DC 12V "
                                                  "or 24V), with the margin for a fan, a probe and the limit pull-ups"))
               if p.name == "dc_in" else p for p in MKS_DLC32.ports)

CONTROLLER = replace(MKS_DLC32, name="CTRL_100x75", length=100 * mm, width=75 * mm, ports=_PORTS,
                     source="assumed: the brief's 100 x 75mm controller board, four holes 82 x 62 apart (the MKS DLC32 "
                            "pattern, kept)")
