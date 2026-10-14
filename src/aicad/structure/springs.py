"""R2 (spec §1): the bought parts' stiffnesses read as springs, each with its band and what it rests on. A `Band` is a
spring's stiffness in its six dofs at the band's stiff end, its centre and its soft end (N/mm along its rows, N·mm/rad
about them; 0 a free dof, `math.inf` rigid there), its `kind` (the weakest of what it rests on: `KINDS`) and its
words: the model with its numbers and sources, as a tip check's term prints it and `holds` names it.

- A carriage on its rail (`guide`): along the rail free (the drive holds it); radial the catalogue's rigidity at its
  preload class (Hiwin); lateral and reverse 0.7 x radial, band 0.5–1.0 (other makers: Hiwin publishes radial only);
  one block's roll k·r² (r ≈ M0X/C0) and pitch and yaw k·L²/12 over its body to its block (derived, unverified).
- A ball-screw drive along its slide (`drive`): THK's and Hiwin's series 1/K = 1/Ks + 1/Kn + 1/Kb + 1/Kc (+ the motor's
  holding stiffness, a parameter): the screw A·E/a at the nut's distance from the fixed support (fixed–fixed
  A·E·L/(a·b)), the nut by Hiwin's M39 at the axial force (each maker's K at its own C: the soft end Hiwin's, the stiff
  end the catalogue's at its smaller C), the fixed support's rigidity (THK), the coupler's torsional stiffness
  reflected through the lead, k_θ·(2π/l)² (derived).

Centres: a band stated with its own centre keeps it (the lateral 0.7); any other's centre is the middle of its
compliance, 2/(1/stiff + 1/soft). Pure: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass

from aicad.cards._core import Source

# a term's kind, strongest first (spec §Principles: "every number says what it is"); a term is as weak as its weakest
KINDS = ("sourced", "given", "derived", "typical", "unverified", "placeholder", "bounded", "omitted")

R2_RESEARCH = "docs/superpowers/research/reports/Router stiffness and machining rules.md"
STIFFNESS_NOTE = ("docs/superpowers/research/research_notes/Router stiffness and machining rules/"
                  "carriage_and_screw_stiffness.md")
OTHER_MAKERS = Source("NSK, Rexroth and Schneeberger linear-guide catalogues (R2 research)", "lateral and reverse-"
                      "radial rigidity about 0.7 x radial, 0.5 to 1.0", "typical", url=STIFFNESS_NOTE,
                      note="unverified: Hiwin publishes radial rigidity only")
BLOCK_MOMENTS = Source("R2 research: carriage and screw stiffness", "one block's roll k·r², r ≈ M0X/C0; pitch and yaw "
                       "k·L²/12 over its body to its block (MGN12H 32.4 to 45.4mm)", "typical", url=STIFFNESS_NOTE,
                       note="derived, unverified: no maker publishes a single block's moment stiffness")
THK_PRELOAD = Source("THK B0-13/14", "preload acts up to about 2.8 x P0; at zero clearance 4.5x softer than at "
                     "-30µm (2.45kN on an HSR)", "maker", url="https://tech.thk.com/en/products/pdf/en_b00_013.pdf")
UNBRANDED = Source("R2 research: carriage and screw stiffness", "an unbranded MGN as Hiwin's Z0 with a ZF-like 4 to "
                   "10µm clearance", "typical", url=STIFFNESS_NOTE, note="unbranded: no measured data")
THK_SERIES = Source("THK General Catalog A15-51 to 54", "eq. 37-39: 1/K = 1/KS + 1/KN + 1/KB + 1/KH; KS = A·E/(1000·L) "
                    "fixed-supported, A·E·L/(1000·a·b) fixed-fixed; E 2.06e5 N/mm²", "maker",
                    url="https://tech.thk.com/en/products/pdf/en_a15_051.pdf")
HIWIN_M39 = Source("Hiwin ballscrew catalogue S99TE22, pp.34-36", "M39: a single nut with backlash, Kn = "
                   "0.8·K·(Fb/(2.8 x 0.1C))^(1/3)", "maker", url="https://hiwin.com/wp-content/uploads/Ballscrew-Catalog.pdf")
HIWIN_NUT_K = Source("Hiwin ballscrew catalogue S99TE22, p.43", "nut stiffness K and dynamic rating C: 12-4B1 18.6 "
                     "kgf/µm (182 N/µm), 570 kgf; 16-5B1 24.1 kgf/µm (236 N/µm), 950 kgf", "maker",
                     url="https://hiwin.com/wp-content/uploads/Ballscrew-Catalog.pdf")
REFLECTED = Source("R2 research: carriage and screw stiffness", "a coupler's torsional stiffness in series along the "
                   "screw, k_θ·(2π/l)²", "typical", url=STIFFNESS_NOTE, note="derived")
STEEL_E = 2.06e5  # MPa: THK's E for a screw shaft (THK_SERIES)
KGF = 9.80665  # N

# the Hiwin rolled nut of the same size as a catalogue screw, (its K in N/mm, its C in N): HIWIN_NUT_K
HIWIN_NUTS = {"SFU1204": (18.6 * KGF * 1000, 570 * KGF), "SFU1605": (24.1 * KGF * 1000, 950 * KGF)}

GUIDE_LATERAL = (0.5, 0.7, 1.0)  # the soft end, centre and stiff end of lateral / radial (OTHER_MAKERS)
PRELOAD_HOLDS = 2.8  # x P0 (THK_PRELOAD)
CLEARANCE_SOFTER = 4.5  # THK_PRELOAD
LIGHT_PRELOAD = 0.02  # x C: Hiwin's light preload Z1 (0 to 0.02·C)


@dataclass(frozen=True)
class Band:
    """A spring's stiffness in its six dofs at the stiff end, centre and soft end of its band (each a (6,) tuple: N/mm
    along its rows, N·mm/rad about them; 0 a free dof, `math.inf` rigid), its `kind` (`KINDS`), its `model` (words
    with its numbers) and the `sources` it names."""

    stiff: tuple
    centre: tuple
    soft: tuple
    kind: str
    model: str
    sources: tuple = ()

    def at(self, end: str) -> tuple:
        """Its stiffness at `end`: "stiff", "centre" or "soft"."""
        return {"stiff": self.stiff, "centre": self.centre, "soft": self.soft}[end]


def weakest(*kinds: str) -> str:
    """The weakest of `kinds` (`KINDS`' order)."""
    return max(kinds, key=KINDS.index)


def middle(stiff: float, soft: float) -> float:
    """A band's centre: the middle of its compliance (rigid ends: the other's double)."""
    if stiff == math.inf and soft == math.inf:
        return math.inf
    if stiff == math.inf:
        return 2 * soft
    if stiff <= 0 or soft <= 0:
        return 0.0
    return 2.0 / (1.0 / stiff + 1.0 / soft)


def series(*ks: float) -> float:
    """Springs in series: 1/Σ(1/k) (an infinite one adds nothing; a zero one frees it)."""
    if any(k <= 0 for k in ks):
        return 0.0
    total = sum(1.0 / k for k in ks if k != math.inf)
    return math.inf if total == 0 else 1.0 / total


def _n_um(k: float) -> str:
    """A stiffness in N/µm, three figures."""
    return f"{k / 1000:.3g}N/µm"


def _nm_rad(k: float) -> str:
    """A rotational stiffness in N·m/rad, three figures."""
    return f"{k / 1000:.3g}N·m/rad"


def guide(spec, preload: str = "Z0") -> Band:
    """A carriage on its rail (`spec` a `CarriageSpec`) at its preload class, or "unbranded" (Hiwin's Z0 stiffness,
    `UNBRANDED`). Rows: along the rail (free), radial (out of the rail's base through the block), lateral."""
    cls = "Z0" if preload == "unbranded" else preload
    k = spec.stiffness(cls).value  # N/mm, Hiwin
    r = spec.m0x.value * 1000 / spec.c0.value  # mm: M0X (N·mm) / C0 (N)
    body, block = spec.body.value, spec.length.value
    mid = (body + block) / 2
    lat = [g * k for g in GUIDE_LATERAL]  # soft, centre, stiff
    # roll: the research's k·r² its centre and stiff end; its soft end the reverse rigidity at its band's 0.5 end,
    # ½(k + k_rev)·r²
    roll = (0.75 * k * r * r, k * r * r, k * r * r)
    pitch = (k * body ** 2 / 12, k * mid ** 2 / 12, k * block ** 2 / 12)
    yaw = (lat[0] * body ** 2 / 12, lat[1] * mid ** 2 / 12, lat[2] * block ** 2 / 12)
    ends = [(0.0, k, lat[i], roll[i], yaw[i], pitch[i]) for i in range(3)]  # rows: along, radial, lateral
    words = (f"{spec.name} {preload}: radial {_n_um(k)} (Hiwin), lateral {GUIDE_LATERAL[1]:g}x "
             f"({GUIDE_LATERAL[0]:g} to {GUIDE_LATERAL[2]:g}, other makers: unverified), roll k·r² {_nm_rad(roll[1])} "
             f"(r = M0X/C0 {r:.3g}mm), pitch and yaw k·L²/12 over {body:g} to {block:g}mm (derived)")
    if preload == "unbranded":
        words += "; unbranded: no measured data (Hiwin Z0's stiffness)"
    sources = (spec.rigidity[0][1].source, OTHER_MAKERS, BLOCK_MOMENTS) + ((UNBRANDED,) if preload == "unbranded"
                                                                          else ())
    return Band(ends[2], ends[1], ends[0], "unverified", words, sources)


def preload_exceeded(spec, preload: str, load: float) -> bool:
    """Whether a block of `spec` at a stated preload class carries `load` (N, its largest across the rail) past
    THK's 2.8 x P0, P0 Hiwin's light preload 0.02·C (Z1): its soft end then takes the clearance curve. Never for Z0
    ("reduced play to very light preload": P0 about 0, its rigidity already Z0's) or an unbranded block."""
    if preload in ("Z0", "unbranded"):
        return False
    return load > PRELOAD_HOLDS * LIGHT_PRELOAD * spec.c.value


def clearance_softened(band: Band) -> Band:
    """A guide's band past its preload: its soft end 4.5x softer across the rail (THK_PRELOAD)."""
    soft = tuple(k / CLEARANCE_SOFTER if i else k for i, k in enumerate(band.soft))
    return Band(band.stiff, tuple(middle(a, b) if i else a for i, (a, b) in enumerate(zip(band.stiff, soft))), soft,
                band.kind, band.model + f"; past THK's 2.8·P0: its soft end {CLEARANCE_SOFTER:g}x softer",
                band.sources + (THK_PRELOAD,))


def nut(screw, fa: float) -> tuple[float, float, str]:
    """`(stiff, soft, words)`: the ball nut's axial stiffness (N/mm) by Hiwin's M39 at the axial force `fa` (N, at
    least 1): each maker's K at its own C, the soft end the softest (Hiwin's own K and C where aicad has its row), the
    stiff end the catalogue's K at its smaller C."""
    fa = max(fa, 1.0)

    def m39(k, c):
        return 0.8 * k * (fa / (0.28 * c)) ** (1 / 3)

    k_cat = screw.nut_k.value
    readings = [(m39(k_cat, screw.ca.value), f"{_n_um(k_cat)} at C {screw.ca.value / 1000:.3g}kN"),
                (m39(k_cat, screw.ca_alt.value), f"{_n_um(k_cat)} at C {screw.ca_alt.value / 1000:.3g}kN")]
    if screw.name in HIWIN_NUTS:
        kh, ch = HIWIN_NUTS[screw.name]
        readings.append((m39(kh, ch), f"Hiwin's {_n_um(kh)} at C {ch / 1000:.3g}kN"))
    stiff = max(readings, key=lambda r: r[0])
    soft = min(readings, key=lambda r: r[0])
    return stiff[0], soft[0], (f"nut {_n_um(soft[0])} to {_n_um(stiff[0])} at {fa:.3g}N (Hiwin M39: {soft[1]} to "
                                f"{stiff[1]})")


def screw_shaft(screw, a: float, length: float | None = None) -> float:
    """The screw's axial stiffness (N/mm) from its fixed support to the nut `a` mm away (THK eq. 38), or fixed–fixed
    over `length` (eq. 39): A·E/a, A·E·L/(a·b), A on the root diameter."""
    area = math.pi * screw.root.value ** 2 / 4
    a = max(a, 1.0)
    if length is None:
        return area * STEEL_E / a
    b = max(length - a, 1.0)
    return area * STEEL_E * length / (a * b)


def reflected(k_theta: float, lead: float) -> float:
    """A torsional stiffness (N·mm/rad) in series along a screw of `lead` (mm): k_θ·(2π/l)² (N/mm)."""
    return k_theta * (2 * math.pi / lead) ** 2


def drive(screw, fixed, coupler, a: float, fa: float, *, holding: float | None = None,
          length: float | None = None) -> Band:
    """A ball-screw drive along its slide: `screw` (a `BallScrewSpec`), `fixed` (its fixed support's
    `EndSupportSpec`), `coupler` (a `CouplerSpec` or None: the drive ends at the screw), the nut `a` mm from the fixed
    support, `fa` the axial force (N) the nut's term is read at, `holding` the motor's holding stiffness (N·mm/rad;
    None: omitted, the drive ending at the coupler), `length` between two fixed supports (fixed–fixed). One dof: along
    the screw (row 0)."""
    ks = screw_shaft(screw, a, length)
    kn_stiff, kn_soft, nut_words = nut(screw, fa)
    kb = fixed.rigidity.value if fixed is not None and fixed.rigidity is not None else math.inf
    kc = reflected(coupler.stiffness.value * 1000, screw.lead.value) if coupler is not None and \
        coupler.stiffness is not None else math.inf
    km = reflected(holding, screw.lead.value) if holding else math.inf
    stiff, soft = series(ks, kn_stiff, kb, kc, km), series(ks, kn_soft, kb, kc, km)
    parts = [f"{screw.name} {'fixed-fixed' if length else f'nut {a:.0f}mm from its {fixed.name if fixed else 'support'}'}"
             f": screw {_n_um(ks)}", nut_words]
    if kb != math.inf:
        parts.append(f"{fixed.name} {_n_um(kb)} (THK)")
    if kc != math.inf:
        parts.append(f"coupler {coupler.stiffness.value:g}N·m/rad, {_n_um(kc)} through its {screw.lead.value:g}mm lead")
    if km != math.inf:
        parts.append(f"the motor's holding {holding / 1000:g}N·m/rad (given), {_n_um(km)}")
    sources = (THK_SERIES, HIWIN_M39, HIWIN_NUT_K) + ((REFLECTED,) if kc != math.inf else ())
    one = lambda k: (k, 0.0, 0.0, 0.0, 0.0, 0.0)  # noqa: E731
    return Band(one(stiff), one(middle(stiff, soft)), one(soft), "derived", "; ".join(parts), sources)


# --- the tool end (spec §1 "The tool end") ------------------------------------------------------------------------

MMC_STEPPED = Source("Mitsubishi Materials: an end mill's deflection (the R2 feasibility study)", "the stiff end a "
                     "stepped rod: the exposed shank at its own diameter, the flutes at 0.8·D; the soft end the whole "
                     "stickout at 0.7·D", "maker",
                     url="https://www.mmc-carbide.com/permanent/courses/70/cutting-edge-classification.html",
                     note="derived: MMC's page does not say over what length its 0.7 to 0.8·D applies, and draws a "
                          "4-flute end mill; a dial at the tip settles it")
FLUTE_STIFF = 0.8  # x D: the flutes' equivalent diameter at the stiff end (MMC_STEPPED)
WHOLE_SOFT = 0.7  # x D: the whole stickout's at the soft end
NTN_7005 = "the NTN 7005's 222.8 N/µm is a bearing, not a spindle: context, never used"


def _cantilever(e: float, segments: list) -> float:
    """A stepped cantilever's tip compliance (mm/N) under a tip force: `segments` [(length, I)] from the tip back to
    its root, δ/P = Σ (x₁³ − x₀³)/(3·E·I) over each segment's span x₀..x₁ from the tip."""
    out, x0 = 0.0, 0.0
    for length, i in segments:
        x1 = x0 + length
        out += (x1 ** 3 - x0 ** 3) / (3 * e * i)
        x0 = x1
    return out


def cutter(spec, stickout: float, e: float = 600000.0) -> Band:
    """An end mill `stickout` mm out of its nut, as a spring at its tip (rows: along the tool, then two across it): its
    stiff end a stepped rod (the flutes `flute_l` at 0.8·D, the exposed shank at its own diameter), its soft end the
    whole stickout at 0.7·D (`MMC_STEPPED`); E carbide's 600GPa. Across: 3EI/L³-equivalent (1/the tip compliance);
    along EA/L; about its axis GJ/L; its tip's turning EI/L (unloaded at a tip load: no term)."""
    d, shank, flutes = spec.d.value, spec.shank.value, spec.flute_l.value
    area_i = lambda dd: math.pi * dd ** 4 / 64  # noqa: E731
    fluted = min(flutes, stickout)
    stepped = [(fluted, area_i(FLUTE_STIFF * d))] + ([(stickout - fluted, area_i(shank))] if stickout > fluted else [])
    whole = [(stickout, area_i(WHOLE_SOFT * d))]
    g = e / (2 * 1.22)  # ν 0.22, carbide (assumed, an axial and torsion term the tip load does not load)

    def ends(segs, dd):
        i = area_i(dd)
        k = 1 / _cantilever(e, segs)
        return (e * math.pi * dd * dd / 4 / stickout, k, k, g * 2 * i / stickout, e * i / stickout, e * i / stickout)

    stiff, soft = ends(stepped, FLUTE_STIFF * d), ends(whole, WHOLE_SOFT * d)
    centre = tuple(middle(a, b) for a, b in zip(stiff, soft))
    words = (f"carbide rod {stickout:.3g}mm out of its nut, stepped (flutes {fluted:.3g}mm at Ø{FLUTE_STIFF * d:.2f}"
             f"{f', shank {stickout - fluted:.3g}mm at Ø{shank:.2f}' if stickout > fluted else ''}) to whole at "
             f"Ø{WHOLE_SOFT * d:.2f} (Mitsubishi {WHOLE_SOFT:g} to {FLUTE_STIFF:g}·D, a 4-flute end mill's figure; "
             f"derived); test: a dial at the tip")
    return Band(stiff, centre, soft, "derived", words, (MMC_STEPPED,))


def nose(stiffness: float | None) -> Band | None:
    """A spindle's nose, collet included, as a radial spring at its nut (rows: along the tool, then across): its
    stated `stiffness` (N/mm, `Spindle(..., stiffness=)`), rigid along and about; None when absent (the term is
    omitted, with its break-even)."""
    if stiffness is None:
        return None
    k = (math.inf, stiffness, stiffness, math.inf, math.inf, math.inf)
    return Band(k, k, k, "given", f"its nose {_n_um(stiffness)} (given, Spindle(..., stiffness=))", ())
