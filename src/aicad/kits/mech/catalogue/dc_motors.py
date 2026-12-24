"""`DcMotor` (E5): a bought brushless or brushed DC motor (`aicad.kits.mech.catalogue.dc_motor_data`), placed as a stepper is, for
`mech.drives_ok` on any coordinate. Pure Python."""
from aicad.core.datums import Datum
from aicad.core.features import Box, Cylinder, Extrude, Holes
from aicad.core.part import Part
from aicad.core.sketch import Sketch
from aicad.core.units import Quantity, mm, value_text
from aicad.errors import caller_source
from aicad.hole import tapped
from aicad.cards import plain
from aicad.parts.bought import PartError
from aicad.kits.mech.catalogue.motors import shaft_turns
from aicad.kits.mech.catalogue.dc_motor_data import DC_MOTORS, BLF42_01, DcMotorSpec


def dc_motor(name: str = "42BLF01") -> DcMotorSpec:
    """A catalogue DC motor by name (`aicad catalog bldc`)."""
    found = DC_MOTORS.get(name.strip().upper()) if isinstance(name, str) else None
    if found is None:
        raise PartError(f"DcMotor: no catalogue motor {value_text(name)} (the catalogue's: {', '.join(DC_MOTORS)}); a "
                        f"motor of your own: DcMotor(spec=DcMotorSpec(...)) from its datasheet",
                        source=caller_source())
    return found


class DcMotor(Part):
    """`DcMotor("42BLF01")` (or `spec=` a `DcMotorSpec` of your own): a DC motor whose square body runs behind its
    face. Origin the flange face's centre, +z out of it, the D-flat facing +y. Ports as a `Nema`'s: `face`, `shaft`
    (the boss face on the axis, n along the shaft), `shaft_tip`, `screws` (the tapped holes, `screw_holes`) and
    `lead` (at the rear, -y). It weighs its catalogue mass (`own_density`), and a `mech.Spin` about its shaft turns
    the shaft with what is on it (`turns_with`)."""

    process = "none"
    spec: DcMotorSpec = BLF42_01

    def __init__(self, model=None, **params):
        if model is not None:
            params["spec"] = dc_motor(model)
        super().__init__(**params)

    @property
    def material(self) -> str:
        return f"dc_motor_{self.spec.name.lower()}"

    def own_density(self, name: str):
        """Its catalogue mass over its drawn solid (`aicad.process.material_of`): the body, the pilot and the shaft."""
        if name != self.material:
            return None
        s = self.spec
        f, L = s.flange.value, s.length.value
        r, rs = s.pilot.value / 2, s.shaft.value / 2
        volume = f * f * L + 3.14159265 * (r * r * s.pilot_h.value + rs * rs * s.shaft_length.value)
        return Quantity(s.mass.value / volume * 1000, "density")  # g/mm³ -> g/cm³

    def build(self):
        s = self.spec
        f, L = plain(s.flange), plain(s.length)
        self.body = Box(f, f, L).at(0 * mm, 0 * mm, -L)
        self.pilot = Cylinder(plain(s.pilot) / 2, plain(s.pilot_h))
        self.shaft_round = Extrude(Sketch.circle(plain(s.shaft) / 2).on(self.pilot.top),
                                   plain(s.shaft_length) - plain(s.flat_length))
        self.shaft_flat = Extrude(Sketch.d_shape(plain(s.shaft), plain(s.flat)).on(self.shaft_round.end),
                                  plain(s.flat_length))
        h = plain(s.bolts) / 2
        self.screw_holes = Holes(tapped(s.screw), plain(s.tapped),
                                 at=[(-h, -h), (h, -h), (h, h), (-h, h)]).through(self.body.top)
        zero = 0 * mm
        self.face_frame = Datum.frame(normal="+z")
        self.shaft_frame = Datum.frame(at=(zero, zero, plain(s.pilot_h)), normal="+z")
        self.tip_frame = Datum.frame(at=(zero, zero, plain(s.pilot_h) + plain(s.shaft_length)), normal="+z")
        self.lead_frame = Datum.frame(at=(zero, -f / 2, -L + 5 * mm), normal="-y")
        self.port("face", self.face_frame)
        self.port("shaft", self.shaft_frame)
        self.port("shaft_tip", self.tip_frame)
        self.port("screws", self.screw_holes)
        self.port("lead", self.lead_frame)

    def turns_with(self, port) -> tuple | None:
        """`Nema.turns_with`'s (`shaft_turns`)."""
        return shaft_turns(self, port)
