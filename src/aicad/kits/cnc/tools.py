"""A router's cutting head as parts (R1 spec §2): `Spindle` (a spindle or trim router: its clamp band, its body, its
nose to the collet nut's face) and `EndMill` (its shank and flutes, its tip where the collet's hold leaves it). The
cutting force acts at the cutter's `tip`: `Load(self.cutter.tip, ...)`. Pure Python."""
import math

from aicad.core.datums import Datum
from aicad.core.features import Box, Cylinder
from aicad.core.part import Part
from aicad.core.power import Power, basis_of
from aicad.core.units import Length, Quantity, mm, require
from aicad.errors import caller_source
from aicad.cards import plain
from aicad.parts.bought import PartError, check_size
from aicad.kits.cnc.tool_data import (C3D_201, ER11, DC52_500W, EQUIVALENT_D, ColletSpec, EndMillSpec, ToolSpec,
                                   collet, end_mill, holder_fix, seat_refusal, spindle, stickout)


class Spindle(Part):
    """A spindle or trim router (`Spindle("DC52_500W", nose=45*mm)`): its tool axis along z, the clamp band's lower
    edge at z = 0, its body up to `body_l` (the band its mount grips: the body's diameter, `clamp_d`; a Kress its 24mm
    collar under a body of the spec's `section_w` x `section_h`), its nose down to the collet nut's face at z = -nose.
    `nose` (from the band's lower edge to the nut's face) is the maker's where one publishes it (the Kress's 27.7mm)
    and else a parameter: measure yours (no maker of a 52, 65 or 80mm spindle or a Makita or DeWalt publishes it; a
    wrong one moves the tip and every Z check). Ports `clamp` (the band's lower edge on the axis, n +z: the mount's
    bore seats it), `nut` (the nut's face on the axis, n -z: `joint(self.spindle.nut, self.cutter.nut)` puts a cutter
    in its collet), `top`, `lead` (W1: where its cable leaves, its top on the axis, n +z, typical: a `Cable`'s end;
    W3: `power=Power.into(volts, watts=power_in)` where its spec gives `volts`).
    A cutter's shank sits inside its nose by design: no no_interference between them (jointed at its `nut`, the two are
    a found `collet` relation, `kernel.collet_relations`, which `parts-overlap` reads as explaining it).
    R2: `stiffness=` its nose's radial stiffness at its nut, collet included (`stiffness=2*N/um`: no maker publishes
    one, so `tip_ok` names its break-even when it is absent; its tilt under a cutter's moment is not in it), `bore=`
    how deep a shank may go past its collet into its shaft (a cutter set deeper is refused without it). Its material is an effective density (its spec's mass over its body; a `ToolSpec` of your own carries its own,
    `own_density`), so its body weighs its catalogue mass; the nose adds its own volume at that density (about 3% on
    a DC52 with a 45mm nose: the heavier figure, a Z axis's load)."""

    traits = frozenset({"tool-holder", "lead", "dc-motor"})  # `aicad.traits`

    process = "none"
    spec: ToolSpec = DC52_500W
    nose: Length = 0 * mm  # 0: the spec's (a parameter where the spec has none)
    nose_d: Length = 0 * mm  # 0: the spec's
    stiffness = None  # R2: its nose's radial stiffness, collet included (given; no maker publishes one)
    bore = None  # R2: how deep a shank may go on past its collet, into its shaft (given; no maker draws it)

    def __init__(self, name=None, *, stiffness=None, bore=None, **params):
        if name is not None:
            params["spec"] = spindle(name)
        super().__init__(**params)
        source = caller_source()
        if stiffness is not None:
            stiffness = require(stiffness, "stiffness", f"Spindle(\"{self.spec.name}\") stiffness= (its nose's radial "
                                f"stiffness, collet included: stiffness=2*N/um)", source)
            if not stiffness.value > 0:
                raise PartError(f"Spindle(\"{self.spec.name}\", stiffness={stiffness}): stiffness= is over 0: its "
                                f"nose's radial stiffness as you measured it (a dial at the nut under a known side "
                                f"load)", source=source)
        if bore is not None:
            bore = require(bore, "length", f"Spindle(\"{self.spec.name}\") bore= (how deep a shank may go past its "
                           f"collet: bore=10*mm)", source)
            if bore.value < 0:
                raise PartError(f"Spindle(\"{self.spec.name}\", bore={bore}): bore= is how deep a shank may go on "
                                f"past its collet, 0 or more", source=source)
        # external state, as Nema(holding=): a fresh copy, a pattern and the build cache keep them
        if stiffness is not None:
            self.stiffness = stiffness
        if bore is not None:
            self.bore = bore

    @property
    def material(self) -> str:
        return self.spec.material

    def own_density(self, name: str):
        """The density of its spec's own material (a `ToolSpec` of your own: its mass over its body), for
        `aicad.process.material_of`; None for any other material (a catalogue head's is
        registered, `aicad.materials`)."""
        s = self.spec
        if name != s.material or not name.startswith("spindle_custom_"):
            return None
        return Quantity(s.effective_density(), "density")

    def _joint_rule(self, name: str, other, source) -> None:
        """Batch 8 (M1): the head's nut decides the collet. A cutter jointed to its `nut` sits in a collet this head
        takes (`tool_data.seats`: a spindle's ER collet for its own nut, a router's own), or the joint is refused,
        naming the collets it takes and the cutters they hold. R2: a cutter set past its collet's length needs the
        spindle's `bore=`, deep enough."""
        cutter = other.owner
        if name == "nut" and other.name == "nut" and isinstance(cutter, EndMill):
            insert = cutter.insert if cutter.insert.value > 0 else None
            refusal = seat_refusal(self.spec, cutter.spec, cutter.collet, insert, self.bore)
            if refusal is not None:
                raise PartError(refusal, source=source)

    def build(self):
        s = self.spec
        for what in ("nose", "nose_d"):  # (fuzz B21)
            check_size(getattr(self, what), f"Spindle(\"{s.name}\") {what}", caller_source())
        if self.nose.value < 0:
            raise PartError(f"Spindle(\"{s.name}\", nose={self.nose}): nose= is negative: it is the distance from the "
                            f"clamp band's lower edge down to the collet nut's face; measure yours, "
                            f"Spindle(\"{s.name}\", nose=45*mm)", source=caller_source())
        s.effective_density()  # a spec with no mass or no body (or a band with no section) is refused, naming the field
        nose = self.nose if self.nose.value > 0 else (plain(s.nose) if s.nose is not None else None)
        if nose is None:
            raise PartError(f"Spindle(\"{s.name}\") needs nose=, from its clamp band's lower edge to its collet nut's "
                            f"face: no maker publishes it (only the Kress 800's, 27.7mm); measure yours, "
                            f"Spindle(\"{s.name}\", nose=45*mm)", source=caller_source())
        r = plain(s.clamp_d) / 2
        if s.band is not None:  # a router with a drawn collar: the band, a body above it
            band = plain(s.band)
            self.band = Cylinder(r, band)
            self.body = Box(plain(s.section_w), plain(s.section_h), plain(s.body_l) - band).at(
                0 * mm, 0 * mm, band)
        else:
            self.body = Cylinder(r, plain(s.body_l))
        d = self.nose_d if self.nose_d.value > 0 else plain(s.nose_d)
        self.nose_body = Cylinder(d / 2, nose).at(0 * mm, 0 * mm, -nose)
        self.clamp_frame = Datum.frame(normal="+z")
        self.nut_frame = Datum.frame(at=(0 * mm, 0 * mm, -nose), normal="-z")
        self.top_frame = Datum.frame(at=(0 * mm, 0 * mm, plain(s.body_l)), normal="+z")
        self.lead_frame = Datum.frame(at=(0 * mm, 0 * mm, plain(s.body_l)), normal="+z")  # W1 (typical)
        self.port("clamp", self.clamp_frame, hardware=s)
        self.port("nut", self.nut_frame)
        self.port("top", self.top_frame)
        # W3: its winding's volts and rated power where its spec gives the volts (a spec without draws nothing)
        power = None if s.volts is None else Power.into(
            plain(s.volts), watts=plain(s.power_in), basis=basis_of(getattr(s.power_in, "source", None)),
            source=f"{s.name}: {s.volts.value:g}V, {s.power_in.value:g}W")
        # W5: its motor's + and - (typical: no maker names them), where it draws
        from aicad.kits.wiring.device_pins import dc_pair_pins

        self.port("lead", self.lead_frame, power=power,
                  pins=None if power is None else dc_pair_pins(f"{s.name}: its motor's terminals"))


class EndMill(Part):
    """An end mill (`EndMill("C3D_201", collet=collet("ER11"))`): its tip at z = 0, its flutes up to `flute_l`, its
    shank up to `oal`; held in `collet` to the least of the collet's length and its shank's (no flutes inside), or
    `insert` (a trim router's collet depth is unpublished: Bosch's 20mm least; at most its shank's length), so its tip
    stands `stickout` out of the nut's face. A shank outside the collet's range is refused, naming the collets and
    cutters that fit (an 8mm shank in a DIN ER11: the vendor's C3D_ER11_8 or an ER20). Its collet is the head's: a
    cutter jointed to a `Spindle`'s nut in a collet that head does not take (another nut's, a router's collet in a
    spindle or a spindle's in a router) is refused at the joint, naming the collets it takes. A carbide cutter
    weighs at carbide's density; in `holds` it is a round rod of 0.8 x its cutting diameter (`catalog_section`,
    Mitsubishi Materials' equivalent diameter), never a slice of this body. Ports `tip` (z = 0, n -z: where the cutting force acts,
    `Load(self.cutter.tip, ...)`), `nut` (the plane that meets the nut's face, n +z:
    `joint(self.spindle.nut, self.cutter.nut)`), `top`."""

    traits = frozenset({"cutter"})

    process = "none"
    material = "carbide"
    spec: EndMillSpec = C3D_201
    collet: ColletSpec = ER11
    insert: Length = 0 * mm  # 0: as deep as the collet holds it

    def __init__(self, name=None, **params):
        if name is not None:
            params["spec"] = end_mill(name)
        if isinstance(params.get("collet"), str):
            params["collet"] = collet(params["collet"])
        super().__init__(**params)

    def catalog_section(self) -> dict:
        """Its section as `holds` reads it (audit m3): a round carbide rod of the equivalent diameter, 0.8 x its cutting
        diameter (`tool_data.EQUIVALENT_D`, Mitsubishi Materials' rule: its flutes are no solid rod), over its whole
        length; the area, second moments, J (2·I, a round section's), outline and their source, as
        `Extrusion.catalog_section` gives them."""
        de = EQUIVALENT_D.value * self.spec.d.value
        i = math.pi * de ** 4 / 64
        return {"area": math.pi * de * de / 4, "ix": i, "iy": i, "j": 2 * i, "w": de, "h": de,
                "source": EQUIVALENT_D.source, "j_source": EQUIVALENT_D.source}

    @property
    def stickout(self):
        return stickout(self.spec, self.collet, None if self.insert.value == 0 else self.insert)

    def build(self):
        s, c = self.spec, self.collet
        if s.fault() is not None:  # (fuzz B16): a spec of your own, checked before it is drawn
            raise PartError(s.fault(), source=caller_source())
        check_size(self.insert, f"EndMill(\"{s.name}\") insert", caller_source())  # (fuzz B21)
        if not c.holds(s.shank):
            whose = getattr(getattr(c.range_max, "source", None), "title", None)  # a ColletSpec of your own: none
            raise PartError(f"EndMill(\"{s.name}\"): its {s.shank} shank is outside the {c.name}'s "
                            f"{c.range_min} to {c.range_max}{f' ({whose})' if whose else ''}: use {holder_fix(s, c)}",
                            source=caller_source())
        flute, oal = plain(s.flute_l), plain(s.oal)
        self.flutes = Cylinder(plain(s.d) / 2, flute)
        self.shank = Cylinder(plain(s.shank) / 2, oal - flute).at(0 * mm, 0 * mm, flute)
        self.tip_frame = Datum.frame(normal="-z")
        self.nut_frame = Datum.frame(at=(0 * mm, 0 * mm, self.stickout), normal="+z")
        self.top_frame = Datum.frame(at=(0 * mm, 0 * mm, oal), normal="+z")
        self.port("tip", self.tip_frame, hardware=s)
        self.port("nut", self.nut_frame)
        self.port("top", self.top_frame)
