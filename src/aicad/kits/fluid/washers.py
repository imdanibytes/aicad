"""Flat seals (fluids round two, 2026-10-28): a hose washer or flat gasket as a value (`washer(od, id, t)`) and a
part (`SealWasher`), the compression a parallel thread's joint gives it (`SealWasherSpec.checks(gap, pressure)`: a G thread
seals on its washer, not its flanks), and `seated_ok(...)`: a flat seal measured where the placed model clamps it (a
washer between two parts, a diaphragm's rim), in `aicad.kits.fluid.kernel.fluid_seats`.

The rules (`GASKET`): an elastomer flat seal is compressed 15 to 35% of its thickness (less does not seat it, more
cuts it or squeezes it out); its seating stress, the rubber's modulus times the strain (a lower bound: no shape
factor), at least m x the pressure (ASME VIII-1 Appendix 2's gasket factor m: 0.5 for an elastomer under 75 Shore A,
1.0 from 75 up; its seating stress y 0). Pure Python: never imports OCP or aicad.kernel."""
from dataclasses import dataclass, field
from typing import ClassVar

from aicad.cards import Source
from aicad.checks import Declaration, Measured, check_part, declares
from aicad.core.datums import Datum
from aicad.core.features import Revolve
from aicad.core.graph import ModelError
from aicad.core.part import Part
from aicad.core.sketch import Sketch
from aicad.core.units import Length, Quantity, mm, require, value_text
from aicad.errors import caller_source
from aicad.kits.fluid.seals import SealError, not_negative
from aicad.checks import check_of

COMPRESSION = (0.15, 0.35)  # an elastomer flat seal's compression, of its thickness
MODULUS = {"epdm": 4.0, "rubber": 4.0, "nbr": 5.5}  # MPa: Young's modulus of a 60 (EPDM washer) / 70 Shore A rubber
GASKET_M = 0.5  # ASME's m for an elastomer under 75 Shore A
GASKET = Source("flat elastomer seals: ASME VIII-1 Appendix 2's gasket factors and the makers' compression range",
                "compressed 15 to 35% of the thickness; m 0.5 (elastomer under 75 Shore A), y 0", "typical",
                note="from memory: ASME's table 2-5.1 lists elastomers without fabric under 75A at m 0.50, y 0 and "
                     "75A or harder at m 1.00, y 200psi; the compression range is the gasket makers' usual for "
                     "solid rubber. The seating stress E x strain has no shape factor: a lower bound")


@dataclass(frozen=True)
class SealWasherSpec:
    """A flat washer `od` x `id` x `t` of an elastomer (`material`: "epdm" by default, a hose washer's)."""

    kind: ClassVar[str] = "washer"  # a Part param type, as a gland is

    od: Quantity
    id: Quantity
    t: Quantity
    material: str = "epdm"

    @property
    def name(self) -> str:
        return f"washer {self.od.value:g} x {self.id.value:g} x {self.t.value:g} {self.material.upper()}"

    def __str__(self) -> str:
        return self.name

    @property
    def modulus(self) -> float:
        return MODULUS.get(self.material, MODULUS["rubber"])

    def checks(self, gap, pressure, *, name: str | None = None):
        """The washer clamped to `gap` (the space the joint leaves it, a length) sealing `pressure`: its compression
        within `COMPRESSION` and its seating stress at least m x the pressure (`GASKET`)."""
        source = caller_source()
        g = require(gap, "length", "washer checks gap", source).value
        p = not_negative(pressure, "stress", "washer checks pressure", source)
        yield from compression_checks(name or self.name, 1 - g / self.t.value, self.modulus, p,
                                      f"{self.t.value:g}mm clamped to {g:g}mm")


def compression_checks(label: str, c: float, modulus: float, p: float, how: str):
    """The two checks of a flat seal compressed `c` (a share), of rubber `modulus` MPa, sealing `p` MPa."""
    lo, hi = COMPRESSION
    yield check_of(f"{label}: compression", lo - 1e-9 <= c <= hi + 1e-9, measured=f"{c:.0%}",
                   expected=f"{lo:.0%} to {hi:.0%}",
                   fix="tighten the joint further (a shorter gap) or a thicker washer" if c < lo
                   else "a stop that leaves the washer more room, or a thinner washer",
                   note=f"{how} ({GASKET.title}, typical)")
    stress, need = modulus * max(c, 0.0), GASKET_M * p
    yield check_of(f"{label}: seating stress", stress >= need - 1e-12, measured=f"{stress:.2f}MPa",
                   expected=f">= {need:.2f}MPa (m {GASKET_M:g} x {p * 10:g}bar)",
                   fix="more compression, or a harder seal",
                   note=f"E {modulus:g}MPa x strain {max(c, 0.0):.0%} (no shape factor: a lower bound)")


def washer(od, id, t, *, material: str = "epdm") -> SealWasherSpec:
    """A flat elastomer washer, `fluid.washer(24*mm, 15*mm, 2*mm)` (a G3/4 hose washer)."""
    source = caller_source()
    od = require(od, "length", "washer od", source)
    id = require(id, "length", "washer id", source)
    t = require(t, "length", "washer t", source)
    if not 0 <= id.value < od.value:
        raise SealError(f"a washer's inside is under its outside, got {id} in {od}", source=source)
    if not 0 < t.value < (od.value - id.value) / 2:
        raise SealError(f"a washer is thinner than its land is wide ({(od.value - id.value) / 2:g}mm), got {t}",
                        source=source)
    if material not in MODULUS:
        raise SealError(f"a washer's material is one of {', '.join(MODULUS)}, got {value_text(material)}",
                        source=source)
    return SealWasherSpec(od, id, t, material)


_SAMPLE = SealWasherSpec(24 * mm, 15 * mm, 2 * mm)


class SealWasher(Part):
    """A flat washer, its underside at height `z` on the owner's axis, drawn free (uncompressed): the parts that
    clamp it overlap it by its compression, which `seated_ok(...)` reads. Bought (trait `seal`)."""

    process = "none"
    material = "rubber"  # its compound (EPDM, NBR) is the spec's: aicad's densities hold rubber's
    traits = frozenset({"seal"})
    spec: SealWasherSpec = _SAMPLE
    z: Length = 0 * mm

    def __init__(self, spec=None, z=None, **params):
        if spec is not None:
            params["spec"] = spec
        if z is not None:
            params["z"] = z
        super().__init__(**params)
        if not isinstance(self.spec, SealWasherSpec):
            raise SealError(f"SealWasher takes a fluid.washer(...), got {value_text(self.spec)}", source=caller_source())

    def build(self):
        s, z = self.spec, self.z.value
        r0, r1, t = s.id.value / 2, s.od.value / 2, s.t.value
        self.axial = Datum.axial("+z")
        self.body = Revolve(Sketch.polygon(points=[(r0 * mm, z * mm), (r1 * mm, z * mm), (r1 * mm, (z + t) * mm),
                                                   (r0 * mm, (z + t) * mm)]).on(self.axial))


@dataclass(frozen=True, eq=False)
class Seated(Declaration):
    measured_by = Measured("aicad.kits.fluid.kernel.fluid_seats:run_seated")
    scope = "joint"

    seal: object = field(default=None, compare=False)
    pressure: Quantity | None = None
    thickness: Quantity | None = None
    modulus: float = MODULUS["nbr"]

    def default_name(self) -> str:
        return f"{getattr(self.seal, 'name', None) or 'seal'} seated"


@declares
def seated_ok(seal, *, pressure, thickness=None, name: str | None = None) -> Seated:
    """A flat seal (a `fluid.SealWasher`, a `fluid.Diaphragm`'s rim, a gasket part turned about its z) is clamped where
    the placed model squeezes it: lines along its axis through it, at radii across it, find the parts each side that
    overlap it; the free span left between them over its own `thickness` (the washer's or the diaphragm's by default)
    is its compression, within 15 to 35% and seating at least 0.5 x `pressure` (`GASKET`)."""
    source = caller_source()
    check_part(seal, "seated", source)
    p = require(pressure, "stress", "seated pressure", source)
    if p.value < 0:
        raise ModelError(f"seated: the pressure is 0 or more, got {p}", code="bad-check-args", source=source)
    spec = getattr(seal, "spec", None)
    if thickness is None:
        t = getattr(spec, "t", None)
        if t is None:
            raise ModelError("seated: give the seal's free thickness, seated_ok(..., thickness=2*mm)",
                             code="bad-check-args", source=source)
    else:
        t = require(thickness, "length", "seated thickness", source)
        if not t.value > 0:
            raise ModelError(f"seated: the seal's free thickness is more than 0mm, got {t}", code="bad-check-args",
                             source=source)
    material = getattr(spec, "material", None) or getattr(seal, "material", "nbr")
    return Seated(seal, p, t, MODULUS.get(material, MODULUS["rubber"]), name=name, source=source)
