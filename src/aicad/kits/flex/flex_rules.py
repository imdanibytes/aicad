"""The flexure rules the flex kit's checks read (`aicad.kits.flex`, `aicad.kits.flex.kernel.flexures`), each on its source: a
leaf root's stress concentration, a notch hinge's (circular and elliptical) and its rotational compliance, printed
PETG's fatigue, Goodman's mean-stress line, Euler's buckling load, and
the printing rules a flexure needs (its thickness in whole perimeters, the gap that keeps two bodies apart on the
bed, its bending kept in the layers).

Pure Python: never imports OCP or `aicad.kernel`."""
import math

from aicad.cards._core import Source

PILKEY_SHOULDER = Source("Pilkey, Formulas for Stress, Strain, and Structural Matrices, 2nd ed. (2005), via "
                         "AMESweb's shoulder fillets in a stepped flat bar", "bending: Kt = C1 + C2(2h/D) + "
                         "C3(2h/D)² + C4(2h/D)³, C1..C4 in √(h/r) and h/r for 0.1 ≤ h/r ≤ 2 and 2 ≤ h/r ≤ "
                         "20",
                         "public", url="https://amesweb.info/stress-concentration-factor-calculator/"
                                       "shoulder-fillets-in-flat-bar.aspx",
                         note="assumed: a leaf meeting a body read as a step to D = 3d (h = d, the leaf's thickness), "
                              "where the fit has all but levelled off; a sharp root (no fillet) at h/r 20, the fit's "
                              "limit (a printed inside corner is about a nozzle's radius)")
KIM_HUANG = Source("Kim and Huang, S-N Curve Characterisation for Composite Materials and Prediction of Remaining "
                   "Fatigue Life Using Damage Function, J. Compos. Sci. 5(3), 76 (2021)", "3D-printed PETG, "
                   "tension-tension at R = 0.4, 5Hz: σmax 50MPa at 5,400 cycles to 20MPa at 186,000 (Appendix A); "
                   "σu 52MPa", "public", url="https://www.mdpi.com/2504-477X/5/3/76",
                   note="derived: each point turned to a fully reversed amplitude by Goodman's line (GOODMAN); the "
                        "specimens' print settings, not a flexure's perimeters, so a flexure's own life may differ")
GOODMAN = Source("Goodman's mean-stress line (Shigley's Mechanical Engineering Design, §6-12)",
                 "σa/Se + σm/Sut = 1: "
                 "an amplitude σa about a mean σm as damaging as a fully reversed σa/(1 − σm/Sut)", "typical",
                 note="assumed for a printed polymer: no mean-stress data for printed PETG beyond Kim and Huang's "
                      "R 0.4")
FATIGUE_SF = Source("aicad's flexure fatigue factor", "the S-N curve's stress over 2", "typical",
                    note="design choice: the curve is a mean of few specimens printed otherwise than a flexure")
EULER = Source("Euler's buckling load of a strut held square at both ends", "P = 4π²EI/L² (K = 0.5)", "typical",
               note="a leaf whose ends ride on bodies is held square at both ends while they stay put; a body that "
                    "turns under the load lets the leaf buckle sooner, toward π²EI/L² (K = 1): the solve itself "
                    "follows that branch")
BUCKLE_SF = Source("aicad's flexure buckling factor", "a leaf's compression under a half of its Euler load", "typical",
                   note="design choice: a thin printed strip is never straight, and buckling under compression gives "
                        "no warning")
PERIMETERS = Source("printing a flexure", "a leaf printed as whole perimeters (outlines) along its length, at least "
                    "two, and no infill: its thickness a whole number of extrusion widths", "typical",
                    note="slicer practice (PrusaSlicer's and Cura's line width about 1.125 x the nozzle): a leaf an "
                         "odd fraction of a line wide gets a gap fill or a thin infill across it, which cracks first")
LAYERS = Source("printing a flexure", "its bending kept in the layers: the leaf's depth along the print direction, so "
                "its perimeters run along it", "typical",
                note="the across-layer rule (aicad help fdm): a leaf bent across its layers peels them apart; one "
                     "lying flat is a stack of a few layers whose strength the S-N data does not cover")
BED_GAP = Source("printing a one-piece mechanism", "the bodies of a print-in-place mechanism at least 0.4mm apart, "
                 "more than a nozzle's line, or they fuse", "typical",
                 note="design choice: 0.4mm or the nozzle's width, the larger; makers' print-in-place guides give "
                      "0.3 to 0.5mm")

NOTCH_KT = Source("SNU OCW, Precision Mechanical Design, Week 12: Flexure Design (lecture notes)",
                  "a circular notch hinge in bending: σmax = Kt·6M/(bt²), Kt = 0.325 + (2.7t + 5.4R)/(t + 8R)",
                  "public", url="https://ocw.snu.ac.kr/sites/default/files/NOTE/Week12%20-%20Flexure%20Design.pdf",
                  note="read this session; the notes give it unattributed (it reads 1.0 as t/R → 0 and 3.0 for a sharp "
                       "notch); the flexure literature's other common form, (1 + t/2R)^(9/20), agrees within 2.5% "
                       "for t/R up to 1 (tests) but its source (attributed to Peterson via Lobontiu) could not be read")
NOTCH_RHO = Source("Chen, Wang and Liu, Generalized equations for estimating stress concentration factors of various "
                   "notch flexure hinges, J. Mech. Des. 136(3), 031009 (2014)", "a notch hinge's bending Kt fitted "
                   "to FEA with the ratio of the notch's radius of curvature at its neck to the neck's thickness as "
                   "the only variable, for circular, elliptic, parabolic, hyperbolic and corner-filleted hinges",
                   "public", url="https://scholar.xjtu.edu.cn/zh/publications/"
                                 "generalized-equations-for-estimating-stress-concentration-factors/",
                   note="its abstract read this session, not its fits; assumed from it: an elliptical notch's Kt is the "
                        "circular one's (NOTCH_KT) at the ellipse's radius of curvature at the neck, a²/b (a its "
                        "semi-axis along the hinge, b across it)")
PAROS_WEISBORD = Source("Paros and Weisbord, How to design flexure hinges, Machine Design 37, 151-156 (1965)",
                        "a circular notch hinge's rotational stiffness M/θ = 2Ebt^(5/2)/(9πR^(1/2)) for t ≪ R; the "
                        "exact Euler-Bernoulli compliance ∫12dx/(Ebt(x)³) over the notch in closed form", "public",
                        url="https://ocw.snu.ac.kr/sites/default/files/NOTE/Week12%20-%20Flexure%20Design.pdf",
                        note="the simplified form read in the SNU notes this session; the paper itself not read: the "
                             "exact form here, θ/M = 3/(2EbR²)·[...] in β = t/2R, is checked against the integral "
                             "it is (tests), not against the paper's printing of it")
NOTCH_BUCKLING = Source("aicad's varying leaf in buckling", "Euler's load of its thinnest section over its length",
                        "typical", note="assumed: conservative; a taper or notch thicker away from its thinnest is "
                                        "stiffer than this in its first mode")

FATIGUE_SAFETY = 2.0  # the S-N curve's stress over this (`FATIGUE_SF`)
BUCKLE_SAFETY = 2.0  # a leaf's compression under its Euler load over this (`BUCKLE_SF`)
MIN_PERIMETERS = 2  # a leaf at least two perimeters thick (`PERIMETERS`)
LINE_WIDTH = 1.125  # x the nozzle: a slicer's default extrusion width (`PERIMETERS`)
WIDTH_TOL = 0.15  # a leaf within 15% of a line of a whole number of lines prints as that many (assumed)
MIN_GAP = 0.4  # mm: two bodies of a one-piece print at least this apart, or the nozzle's width (`BED_GAP`)
STEP_RATIO = 3.0  # a leaf's root read as a step to D = 3d (`PILKEY_SHOULDER`)
SHARP_HR = 20.0  # a sharp root read at h/r 20, the fit's limit (`PILKEY_SHOULDER`)
ALONG_COS = math.cos(math.radians(15))  # a leaf's depth within 15deg of the print direction is in the layers

# Kim and Huang's Appendix A: (σmax MPa, log10 N) at R = 0.4 (the 0.5-cycle point extrapolated, left out), σu 52MPa
PETG_SN = ((50, 3.73), (49, 3.80), (48, 4.09), (47, 4.17), (46, 4.25), (44, 4.43), (43, 4.49), (40, 4.63), (38, 4.74),
           (35, 4.83), (33, 4.91), (30, 4.99), (25, 5.11), (23, 5.20), (20, 5.27))
PETG_SU = 52.0
SN_R = 0.4
# printed materials with fatigue data: name -> (the S-N points, σu, R, source)
FATIGUE = {"petg": (PETG_SN, PETG_SU, SN_R, KIM_HUANG)}


def kt_root(t: float, r: float) -> float:
    """A leaf root's bending stress concentration (`PILKEY_SHOULDER`): a leaf `t` thick (mm) meeting a body through
    fillets of radius `r` (0: sharp, read at h/r 20), as a step from D = 3t."""
    h = (STEP_RATIO - 1) * t / 2
    hr = SHARP_HR if r <= 0 else min(max(h / r, 0.1), SHARP_HR)
    q = math.sqrt(hr)
    if hr <= 2.0:
        c = (1.006 + 0.967 * q + 0.013 * hr, -0.270 - 2.372 * q + 0.708 * hr,
             0.662 + 1.157 * q - 0.908 * hr, -0.405 + 0.249 * q - 0.200 * hr)
    else:
        c = (1.058 + 1.002 * q - 0.038 * hr, -3.652 + 1.639 * q - 0.436 * hr,
             6.170 - 5.687 * q + 1.175 * hr, -2.558 + 3.046 * q - 0.701 * hr)
    x = 2 * h / (STEP_RATIO * t)
    return max(1.0, c[0] + c[1] * x + c[2] * x ** 2 + c[3] * x ** 3)


def kt_notch(t: float, rho: float) -> float:
    """A notch hinge's bending stress concentration at its neck (`NOTCH_KT`): its neck `t` thick (mm), the notch's
    radius of curvature there `rho` (mm: a circular notch's radius; an elliptical one's a²/b, `NOTCH_RHO`)."""
    return 0.325 + (2.7 * t + 5.4 * rho) / (t + 8 * rho)


def notch_rho(shape: str, along: float, across: float) -> float:
    """A notch's radius of curvature at its neck: a circle's radius, an ellipse's a²/b (`NOTCH_RHO`); `along` its
    semi-axis along the hinge, `across` its depth."""
    return along if shape == "circular" else along ** 2 / across


def notch_compliance(e: float, b: float, t: float, r: float) -> float:
    """A circular notch hinge's rotational compliance θ/M (rad/(N·mm); MPa, mm) under a moment, Euler-Bernoulli over
    the whole notch (`PAROS_WEISBORD`'s exact form): its neck `t`, radius `r`, depth `b`."""
    be = t / (2 * r)
    q = 2 * be + be ** 2
    return 3 / (2 * e * b * r ** 2) / q * ((3 + 4 * be + 2 * be ** 2) / ((1 + be) * q)
                                           + 6 * (1 + be) / q ** 1.5 * math.atan(math.sqrt((2 + be) / be)))


def notch_stiffness_thin(e: float, b: float, t: float, r: float) -> float:
    """Paros and Weisbord's simplified rotational stiffness M/θ = 2Ebt^(5/2)/(9π√R) (N·mm/rad), for t ≪ r."""
    return 2 * e * b * t ** 2.5 / (9 * math.pi * math.sqrt(r))


def peak_stress(fibres, kt) -> tuple:
    """`(stress MPa, where 0..1)`: a leaf state's peak surface stress from its nodes' `fibres` (each node's two
    surface stresses), each node's bending times its Kt: `kt` a number (its end nodes', a root's) or one per node."""
    best, at = 0.0, 0.0
    last = len(fibres) - 1
    kts = node_kts(kt, last + 1)
    for k, (left, right) in enumerate(fibres):
        axial, bend = (left + right) / 2, (right - left) / 2
        s = abs(axial) + abs(bend) * kts[k]
        if s > best:
            best, at = s, k / last
    return best, at


def node_kts(kt, nodes: int) -> tuple:
    """Each node's Kt: `kt` a number (the two end nodes', 1 between) or already one per node."""
    if isinstance(kt, (int, float)):
        return tuple(kt if k in (0, nodes - 1) else 1.0 for k in range(nodes))
    return tuple(kt)


def reversed_amplitude(amp: float, mean: float, su: float) -> float:
    """Goodman's fully reversed amplitude for `amp` about `mean` (MPa; a compressive mean counts as zero), under the
    strength `su`; infinite at or past it."""
    m = max(mean, 0.0)
    return math.inf if m >= su else amp / (1 - m / su)


def sn_curve(material: str) -> list | None:
    """`[(log10 N, fully reversed amplitude MPa), ...]`, longest life last, of a printed material with fatigue data,
    else None."""
    data = FATIGUE.get(material)
    if data is None:
        return None
    points, su, r, _ = data
    out = []
    for smax, logn in points:
        amp, mean = smax * (1 - r) / 2, smax * (1 + r) / 2
        out.append((logn, reversed_amplitude(amp, mean, su)))
    return sorted(out)


def fatigue_strength(material: str, cycles: float) -> tuple | None:
    """`(amplitude MPa, extrapolated)`: the fully reversed amplitude `material` survives for `cycles` on its S-N
    points (log-linear between them; past the longest life, on the line through the last three points in log-log,
    Basquin's form, and said to be extrapolated), not divided by the safety factor; None without data."""
    curve = sn_curve(material)
    if curve is None:
        return None
    x = math.log10(max(cycles, 1.0))
    if x <= curve[0][0]:
        return curve[0][1], False
    for (x0, s0), (x1, s1) in zip(curve, curve[1:]):
        if x0 <= x <= x1:
            return s0 + (s1 - s0) * (x - x0) / (x1 - x0), False
    tail = curve[-3:]
    xs = [p[0] for p in tail]
    ys = [math.log10(p[1]) for p in tail]
    xm, ym = sum(xs) / 3, sum(ys) / 3
    slope = sum((a - xm) * (b - ym) for a, b in zip(xs, ys)) / sum((a - xm) ** 2 for a in xs)
    return 10 ** (ys[-1] + slope * (x - xs[-1])), True


def lines(t: float, nozzle: float) -> float:
    """How many extrusion lines a leaf `t` thick is, at a nozzle's line width (`LINE_WIDTH`)."""
    return t / (LINE_WIDTH * nozzle)


def euler(e: float, i: float, length: float) -> float:
    """A leaf's buckling load held square at both ends (N; MPa, mm⁴, mm): 4π²EI/L² (`EULER`)."""
    return 4 * math.pi ** 2 * e * i / length ** 2
