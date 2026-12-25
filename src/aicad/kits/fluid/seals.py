"""O-rings and their glands (the hose valve, 2026-10-28; fluids round two): an O-ring as a value (`oring(d1, d2)`,
ISO 3601-1's cross-sections) or an X-ring (`xring(d1, d2)`, the four-lobed ring Minnesota Rubber sells as the
Quad-Ring), a gland that sizes its groove from the ring and the cylinder or face it seals on (`Gland`: radial,
"piston" or "rod", or axial, "face"), with back-up rings or without, the gland's checks (squeeze, stretch or
compression, fill, extrusion gap, friction) and the ring as a part (`ORing`). Pure Python: never imports OCP or
aicad.kernel.

Every rule is the O-ring handbooks' (Parker ORD 5700's gland tables and charts), first written from memory and read
on 2026-10-28 against the copies of Parker's charts and the makers' guides that open (Parker's own PDFs did not read):
each `Source` says what was read. The numbers are typical, not a maker's catalogue."""
import dataclasses
import math
from dataclasses import dataclass
from typing import ClassVar

from aicad.cards import Source
from aicad.core.datums import Datum
from aicad.core.features import Revolve
from aicad.core.part import Part
from aicad.core.sketch import Sketch, TurnedLimits
from aicad.core.units import Length, Quantity, mm, require, value_text
from aicad.errors import AicadError, caller_source
from aicad.checks import check_of

# O-ring cross-sections, mm (read 2026-10-28: ISO 3601-1:2002 table 2 in iTeh's sample, AS568's list): AS568's (1.02 to 6.99, the inch series ISO 3601-1 carries too),
# ISO 3601-1's and DIN 3771's metric series G (1.8, 2.65, 3.55, 5.3, 7), and the round metric sections the makers' lists
# carry (1, 1.5, 2, 2.5, 3, 4, 5: no standard's)
SECTIONS = (1.0, 1.02, 1.27, 1.5, 1.52, 1.78, 1.8, 2.0, 2.5, 2.62, 2.65, 3.0, 3.53, 3.55, 4.0, 5.0, 5.3, 5.33, 6.99,
            7.0)
SQUEEZE = {"static": (0.15, 0.30), "dynamic": (0.10, 0.20)}  # the gland's squeeze range, of the section
DEFAULT_SQUEEZE = {"static": 0.20, "dynamic": 0.13}
WIDTH = 1.4  # the groove's width, of the section, without back-up rings
MAX_FILL = 0.85  # the ring's section over the groove's, at most
MAX_STRETCH = 0.05  # a piston gland's ring stretched onto its groove floor, at most
MAX_COMPRESSION = 0.03  # a rod gland's ring squeezed round into its groove, at most
FRICTION = 0.3  # NBR on a turned metal surface, water-lubricated
E_70 = 5.5  # MPa, the Young's modulus of a 70 Shore A NBR
# (bar, the largest radial extrusion gap, mm) for a 70 Shore A ring without a back-up ring, up to that pressure: the
# chart's steps (500, 1000, 1500, 2000 and 3000psi; .016, .010, .006, .004, .002in of diametral clearance), halved
EXTRUSION_70 = ((34.5, 0.20), (68.9, 0.13), (103.4, 0.075), (137.9, 0.05), (206.8, 0.025))
# X-rings (Quad-Rings): Minnesota Rubber's gland table (read 2026-10-28) for the AS568 sections 1.78 to 6.99: groove
# width 2.03, 2.92, 3.94, 6.10, 7.87mm (1.11 to 1.14 x the section) and gland depth 1.42, 2.26, 3.10, 4.78, 6.20mm
# (squeeze 10.5 to 20%), stretch at most about 3%, fill under about 90%
X_SECTIONS = (1.78, 2.62, 3.53, 5.33, 6.99)
X_SQUEEZE = {"static": (0.10, 0.25), "dynamic": (0.10, 0.20)}
X_DEFAULT_SQUEEZE = {"static": 0.15, "dynamic": 0.12}
X_WIDTH = 1.14
X_MAX_FILL = 0.90
X_MAX_STRETCH = 0.03
# a face gland (axial squeeze, static only): Parker's face-seal squeeze is at the top of the static range
FACE_SQUEEZE = (0.15, 0.30)
FACE_DEFAULT_SQUEEZE = 0.25
MAX_FACE_COMPRESSION = 0.03  # internal pressure: the ring's outside pressed into the groove's outer wall, at most
# a back-up ring's thickness (mm) by the ring's section (Parker's Parbak 8-xxx: .055in up to the -2xx sections, .070
# for -3xx, .095 for -4xx; from memory): the groove widens by it per back-up ring
BACKUP_T = ((3.6, 1.40), (5.4, 1.78), (99.0, 2.41))
# (bar, the largest radial gap, mm) for a 70 Shore A ring with back-up rings (PTFE): aicad's typical figure, unread
EXTRUSION_BACKUP = ((138.0, 0.20), (345.0, 0.13), (690.0, 0.08))
SIZES = Source("ISO 3601-1:2012 and SAE AS568, O-ring sizes", "an O-ring by its inside diameter and section (AS568's "
               "dash sizes, ISO 3601-1's metric series G, DIN 3771), NBR 70 Shore A: a seal supplier's stock ring",
               "standard", note="the sizes are the standards'; the ring is bought by its d1 x d2 and compound")
QUAD = Source("Minnesota Rubber, Quad-Ring groove design", "Quad-Ring (X-ring) glands for AS568's sections: groove "
              "width 1.11 to 1.14 x the section, gland depth 80 to 89.5% of it (squeeze 10.5 to 20%), stretch at most "
              "about 3%, fill under about 90%; a face gland's depth is the gland depth less the faces' gap; a back-up "
              "ring widens the groove by its thickness", "typical",
              url="https://www.mnrubber.com/tools-resources/design-guide/rubber-standard-parts/groove-design-quad-ring-seals/",
              note="read 2026-10-28 (the table's column heads were garbled; read as width then depth). Its squeeze "
                   "ranges are taken as 10 to 20% dynamic and 10 to 25% static, aicad's; the X-ring's section area "
                   "is taken as its circle's (an estimate: the lobes and the hollow sides about cancel), and its "
                   "friction by Lindley's O-ring formula (an O-ring's, an upper bound: the makers claim less)")
BACKUP = Source("Parker Parbak back-up rings", "a back-up ring .055in thick for the -0xx to -2xx sections, .070 for "
                "-3xx, .095 for -4xx, the groove widened by it; with PTFE back-up rings a 70 Shore A ring holds a "
                "0.20mm radial gap to 138bar, 0.13 to 345, 0.08 to 690", "typical",
                note="from memory: the thicknesses are Parker's catalogue's as recalled, the pressures aicad's figure "
                     "(the makers' pages that opened gave no numbers); one back-up ring on the side away from the "
                     "pressure, two where it changes side")
HANDBOOK = Source("Parker O-Ring Handbook ORD 5700", "radial glands: squeeze 15 to 30% static and 10 to 20% "
                  "reciprocating, groove width about 1.4 x the section, fill at most 85%, a piston ring stretched at most "
                  "5%, a rod ring compressed round at most 3%; the extrusion chart (figure 3-2) for 70 Shore A without "
                  "back-up rings, its clearance diametral", "typical",
                  url="https://allsealsinc.com/pdfs/Static-oring-glands.pdf",
                  note="read 2026-10-28 in copies, not Parker's own PDFs (they did not read): Parker's design chart 4-1 "
                       "(static radial, allsealsinc's copy) squeezes 22 to 32% for the 004 to 050 rings down to 15 to "
                       "20% for the 425 to 475, and its reciprocating chart 15 to 25% at the 1.78 section, 9% or 8% at "
                       "3.53 and 5.33: aicad's ranges are the middle sizes', kept; the groove width is the top of "
                       "Parker's 1.33 to 1.40. The extrusion chart's steps (Seal & Design's 70 Shore A table) are the "
                       "diametral clearance (Apple Rubber's chart says so): they were taken as the radial gap, twice "
                       "the limit; now halved. Fill (Global O-Ring's 75 to 90%) and stretch (eFunda's 1 to 5%) agree; "
                       "the rod ring's 3% and the friction's 0.3 are unread")
# the groove's limits on a drawing: its floor diameter h9 in a piston (the groove in the inner part), H9 in a bore
# (rod), its width +0.25/0 (`kernel.drawing_auto`'s turned profiles read a groove `section` drew by its `kit`)
GROOVE_FIT = {"piston": "h9", "rod": "H9"}
GROOVE_WIDTH_TOL = (0.25, 0.0)
GROOVES = Source("ISO 3601-2:2016, O-rings: housings for general applications", "radial housings: the groove "
                 "diameter h9 (piston) or H9 (rod), the groove width +0.25/0", "typical",
                 note="from memory: not read against the standard; check against it")
LINDLEY = Source("Lindley, 'Compression characteristics of laterally-unstrained rubber O-rings', J. IRI 1 (1967)",
                 "a ring's load per length "
                 "F/L = E d2 (1.25 e^1.5 + 50 e^6), e the squeeze", "typical",
                 note="friction = mu (F/L + p w) pi D, mu 0.3 water-lubricated NBR, w the contact width; an estimate. "
                      "The title was 'Load-compression relationships of rubber cylinders' (1966), recalled: Lindley's "
                      "1966 paper is J. Strain Analysis's on rubber units, the O-ring one J. IRI's (1967; as cited in "
                      "doi:10.1007/s12206-010-0201-2). The formula itself is unread; E 5.5MPa for NBR 70 is unread "
                      "(Persson's NBR 70 O-ring model, arXiv 2110.10776, takes 7MPa at large strain)")


class SealError(AicadError):
    """An O-ring or a gland refused at its line, with the fix (`bad-seal`)."""

    code = "bad-seal"


def not_negative(value, dim: str, what: str, source) -> float:
    """`value` of `dim` as a number, refused below 0: a pressure (over the air's), a roughness, a limit."""
    got = require(value, dim, what, source)
    if got.value < 0:
        raise SealError(f"{what} is 0 or more, got {got}", source=source)
    return got.value


@dataclass(frozen=True)
class ORingSpec:
    """An O-ring (`profile` "o") or an X-ring ("x", four-lobed: the Quad-Ring): inside diameter `d1`, section `d2`,
    compound `material` (NBR 70 Shore A). `d` is its outside diameter."""

    d1: Quantity
    d2: Quantity
    material: str = "nbr"
    hardness: int = 70
    profile: str = "o"

    @property
    def name(self) -> str:
        what = "X-ring" if self.profile == "x" else "O-ring"
        return f"{what} {self.d1.value:g} x {self.d2.value:g} {self.material.upper()} {self.hardness}"

    @property
    def d(self) -> Quantity:
        return self.d1 + 2 * self.d2

    def __str__(self) -> str:
        return self.name


def _ring(d1, d2, material, hardness, what: str, sections, words: str, source) -> tuple:
    d1 = require(d1, "length", f"{what} d1", source)
    d2 = require(d2, "length", f"{what} d2", source)
    if not d1.value > 0:
        raise SealError(f"an {what}'s inside diameter is more than 0mm, got {d1}", source=source)
    if not any(abs(d2.value - s) < 1e-6 for s in sections):
        near = min(sections, key=lambda s: abs(s - d2.value))
        raise SealError(f"an {what}'s section is one of {words} ({', '.join(f'{s:g}' for s in sections)}mm), got "
                        f"{d2}; the nearest is {near:g}mm", source=source)
    if hardness != 70:
        raise SealError(f"aicad's extrusion chart is 70 Shore A's; got hardness {value_text(hardness)}", source=source)
    return d1, d2


def oring(d1, d2, *, material: str = "nbr", hardness: int = 70) -> ORingSpec:
    """An O-ring `d1` x `d2` (inside diameter x section), NBR 70 Shore A: `fluid.oring(23.52*mm, 2.62*mm)`. The section
    must be one of `SECTIONS` (AS568's, ISO 3601-1's or a maker's round metric one); the inside diameter is not checked against a maker's list."""
    source = caller_source()
    d1, d2 = _ring(d1, d2, material, hardness, "O-ring", SECTIONS, "AS568's, ISO 3601-1's or the makers' metric ones",
                   source)
    return ORingSpec(d1, d2, material, hardness)


def xring(d1, d2, *, material: str = "nbr", hardness: int = 70) -> ORingSpec:
    """An X-ring `d1` x `d2`, the four-lobed ring sold as the Quad-Ring (one profile, two names): it seals on two lips
    a side, does not roll in a sliding gland, and takes a narrower groove and less squeeze than an O-ring
    (`QUAD`). The section is one of AS568's (`X_SECTIONS`: 1.78 to 6.99mm)."""
    source = caller_source()
    d1, d2 = _ring(d1, d2, material, hardness, "X-ring", X_SECTIONS, "AS568's", source)
    return ORingSpec(d1, d2, material, hardness, "x")


quad_ring = xring


def _extrusion_gap(bar: float, backups: int = 0) -> float | None:
    """The largest radial gap (mm) a 70 Shore A ring holds at `bar`: the step of `EXTRUSION_70` that holds it
    without a back-up ring, of `EXTRUSION_BACKUP` with one or two; None above the table's last row."""
    table = EXTRUSION_BACKUP if backups else EXTRUSION_70
    return next((g for p, g in table if bar <= p + 1e-9), None)


def backup_thickness(d2: float) -> float:
    """A back-up ring's thickness (mm) for a ring of section `d2` (mm), `BACKUP_T`."""
    return next(t for top, t in BACKUP_T if d2 <= top)


SIDES = ("piston", "rod", "face")


@dataclass(frozen=True, init=False)
class Gland:
    """An O-ring or X-ring gland: `ring` in a groove, sealing on a cylinder or a face across a `gap`.

    Radial glands. `kind="piston"` (its `side`): the groove is in the inner part (a piston, a plug), `d` is the bore it
    seals in; `kind="rod"`: the groove is in the bore of the outer part, `d` is the rod. `service` is "static" or
    "dynamic" (the parts slide); `gap` the radial clearance.

    Face (axial) glands, `kind="face"`: the groove is cut in a flat face (a flange, a cap's end) and the ring is
    squeezed along the axis onto the face that closes it; static only, `gap` the axial gap between the two faces (0 when
    they are clamped metal to metal). `pressure="internal"` (the fluid inside the ring: it pushes the ring outward, so
    `d` is the groove's outside diameter and the ring's outside sits against it) or `"external"` (`d` the groove's
    inside diameter, the ring stretched onto it). `opens` is "+z" or "-z": the way the groove opens, in the grooved
    part's axis (its face's outward normal).

    `squeeze` the share of the section the ring is pressed by (O-ring: 13% dynamic, 20% static, 25% face; X-ring 12%
    dynamic, 15% static and face). `backups` (0, 1 or 2) back-up rings widen the groove by their thickness each and
    raise the pressure the gap holds (`BACKUP`). The groove's floor diameter (radial), its width and depth follow
    (`groove_d`, `groove_id`, `groove_od`, `width`, `depth`), and `section(z)` is the groove's half-section to cut
    (`Revolve(gland.section(z).on(Datum.axial("+z")), cut=True)`; for a face gland `z` is the face's height);
    `ORing(gland, z)` places the ring in it.

    `checks(pressure)`: the squeeze within its range, the ring's stretch (piston, external face) or compression (rod,
    internal face), the groove's fill, the gap against the extrusion chart at `pressure`; `friction(pressure)` the
    ring's sliding friction."""

    kind: ClassVar[str] = "gland"  # a Part param type, as catalog items are (`core.part` reads `kind`)

    ring: ORingSpec
    side: str
    d: Quantity
    gap: Quantity
    service: str
    squeeze_target: float
    pressure: str
    opens: str
    backups: int

    def __init__(self, ring: ORingSpec, kind: str, d, *, gap=None, service: str | None = None,
                 squeeze: float | None = None, pressure: str = "internal", opens: str = "+z", backups: int = 0):
        source = caller_source()
        if not isinstance(ring, ORingSpec):
            raise SealError(f"Gland takes an O-ring, fluid.oring(d1, d2), or an X-ring, fluid.xring(d1, d2), got "
                            f"{value_text(ring)}", source=source)
        if kind not in SIDES:
            raise SealError(f'a gland\'s kind is "piston" (the groove in the inner part), "rod" (in the bore) or '
                            f'"face" (in a flat face, squeezed along the axis), got {value_text(kind)}', source=source)
        face = kind == "face"
        if service is None:
            service = "static" if face else "dynamic"
        if service not in SQUEEZE:
            raise SealError(f'a gland\'s service is "static" or "dynamic", got {value_text(service)}', source=source)
        if face and service != "static":
            raise SealError('a face gland is static: its ring is squeezed between two clamped faces (a rotating or '
                            'sliding face seal is not in aicad)', source=source)
        if pressure not in ("internal", "external"):
            raise SealError(f'a face gland\'s pressure is "internal" (the fluid inside the ring) or "external", got '
                            f"{value_text(pressure)}", source=source)
        if opens not in ("+z", "-z"):
            raise SealError(f'a face gland opens "+z" or "-z" (its face\'s outward normal along the part\'s axis), '
                            f"got {value_text(opens)}", source=source)
        if backups not in (0, 1, 2) or isinstance(backups, bool):
            raise SealError(f"a gland's backups is 0, 1 or 2 back-up rings, got {value_text(backups)}", source=source)
        d = require(d, "length", "Gland d", source)
        gap = require(0 * mm if gap is None and face else 0.05 * mm if gap is None else gap, "length", "Gland gap",
                      source)
        if not 0 <= gap.value < ring.d2.value / 2:
            raise SealError(f"a gland's gap is 0mm to half the section, got {gap}", source=source)
        if face:
            default = FACE_DEFAULT_SQUEEZE if ring.profile == "o" else X_DEFAULT_SQUEEZE["static"]
        else:
            default = (DEFAULT_SQUEEZE if ring.profile == "o" else X_DEFAULT_SQUEEZE)[service]
        target = default if squeeze is None else squeeze
        if not (isinstance(target, (int, float)) and 0 < target < 0.5):
            raise SealError(f"a gland's squeeze is a share of the section, over 0 and under 0.5, got "
                            f"{value_text(squeeze)}", source=source)
        for k, v in (("ring", ring), ("side", kind), ("d", d), ("gap", gap), ("service", service),
                     ("squeeze_target", float(target)), ("pressure", pressure), ("opens", opens),
                     ("backups", backups)):
            object.__setattr__(self, k, v)
        if self.depth.value - gap.value <= 0:
            raise SealError(f"the gap {gap} leaves no groove at a squeeze of {target:.0%}", source=source)
        inside = self.groove_id if face else self.groove_d if kind == "piston" else d
        if inside.value <= 0:
            groove = f"face groove {self.width.value:g}mm wide" if face else f"groove {self.depth.value:g}mm deep"
            raise SealError(f"a {groove} does not fit inside Ø{d.value:g}" if kind != "rod" else
                            f"a rod is more than 0mm across, got {d}", source=source)

    def __str__(self) -> str:
        what = f"{self.side} gland, {self.ring.name} "
        if self.side == "face":
            return what + f"in a face groove Ø{self.groove_id.value:g} to Ø{self.groove_od.value:g} ({self.pressure})"
        return what + f"on Ø{self.d.value:g} ({self.service})"

    @property
    def _x(self) -> bool:
        return self.ring.profile == "x"

    @property
    def depth(self) -> Quantity:
        """The gland's depth: from the groove's floor to the cylinder or face it seals on (the gap included)."""
        return self.ring.d2 * (1 - self.squeeze_target)

    @property
    def groove_d(self) -> Quantity:
        """The groove's floor diameter: `d - 2 depth` (piston), `d + 2 depth` (rod); a face groove's `d`."""
        if self.side == "face":
            return self.d
        return self.d - 2 * self.depth if self.side == "piston" else self.d + 2 * self.depth

    @property
    def groove_id(self) -> Quantity:
        """A face groove's inside diameter (`d` under external pressure, `d - 2 width` under internal)."""
        return self.d - 2 * self.width if self.pressure == "internal" else self.d

    @property
    def groove_od(self) -> Quantity:
        """A face groove's outside diameter (`d` under internal pressure, `d + 2 width` under external)."""
        return self.d if self.pressure == "internal" else self.d + 2 * self.width

    @property
    def groove_depth(self) -> Quantity:
        """How deep the groove is cut into its part: the gland's depth less the gap."""
        return self.depth - self.gap

    @property
    def backup_t(self) -> float:
        """One back-up ring's thickness (mm) for this ring (`BACKUP`)."""
        return backup_thickness(self.ring.d2.value)

    @property
    def _wall(self) -> tuple[float, float]:
        """A face gland's (inside, outside) diameters the ring sits between: the groove's, a back-up ring's thickness
        in from its low-pressure wall (the outside under internal pressure) when it has any."""
        t = 2 * self.backup_t if self.backups else 0.0
        if self.pressure == "internal":
            return self.groove_id.value, self.groove_od.value - t
        return self.groove_id.value + t, self.groove_od.value

    @property
    def width(self) -> Quantity:
        """The groove's width (axial for a radial gland, radial for a face one): 1.4 x the section (an O-ring) or 1.14
        (an X-ring), plus each back-up ring's thickness, rounded up to 0.05mm."""
        w = (X_WIDTH if self._x else WIDTH) * self.ring.d2.value + self.backups * self.backup_t
        return math.ceil(w / 0.05 - 1e-9) * 0.05 * mm

    @property
    def part_d(self) -> Quantity:
        """The grooved part's diameter at the gland: the piston's outside (`d - 2 gap`) or the bore (`d + 2 gap`);
        a face gland's `d`."""
        if self.side == "face":
            return self.d
        return self.d - 2 * self.gap if self.side == "piston" else self.d + 2 * self.gap

    @property
    def stretch(self) -> float:
        """A piston ring's stretch onto its groove floor (groove_d / d1 - 1), or an external face ring's onto the
        groove's inside; a rod ring's round compression into its groove, negative (groove_d / d - 1), or an internal
        face ring's into the groove's outside wall."""
        if self.side == "face":
            inside, outside = self._wall
            return outside / self.ring.d.value - 1 if self.pressure == "internal" else inside / self.ring.d1.value - 1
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
        """The ring's section over the groove's (its width by its depth to the sealed surface), the back-up rings'
        thickness taken out of the width (an X-ring's section taken as its circle's: `QUAD`)."""
        room = self.width.value - self.backups * self.backup_t
        return math.pi / 4 * self.section_d ** 2 / (room * self.depth.value)

    @property
    def ring_r(self) -> Quantity:
        """The radius of the ring's centre line as fitted: on the groove floor (piston), against it (rod); against
        the groove's outside wall (internal face) or on its inside (external face), or against the back-up ring there."""
        if self.side == "face":
            inside, outside = self._wall
            if self.pressure == "internal":
                return (outside / 2 - self.section_d / 2) * mm
            return (inside / 2 + self.section_d / 2) * mm
        r = self.groove_d.value / 2
        return (r + self.section_d / 2 if self.side == "piston" else r - self.section_d / 2) * mm

    def ring_centre(self, z) -> tuple[float, float]:
        """The fitted ring's section centre (r, v) in mm, for the groove cut by `section(z)`: a radial gland's in the
        middle of the width the back-up rings leave (one: at the `z + width` side; two: one each side), a face gland's
        on the groove's floor."""
        z = require(z, "length", "Gland.ring_centre z", caller_source()).value
        if self.side == "face":
            sign = 1.0 if self.opens == "+z" else -1.0
            return self.ring_r.value, z - sign * (self.groove_depth.value - self.section_d / 2)
        free = self.width.value - (self.backup_t if self.backups == 1 else 0.0)
        return self.ring_r.value, z + free / 2

    @property
    def seal_d(self) -> Quantity:
        """The diameter the pressure acts inside of across this gland: the sealed cylinder `d`; a face gland's
        ring's outside under internal pressure (the groove's outside, or a back-up ring's inside), its inside under
        external."""
        if self.side == "face":
            inside, outside = self._wall
            return (outside if self.pressure == "internal" else inside) * mm
        return self.d

    def section(self, z) -> Sketch:
        """The groove's half-section in the axial plane (u the radius, v along the axis): a radial gland's from `z`
        up by its width; a face gland's from the face at `z` into the part by its groove depth (against `opens`),
        standing 0.5mm proud of the face. Cut it from a part turned about z,
        `Revolve(gland.section(z).on(Datum.axial("+z")), cut=True)`."""
        z = require(z, "length", "Gland.section z", caller_source()).value
        if self.side == "face":
            sign = 1.0 if self.opens == "+z" else -1.0
            r0, r1 = self.groove_id.value / 2, self.groove_od.value / 2
            v0, v1 = sorted((z - sign * self.groove_depth.value, z + sign * 0.5))
        else:
            r0, r1 = sorted((self.groove_d.value / 2,
                             self.part_d.value / 2 + (0.5 if self.side == "piston" else -0.5)))
            v0, v1 = z, z + self.width.value
        s = Sketch.polygon(points=[(r0 * mm, v0 * mm), (r1 * mm, v0 * mm), (r1 * mm, v1 * mm), (r0 * mm, v1 * mm)])
        if self.side == "face":  # a radial groove's drawing gives its floor and width their limits; a face groove's none yet
            return s
        floor = (self.groove_d.value / 2, GROOVE_FIT[self.side])
        return dataclasses.replace(s, kit="fluid", limits=TurnedLimits((floor,), GROOVE_WIDTH_TOL))

    def friction(self, pressure) -> Quantity:
        """The ring's sliding friction at `pressure` (a stress): mu (F/L + p w) pi D, F/L Lindley's load per length
        at its squeeze, w its contact width (about d2 sqrt(squeeze)); typical (`LINDLEY`). An X-ring's by the same
        formula, an upper bound (`QUAD`)."""
        p = not_negative(pressure, "stress", "Gland.friction pressure", caller_source())
        e, d2 = max(self.squeeze, 0.0), self.section_d  # a ring thinned past its gland's depth does not touch
        per_length = E_70 * d2 * (1.25 * e ** 1.5 + 50 * e ** 6)
        contact = d2 * math.sqrt(e)
        return FRICTION * (per_length + p * contact) * math.pi * self.d.value * Quantity(1.0, "force")

    def _ranges(self) -> tuple:
        """(squeeze range, most stretch, most compression, most fill, source) for this ring and gland."""
        if self.side == "face":
            squeeze = FACE_SQUEEZE if not self._x else X_SQUEEZE["static"]
        else:
            squeeze = (X_SQUEEZE if self._x else SQUEEZE)[self.service]
        stretch = X_MAX_STRETCH if self._x else MAX_STRETCH
        compression = MAX_FACE_COMPRESSION if self.side == "face" else MAX_COMPRESSION
        return squeeze, stretch, compression, X_MAX_FILL if self._x else MAX_FILL, QUAD if self._x else HANDBOOK

    def checks(self, pressure, *, name: str | None = None):
        """The gland's checks at `pressure` (a stress, the most it seals: `10*bar`)."""
        p = not_negative(pressure, "stress", "Gland.checks pressure", caller_source())
        what = "X-ring " if self._x else ""
        if self.side == "face":
            default = f"face gland {what}{self.ring.d1.value:g} x {self.ring.d2.value:g} ({self.pressure})"
        else:
            default = f"{self.side} gland {what}{self.ring.d1.value:g} x {self.ring.d2.value:g} on Ø{self.d.value:g}"
        label = name or default
        (lo, hi), most_stretch, most_compression, most_fill, book = self._ranges()
        service = "face" if self.side == "face" else self.service
        yield check_of(f"{label}: squeeze", lo - 1e-9 <= self.squeeze <= hi + 1e-9, measured=f"{self.squeeze:.1%}",
                       expected=f"{lo:.0%} to {hi:.0%} ({service})",
                       fix="a gland depth nearer the section (Gland(squeeze=)), or the next section",
                       note=f"depth {self.depth.value:.2f}mm against the fitted section {self.section_d:.2f}mm "
                            f"({book.title}, typical)")
        stretched = self.side == "piston" or (self.side == "face" and self.pressure == "external")
        if stretched:
            ok = -1e-9 <= self.stretch <= most_stretch + 1e-9
            floor = self._wall[0] if self.side == "face" else self.groove_d.value
            yield check_of(f"{label}: stretch", ok, measured=f"{self.stretch:.1%}",
                           expected=f"0 to {most_stretch:.0%}",
                           fix=(f"a ring nearer the groove's Ø{floor:.2f}mm: its inside diameter "
                                f"{floor / (1 + 0.02):.2f}mm stretches it 2%"))
        else:
            c = -self.stretch
            ok = -1e-9 <= c <= most_compression + 1e-9
            wall = self._wall[1] if self.side == "face" else self.groove_d.value
            yield check_of(f"{label}: compression", ok, measured=f"{c:.1%}", expected=f"0 to {most_compression:.0%}",
                           fix=(f"a ring whose outside diameter is nearer the groove's Ø{wall:.2f}mm: inside "
                                f"{wall * 1.01 - 2 * self.ring.d2.value:.2f}mm presses it 1%"))
        yield check_of(f"{label}: fill", self.fill <= most_fill + 1e-9, measured=f"{self.fill:.0%}",
                       expected=f"<= {most_fill:.0%}", fix="a wider groove (the ring swells in water and heat)")
        limit = _extrusion_gap(p * 10, self.backups)
        ok = limit is not None and self.gap.value <= limit + 1e-9
        if limit is None:
            shown = "none (a harder ring)" if self.backups else "none (a back-up ring, or a harder ring)"
        else:
            shown = f"{limit:.2f}mm"
        backed = (f"with {self.backups} back-up ring{'s' if self.backups > 1 else ''} ({BACKUP.title}, typical)"
                  if self.backups else f"without a back-up ring ({HANDBOOK.title}'s chart, typical)")
        yield check_of(f"{label}: extrusion gap", ok, measured=f"{self.gap.value:.3f}mm", expected=f"<= {shown}",
                       fix="a closer fit across the gland" + ("" if self.backups else ", or a back-up ring "
                                                                                       "(Gland(backups=1))"),
                       note=f"at {p * 10:g}bar, 70 Shore A {backed}")


_SAMPLE = Gland(ORingSpec(10 * mm, 2 * mm), "piston", 14 * mm)


def _x_section(cu: float, cv: float, size: float) -> Sketch:
    """An X-ring's four-lobed section `size` across, centred on (cu, cv): a lobe at each corner, the sides between
    them hollowed (a drawing of the profile, not a maker's)."""
    h, a, c, dip = size / 2, 0.2 * size, 0.4 * size, 0.06 * size
    pts = []
    for k in range(4):  # each side: its lobe's end, the hollow's middle, the next lobe's start
        cs, sn = math.cos(k * math.pi / 2), math.sin(k * math.pi / 2)

        def turn(u, v, cs=cs, sn=sn):
            return cu + u * cs - v * sn, cv + u * sn + v * cs

        pts.append((turn(h, -a), turn(h - dip, 0.0), turn(h, a), turn(c, c)))
    path = Sketch.path(start=(pts[0][0][0] * mm, pts[0][0][1] * mm))
    for k, (start, hollow, end, corner) in enumerate(pts):
        path = path.arc_to((end[0] * mm, end[1] * mm), through=(hollow[0] * mm, hollow[1] * mm))
        nxt = pts[(k + 1) % 4][0]
        if k < 3:
            path = path.arc_to((nxt[0] * mm, nxt[1] * mm), through=(corner[0] * mm, corner[1] * mm))
    return path.arc_to((pts[0][0][0] * mm, pts[0][0][1] * mm), through=(pts[3][3][0] * mm, pts[3][3][1] * mm)).close()


class ORing(Part):
    """An O-ring or X-ring as fitted in its gland, its section (`gland.section_d` across) turned on the gland's ring
    radius, at height `z` along the owner's axis (as `gland.section(z)` was cut: a radial groove's bottom, a face
    groove's face); bought, NBR. It overlaps both parts it seals between by its squeeze: `no_interference(...,
    allow=)` or leave the pair unchecked."""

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
        object.__setattr__(self, "bought_source", QUAD if self.gland.ring.profile == "x" else SIZES)

    def build(self):
        g = self.gland
        r, v = g.ring_centre(self.z)
        self.axial = Datum.axial("+z")
        if g.ring.profile == "x":
            self.body = Revolve(_x_section(0.0, 0.0, g.section_d).on(self.axial, offset=(r * mm, v * mm)),
                                offset=-r * mm)
        else:
            self.body = Revolve(Sketch.circle(g.section_d / 2 * mm).on(self.axial, offset=(r * mm, v * mm)),
                                offset=-r * mm)
