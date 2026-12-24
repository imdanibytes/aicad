"""Lead screws and their nuts (D1 spec §1): `LeadScrew` (a plain rod, its thread cosmetic: designation, lead and
length) and `FlangeNut` (vendor-typical T8). Pure Python."""
from aicad.core.datums import Datum
from aicad.core.features import Cylinder, Holes
from aicad.core.part import Part
from aicad.core.units import Length, Quantity, mm
from aicad.kits.mech.catalogue.data import FlangeNutSpec, LeadScrewSpec, flange_nut, lead_screw
from aicad.cards import plain
from aicad.parts.bought import maker_holes, screw_hardware


class LeadScrew(Part):
    """A trapezoidal lead screw (`LeadScrew("Tr8x2", 150*mm)`), modelled as its major diameter, z 0 to `length`;
    `.lead` and `.thread` (`thread.trapezoidal`'s form) are its thread's. Ports `bottom`, `top`, `centre` (a frame
    on its axis halfway along, n +z)."""

    process = "none"
    material = "stainless_316"
    spec: LeadScrewSpec = lead_screw("Tr8x2")
    length: Length = 150 * mm

    def __init__(self, designation=None, length=None, **params):
        if designation is not None:
            params["spec"] = lead_screw(designation)
        if length is not None:
            params["length"] = length
        super().__init__(**params)

    @property
    def lead(self) -> Quantity:
        return self.spec.lead

    @property
    def thread(self):
        return self.spec.thread

    def build(self):
        self.rod = Cylinder(plain(self.spec.d) / 2, self.length)
        self.centre_frame = Datum.frame(at=(0 * mm, 0 * mm, self.length / 2), normal="+z")
        self.port("bottom", self.rod.bottom, hardware=self.spec)
        self.port("top", self.rod.top)
        self.port("centre", self.centre_frame)


class FlangeNut(Part):
    """A lead screw's flange nut (`FlangeNut("T8")`, vendor-typical): the flange's body-side face at z = 0, the
    flange below it, the body rising from it, the thread's bore through. Ports `flange` (that face, n +z: put it
    under the carriage, `joint(self.carriage.nut_seat, self.nut.flange)`, so the carriage's weight bears on it) and
    `screws` (its holes, the spec's `hole_d` for its `screw` (R1: `hole.clearance(M3, d=3.5*mm)` on a T8), so
    `screw_fits(through=nut.holes)` reads them)."""

    traits = frozenset({"flange-nut"})  # `aicad.traits`

    process = "none"
    material = "brass"
    spec: FlangeNutSpec = flange_nut("T8")

    def __init__(self, name=None, **params):
        if name is not None:
            params["spec"] = flange_nut(name)
        super().__init__(**params)

    def build(self):
        s = self.spec
        t = plain(s.flange_t)
        self.flange_disc = Cylinder(plain(s.flange_d) / 2, t).at(0 * mm, 0 * mm, -t)
        self.body = Cylinder(plain(s.body_d) / 2, plain(s.length) - t).on(self.flange_disc.top)
        self.bore = Holes(plain(s.thread_d)).through(self.body.top)
        # R1: the spec's own holes for its own screw (the T8's Ø3.5 for M3), never a fixed M3
        self.holes = Holes(maker_holes(s.screw, s.hole_d), at=s.pattern()).through(self.flange_disc.bottom)
        self.flange_frame = Datum.frame(normal="+z")
        self.port("flange", self.flange_frame, hardware=s)
        self.port("screws", self.holes, **screw_hardware(s.screw))
