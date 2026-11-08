"""R2 (spec §1): the bought parts' stiffnesses read as springs, each with its band and what it rests on. A `Band` is a
spring's stiffness in its six dofs at the band's stiff end, its centre and its soft end (N/mm along its rows, N·mm/rad
about them; 0 a free dof, `math.inf` rigid there), its `kind` (the weakest of what it rests on: `KINDS`) and its
words: the model with its numbers and sources, as a tip check's term prints it and `holds` names it.

- A carriage on its rail (`guide`): along the rail free (the drive holds it); radial the catalogue's rigidity at its
  preload class (Hiwin); lateral and reverse-radial 0.7 x radial, band 0.5–1.0 (other makers: Hiwin publishes radial
  only). Its radial rows push and pull (a couple, a block's own roll and pitch), so the radial row, roll and pitch take
  the mean of radial and reverse-radial, ½(1 + 0.5 to 1.0)·k (the research's k̄), except where a group's every block
  is pushed one way, which pulls them all off for one of the load's signs: `tip_ok` reads those radial rows at
  reverse-radial's own 0.5 to 1.0·k (R2 fix B2; `holds` keeps the mean); one block's roll k̄·r² (r ≈ M0X/C0)
  and pitch k̄·L²/12, yaw k_lat·L²/12, over its body to its block (derived, unverified).
- A ball-screw drive along its slide (`drive`): THK's and Hiwin's series 1/K = 1/Ks + 1/Kn + 1/Kb + 1/Kc (+ the motor's
  holding stiffness, a parameter): the screw A·E/a at the nut's distance from the fixed support (fixed–fixed
  A·E·L/(a·b)), the nut by Hiwin's M39 at the axial force (each maker's K at its own C: the catalogue's K at the
  rating that shares its source, TBI's 255 N/µm at TBI's 8.85kN on an SFU1204, and Hiwin's own K and C where aicad has
  its row; the band runs from the softest reading to the stiffest), the fixed support's rigidity (THK), the coupler's
  torsional stiffness reflected through the lead, k_θ·(2π/l)² (derived).

Centres: a band stated with its own centre keeps it (the lateral 0.7); any other's centre is the middle of its
compliance, 2/(1/stiff + 1/soft). Pure: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass

from aicad.cards._core import Source

# a term's kind, strongest first (spec §Principles: "every number says what it is"); a term is as weak as its weakest
# R3 (spec §5): "calibrated" a joint term scaled to a dial test of the machine (`tip_ok(measured=)`)
KINDS = ("sourced", "given", "calibrated", "derived", "typical", "unverified", "placeholder", "bounded", "omitted")

R2_RESEARCH = "docs/superpowers/research/reports/Router stiffness and machining rules.md"
STIFFNESS_NOTE = ("docs/superpowers/research/research_notes/Router stiffness and machining rules/"
                  "carriage_and_screw_stiffness.md")
OTHER_MAKERS = Source("NSK, Rexroth and Schneeberger linear-guide catalogues (R2 research)", "lateral and reverse-"
                      "radial rigidity about 0.7 x radial, 0.5 to 1.0; under a moment a block's rows push and pull, "
                      "so its moment terms take the mean (k + k_rev)/2 (k̄ ≈ 0.85·k)", "typical", url=STIFFNESS_NOTE,
                      note="unverified: Hiwin publishes radial rigidity only")
BLOCK_MOMENTS = Source("R2 research: carriage and screw stiffness", "one block's roll k·r², r ≈ M0X/C0; pitch and yaw "
                       "k·L²/12 over its body to its block (MGN12H 32.4 to 45.4mm)", "typical", url=STIFFNESS_NOTE,
                       note="derived, unverified: no maker publishes a single block's moment stiffness")
THK_PRELOAD = Source("THK B0-13/14", "preload acts up to about 2.8 x P0; at zero clearance 4.5x softer than at "
                     "-30µm (2.45kN on an HSR)", "maker", url="https://tech.thk.com/en/products/pdf/en_b00_013.pdf")
HIWIN_PRELOAD = Source("Hiwin linear guideways 2024 §3.1.6 Table 3.3; Hiwin MG 2023 Table 3.75", "HG: Z0 slight "
                       "preload 0 to 0.02·C, ZA 0.05 to 0.07·C, ZB over 0.1·C; MGN: Z0 reduced play to very light "
                       "preload (0 to 3µm), Z1 light preload 0 to 0.02·C", "maker",
                       url="https://www.albeco.com.pl/pl/katalog/preview/hiwin-linear-guideways-accessories.pdf",
                       note="the MG catalogue: https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_"
                            "Catalog_2023.pdf; P0 each class's range read at its top, as the spec reads Z1: 0.02·C "
                            "for MGN Z1 and HG Z0, 0.07·C for ZA, and ZB at 0.1·C, the one figure its 'over 0.1·C' "
                            "gives (a block at its class's lower end lets go sooner: the warning is the latest it "
                            "may come); MGN Z0's P0 is about 0, its rigidity Z0's own (both as the R2 research reads "
                            "them)")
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
GUIDE_REVERSE = (0.5, 0.7, 1.0)  # the soft end, centre and stiff end of reverse-radial / radial (OTHER_MAKERS)
PUSH_PULL = tuple((1 + r) / 2 for r in GUIDE_REVERSE)  # the mean of radial and reverse-radial: 0.75, 0.85, 1.0
PRELOAD_HOLDS = 2.8  # x P0 (THK_PRELOAD)
CLEARANCE_SOFTER = 4.5  # THK_PRELOAD: zero clearance against -30µm
LIGHT_PRELOAD = 0.02  # x C: Hiwin's light preload Z1 (0 to 0.02·C)
# P0 as a share of C by series and class (HIWIN_PRELOAD); 0: no stated preload (MGN Z0), never exceeded
# R2 fix B2 (fix-B-rereview m1): every range at its top, ZB at the floor it alone gives
PRELOAD_P0 = {"MGN": {"Z0": 0.0, "Z1": LIGHT_PRELOAD}, "HG": {"Z0": LIGHT_PRELOAD, "ZA": 0.07, "ZB": 0.10}}
# R2 fix H1 (the final review's m4): clearance classes, no preload, so never `preload-exceeded`: Hiwin's MGN ZF, 4 to 10µm of
# clearance (Hiwin MG 2023 Table 3.75, `tip_data.HIWIN_PLAY`); no catalogue carriage takes one, a block of your own may
CLEARANCE = ("ZF",)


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
    # the radial rows push and pull (the research's k̄ = (k + k_rev)/2 for a couple): the radial row, roll and pitch
    rad = [g * k for g in PUSH_PULL]
    roll = tuple(kk * r * r for kk in rad)
    pitch = (rad[0] * body ** 2 / 12, rad[1] * mid ** 2 / 12, rad[2] * block ** 2 / 12)
    yaw = (lat[0] * body ** 2 / 12, lat[1] * mid ** 2 / 12, lat[2] * block ** 2 / 12)
    ends = [(0.0, rad[i], lat[i], roll[i], yaw[i], pitch[i]) for i in range(3)]  # rows: along, radial, lateral
    words = (f"{spec.name} {preload}: radial {_n_um(k)} (Hiwin), lateral {GUIDE_LATERAL[1]:g}x "
             f"({GUIDE_LATERAL[0]:g} to {GUIDE_LATERAL[2]:g}) and reverse-radial {GUIDE_REVERSE[1]:g}x "
             f"({GUIDE_REVERSE[0]:g} to {GUIDE_REVERSE[2]:g}) (other makers: unverified); the radial row, roll and "
             f"pitch at the mean of radial and reverse-radial, {PUSH_PULL[1]:g}x ({PUSH_PULL[0]:g} to "
             f"{PUSH_PULL[2]:g}), a group pulled off its rails on every block at reverse-radial's own (tip_ok); "
             f"roll k̄·r² {_nm_rad(roll[1])} (r = M0X/C0 {r:.3g}mm), pitch and yaw k·L²/12 over {body:g} to "
             f"{block:g}mm (derived)")
    if preload == "unbranded":
        words += "; unbranded: no measured data (Hiwin Z0's stiffness)"
    sources = (spec.rigidity[0][1].source, OTHER_MAKERS, BLOCK_MOMENTS) + ((UNBRANDED,) if preload == "unbranded"
                                                                          else ())
    return Band(ends[2], ends[1], ends[0], "unverified", words, sources)


def _series(spec) -> str | None:
    """`spec`'s family in `PRELOAD_P0` ("MGN" for MGN and MGW blocks, "HG"), from its rail, or None."""
    rail = str(getattr(spec, "rail", "") or "")
    return "MGN" if rail.startswith(("MGN", "MGW")) else "HG" if rail.startswith("HG") else None


def preload_p0(spec, preload: str) -> tuple[float, str]:
    """`(P0, words)`: a block of `spec`'s stated preload at class `preload` (N; 0 where none is stated: MGN Z0, an
    unbranded block, a clearance class, `CLEARANCE`: MGN ZF), by its series' classes (`HIWIN_PRELOAD`). A block of your
    own outside them: Z0 none, any other class Hiwin's light preload 0.02·C, labelled assumed."""
    c = spec.c.value
    if preload == "unbranded":
        return 0.0, "unbranded: no stated preload"
    if preload in CLEARANCE:
        return 0.0, f"{preload}: a clearance class, no preload (Hiwin MG 2023 Table 3.75: MGN ZF 4 to 10µm of clearance)"
    series = _series(spec)
    share = PRELOAD_P0.get(series, {}).get(preload)
    if share is not None:
        return share * c, (f"{series} {preload}: P0 {share:g}·C, {share * c:.3g}N (Hiwin)" if share else
                           f"{series} {preload}: no stated preload (Hiwin)")
    if preload == "Z0":
        return 0.0, "Z0: no stated preload (assumed: a block of your own, read as an MGN's Z0)"
    return (LIGHT_PRELOAD * c, f"{preload}: P0 {LIGHT_PRELOAD:g}·C, {LIGHT_PRELOAD * c:.3g}N (assumed: a block of your "
                               f"own, read at Hiwin's light preload)")


def preload_exceeded(spec, preload: str, load: float) -> bool:
    """Whether a block of `spec` at a stated preload class carries `load` (N, its largest across the rail) past
    THK's 2.8 x P0 (`preload_p0`: P0 per series and class): one row then unloads and the block runs toward its
    clearance curve (THK: 4.5x softer at zero clearance), which the band's soft end does not carry. Never where no
    preload is stated (an MGN's Z0, "reduced play to very light preload", its rigidity already Z0's; an unbranded
    block)."""
    p0, _ = preload_p0(spec, preload)
    return p0 > 0 and load > PRELOAD_HOLDS * p0


def preload_fix(spec, preload: str) -> str:
    """What to do for a block past 2.8·P0: a heavier class where its series has one, else a larger block or more."""
    classes = [c for c, _ in getattr(spec, "rigidity", ())]
    heavier = classes[classes.index(preload) + 1:] if preload in classes else []
    words = f"a heavier preload class ({', '.join(heavier)}), " if heavier else ""
    return f"{words}a larger block or more blocks, or the load nearer its rails"


def preload_words(spec, preload: str) -> str:
    """A `preload-exceeded` warning's tail: what the model doesn't carry, and its fix (`preload_fix`)."""
    _, p0 = preload_p0(spec, preload)
    return (f"past THK's {PRELOAD_HOLDS:g} x its preload ({p0}): one row unloads and it runs toward its clearance "
            f"curve (THK: {CLEARANCE_SOFTER:g}x softer at zero clearance), which this reading's soft end does not "
            f"carry: {preload_fix(spec, preload)}")


def nut(screw, fa: float) -> tuple[float, float, str]:
    """`(stiff, soft, words)`: the ball nut's axial stiffness (N/mm) by Hiwin's M39 at the axial force `fa` (N, at
    least 1), each maker's K at its own C: the catalogue's `nut_k` at the rating (`ca` or `ca_alt`) that shares its
    source (TBI's 255 N/µm at TBI's 8.85kN on an SFU1204, never at another maker's C), and Hiwin's own K and C where
    aicad has its row (`HIWIN_NUTS`); the band from the softest reading to the stiffest. A K that shares no rating's
    source is read at the larger rating (the softer reading), labelled assumed."""
    fa = max(fa, 1.0)

    def m39(k, c):
        return 0.8 * k * (fa / (0.28 * c)) ** (1 / 3)

    k_cat = screw.nut_k.value
    k_src = getattr(screw.nut_k, "source", None)
    own = [q for q in (screw.ca, screw.ca_alt) if getattr(q, "source", None) == k_src]
    if own:
        c = own[0]
        who = f" ({k_src.title.split(' ')[0]})" if k_src is not None else ""
        readings = [(m39(k_cat, c.value), f"{_n_um(k_cat)} at C {c.value / 1000:.3g}kN{who}")]
    else:
        c = max(screw.ca.value, screw.ca_alt.value)
        readings = [(m39(k_cat, c), f"{_n_um(k_cat)} at C {c / 1000:.3g}kN (assumed: its K's own C unknown, read at "
                                    f"the larger rating, the softer reading)")]
    if screw.name in HIWIN_NUTS:
        kh, ch = HIWIN_NUTS[screw.name]
        readings.append((m39(kh, ch), f"Hiwin's {_n_um(kh)} at C {ch / 1000:.3g}kN"))
    stiff = max(readings, key=lambda r: r[0])
    soft = min(readings, key=lambda r: r[0])
    span = soft[1] if stiff is soft else f"{soft[1]} to {stiff[1]}"
    return stiff[0], soft[0], f"nut {_n_um(soft[0])} to {_n_um(stiff[0])} at {fa:.3g}N (Hiwin M39: {span})"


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
FEW_FLUTES = Source("the R2 feasibility study, §2.5", "at an illustrative 0.6·D for a 1-flute gullet, the Onsrud "
                    "63-620's whole-stickout term is 56.9µm at 30N", "typical",
                    url="docs/superpowers/research/research_notes/Router stiffness and machining rules/"
                        "r2_feasibility.md",
                    note="assumed: Mitsubishi's 0.7·D is a 4-flute end mill's; under 4 flutes the core can be "
                         "thinner, so the soft end takes the study's 0.6·D whatever the count under 4 (a 2- or "
                         "3-flute core sits between); a dial at the tip settles it")
FLUTE_STIFF = 0.8  # x D: the flutes' equivalent diameter at the stiff end (MMC_STEPPED)
WHOLE_SOFT = 0.7  # x D: the whole stickout's at the soft end, 4 flutes or more (MMC_STEPPED)
FEW_SOFT = 0.6  # x D: the whole stickout's at the soft end under 4 flutes (FEW_FLUTES, assumed)
MMC_FLUTES = 4  # the flute count Mitsubishi's figure is drawn on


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
    whole stickout at 0.7·D (`MMC_STEPPED`, a 4-flute end mill's figure), at 0.6·D under 4 flutes (`FEW_FLUTES`,
    assumed: the feasibility study's 1-flute case); E carbide's 600GPa. Across: 3EI/L³-equivalent (1/the tip
    compliance); along EA/L; about its axis GJ/L; its tip's turning EI/L (unloaded at a tip load: no term)."""
    d, shank, flutes = spec.d.value, spec.shank.value, spec.flute_l.value
    count = spec.flutes
    few = count < MMC_FLUTES
    soft_d = (FEW_SOFT if few else WHOLE_SOFT) * d
    area_i = lambda dd: math.pi * dd ** 4 / 64  # noqa: E731
    fluted = min(flutes, stickout)
    stepped = [(fluted, area_i(FLUTE_STIFF * d))] + ([(stickout - fluted, area_i(shank))] if stickout > fluted else [])
    whole = [(stickout, area_i(soft_d))]
    g = e / (2 * 1.22)  # ν 0.22, carbide (assumed, an axial and torsion term the tip load does not load)

    def ends(segs, dd):
        i = area_i(dd)
        k = 1 / _cantilever(e, segs)
        return (e * math.pi * dd * dd / 4 / stickout, k, k, g * 2 * i / stickout, e * i / stickout, e * i / stickout)

    stiff, soft = ends(stepped, FLUTE_STIFF * d), ends(whole, soft_d)
    centre = tuple(middle(a, b) for a, b in zip(stiff, soft))
    n = f"{count} flute{'' if count == 1 else 's'}"
    if few:
        rule = (f"Mitsubishi {FLUTE_STIFF:g}·D stepped, a 4-flute end mill's figure; its {n} whole at "
                f"{FEW_SOFT:g}·D, assumed: the feasibility study's 1-flute core")
    else:
        rule = f"Mitsubishi {WHOLE_SOFT:g} to {FLUTE_STIFF:g}·D, a 4-flute end mill's figure, its {n}"
    words = (f"carbide rod {stickout:.3g}mm out of its nut, stepped (flutes {fluted:.3g}mm at Ø{FLUTE_STIFF * d:.2f}"
             f"{f', shank {stickout - fluted:.3g}mm at Ø{shank:.2f}' if stickout > fluted else ''}) to whole at "
             f"Ø{soft_d:.2f} ({rule}; derived); test: a dial at the tip")
    # R2 fix B2 (fix-B-rereview m2): under 4 flutes the soft end rests on FEW_FLUTES' assumed 0.6·D: as weak as it
    kind = weakest("derived", FEW_FLUTES.kind) if few else "derived"
    return Band(stiff, centre, soft, kind, words, (MMC_STEPPED,) + ((FEW_FLUTES,) if few else ()))


def cutter_short(spec, stickout: float) -> str:
    """`cutter`'s band in a report's ranked line: its stickout, its soft end's diameter and the rule by flute count."""
    d, count = spec.d.value, spec.flutes
    if count < MMC_FLUTES:
        rule = f"Mitsubishi {FLUTE_STIFF:g}·D; {count} flute{'' if count == 1 else 's'}: {FEW_SOFT:g}·D, assumed"
        soft_d = FEW_SOFT * d
    else:
        rule, soft_d = f"Mitsubishi {WHOLE_SOFT:g} to {FLUTE_STIFF:g}·D", WHOLE_SOFT * d
    return f"carbide rod {stickout:.3g}mm out of its nut, stepped to whole at Ø{soft_d:.2f} ({rule})"


# fab gaps 2026-11-08: a ball's contact deflection, inner and outer race together, delta = c * Q^(2/3) / Dw^(1/3) (mm, Q
# the ball's load in N, Dw its diameter in mm): Palmgren's form, its constant the KBC bearing catalogue's (Eq. 10-1,
# Table 10-3: c = 207e-5 at a groove ratio of 0.52, Q in kgf), turned to N (x 9.80665^(-2/3))
BALL_C = 207e-5 * 9.80665 ** (-2 / 3)
BALL_SOURCE = Source("KBC bearing catalogue, 'Bearing Preload' (Eq. 10-1, Table 10-3); NASA RP-1105 (Hamrock and "
                     "Anderson 1983) section 8.2", "a ball's deflection c/sin(a)·(Q²/Da)^(1/3), c 207e-5 at a groove "
                     "ratio of 0.52 (Q in kgf, mm); the most loaded ball's load 5·Fr/Z ('the more conservative "
                     "value of 5')", "typical", url="https://promshop.info/cataloguespdf/kbc10.pdf",
                     note="rigid rings, no clearance: a bearing's play is apart from it; the constant turned to N "
                          "(derived), the radial form for a deep-groove bearing's 0 contact angle")
STEEL_E = 206000.0  # N/mm²: the shaft's (a bearing steel's, typical)


def ball_bearing_deflection(balls: int, ball_d: float, radial: float) -> float:
    """mm: a deep-groove ball bearing's radial approach under `radial` N (its most loaded ball 5·Fr/Z, `BALL_C`)."""
    if radial <= 0:
        return 0.0
    q = 5.0 * radial / balls
    return BALL_C * q ** (2 / 3) / ball_d ** (1 / 3)


def shaft_nose_deflection(front, rear, shaft_d: float, span: float, overhang: float, force: float,
                          chuck_d: float | None = None, chuck_l: float = 0.0, span_bends: bool = True) -> float:
    """mm at the nut under `force` N across the tool: the overhang's bending as a cantilever from the front bearing
    (the chuck's `chuck_l` at the nut on its own Ø, the shaft's rest: F·(c³/3EI_c + (a³ - c³)/3EI_s)), its turn at
    the front bearing from the span's bending (F·a²·L/3EI_s, the bearings simple supports) and each bearing's
    approach, levered to the nut ((a+L)/L at the front, a/L at the rear). `span_bends=False`: the span rigid (a
    rotor's core pressed on the shaft between its bearings)."""
    a, length = overhang, span
    i = math.pi * shaft_d ** 4 / 64
    c = chuck_l if chuck_d is not None else 0.0
    ic = math.pi * chuck_d ** 4 / 64 if chuck_d is not None else i
    bend = force * (c ** 3 / (3 * STEEL_E * ic) + (a ** 3 - c ** 3) / (3 * STEEL_E * i)
                    + (a * a * length / (3 * STEEL_E * i) if span_bends else 0.0))
    f_front, f_rear = force * (a + length) / length, force * a / length
    return (bend + ball_bearing_deflection(front.balls, front.ball_d, f_front) * (a + length) / length
            + ball_bearing_deflection(rear.balls, rear.ball_d, f_rear) * a / length)


def nose_from_shaft(shaft, force: float) -> Band:
    """A spindle's nose from its shaft and bearings (`parts.tool_data.SpindleShaft`), read at `force` N (the check's
    load: a ball's contact stiffens with load, so the secant there): the stiff end the stiffest corner of its
    overhang and span ranges with the span rigid (its rotor's core), the soft end the softest corner with the bare
    shaft bending between its bearings, the centre their middles on the bare shaft. The collet is not in it (no source rates
    one): `tip_ok` names it apart. Rigid along the tool and about it."""
    from aicad.parts.tool_data import BALL_BEARINGS

    front, rear = BALL_BEARINGS[shaft.front], BALL_BEARINGS[shaft.rear]
    force = max(force, 1e-6)

    def k(a, length, bends):
        kr = force / shaft_nose_deflection(front, rear, shaft.shaft_d, length, a, force, shaft.chuck_d,
                                           shaft.chuck_l, bends)
        return (math.inf, kr, kr, math.inf, math.inf, math.inf)

    # the span between the bearings carries the rotor's core, pressed on: rigid there at the stiff end, the bare
    # shaft at the soft end (no maker draws the core's grip), the bare shaft's at the centre too
    (alo, ahi), (llo, lhi) = shaft.overhang, shaft.span
    corners = [(a, length) for a in (alo, ahi) for length in (llo, lhi)]  # a longer span bends more but levers
    # its bearings less: neither end is a fixed corner
    stiff = max((k(a, length, False) for a, length in corners), key=lambda t: t[1])
    soft = min((k(a, length, True) for a, length in corners), key=lambda t: t[1])
    mid = k((alo + ahi) / 2, (llo + lhi) / 2, True)[1]
    kc = min(max(mid, soft[1]), stiff[1])
    centre = (math.inf, kc, kc, math.inf, math.inf, math.inf)
    pair = shaft.front if shaft.front == shaft.rear else f"{shaft.front} and {shaft.rear}"
    chuck = f", its last {shaft.chuck_l:g}mm a Ø{shaft.chuck_d:g} chuck" if shaft.chuck_d is not None else ""
    model = (f"its nose from its shaft: Ø{shaft.shaft_d:g}{chuck} on {'2 x ' if shaft.front == shaft.rear else ''}{pair}, "
             f"{llo:g} to {lhi:g}mm apart, {alo:g} to {ahi:g}mm to the nut, the span the bare shaft to "
             f"rigid (its rotor's core); {_n_um(soft[1])} to {_n_um(stiff[1])} at {force:.3g}N (balls by Palmgren's "
             f"contact, no play; the collet apart)")
    sources = tuple(x for x in (shaft.source, front.source, rear.source, BALL_SOURCE) if x is not None)
    return Band(stiff, centre, soft, "typical", model, sources)


def nose(stiffness: float | None) -> Band | None:
    """A spindle's nose, collet included, as a radial spring at its nut (rows: along the tool, then across): its
    stated `stiffness` (N/mm, `Spindle(..., stiffness=)`), rigid along and about; None when absent (the term is
    omitted, with its break-even)."""
    if stiffness is None:
        return None
    k = (math.inf, stiffness, stiffness, math.inf, math.inf, math.inf)
    return Band(k, k, k, "given", f"its nose {_n_um(stiffness)} (given, Spindle(..., stiffness=))", ())
