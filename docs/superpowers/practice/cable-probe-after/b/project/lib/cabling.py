"""The router's cabling hardware (cable-probe b): everything a cable is tied to or ends on that aicad.parts has no part for.

Clip      a printed P-clip pad, 12 x 12 x 3 PETG, lying on one face of the frame; its port `c` is the cable's centre,
          d/2 off the pad's face (the seated rule), its n the way the cable runs there. Made per face and run by
          `clip(face, run)`: a part's string attributes are a subclass's, not parameters.
Junction  a clip whose port carries a crimp housing (MICROFIT_3): where a motor's stock lead meets the cable that
          runs on to the board (two housings, one pair).
LimitSwitch  a 36 x 12 mechanical end-stop module (a roller-lever switch and a 3-pin JST XH header), `term` the cable's
          end on the header: aicad.parts has no switch (stated sizes, typical).
Riser     the plate that carries X's drag chain's moving bracket (and J_z, the Z motor's junction) off X's plate, with a
          boom for the spindle's cable; in the world's axes (see the class).
"""
from aicad import *
from aicad.parts import JST_XH, MICROFIT_3

DIRS = {"+x": (1, 0, 0), "-x": (-1, 0, 0), "+y": (0, 1, 0), "-y": (0, -1, 0), "+z": (0, 0, 1), "-z": (0, 0, -1)}
PAD = 12 * mm        # the clip's pad, square
PAD_T = 3 * mm       # and its thickness: a cable's centre sits PAD_T + d/2 + LIFT off the face it is tied to
LIFT = 0.8 * mm      # aicad lets a clip's port stand up to 1mm further off its face; a cable that bends away just past the
                     # pad's edge then clears it (at d/2 it grazes the pad's end: clear, 0.06mm³)


class Clip(Part):
    """A cable clip: a 12 x 12 x 3 pad on a face (its origin on the face, `face` the way the pad stands out of it),
    the cable's port `c` over the pad's middle, d/2 off its face, n along `run` (square to `face`)."""

    process = "fdm"
    material = "petg"
    d: Length = 7 * mm
    t: Length = 3 * mm        # the pad's thickness: a standoff when the cable must stand off the face
    face = "+z"
    run = "+x"
    hardware = None

    def build(self):
        n = DIRS[self.face]
        size = [PAD, PAD, PAD]
        centre = [0 * mm, 0 * mm, 0 * mm]
        at = [0 * mm, 0 * mm, 0 * mm]
        for i in range(3):
            if n[i]:
                size[i] = self.t
                centre[i] = n[i] * self.t / 2
                at[i] = n[i] * (self.t + self.d / 2 + LIFT)
        self.pad = Box(size[0], size[1], size[2]).at(centre[0], centre[1], centre[2] - size[2] / 2)
        self.run_frame = Datum.frame(at=tuple(at), normal=self.run)
        if self.hardware is None:
            self.port("c", self.run_frame)
        else:
            self.port("c", self.run_frame, hardware=self.hardware)


_CLASSES = {}


def clip(face, run, hardware=None):
    """The Clip subclass for a pad on `face` (the way it stands out of its surface) carrying a cable along `run`."""
    key = (face, run, hardware.name if hardware is not None else None)
    if key not in _CLASSES:
        name = "Clip" if hardware is None else "Junction"
        name += "_" + face.replace("+", "p").replace("-", "m") + "_" + run.replace("+", "p").replace("-", "m")
        _CLASSES[key] = type(name, (Clip,), {"face": face, "run": run, "hardware": hardware, "__module__": __name__})
    return _CLASSES[key]


def junction(face, run):
    return clip(face, run, MICROFIT_3)


class LimitSwitch(Part):
    """A mechanical end-stop module: a 36 x 12 x 1.6 board lying on a face (`face`, the way it stands out of it), its
    long axis along `run` (square to `face`), a 20 x 6.4 x 10 roller-lever switch on it and a 3-pin JST XH header at
    its +run end. Stated sizes (typical: no maker's drawing is behind them). The origin is the board's centre on the
    face; `term` is the XH housing's cable end, 4mm past the header, n along `run`."""

    process = "none"
    material = "pcb_assembly"
    face = "+z"
    run = "+x"

    def build(self):
        n, r = DIRS[self.face], DIRS[self.run]
        c = (n[1] * r[2] - n[2] * r[1], n[2] * r[0] - n[0] * r[2], n[0] * r[1] - n[1] * r[0])  # across: n x r

        def box(a0, alen, b0, blen, w0, wlen):
            """A Box spanning a0..a0+alen along run, b0.. across, w0.. out of the face, as (size, bottom-centre)."""
            size = [abs(r[i]) * alen + abs(c[i]) * blen + abs(n[i]) * wlen for i in range(3)]
            mid = [r[i] * (a0 + alen / 2) + c[i] * (b0 + blen / 2) + n[i] * (w0 + wlen / 2) for i in range(3)]
            return Box(size[0], size[1], size[2]).at(mid[0], mid[1], mid[2] - size[2] / 2)

        self.pcb = box(-18 * mm, 36 * mm, -6 * mm, 12 * mm, 0 * mm, 1.6 * mm)
        self.switch = box(-16 * mm, 20 * mm, -3.2 * mm, 6.4 * mm, 1.6 * mm, 10 * mm)
        self.header = box(10 * mm, 8 * mm, -3 * mm, 6 * mm, 1.6 * mm, 6 * mm)
        at = [r[i] * 22 * mm + n[i] * 4.6 * mm for i in range(3)]
        self.term_frame = Datum.frame(at=tuple(at), normal=self.run)
        self.port("term", self.term_frame, hardware=JST_XH)


_SWITCHES = {}


def limit_switch(face, run):
    """The LimitSwitch subclass lying on `face` with its header end along `run`."""
    if (face, run) not in _SWITCHES:
        name = "LimitSwitch_" + face.replace("+", "p").replace("-", "m") + "_" + run.replace("+", "p").replace("-", "m")
        _SWITCHES[(face, run)] = type(name, (LimitSwitch,), {"face": face, "run": run, "__module__": __name__})
    return _SWITCHES[(face, run)]


class Riser(Part):
    """The plate that holds X's drag chain's moving bracket over the beam, and the boom the spindle's
    cable runs out on: 6061, a top plate 136 x 66 x 12 (x 0 to 136, y 109 to 175, z 416.5 to 428.5: the bracket's seat,
    the chain's upper run's underside) on two 12 x 12 legs bolted to the top of X's plate (z 395, y 109 to 121), and
    a boom 36 x 89 x 12 forward from its right end (x 100 to 136, y 20 to 109) clear of the Z stage (its plate reaches
    x 82.5). In the world's axes (placed `axis="+y"` at `(pos, -X_Z, X_Y)`: its origin the
    world's at pos = 0). Its port `jz` is the Z motor's junction, on the chain's neutral line, n -x."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.top = Box(136 * mm, 66 * mm, 12 * mm).at(68 * mm, 142 * mm, 416.5 * mm)
        self.boom = Box(36 * mm, 89 * mm, 12 * mm).at(118 * mm, 64.5 * mm, 416.5 * mm)
        self.legs = Box(12 * mm, 12 * mm, 21.5 * mm).at_each([Pose(8 * mm, 115 * mm, 395 * mm),
                                                              Pose(64 * mm, 115 * mm, 395 * mm)])
        self.jz_frame = Datum.frame(at=(35 * mm, 149.5 * mm, 438.15 * mm), normal="-x")
        self.port("jz", self.jz_frame, hardware=MICROFIT_3)
