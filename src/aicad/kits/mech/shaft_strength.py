"""A shaft's strength at its notches (DIN 743) and its stiffness as a stepped beam (the helical reducer's finding 4,
plan rev 2 item 6). Pure Python: the numbers behind `mech.ShaftLoads`'s strength, deflection, slope and twist checks.

A shaft is `steps`, `[(z0, z1, d)]` along its own z (mm), solid and round; its loads are point forces at points
`(x, y, z)` (a gear's mesh force at its pitch radius, a bearing's reaction on the axis), a torque where its coupling
is. Along it: the bending moment (the forces to the left of a section, about it), the torque and the axial force.

**Strength, DIN 743 (2012).** At each notch (a shoulder between two steps, a keyseat, a groove) the nominal
stresses in the smaller section: bending fully reversed (the shaft turns under a still load), torsion steady (or
fully reversed for a reversing drive), the axial force steady. The notch's fatigue limits are the material's
(sigma_bW = 0.5 R_m(d), tau_tW = 0.3 R_m(d), R_m(d) = K1(d_eff) R_m,N) over the total influence factor K = (beta /
K2(d) + 1/K_F - 1) / K_V (K_V 1: no surface treatment), beta the notch factor (a shoulder's and a groove's from
alpha over the support number n of the stress gradient; a keyseat's from DIN 743-2's own formula, at 40mm and moved
to d by K3), K2 the geometric size factor, K_F the roughness factor; the amplitude it bears with its mean stress
held in proportion (DIN 743-1's case 2, the mean-stress sensitivity psi), capped where the line to yield
(sigma_FK, the static proof's) falls lower; a compressive axial mean by §4.3's H rule, read no better than none; the safety S = 1 / sqrt((sigma_a / sigma_ADK)^2 + (tau_a /
tau_ADK)^2). The static safety against yield: the peak loads against K1 K2F gamma_F R_e,N
(K2F 1.2 in bending and torsion of a solid shaft, gamma_F by the notch). Both against DIN 743-1's S_min 1.2.

**Stiffness.** The shaft as a beam on two pins (its bearings): curvature M / EI integrated exactly over each step
(M is linear between loads, EI constant along a step), the line through the bearings taken off; the slope at each
bearing, the deflection and slope at each gear. The twist: T / GJ integrated between the torque's points."""
import math
from dataclasses import dataclass, field

from aicad.cards._core import Source
from aicad.kits.mech.spec import GearError

_FROM_MEMORY = ("from memory of the standard: the cloud network blocks DIN's and Beuth's sites and no open source "
                "printing the formulas was found (2026-10-28); read it against DIN 743-1/-2:2012 before trusting a "
                "margin under 1.5")
_DIN_743_1_READ = ("read 2026-12-18 in DIN 743-1:2012 §4.3 itself (eq. 5-24): sigma_WK, K, both cases and their switch "
                   "conditions, the H rule for a compressive mean, psi, sigma_mv and tau_mv")
_MESYS = ("read 2026-12-18 in MESYS's 'Shaft Analysis - Calculation Basis: DIN 743' (2014), a vendor's summary of the "
          "standard")

DIN_743_1 = Source("DIN 743-1:2012 Calculation of load capacity of shafts and axles, general", "the safety S = 1 / "
                   "sqrt((sigma_zda/sigma_zdADK + sigma_ba/sigma_bADK)^2 + (tau_ta/tau_tADK)^2), case 2 (the mean "
                   "stress in proportion to the amplitude, sigma_ADK = sigma_WK / (1 + psi_K sigma_mv/sigma_a), "
                   "psi_K = sigma_WK / (2 K1 R_m,N - sigma_WK), or sigma_FK / (1 + sigma_mv/sigma_a) where that is "
                   "lower: the amplitude limit capped by yield), the static "
                   "proof against K1 K2F gamma_F R_e,N (K2F 1.2 for bending and torsion of a solid shaft; gamma_F "
                   "1.0, 1.05, 1.1, 1.15 for a circumferential notch of beta_sigma up to 1.5, 2, 3 and over; 1.0 in "
                   "torsion and at a keyseat), S_min 1.2", "standard",
                   note=_DIN_743_1_READ + ". aicad takes case 2 (every load scales with K_A, so mean over amplitude "
                        "holds; §4.3 takes case 2 in case of doubt when sigma_zdm + sigma_bm >= 0): eq. 15-17 up to "
                        "the switch sigma_mv/sigma_a <= (sigma_FK - sigma_WK) / (sigma_WK - sigma_FK psi), eq. 18-19 "
                        "past it. Case 1 (eq. 10-14) is not offered. A sigma_mv under 0 is read as 0, not by Table A.1 "
                        "(sigma_mvgrenzF1, F2), which is unread. sigma_FK (eq. 31-32) and the static proof " +
                        _MESYS)
DIN_743_2 = Source("DIN 743-2:2012 Theoretical stress concentration factors and fatigue notch factors", "a "
                   "shoulder's alpha_sigma,b = 1 + 1/sqrt(0.62 r/t + 11.6 r/d (1 + 2r/d)^2 + 0.2 (r/t)^3 d/D), "
                   "alpha_sigma,zd = 1 + 1/sqrt(0.62 r/t + 7 r/d (1 + 2r/d)^2), alpha_tau = 1 + 1/sqrt(3.4 r/t + "
                   "38 r/d (1 + 2r/d)^2 + (r/t)^2 d/D); a groove's 0.2, 5.5 and 0.22, 2.74 and 0.7, 20.6; beta = "
                   "alpha / n, n = 1 + sqrt(G' mm) 10^-(0.33 + R_e(d)/712MPa), G' = 2.3/r (1 + phi) (a groove's "
                   "2/r (1 + phi)) in bending and tension, 1.15/r (a groove's 1/r) in torsion, phi = 1/(4 sqrt(t/r) + "
                   "2); a keyseat's beta_sigma = 3.0 (R_m(d)/1000MPa)^0.38 at d_BK 40mm, beta_tau = 0.56 beta_sigma "
                   "+ 0.1, moved to d by K3 = 1 - 0.2 lg(beta) lg(d/7.5mm)/lg 20; K2 = 1 - 0.2 lg(d/7.5mm)/lg 20 "
                   "(7.5 to 150mm); K_F,sigma = 1 - 0.22 lg(Rz/um) (lg(R_m(d)/20MPa) - 1), K_F,tau = 0.575 "
                   "K_F,sigma + 0.425", "standard",
                   note=_MESYS + ": K2, K3 and K_F match; the notches' alpha, G' and n and the keyseat's beta are not "
                        "in it, still " + _FROM_MEMORY)
DIN_743_3 = Source("DIN 743-3:2012 Strength of materials", "the fatigue limits of the polished 7.5mm specimen, "
                   "sigma_bW 0.5 R_m, sigma_zdW 0.4 R_m, tau_tW 0.3 R_m; the technological size factor of a quenched "
                   "and tempered steel K1 = 1 - 0.26 lg(d_eff/16mm) on R_m and 1 - 0.34 lg(d_eff/16mm) on R_e (16 to "
                   "300mm; 1 under 16mm)", "standard", note=_MESYS + ": the fatigue limits and both K1 laws match")
EN_10083 = Source("EN 10083-2/-3:2006 Steels for quenching and tempering", "R_m and R_e of the +QT condition at "
                  "d 16mm or less (DIN 743's reference size d_B): 42CrMo4 1100 and 900MPa, 34CrNiMo6 1200 and "
                  "1000, C45 700 and 490", "standard", note="the tables' minimums, from memory; no open copy read")
SHAFT_ELASTIC = Source("Steel's elastic constants for shafts", "E 210000MPa, G = E / (2 (1 + 0.3)) 80800MPa",
                       "typical", note="the usual handbook figures (Roloff/Matek, Shigley); the gear rating's ISO "
                       "6336 Z_E keeps its 206000")
SLOPE_LIMIT = Source("Shaft slope at a deep-groove ball bearing", "0.001rad (3.4 arcmin)", "typical",
                     note="Shigley (9th ed.) Table 7-2's range for a deep-groove ball bearing, 0.001 to 0.003rad, "
                          "its lower end; SKF puts a deep-groove bearing's tolerable misalignment at 2 to 10 "
                          "arcmin by its clearance and load. From memory, unread")
GEAR_DEFLECTION = Source("Shaft deflection at a gear", "0.01 m_n (Shigley's 0.01in / P, P the diametral pitch)",
                         "typical", note="Shigley (9th ed.) Table 7-2, from memory, unread; its uncrowned spur gears' "
                         "slope under 0.0005rad is given in the note, against ISO 6336's K_Hbeta (the reducer's 1.3)")
TWIST_LIMIT = Source("Torsional stiffness of a machine shaft", "0.25deg per metre", "typical",
                     note="the usual limit for transmission shafts (Roloff/Matek's 0.25 to 0.5deg/m), from memory; an "
                          "information unless a design asks it (twist_per_m=)")
TOOL_NOSE = Source("A turned shoulder's fillet radius", "0.4mm: a turning insert's nose radius", "typical",
                   note="the model's shoulders are sharp corners; a shaft is turned with a nose radius of 0.2 to "
                        "1.2mm (ISO 1832's nose radii), 0.4 the common finishing insert. Give fillet= the drawn one")
ROUGHNESS = Source("A turned shaft's surface", "Rz 6.3um (fine turned; a ground bearing seat Rz 2.5 to 4)",
                   "typical", note="DIN 743-2's K_F reads Rz; the usual finish of a turned shaft (DIN 4766-1's "
                   "ranges), from memory")
MIN_SAFETY = 1.2  # DIN 743-1's S_min, fatigue and static


@dataclass(frozen=True)
class ShaftSteel:
    """A shaft steel for DIN 743: `tensile` R_m,N and `yield_strength` R_e,N at DIN 743's reference size (16mm),
    `treatment` ("qt", quenched and tempered: K1's law), the elastic modulus, and its source."""

    name: str
    tensile: float  # MPa
    yield_strength: float  # MPa
    treatment: str = "qt"
    youngs: float = 210000.0  # MPa
    poisson: float = 0.3
    source: Source = field(default=EN_10083, compare=False)

    @property
    def shear(self) -> float:
        return self.youngs / (2 * (1 + self.poisson))


SHAFT_STEELS = {
    "42CrMo4": ShaftSteel("42CrMo4", 1100.0, 900.0),
    "34CrNiMo6": ShaftSteel("34CrNiMo6", 1200.0, 1000.0),
    "C45": ShaftSteel("C45", 700.0, 490.0),
}


# --- DIN 743's factors ---------------------------------------------------------------------------------------------

def k1(d_eff: float) -> tuple[float, float]:
    """(on R_m, on R_e): a quenched and tempered steel's technological size factor for a bar of `d_eff` mm."""
    if d_eff <= 16:
        return 1.0, 1.0
    if d_eff <= 300:
        x = math.log10(d_eff / 16)
        return 1 - 0.26 * x, 1 - 0.34 * x
    return 0.67, 0.57


def k2(d: float) -> float:
    """The geometric size factor in bending and torsion for a section of `d` mm (1 in tension)."""
    if d < 7.5:
        return 1.0
    if d >= 150:
        return 0.8
    return 1 - 0.2 * math.log10(d / 7.5) / math.log10(20)


def roughness(rz: float, rm_d: float) -> tuple[float, float]:
    """(K_F,sigma, K_F,tau) for a surface of Rz `rz` um on a steel of R_m(d) `rm_d` MPa."""
    kf = 1 - 0.22 * math.log10(max(rz, 1.0)) * (math.log10(rm_d / 20) - 1)
    return kf, 0.575 * kf + 0.425


def support(g: float, re_d: float) -> float:
    """The support number n for a stress gradient `g` (1/mm) on a steel of R_e(d) `re_d` MPa."""
    return 1 + math.sqrt(g) * 10 ** -(0.33 + re_d / 712)


def _phi(t: float, r: float, d: float) -> float:
    return 1 / (4 * math.sqrt(t / r) + 2) if t / d <= 0.25 else 0.0


def circumferential_betas(kind: str, d: float, big: float, r: float, re_d: float) -> tuple[float, float, float]:
    """(beta tension, beta bending, beta torsion) at a shoulder (`kind` "shoulder": d to `big` D) or a groove
    ("groove": d its root, `big` the shaft's D), its fillet or root radius `r` (mm)."""
    t = (big - d) / 2
    q = r / d
    if kind == "shoulder":
        az = 1 + 1 / math.sqrt(0.62 * r / t + 7 * q * (1 + 2 * q) ** 2)
        ab = 1 + 1 / math.sqrt(0.62 * r / t + 11.6 * q * (1 + 2 * q) ** 2 + 0.2 * (r / t) ** 3 * d / big)
        at = 1 + 1 / math.sqrt(3.4 * r / t + 38 * q * (1 + 2 * q) ** 2 + (r / t) ** 2 * d / big)
        gz = gb = 2.3 / r * (1 + _phi(t, r, d))
        gt = 1.15 / r
    else:
        az = 1 + 1 / math.sqrt(0.22 * r / t + 2.74 * q * (1 + 2 * q) ** 2)
        ab = 1 + 1 / math.sqrt(0.2 * r / t + 5.5 * q * (1 + 2 * q) ** 2)
        at = 1 + 1 / math.sqrt(0.7 * r / t + 20.6 * q * (1 + 2 * q) ** 2)
        gz = gb = 2 / r * (1 + _phi(t, r, d))
        gt = 1 / r
    return az / support(gz, re_d), ab / support(gb, re_d), at / support(gt, re_d)


def keyseat_betas(d: float, rm_d: float) -> tuple[float, float, float]:
    """(beta tension, beta bending, beta torsion) at a keyseat in a shaft of `d` mm, R_m(d) `rm_d`."""
    b40 = 3.0 * (rm_d / 1000) ** 0.38
    t40 = 0.56 * b40 + 0.1

    def k3(beta: float, dd: float) -> float:
        return 1 - 0.2 * math.log10(beta) * math.log10(max(dd, 7.5) / 7.5) / math.log10(20)

    bs, bt = b40 * k3(b40, 40) / k3(b40, d), t40 * k3(t40, 40) / k3(t40, d)
    return bs, bs, bt


def gamma_f(kind: str, beta_b: float) -> float:
    """DIN 743-1's static increase factor gamma_F in bending and tension (1 in torsion)."""
    if kind == "keyseat" or beta_b <= 1.5:
        return 1.0
    return 1.05 if beta_b <= 2 else 1.1 if beta_b <= 3 else 1.15


def mean_stresses(s_m: float, t_m: float) -> tuple[float, float]:
    """(sigma_mv, tau_mv), DIN 743-1 eq. 23-24, for a direct mean `s_m` (sigma_zdm + sigma_bm, MPa, + in tension)
    and a torsional mean `t_m`. A compressive direct mean takes §4.3's H = s_m^3/|s_m| + 3 t_m^2, sigma_mv =
    sign(H) sqrt|H|. A sigma_mv under 0 (compression outweighing the torsion) is read as 0, and tau_mv 0 with it:
    the standard sends that range to its Table A.1 limits (sigma_mvgrenzF1, F2), not modelled; a compressive mean
    only raises the endurable amplitude, so 0 is on the safe side."""
    if s_m >= 0:
        mv = math.sqrt(s_m ** 2 + 3 * t_m ** 2)
    else:
        h = s_m ** 3 / abs(s_m) + 3 * t_m ** 2
        mv = math.copysign(math.sqrt(abs(h)), h)
    if mv < 0:
        return 0.0, 0.0
    return mv, mv / math.sqrt(3)


@dataclass(frozen=True)
class NotchResult:
    """One notch's reading: `kind`, `z` (mm along the shaft), `d` (its section), `label` (what it is), the
    nominal stresses at the fatigue loads (bending amplitude, torsion mean and amplitude, the axial mean, MPa),
    `betas` (tension, bending, torsion), and the `fatigue` and `static` safeties (inf where unloaded)."""

    kind: str
    z: float
    d: float
    label: str
    bending: float
    torsion: tuple[float, float]
    axial: float
    betas: tuple[float, float, float]
    fatigue: float
    static: float


def notch_safety(kind: str, z: float, d: float, label: str, betas, steel: ShaftSteel, d_eff: float, rz: float,
                 bending: float, torque: float, axial: float, *, application: float, peak: float,
                 reversing: bool) -> NotchResult:
    """DIN 743's fatigue and static safety at one notch of section `d` (mm) under the nominal `bending` moment and
    `torque` (N·mm) and `axial` force (N, + in tension): fatigue at `application` times them, static at `peak` times
    them. The fatigue is DIN 743-1's case 2 (every load scales with the duty, so the ratio of mean to amplitude
    holds), eq. 15-19."""
    k1m, k1e = k1(d_eff)
    rm_d, re_d = k1m * steel.tensile, k1e * steel.yield_strength
    wb, wt, area = math.pi * d ** 3 / 32, math.pi * d ** 3 / 16, math.pi * d * d / 4
    _, beta_b, beta_t = betas
    kfs, kft = roughness(rz, rm_d)
    k_s = beta_b / k2(d) + 1 / kfs - 1
    k_t = beta_t / k2(d) + 1 / kft - 1
    s_wk, t_wk = 0.5 * rm_d / k_s, 0.3 * rm_d / k_t
    psi_s, psi_t = s_wk / (2 * rm_d - s_wk), t_wk / (2 * rm_d - t_wk)
    # the component yield points sigma_FK = K1(d_eff) K2F gamma_F R_e: the static proof's, and the fatigue's cap
    gf = gamma_f(kind, beta_b)
    s_fk, z_fk, t_fk = 1.2 * gf * re_d, gf * re_d, 1.2 * re_d / math.sqrt(3)
    sb_a = application * abs(bending) / wb
    tau = application * abs(torque) / wt
    t_a, t_m = (tau, 0.0) if reversing else (0.0, tau)
    s_m = application * axial / area  # sigma_zdm (the bending mean is 0: the shaft turns under a still load)
    mean, t_mv = mean_stresses(s_m, t_m)
    # case 2: sigma_a / sigma_ADK, sigma_ADK = sigma_WK / (1 + psi sigma_mv / sigma_a) (eq. 15-17), or past the
    # switch the line to yield, sigma_FK / (1 + sigma_mv / sigma_a) (eq. 18-19): the larger term (the smaller
    # sigma_ADK) is the one the switch picks
    term_s = max(sb_a / s_wk + psi_s * mean / s_wk, (sb_a + mean) / s_fk) if sb_a > 0 else 0.0
    term_t = max(t_a / t_wk + psi_t * t_mv / t_wk, (t_a + t_mv) / t_fk) if t_a > 0 else 0.0
    fatigue = 1 / math.hypot(term_s, term_t) if term_s or term_t else math.inf
    sb_max, t_max, sz_max = peak * abs(bending) / wb, peak * abs(torque) / wt, peak * abs(axial) / area
    static_term = math.hypot(sz_max / z_fk + sb_max / s_fk, t_max / t_fk)
    static = 1 / static_term if static_term else math.inf
    return NotchResult(kind, z, d, label, sb_a, (t_m, t_a), s_m, tuple(betas), fatigue, static)


# --- the beam ------------------------------------------------------------------------------------------------------

def section_at(steps, z: float) -> float | None:
    """The diameter of `steps` at `z` (mm), the larger where two meet; None off the shaft."""
    got = [d for z0, z1, d in steps if z0 - 1e-9 <= z <= z1 + 1e-9]
    return max(got) if got else None


class ShaftBeam:
    """A stepped shaft on two pins under point forces: `steps` [(z0, z1, d)], `forces` [((fx, fy, fz), (px, py,
    pz))] (N, mm; the bearings' reactions among them), `torques` [(z, T)] (N·mm, a coupling's), the pins at `pins`
    (z, z), `youngs` and `shear` (MPa). `at(z)` the moment (Mx, My), torque and axial force just right of z;
    `deflection()` each point's (w, slope) in the plane pair, the bearings' line taken off."""

    def __init__(self, steps, forces, torques, pins, youngs: float, shear: float):
        self.steps, self.forces, self.torques = sorted(steps), list(forces), list(torques)
        self.pins, self.youngs, self.shear = pins, youngs, shear
        zs = {z for z0, z1, _ in self.steps for z in (z0, z1)} | {p[2] for _, p in self.forces}
        zs |= {z for z, _ in self.torques} | set(pins)
        self.points = sorted(zs)

    def at(self, z: float, left: bool = False) -> tuple[float, float, float, float]:
        """(Mx, My, T, N) just right of `z` (just left with `left`): the forces and torques on the -z side,
        about the section."""
        mx = my = t = n = 0.0
        for (fx, fy, fz), (px, py, pz) in self.forces:
            if pz < z - 1e-9 or (not left and pz <= z + 1e-9):
                dz = pz - z
                mx += py * fz - dz * fy
                my += dz * fx - px * fz
                t += px * fy - py * fx
                n += fz
        for zt, tt in self.torques:
            if zt < z - 1e-9 or (not left and zt <= z + 1e-9):
                t += tt
        return mx, my, t, n

    def total_torque(self) -> float:
        return self.at(self.points[-1] + 1.0)[2]

    def torque(self, z: float, left: bool = False) -> float:
        """The torque carried at z: from the -z side, or, when the torques do not balance (a mesh's loss with no
        coupling to take it), the larger of the two sides."""
        t = self.at(z, left)[2]
        rest = self.total_torque()
        if abs(rest) < 1e-9 * max(1.0, abs(t)):
            return abs(t)
        return max(abs(t), abs(rest - t))

    def deflection(self) -> dict:
        """{z: ((wx, wy), (sx, sy))} at every point, mm and rad, zero at both pins."""
        out_w = {self.points[0]: (0.0, 0.0)}
        out_s = {self.points[0]: (0.0, 0.0)}
        w, s = [0.0, 0.0], [0.0, 0.0]
        for a, b in zip(self.points, self.points[1:]):
            h = b - a
            d = section_at(self.steps, (a + b) / 2)
            if d is None:
                raise GearError(f"a shaft has no section between z {a:g} and {b:g}mm: give its steps there")
            ei = self.youngs * math.pi * d ** 4 / 64
            mx0, my0, _, _ = self.at(a)
            mx1, my1, _, _ = self.at(b, left=True)
            for k, (c0, c1) in enumerate(((-my0 / ei, -my1 / ei), (mx0 / ei, mx1 / ei))):
                w[k] += s[k] * h + h * h * (2 * c0 + c1) / 6
                s[k] += h * (c0 + c1) / 2
            out_w[b], out_s[b] = tuple(w), tuple(s)
        za, zb = self.pins
        fix = []
        for k in range(2):
            c1 = -(out_w[zb][k] - out_w[za][k]) / (zb - za)
            fix.append((-out_w[za][k] - c1 * za, c1))
        return {z: (tuple(out_w[z][k] + fix[k][0] + fix[k][1] * z for k in range(2)),
                    tuple(out_s[z][k] + fix[k][1] for k in range(2))) for z in self.points}

    def twist(self, z0: float, z1: float) -> float:
        """The twist (rad) between z0 and z1: the torque over GJ integrated along the steps."""
        lo, hi = min(z0, z1), max(z0, z1)
        total = 0.0
        for a, b in zip(self.points, self.points[1:]):
            a, b = max(a, lo), min(b, hi)
            if b <= a:
                continue
            d = section_at(self.steps, (a + b) / 2)
            total += self.torque((a + b) / 2) * (b - a) / (self.shear * math.pi * d ** 4 / 32)
        return total
