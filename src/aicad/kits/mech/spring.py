"""Helical compression springs (the hose valve, 2026-10-28): a spring as a value (`CompressionSpring`, EN 13906-1's
cold-coiled round-wire spring) with its rate, forces, stresses, solid length and buckling, the checks of a working
range of lengths, its fatigue when it is cycled over them (`fatigue_checks`: the corrected stress range against the
wire's Goodman diagram), and the spring as a part (`CoilSpring`). Pure Python: never imports OCP or aicad.kernel.

EN 13906-1 and the wire standards (EN 10270-1's patented DH, EN 10270-3's stainless 1.4310) were first written from
memory; on 2026-10-28 they were read where samples and wire makers' tables open, and each `Source` says what was."""
import math
from dataclasses import dataclass
from typing import ClassVar

from aicad.cards._core import Source
from aicad.core.features import HelicalSweep
from aicad.core.part import Part
from aicad.core.sketch import Sketch
from aicad.core.units import Length, Quantity, mm, require, value_text
from aicad.errors import AicadError, caller_source
from aicad.kits.mech.spec import check_of

# wire -> (G MPa, E MPa, Rm(d) = a - b ln(d/mm) MPa (the grade's least tensile strength), the part's material)
WIRES = {"stainless_302": (70000.0, 185000.0, 1815.0, 265.0, "stainless_302"),
         "music_wire": (81500.0, 206000.0, 2230.0, 360.0, "steel")}
STATIC = 0.5  # the static allowable shear stress, of Rm, at the shortest working length
SOLID = 0.56  # at the solid length (set-free when coiled), of Rm
EN_13906 = Source("EN 13906-1:2013, cylindrical helical compression springs", "rate G d^4 / (8 D^3 n); Bergstrasser's "
                  "k = (w + 0.5)/(w - 0.75); the solid length n_t d (ground ends), (n_t + 1.5) d (not ground); the least "
                  "sum of gaps S_a = n (0.0015 D^2/d + 0.1 d); buckling by the seating coefficient nu (0.5 both ends "
                  "guided); an index w = D/d of 4 to 20", "typical",
                  url="https://cdn.standards.iteh.ai/samples/38074/dc919140f4c049d693d94831cb248018/SIST-EN-13906-1-2014.pdf",
                  note="read 2026-10-28 as far as iTeh's sample of the standard goes (to its section 6): the index's 4 "
                       "to 20 (table 1) and the rate (AmesWeb's too); the buckling limit agrees with Shigley's "
                       "stability limit at nu 0.5 and 1. Bergstrasser's k, the solid lengths, S_a and the allowed "
                       "stresses (0.5 and 0.56 Rm) lie past the sample: unread. Shigley allows 35% of Sut for a "
                       "stainless spring not set out, under the 0.5 taken here")
EN_10270 = Source("EN 10270-1 (DH) and EN 10270-3 (1.4310 NS) spring wire", "the least tensile strength Rm by "
                  "diameter, fitted a - b ln d under the tables' least values at 0.5 to 5mm: DH 2230 - 360 ln d, 1.4310 NS "
                  "1815 - 265 ln d MPa (d in mm); G 81.5 and 70GPa, E 206 and 185GPa", "typical",
                  url="https://tubingchina.com/Stainless-Steel-for-Spring-Application.htm",
                  note="read 2026-10-28: DH's least values 2480, 2230, 1980, 1840 and 1660MPa at 0.5, 1, 2, 3 and 5mm "
                       "(EN 10270-1) sit within 9MPa of the fit, on the safe side; 1.4310 NS's 2000, 1850, 1650, 1550 "
                       "and 1400 (EN 10270-3 table 2, tubingchina's; HS's from Rapid Online's excerpt run 150 higher). "
                       "The 1.4310 fit was 2000 - 220 ln d, recalled, 150 to 250MPa over NS: HS's line. G and E "
                       "match EN 10270-3 table A.1 (Rapid Online's: G 70 to 73, E 180 to 195GPa)")
# EN 13906-1's fatigue (Goodman) diagrams of cold-coiled springs as VDFI L-001 redrew them, 10^7 cycles: the upper
# stress tau_k2 a spring stands from a lower stress tau_k1 is TU(d) + slope tau_k1, cut off at TO(d); TU and TO fall
# with log10 d from their values at d 1mm, and shot peening raises TU and flattens the slope. Per wire: (TO at 1mm,
# its fall a decade of d, TU at 1mm, its fall, the slope; peened: TU, its fall, the slope; the 10^6 line's stroke over
# the 10^7 line's, not peened and peened; the diagrams' largest d, mm)
FATIGUE = {"stainless_302": (900.0, 305.0, 335.0, 138.0, 0.911, 595.0, 172.0, 0.804, 1.17, 1.14, 8.0),
           "music_wire": (1195.0, 435.0, 430.0, 150.0, 0.879, 710.0, 180.0, 0.773, 1.10, 1.10, 10.0)}
STATIC_CYCLES = 1e4  # EN 13906-1: under 10^4 cycles a spring is loaded statically (`checks` holds it)
VDFI = Source("VDFI L-001 Goodman diagrams for EN 13906-1 springs (IGF 19693 BR), HEXAGON's records 112 (DH) and 113 "
              "(1.4310)", "N 10^7: tau_k2 = TU + slope tau_k1, at most TO; DH TO 1195 - 435 lg d, TU 430 - 150 lg d, "
              "slope 0.879 (peened TU 710 - 180 lg d, slope 0.773), d 1 to 10mm; 1.4310 TO 900 - 305 lg d, TU 335 - "
              "138 lg d, slope 0.911 (peened TU 595 - 172 lg d, slope 0.804), d 1 to 8mm; the 10^6 line's stroke "
              "1.10 x the 10^7 line's (DH), 1.17 and peened 1.14 (1.4310)", "typical",
              url="https://www.hexagon.de/pdf/info202e.pdf",
              note="read 2026-10-28 (HEXAGON Info 202, as quoted lines): TU is the stroke at tau_k1 = 0 (\"stroke "
                   "tension at tau1=0 and d=1mm\"), TO the cut-off. EN 13906-1:2013's own Figures 13 to 22 were not "
                   "open; HEXAGON Info 195 says the VDFI lines sit under them at a low tau_k1 (1.4310 at d 3mm). The "
                   "stroke between the 10^6 and 10^7 lines is taken log-linear in N (aicad's reading); DH stands "
                   "for music wire")


class SpringError(AicadError):
    """A spring refused at its line, with the fix (`bad-spring`)."""

    code = "bad-spring"


@dataclass(frozen=True, init=False)
class CompressionSpring:
    """A cylindrical helical compression spring of round `wire` d, mean coil diameter `D`, `active` coils, `free`
    length L0, closed `ends` ("ground" or "closed": two dead coils either way) and wire `material` ("stainless_302",
    EN 10270-3's 1.4310; "music_wire", EN 10270-1's DH). `rate`, `force(L)`, `stress(L)` (Bergstrasser-corrected),
    `solid` (L_c), `shortest` (L_c + S_a, the least working length), `buckles(L)`; `checks(shortest, longest)` the
    working range's, `fatigue_checks(shortest, longest, cycles=)` its fatigue cycled over it."""

    kind: ClassVar[str] = "spring"  # a Part param type, as catalog items are (`core.part` reads `kind`)

    d: Quantity
    D: Quantity
    active: float
    free: Quantity
    ends: str
    material: str
    guided: bool

    def __init__(self, d, D, active, free, *, ends: str = "ground", material: str = "stainless_302",
                 guided: bool = True):
        source = caller_source()
        d = require(d, "length", "CompressionSpring d", source)
        D = require(D, "length", "CompressionSpring D", source)
        free = require(free, "length", "CompressionSpring free", source)
        if not (isinstance(active, (int, float)) and not isinstance(active, bool) and active >= 2):
            raise SpringError(f"a spring has at least 2 active coils, got {value_text(active)}", source=source)
        if ends not in ("ground", "closed"):
            raise SpringError(f'a spring\'s ends are "ground" or "closed", got {value_text(ends)}', source=source)
        if material not in WIRES:
            raise SpringError(f"spring wire is one of {', '.join(WIRES)}, got {value_text(material)}", source=source)
        if not 0 < d.value < D.value:
            raise SpringError(f"a spring's wire ({d}) is thinner than its mean diameter ({D})", source=source)
        for k, v in (("d", d), ("D", D), ("active", float(active)), ("free", free), ("ends", ends),
                     ("material", material), ("guided", bool(guided))):
            object.__setattr__(self, k, v)
        if free.value <= self.solid.value:
            raise SpringError(f"the free length {free} is not over the solid length {self.solid}", source=source)

    @property
    def index(self) -> float:
        return self.D.value / self.d.value

    @property
    def total(self) -> float:
        """The total coils: the active ones and a dead coil at each end."""
        return self.active + 2

    @property
    def outside_d(self) -> Quantity:
        return self.D + self.d

    @property
    def inside_d(self) -> Quantity:
        return self.D - self.d

    @property
    def G(self) -> float:
        return WIRES[self.material][0]

    @property
    def Rm(self) -> float:
        """The wire's least tensile strength (MPa) at its diameter (`EN_10270`)."""
        _, _, a, b, _ = WIRES[self.material]
        return a - b * math.log(self.d.value)

    @property
    def rate(self) -> Quantity:
        """G d^4 / (8 D^3 n), N/mm."""
        return self.G * self.d.value ** 4 / (8 * self.D.value ** 3 * self.active) * Quantity(1.0, "stiffness")

    @property
    def solid(self) -> Quantity:
        """L_c: n_t d with ground ends, (n_t + 1.5) d with closed ones."""
        return (self.total + (0 if self.ends == "ground" else 1.5)) * self.d

    @property
    def shortest(self) -> Quantity:
        """L_c + S_a, the shortest a spring works at: S_a = n (0.0015 D^2/d + 0.1 d), the least sum of the gaps."""
        sa = self.active * (0.0015 * self.D.value ** 2 / self.d.value + 0.1 * self.d.value)
        return self.solid + sa * mm

    def force(self, length) -> Quantity:
        """The force (N) at `length`: rate x (L0 - L)."""
        L = require(length, "length", "CompressionSpring.force length", caller_source())
        return self.rate.value * (self.free.value - L.value) * Quantity(1.0, "force")

    def length_at(self, force) -> Quantity:
        """The length (mm) at which the spring pushes `force`."""
        F = require(force, "force", "CompressionSpring.length_at force", caller_source())
        return (self.free.value - F.value / self.rate.value) * mm

    @property
    def k(self) -> float:
        """Bergstrasser's stress correction (w + 0.5)/(w - 0.75)."""
        w = self.index
        return (w + 0.5) / (w - 0.75)

    def stress(self, length) -> float:
        """The corrected shear stress (MPa) at `length`: k 8 F D / (pi d^3)."""
        F = self.force(length).value
        return self.k * 8 * F * self.D.value / (math.pi * self.d.value ** 3)

    def buckles(self, length) -> bool:
        """Whether the spring buckles at `length` (EN 13906-1, seating coefficient 0.5 with both ends guided, 1
        otherwise), unguided along its axis."""
        L = require(length, "length", "CompressionSpring.buckles length", caller_source()).value
        return self.free.value - L > self.buckling_deflection

    @property
    def buckling_deflection(self) -> float:
        """The deflection (mm) at which it buckles, infinite if never (EN 13906-1)."""
        g_e = self.G / WIRES[self.material][1]
        nu = 0.5 if self.guided else 1.0
        l0 = self.free.value
        root = 1 - (1 - g_e) / (0.5 + g_e) * (math.pi * self.D.value / (nu * l0)) ** 2
        if root < 0:
            return math.inf
        return l0 * 0.5 / (1 - g_e) * (1 - math.sqrt(root))

    @property
    def name(self) -> str:
        return (f"compression spring d {self.d.value:g} x D {self.D.value:g} x {self.active:g} active coils, "
                f"L0 {self.free.value:g}mm, {self.material}")

    def __str__(self) -> str:
        return self.name

    def checks(self, shortest, longest, *, axis_guided: bool = False, name: str | None = None):
        """The spring working from `longest` to `shortest` (lengths): its index, the shortest length against L_c +
        S_a, the corrected stress there against 0.5 Rm and at solid against 0.56 Rm, buckling unless `axis_guided`
        (on a rod or in a bore), and the longest length under the free one (it stays preloaded)."""
        source = caller_source()
        lo = require(shortest, "length", "CompressionSpring.checks shortest", source)
        hi = require(longest, "length", "CompressionSpring.checks longest", source)
        label = name or f"spring {self.d.value:g} x {self.D.value:g}"
        w = self.index
        yield check_of(f"{label}: index", 4 - 1e-9 <= w <= 20 + 1e-9, measured=f"{w:.1f}", expected="4 to 20",
                       fix="a thicker or thinner wire for the coil (EN 13906-1)")
        yield check_of(f"{label}: shortest length", lo.value >= self.shortest.value - 1e-9, measured=f"{lo.value:.2f}mm",
                       expected=f">= {self.shortest.value:.2f}mm (L_c {self.solid.value:.2f} + S_a)",
                       fix="fewer coils, a thinner wire, or a longer space", note=EN_13906.title)
        tau, allow = self.stress(lo), STATIC * self.Rm
        yield check_of(f"{label}: stress", tau <= allow + 1e-9, measured=f"{tau:.0f}MPa",
                       expected=f"<= {allow:.0f}MPa (0.5 Rm, {self.material} at Ø{self.d.value:g})",
                       fix="a thicker wire or a larger coil", note=f"at {lo.value:.2f}mm, {self.force(lo).value:.1f}N; "
                       f"Rm {self.Rm:.0f}MPa ({EN_10270.title}, typical)")
        tau_c, allow_c = self.stress(self.solid), SOLID * self.Rm
        yield check_of(f"{label}: stress at solid", tau_c <= allow_c + 1e-9, measured=f"{tau_c:.0f}MPa",
                       expected=f"<= {allow_c:.0f}MPa (0.56 Rm)", fix="a thicker wire, or pre-set the spring",
                       note="coiled to solid in assembly or by mistake, it must not take a set")
        if not axis_guided:
            sk = self.buckling_deflection
            ok = self.free.value - lo.value <= sk
            yield check_of(f"{label}: buckling", ok, measured=f"{self.free.value - lo.value:.1f}mm",
                           expected=f"<= {sk:.1f}mm" if math.isfinite(sk) else "any (it never buckles)",
                           fix="guide it on a rod or in a bore (axis_guided=True), or a stubbier spring")
        yield check_of(f"{label}: preload", hi.value < self.free.value - 1e-9, measured=f"{hi.value:.2f}mm",
                       expected=f"< {self.free.value:g}mm (L0)", fix="a longer free length: it would rattle")

    def fatigue_strength(self, lower: float, *, cycles: float = 1e7, peened: bool = False) -> float:
        """The stroke tau_kH (MPa) the spring stands `cycles` times from a lower corrected stress `lower` (MPa): its
        wire's Goodman diagram (`VDFI`), min(TU(d) + slope lower, TO(d)) - lower at 10^7 cycles, that times the 10^6
        line's factor at 10^6 (log-linear in N between), the upper stress never past TO. Past 10^7 it is the 10^7 line, under 10^6 the 10^6 one; a
        wire under 1mm reads the 1mm line, one over the diagram's largest d its lines carried on."""
        to1, dto, tu1, dtu, slope, ktu1, kdtu, kslope, e6, ke6, _ = FATIGUE[self.material]
        lg = math.log10(max(self.d.value, 1.0))
        top = to1 - dto * lg
        tu, s, f6 = (ktu1 - kdtu * lg, kslope, ke6) if peened else (tu1 - dtu * lg, slope, e6)
        decades = min(max(7.0 - math.log10(cycles), 0.0), 1.0)  # 0 at 10^7 and over, 1 at 10^6 and under
        stroke = min(tu + s * lower, top) - lower
        return max(min(stroke * f6 ** decades, top - lower), 0.0)  # every line's cut-off is TO

    def fatigue_checks(self, shortest, longest, *, cycles: float, peened: bool = False, name: str | None = None):
        """The spring cycled `cycles` times between `longest` and `shortest` (lengths): the corrected stress range
        tau_kh = tau_k2 - tau_k1 (Bergstrasser's k, at the shortest and the longest length) against the stroke
        tau_kH its wire's Goodman diagram stands from tau_k1 (`fatigue_strength`: EN 13906-1's, as VDFI L-001
        drew it), shot-`peened` or not. Under 10^4 cycles a spring is loaded statically, and `checks` holds it.
        Yields one check."""
        source = caller_source()
        lo = require(shortest, "length", "CompressionSpring.fatigue_checks shortest", source)
        hi = require(longest, "length", "CompressionSpring.fatigue_checks longest", source)
        if not (isinstance(cycles, (int, float)) and not isinstance(cycles, bool) and math.isfinite(cycles)
                and cycles >= STATIC_CYCLES):
            raise SpringError(f"fatigue_checks cycles= is a number of cycles, 10^4 or more (under it a spring is "
                              f"loaded statically: spring.checks(...) holds it), got {value_text(cycles)}",
                              source=source)
        if not isinstance(peened, bool):
            raise SpringError(f"fatigue_checks peened= is True or False, got {value_text(peened)}", source=source)
        if not lo.value < hi.value <= self.free.value + 1e-9:
            raise SpringError(f"fatigue_checks takes the shortest length, then the longer one it is cycled from, at "
                              f"most the free length {self.free}: got {lo} and {hi}", source=source)
        if self.material not in FATIGUE:
            raise SpringError(f"no Goodman diagram for {self.material} wire: fatigue_checks reads "
                              f"{', '.join(FATIGUE)}", source=source)
        label = name or f"spring {self.d.value:g} x {self.D.value:g}"
        t1, t2 = self.stress(hi), self.stress(lo)
        allow = self.fatigue_strength(t1, cycles=cycles, peened=peened)
        line = ("the 10^7 line" + (", the diagrams' last" if cycles > 1e7 else "") if cycles >= 1e7 else
                "the 10^6 line" if cycles <= 1e6 else "between the 10^6 and 10^7 lines")
        largest = FATIGUE[self.material][10]
        wide = f", past the diagram's {largest:g}mm: its lines carried on" if self.d.value > largest else ""
        fix = "a thicker wire, a larger coil, more coils or a shorter stroke"
        yield check_of(f"{label}: fatigue", t2 - t1 <= allow + 1e-9, measured=f"{t2 - t1:.0f}MPa",
                       expected=f"<= {allow:.0f}MPa (tau_kH from tau_k1 {t1:.0f}MPa)",
                       fix=fix if peened else fix + ", or a shot-peened spring (peened=True)",
                       note=f"tau_k1 {t1:.0f}MPa at {hi.value:.2f}mm, tau_k2 {t2:.0f}MPa at {lo.value:.2f}mm; "
                            f"{cycles:.3g} cycles ({line}), {self.material} {'shot-peened' if peened else 'not peened'}"
                            f" at Ø{self.d.value:g}{wide} ({VDFI.title}, typical)")


_SAMPLE = CompressionSpring(1 * mm, 8 * mm, 5, 20 * mm)


class CoilSpring(Part):
    """A compression spring at `length` (its ends' distance), a true helix of round wire standing on its owner's
    origin along +z: `spec.total` coils evenly over it, the wire's ends cut flat at 0 and `length` as ground ends are
    (not closed: the coils keep one pitch to the end). Bought; stainless (a music-wire spring: subclass it,
    `material = "steel"`)."""

    process = "none"
    material = "stainless_302"
    traits = frozenset({"spring"})
    spec: CompressionSpring = _SAMPLE
    length: Length = 15 * mm

    def __init__(self, spec=None, length=None, **params):
        if spec is not None:
            params["spec"] = spec
        if length is not None:
            params["length"] = length
        super().__init__(**params)
        source = caller_source()
        if not isinstance(self.spec, CompressionSpring):
            raise SpringError(f"CoilSpring takes a mech.CompressionSpring, got {value_text(self.spec)}", source=source)
        if self.length.value <= self.spec.d.value * self.spec.total + 1e-6:
            raise SpringError(f"a {self.spec.total:g}-coil spring of {self.spec.d} wire drawn at {self.length} touches "
                              f"coil to coil: draw it over {self.spec.d.value * self.spec.total:g}mm (its solid "
                              f"length)", source=source)

    def sweep_tube(self) -> tuple:
        """`(inner radius, outer radius, length)` mm along its own +z from its origin: the tube round every coil that
        a build order's sweep reads for it (`kernel.envelope._envelope`, GitHub #68: a helix's sweep took seconds a
        step), never less than the wire."""
        s = self.spec
        return s.D.value / 2 - s.d.value / 2, s.D.value / 2 + s.d.value / 2, self.length.value

    def squeeze(self) -> float:
        """How far (mm) its ends may be pressed together from as drawn, to its shortest working length
        (`spec.shortest`): a build order may press a part resting on either end that far into it while another part
        goes on (a valve spring compressor holding a retainer down while its collets go in: `kernel.states._pressed`)."""
        return max(self.length.value - self.spec.shortest.value, 0.0)

    def build(self):
        s, L = self.spec, self.length.value
        d, r = s.d.value, s.D.value / 2
        # the sweep is clipped to [0, length] along its axis: the wire's ends come out flat, as ground
        self.coil = HelicalSweep(Sketch.circle(d / 2 * mm).at(r * mm, 0 * mm), pitch=L / s.total * mm, length=L * mm)
