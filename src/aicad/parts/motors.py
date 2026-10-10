"""Motors and couplers (D1 spec §1): `Nema` and `Coupler`, bought-in parts with sourced dimensions
(`aicad.parts.data`). Pure Python."""
from aicad.catalog import M5
from aicad.core.datums import Datum
from aicad.core.features import Box, Cylinder, Extrude, Holes
from aicad.core.part import Part
from aicad.core.sketch import Sketch
from aicad.core.units import Quantity, mm
from aicad.hole import clearance, tapped
from aicad.parts.data import CouplerSpec, NemaSpec, coupler, nema


def _plain(q: Quantity) -> Quantity:
    return Quantity(q.value, q.dim)


class Nema(Part):
    """A NEMA 14, 17 or 23 stepper (`Nema(17, length=40*mm)`; the body lengths are the drawings' families). Origin
    the flange face's centre, +z out of it: the body behind (−z), the pilot boss and the shaft in front, the D-flat
    the shaft's last `flat_length` facing +y, the connector's keep-out at the rear on −y. Ports: `face` (the flange
    face, n +z: `joint(self.plate.seat, self.motor.face)`), `shaft` (the boss face on the axis, n along the shaft),
    `shaft_tip`, `screws` (the tapped holes: `screw_fits(M3, 8*mm, through=plate.holes, into=motor.screws)`)."""

    process = "none"
    material = "steel"
    spec: NemaSpec = nema(17)

    def __init__(self, size=None, length=None, **params):
        if size is not None or length is not None:
            params["spec"] = nema(17 if size is None else size, length)
        super().__init__(**params)

    def build(self):
        s = self.spec
        f, L = _plain(s.flange), _plain(s.length)
        self.body = Box(f, f, L).at(0 * mm, 0 * mm, -L)
        self.pilot = Cylinder(_plain(s.pilot) / 2, _plain(s.pilot_h))
        # the shaft round its whole length, then the flat cut from the tip: a D extruded on a round end of the same
        # diameter fails the fuse's guard (OCCT-046)
        d = _plain(s.shaft)
        flat_v = _plain(s.flat) - d / 2  # the flat's offset from the axis on +y: `flat` across from the far side
        self.shaft_body = Extrude(Sketch.circle(d / 2).on(self.pilot.top), _plain(s.shaft_length))
        self.flat_cut = Extrude(Sketch.rect(d + 2 * mm, d / 2).on(self.shaft_body.end, offset=(0 * mm, flat_v + d / 4)),
                                _plain(s.flat_length), cut=True)
        w, h, proud = (_plain(c) for c in s.connector)
        self.connector = Box(w, proud, h).at(0 * mm, -(f / 2 + proud / 2), -L)
        if s.tapped is not None:
            self.screw_holes = Holes(tapped(s.screw), _plain(s.tapped), at=s.pattern()).through(self.body.top)
        else:  # NEMA 23: the flange's through holes, 5mm deep (a typical flange)
            self.screw_holes = Holes(clearance(M5, "close"), 5 * mm, at=s.pattern()).through(self.body.top)
        self.face_frame = Datum.frame(normal="+z")
        self.shaft_frame = Datum.frame(at=(0 * mm, 0 * mm, _plain(s.pilot_h)), normal="+z")
        self.tip_frame = Datum.frame(at=(0 * mm, 0 * mm, _plain(s.pilot_h) + _plain(s.shaft_length)), normal="+z")
        self.port("face", self.face_frame, hardware=s)
        self.port("shaft", self.shaft_frame)
        self.port("shaft_tip", self.tip_frame)
        self.port("screws", self.screw_holes, hardware=s.screw)


class Coupler(Part):
    """A helical shaft coupler (`Coupler(5*mm, 8*mm)`, vendor-typical Ø19 x 25mm): z 0 to its length, the d1 bore
    from the bottom, d2 from the top. Ports `end_a`/`end_b` (its end faces), `seat_a`/`seat_b` (where each shaft's
    tip sits, 0.5mm either side of the middle: `joint(self.motor.shaft_tip, self.coupler.seat_a)`), `set_a`/`set_b`
    (the set screws' heads on its side, n +x, M3: `reach(self.coupler.set_a)`)."""

    process = "none"
    material = "aluminium_6061"
    spec: CouplerSpec = coupler()

    def __init__(self, d1=None, d2=None, kind="helical", **params):
        if d1 is not None or d2 is not None or kind != "helical":
            params["spec"] = coupler(5 * mm if d1 is None else d1, 8 * mm if d2 is None else d2, kind)
        super().__init__(**params)

    def build(self):
        s = self.spec
        L, r = _plain(s.length), _plain(s.od) / 2
        self.body = Cylinder(r, L)
        self.bore_a = Holes(_plain(s.d1), L / 2 + 1 * mm).through(self.body.bottom)
        self.bore_b = Holes(_plain(s.d2), L / 2).through(self.body.top)
        e = _plain(s.set_from_end)
        self.end_a_frame = Datum.frame(normal="-z")
        self.end_b_frame = Datum.frame(at=(0 * mm, 0 * mm, L), normal="+z")
        self.seat_a_frame = Datum.frame(at=(0 * mm, 0 * mm, L / 2 - 0.5 * mm), normal="-z")
        self.seat_b_frame = Datum.frame(at=(0 * mm, 0 * mm, L / 2 + 0.5 * mm), normal="+z")
        self.set_a_frame = Datum.frame(at=(r, 0 * mm, e), normal="+x")
        self.set_b_frame = Datum.frame(at=(r, 0 * mm, L - e), normal="+x")
        self.port("end_a", self.end_a_frame, hardware=s)
        self.port("end_b", self.end_b_frame)
        self.port("seat_a", self.seat_a_frame)
        self.port("seat_b", self.seat_b_frame)
        self.port("set_a", self.set_a_frame, hardware=s.set_screw)
        self.port("set_b", self.set_b_frame, hardware=s.set_screw)
