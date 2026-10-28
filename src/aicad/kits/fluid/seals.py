"""O-rings and their glands (the hose valve, 2026-10-28): an O-ring as a value (`oring(d1, d2)`, ISO 3601-1's
cross-sections), a radial gland that sizes its groove from the ring and the cylinder it seals on (`Gland`), the
gland's checks (squeeze, stretch or compression, fill, extrusion gap, friction) and the ring as a part (`ORing`).
Pure Python: never imports OCP or aicad.kernel.

Every rule is the O-ring handbooks' (Parker ORD 5700's gland tables and charts), read from memory: the cloud network
blocks the makers' sites, so each `Source` says so and the numbers are typical, not a maker's catalogue."""
import math
from dataclasses import dataclass
from typing import ClassVar

from aicad.cards._core import Source
from aicad.core.datums import Datum
from aicad.core.features import Revolve
from aicad.core.part import Part
from aicad.core.sketch import Sketch
from aicad.core.units import Length, Quantity, mm, require, value_text
from aicad.errors import AicadError, caller_source
from aicad.kits.mech.spec import check_of

# ISO 3601-1's cross-sections: the inch series (AS568's 0xx to 4xx) and the metric ones DIN 3771 and the makers' lists
# carry, mm
SECTIONS = (1.0, 1.5, 1.78, 2.0, 2.5, 2.62, 3.0, 3.53, 4.0, 5.0, 5.33, 6.99)
SQUEEZE = {"static": (0.15, 0.30), "dynamic": (0.10, 0.20)}  # the gland's squeeze range, of the section
DEFAULT_SQUEEZE = {"static": 0.20, "dynamic": 0.13}
WIDTH = 1.4  # the groove's width, of the section, without back-up rings
MAX_FILL = 0.85  # the ring's section over the groove's, at most
MAX_STRETCH = 0.05  # a piston gland's ring stretched onto its groove floor, at most
MAX_COMPRESSION = 0.03  # a rod gland's ring squeezed round into its groove, at most
FRICTION = 0.3  # NBR on a turned metal surface, water-lubricated
E_70 = 5.5  # MPa, the Young's modulus of a 70 Shore A NBR
# (bar, the largest radial extrusion gap, mm) for a 70 Shore A ring without a back-up ring
EXTRUSION_70 = ((10.0, 0.40), (35.0, 0.30), (70.0, 0.15), (100.0, 0.10), (140.0, 0.06), (200.0, 0.03))
HANDBOOK = Source("Parker O-Ring Handbook ORD 5700", "radial glands: squeeze 15 to 30% static and 10 to 20% "
                  "reciprocating, groove width about 1.4 x the section, fill at most 85%, a piston ring stretched at most "
                  "5%, a rod ring compressed round at most 3%; the extrusion chart for 70 Shore A without back-up rings",
                  "typical", note="from memory: the cloud network blocks parker.com; check against the handbook")
LINDLEY = Source("Lindley, 'Load-compression relationships of rubber cylinders' (1966)", "a ring's load per length "
                 "F/L = E d2 (1.25 e^1.5 + 50 e^6), e the squeeze", "typical",
                 note="friction = mu (F/L + p w) pi D, mu 0.3 water-lubricated NBR, w the contact width; an estimate")


class SealError(AicadError):
    """An O-ring or a gland refused at its line, with the fix (`bad-seal`)."""

    code = "bad-seal"


@dataclass(frozen=True)
class ORingSpec:
    """An O-ring: inside diameter `d1`, section `d2`, compound `material` (NBR 70 Shore A). `d` is its outside
    diameter."""

    d1: Quantity
    d2: Quantity
    material: str = "nbr"
    hardness: int = 70

    @property
    def name(self) -> str:
        return f"O-ring {self.d1.value:g} x {self.d2.value:g} {self.material.upper()} {self.hardness}"

    @property
    def d(self) -> Quantity:
        return self.d1 + 2 * self.d2

    def __str__(self) -> str:
        return self.name


def oring(d1, d2, *, material: str = "nbr", hardness: int = 70) -> ORingSpec:
    """An O-ring `d1` x `d2` (inside diameter x section), NBR 70 Shore A: `fluid.oring(23.52*mm, 2.62*mm)`. The section
    must be one of ISO 3601-1's (`SECTIONS`); the inside diameter is not checked against a maker's list."""
    source = caller_source()
    d1 = require(d1, "length", "oring d1", source)
    d2 = require(d2, "length", "oring d2", source)
    if not d1.value > 0:
        raise SealError(f"an O-ring's inside diameter is more than 0mm, got {d1}", source=source)
    if not any(abs(d2.value - s) < 1e-6 for s in SECTIONS):
        near = min(SECTIONS, key=lambda s: abs(s - d2.value))
        raise SealError(f"an O-ring's section is one of ISO 3601-1's ({', '.join(f'{s:g}' for s in SECTIONS)}mm), "
                        f"got {d2}; the nearest is {near:g}mm", source=source)
    if hardness != 70:
        raise SealError(f"aicad's extrusion chart is 70 Shore A's; got hardness {value_text(hardness)}", source=source)
    return ORingSpec(d1, d2, material, hardness)


def _extrusion_gap(bar: float) -> float | None:
    """The largest radial gap (mm) a 70 Shore A ring holds at `bar` without a back-up ring, by log interpolation of
    `EXTRUSION_70`; None above its last row."""
    rows = EXTRUSION_70
    if bar <= rows[0][0]:
        return rows[0][1]
    for (p0, g0), (p1, g1) in zip(rows, rows[1:]):
        if bar <= p1:
            t = (math.log(bar) - math.log(p0)) / (math.log(p1) - math.log(p0))
            return math.exp(math.log(g0) + t * (math.log(g1) - math.log(g0)))
    return None


@dataclass(frozen=True, init=False)
class Gland:
    """A radial O-ring gland: `ring` in a groove, sealing on a cylinder of diameter `d` across a radial `gap`.

    `kind="piston"` (its `side`): the groove is in the inner part (a piston, a plug), `d` is the bore it seals in;
    `kind="rod"`: the groove is in the bore of the outer part, `d` is the rod. `service` is "static" or "dynamic" (the parts slide);
    `squeeze` the share of the section the ring is pressed by (13% dynamic, 20% static by default). The groove's floor
    diameter, width and depth follow (`groove_d`, `width`, `depth`), and `section(z)` is the groove's half-section to
    cut (`Revolve(gland.section(z).on(Datum.axial("+z")), cut=True)`); `ORing(gland, z)` places the ring in it.

    `checks(pressure)`: the squeeze within its range, the ring's stretch (piston) or compression (rod), the groove's
    fill, the gap against the extrusion chart at `pressure`; `friction(pressure)` the ring's sliding friction."""

    kind: ClassVar[str] = "gland"  # a Part param type, as catalog items are (`core.part` reads `kind`)

    ring: ORingSpec
    side: str
    d: Quantity
    gap: Quantity
    service: str
    squeeze_target: float

    def __init__(self, ring: ORingSpec, kind: str, d, *, gap=0.05 * mm, service: str = "dynamic",
                 squeeze: float | None = None):
        source = caller_source()
        if not isinstance(ring, ORingSpec):
            raise SealError(f"Gland takes an O-ring, fluid.oring(d1, d2), got {value_text(ring)}", source=source)
        if kind not in ("piston", "rod"):
            raise SealError(f'a gland\'s kind is "piston" (the groove in the inner part) or "rod" (in the bore), got '
                            f"{value_text(kind)}; face glands are not in aicad yet", source=source)
        if service not in SQUEEZE:
            raise SealError(f'a gland\'s service is "static" or "dynamic", got {value_text(service)}', source=source)
        d = require(d, "length", "Gland d", source)
        gap = require(gap, "length", "Gland gap", source)
        if not 0 <= gap.value < ring.d2.value / 2:
            raise SealError(f"a gland's radial gap is 0mm to half the section, got {gap}", source=source)
        target = DEFAULT_SQUEEZE[service] if squeeze is None else squeeze
        if not (isinstance(target, (int, float)) and 0 < target < 0.5):
            raise SealError(f"a gland's squeeze is a share of the section, over 0 and under 0.5, got "
                            f"{value_text(squeeze)}", source=source)
        for k, v in (("ring", ring), ("side", kind), ("d", d), ("gap", gap), ("service", service),
                     ("squeeze_target", float(target))):
            object.__setattr__(self, k, v)
        if self.depth.value - gap.value <= 0:
            raise SealError(f"the gap {gap} leaves no groove at a squeeze of {target:.0%}", source=source)

    def __str__(self) -> str:
        return f"{self.side} gland, {self.ring.name} on Ø{self.d.value:g} ({self.service})"

    @property
    def depth(self) -> Quantity:
        """The gland's radial depth: from the groove's floor to the cylinder it seals on (the gap included)."""
        return self.ring.d2 * (1 - self.squeeze_target)

    @property
    def groove_d(self) -> Quantity:
        """The groove's floor diameter: `d - 2 depth` (piston), `d + 2 depth` (rod)."""
        return self.d - 2 * self.depth if self.side == "piston" else self.d + 2 * self.depth

    @property
    def width(self) -> Quantity:
        """The groove's axial width, 1.4 x the section rounded up to 0.05mm."""
        return math.ceil(WIDTH * self.ring.d2.value / 0.05 - 1e-9) * 0.05 * mm

    @property
    def part_d(self) -> Quantity:
        """The grooved part's diameter at the gland: the piston's outside (`d - 2 gap`) or the bore (`d + 2 gap`)."""
        return self.d - 2 * self.gap if self.side == "piston" else self.d + 2 * self.gap

    @property
    def stretch(self) -> float:
        """A piston ring's stretch onto its groove floor (groove_d / d1 - 1); a rod ring's round compression into
        its groove, negative (groove_d / d - 1)."""
        if self.side == "piston":
            return self.groove_d.value / self.ring.d1.value - 1
        return self.groove_d.value / self.ring.d.value - 1

    @property
    def section_d(self) -> float:
        """The ring's section as fitted (mm): a stretched ring's thins as its volume holds (d2 / sqrt(1 + s))."""
        return self.ring.d2.value / math.sqrt(1 + max(0.0, self.stretch))

    @property
    def squeeze(self) -> float:
        """The fitted ring's squeeze: (section - depth) / section."""
        return (self.section_d - self.depth.value) / self.section_d

    @property
    def fill(self) -> float:
        """The ring's section over the groove's (its width by its depth to the sealed cylinder)."""
        return math.pi / 4 * self.section_d ** 2 / (self.width.value * self.depth.value)

    @property
    def ring_r(self) -> Quantity:
        """The radius of the ring's centre line as fitted: on the groove floor (piston), against it (rod)."""
        r = self.groove_d.value / 2
        return (r + self.section_d / 2 if self.side == "piston" else r - self.section_d / 2) * mm

    @property
    def seal_d(self) -> Quantity:
        """The diameter the pressure acts inside of across this gland: the sealed cylinder `d`."""
        return self.d

    def section(self, z) -> Sketch:
        """The groove's half-section in the axial plane (u the radius, v along the axis), from `z` up by its width:
        cut it from a part turned about z, `Revolve(gland.section(z).on(Datum.axial("+z")), cut=True)`."""
        z = require(z, "length", "Gland.section z", caller_source()).value
        r0, r1 = sorted((self.groove_d.value / 2, self.part_d.value / 2 + (0.5 if self.side == "piston" else -0.5)))
        z1 = z + self.width.value
        return Sketch.polygon(points=[(r0 * mm, z * mm), (r1 * mm, z * mm), (r1 * mm, z1 * mm), (r0 * mm, z1 * mm)])

    def friction(self, pressure) -> Quantity:
        """The ring's sliding friction at `pressure` (a stress): mu (F/L + p w) pi D, F/L Lindley's load per length
        at its squeeze, w its contact width (about d2 sqrt(squeeze)); typical (`LINDLEY`)."""
        p = require(pressure, "stress", "Gland.friction pressure", caller_source()).value
        e, d2 = max(self.squeeze, 0.0), self.section_d  # a ring thinned past its gland's depth does not touch
        per_length = E_70 * d2 * (1.25 * e ** 1.5 + 50 * e ** 6)
        contact = d2 * math.sqrt(e)
        return FRICTION * (per_length + p * contact) * math.pi * self.d.value * Quantity(1.0, "force")

    def checks(self, pressure, *, name: str | None = None):
        """The gland's checks at `pressure` (a stress, the most it seals: `10*bar`)."""
        p = require(pressure, "stress", "Gland.checks pressure", caller_source()).value
        label = name or f"{self.side} gland {self.ring.d1.value:g} x {self.ring.d2.value:g} on Ø{self.d.value:g}"
        lo, hi = SQUEEZE[self.service]
        yield check_of(f"{label}: squeeze", lo - 1e-9 <= self.squeeze <= hi + 1e-9, measured=f"{self.squeeze:.1%}",
                       expected=f"{lo:.0%} to {hi:.0%} ({self.service})",
                       fix="a gland depth nearer the section (Gland(squeeze=)), or the next section",
                       note=f"depth {self.depth.value:.2f}mm against the fitted section {self.section_d:.2f}mm "
                            f"({HANDBOOK.title}, typical)")
        if self.side == "piston":
            ok = -1e-9 <= self.stretch <= MAX_STRETCH + 1e-9
            yield check_of(f"{label}: stretch", ok, measured=f"{self.stretch:.1%}", expected=f"0 to {MAX_STRETCH:.0%}",
                           fix=(f"a ring nearer the groove floor's Ø{self.groove_d.value:.2f}mm: its inside diameter "
                                f"{self.groove_d.value / (1 + 0.02):.2f}mm stretches it 2%"))
        else:
            c = -self.stretch
            ok = -1e-9 <= c <= MAX_COMPRESSION + 1e-9
            yield check_of(f"{label}: compression", ok, measured=f"{c:.1%}", expected=f"0 to {MAX_COMPRESSION:.0%}",
                           fix=(f"a ring whose outside diameter is nearer the groove floor's Ø{self.groove_d.value:.2f}"
                                f"mm: inside {self.groove_d.value * 1.01 - 2 * self.ring.d2.value:.2f}mm presses it 1%"))
        yield check_of(f"{label}: fill", self.fill <= MAX_FILL + 1e-9, measured=f"{self.fill:.0%}",
                       expected=f"<= {MAX_FILL:.0%}", fix="a wider groove (the ring swells in water and heat)")
        limit = _extrusion_gap(p * 10)
        ok = limit is not None and self.gap.value <= limit + 1e-9
        shown = "none (a back-up ring, or a harder ring)" if limit is None else f"{limit:.2f}mm"
        yield check_of(f"{label}: extrusion gap", ok, measured=f"{self.gap.value:.3f}mm", expected=f"<= {shown}",
                       fix="a closer fit across the gland, or a back-up ring",
                       note=f"at {p * 10:g}bar, 70 Shore A without a back-up ring ({HANDBOOK.title}'s chart, typical)")


_SAMPLE = Gland(ORingSpec(10 * mm, 2 * mm), "piston", 14 * mm)


class ORing(Part):
    """An O-ring as fitted in its gland, a torus of its section (`gland.section_d`) on the gland's ring radius, at
    height `z` (the groove's bottom, as `gland.section(z)` was cut) along the owner's axis; bought, NBR. It overlaps
    both parts it seals between by its squeeze: `no_interference(..., allow=)` or leave the pair unchecked."""

    process = "none"
    material = "nbr"
    traits = frozenset({"seal"})
    gland: Gland = _SAMPLE
    z: Length = 0 * mm

    def __init__(self, gland=None, z=None, **params):
        if gland is not None:
            params["gland"] = gland
        if z is not None:
            params["z"] = z
        super().__init__(**params)
        if not isinstance(self.gland, Gland):
            raise SealError(f"ORing takes a fluid.Gland, got {value_text(self.gland)}", source=caller_source())

    def build(self):
        g = self.gland
        r, w = g.section_d / 2, g.width.value
        self.axial = Datum.axial("+z")
        self.body = Revolve(Sketch.circle(r * mm).on(self.axial, offset=(g.ring_r, self.z + w / 2 * mm)),
                            offset=-g.ring_r)
