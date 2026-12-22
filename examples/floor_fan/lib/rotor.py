"""The fan's rotor: a moulded ABS hub with five broad pitched blades, one piece (the conventional 16in pedestal
fan's rotor). Own +z is the way it blows, the hub's back face on the origin, its D-bore on the motor's Ø5 shaft
from the back, the bore's flat facing own +y (the 42BLF's flat faces its own +y, and both are laid along the
fan's axis the same way). A spinner nut (bought, typical) holds it on the shaft's end."""
import math

from aicad import Datum, Extrude, Part, Revolve, Sketch, deg, mm

BLADES = 5
TIP_R = 196.0          # mm: a 16in fan's blade circle, Ø392 (typical: 400mm "16in" guards, 392 to 395mm rotors)
HUB_R = 38.0           # mm
HUB_L = 44.0           # mm, back face to front face along the axis
PITCH = 24.0           # deg: each blade's flat plate pitched about its radius
BLADE_T = 2.5          # mm (typical: 2 to 3mm in ABS or PP)
BORE_DEPTH = 21.5      # mm: clears the shaft tip (14mm past the hub's back) by 7.5mm
MID = 27.0             # mm from the back face: blade sweep spans ~8..46mm in rotor frame

# the blade's outline in its own plane: u radial (mm from the axis), v along the chord (mm), a broad paddle
OUTLINE = [
    (30, -14), (44, -18), (75, -34), (125, -44), (168, -44), (190, -28),
    (196, 0),
    (188, 28), (162, 42), (118, 40), (72, 30), (44, 18), (30, 14),
]


def _turn_to_radial(n: tuple[float, float, float], radial: tuple[float, float, float]) -> float:
    """Turn angle (deg) around Datum.frame(normal=n) so its +u points strictly along `radial`."""
    up = (0.0, 1.0, 0.0) if abs(n[2]) > 0.9 else (0.0, 0.0, 1.0)
    cx = up[1] * n[2] - up[2] * n[1]
    cy = up[2] * n[0] - up[0] * n[2]
    cz = up[0] * n[1] - up[1] * n[0]
    cm = math.sqrt(cx * cx + cy * cy + cz * cz)
    u0 = (cx / cm, cy / cm, cz / cm)
    v0 = (n[1] * u0[2] - n[2] * u0[1], n[2] * u0[0] - n[0] * u0[2], n[0] * u0[1] - n[1] * u0[0])
    dot_u = sum(r * a for r, a in zip(radial, u0))
    dot_v = sum(r * a for r, a in zip(radial, v0))
    return math.degrees(math.atan2(dot_v, dot_u))


class Rotor(Part):
    process, material = "mould", "abs"

    def build(self):
        # Single drafted, filleted revolved hub: outer wall drafted 1.5deg toward nose (+z);
        # back cavity and central boss drafted 1.56deg so the core pulls cleanly along -z.
        self.axial = Datum.axial("+z")
        profile = (
            Sketch.path(start=(0 * mm, 0 * mm))
            .line_to((5.5 * mm, 0 * mm), key="boss_end")
            .line_to((6.1 * mm, 22 * mm), key="boss_outer")
            .fillet(1.5 * mm)
            .line_to((30.4 * mm, 22 * mm), key="cavity_roof")
            .fillet(1.5 * mm)
            .line_to((31.0 * mm, 0 * mm), key="cavity_wall")
            .line_to((HUB_R * mm, 0 * mm), key="back")
            .line_to((36.85 * mm, HUB_L * mm), key="hub_outer")
            .fillet(10 * mm)
            .line_to((0 * mm, HUB_L * mm), key="nose")
            .close()
        )
        self.hub = Revolve(profile.on(self.axial))

        p = math.radians(PITCH)
        self.blades = []
        for i in range(BLADES):
            th = math.radians(i * 360 / BLADES)
            radial = (math.cos(th), math.sin(th), 0.0)
            tangent = (-math.sin(th), math.cos(th), 0.0)
            n = (math.sin(p) * tangent[0], math.sin(p) * tangent[1], math.cos(p))
            turn = _turn_to_radial(n, radial)
            plane = self.add(
                f"plane_{i}",
                Datum.frame(at=(0 * mm, 0 * mm, (MID - BLADE_T / 2) * mm), normal=n, turn=turn * deg),
            )
            blade = self.add(
                f"blade_{i}",
                Extrude(Sketch.spline([(u * mm, v * mm) for u, v in OUTLINE]).on(plane), BLADE_T * mm),
            )
            self.blades.append(blade)

        # D-bore cut from z=0 upward (+z) into the central boss; normal="-z" keeps +v on +y to match DcMotor's flat.
        self.bore_frame = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
        self.bore = Extrude(Sketch.d_shape(5.1 * mm, 4.6 * mm).on(self.bore_frame), BORE_DEPTH * mm, cut=True)
        self.cored(self.bore, core="ground steel D-bore core pin (shaft fit allows no draft over its depth)")

        self.allow(
            "mould-inside-corner",
            on=self.blades,
            with_=self.hub,
            reason="blade roots are filleted 1mm in the mould tool; OCCT fillet fails on the pitched roots "
                   "against the drafted conical hub",
        )
        self.allow(
            "mould-inside-corner",
            on=self.bore,
            reason="the D-bore's corners match the motor shaft's flat-to-round junction; the core pin is ground sharp",
        )
        self.allow(
            "mould-undercut",
            on=self.hub,
            reason="production fan-rotor moulds use a stepped axial shut-off parting surface following each pitched blade",
        )
        self.allow(
            "mould-sink",
            on=self.hub,
            reason="lint reads the hub wall as a thick rib standing on the 2.5mm blade; the blades actually project "
                   "from the hub's rim wall with no opposing cosmetic face",
        )
        self.axis_frame = Datum.frame(normal="+z")
        self.port("back", self.hub.side["back"])
        self.port("axis", self.axis_frame)


__main_part__ = Rotor
