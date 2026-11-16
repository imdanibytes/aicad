"""Hand physics the enclosure needs and aicad does not model: the regulator's heat in the box, the patch
antenna's resonance, beamwidth and gain, and thermal growth. Plain floats in SI units (metres, kelvin,
watts); every constant says whether it is a datasheet figure, a textbook formula or assumed.

Sources: Balanis, Antenna Theory, 3rd ed., ch. 14 (transmission-line model of a rectangular patch);
Hammerstad (fringing length); TI LM7805 / LM340 datasheet (theta_jc 5 K/W TO-220, Tj 125C operating max);
CIBSE Guide A / ASHRAE stack-ventilation orifice formula (Cd 0.6); typical PETG figures (k 0.2 W/mK,
CTE 68e-6/K, HDT about 70C at 0.45MPa); FR-4 in-plane CTE about 14e-6/K."""
from math import asin, cos, degrees, log10, pi, radians, sin, sqrt

C0 = 299_792_458.0  # m/s

# ---- the regulator, the box, the air (assumed unless marked) ----
P_REG = (12.0 - 5.0) * 0.4  # W: a linear regulator drops (Vin - Vout) at the load's current (given: 2.8W)
THETA_JC = 5.0  # K/W, LM7805 TO-220 junction to case (datasheet)
THETA_CS = 0.5  # K/W, tab to clip-on heatsink with grease (typical)
THETA_SA = 15.0  # K/W, a 25mm clip-on TO-220 heatsink in still air (assumed: typical 12 to 20 K/W)
TJ_MAX = 125.0  # C, operating junction maximum (datasheet)
H_OUT = 9.0  # W/m2K, outside: natural convection plus radiation on a shaded wall (typical 7 to 10)
H_IN = 6.0  # W/m2K, inside air to the walls (typical, still air plus radiation)
K_PETG = 0.2  # W/mK (typical)
ALPHA_PETG = 68e-6  # 1/K (typical)
ALPHA_FR4 = 14e-6  # 1/K in-plane (typical)
PETG_HDT = 70.0  # C at 0.45MPa (typical); PETG's glass transition is about 80C
CD = 0.6  # vent discharge coefficient (sharp-edged slot, typical)
RHO_AIR, CP_AIR, G = 1.13, 1007.0, 9.81


def box_air_rise(area_out, wall, vent_area=0.0, stack_h=0.0, t_amb=40.0, power=P_REG):
    """The inside air's rise over ambient, K: the heat leaves through the walls (inside film, PETG, outside
    film, in series over the exposed area) and, with vents, by the stack effect through a low and a high
    group of vent_area each (in series: A_eff = A / sqrt(2)), stack_h apart. Solved by bisection."""
    r_walls = 1 / (H_IN * area_out) + wall / (K_PETG * area_out) + 1 / (H_OUT * area_out)
    a_eff = vent_area / sqrt(2)

    def heat_out(dt):
        flow = CD * a_eff * sqrt(max(0.0, 2 * G * stack_h * dt / (t_amb + 273.15)))  # m3/s
        return dt / r_walls + RHO_AIR * CP_AIR * flow * dt

    lo, hi = 0.0, 300.0
    for _ in range(80):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if heat_out(mid) < power else (lo, mid)
    return (lo + hi) / 2


def junction(t_air, power=P_REG):
    """The regulator's junction, C, over the box's air through its case, the grease and the heatsink."""
    return t_air + power * (THETA_JC + THETA_CS + THETA_SA)


def heatsink(t_air, power=P_REG):
    """The heatsink's temperature, C."""
    return t_air + power * THETA_SA


# ---- the patch (Balanis 14.2, transmission-line model) ----
def patch_eps_eff(eps_r, h, w):
    return (eps_r + 1) / 2 + (eps_r - 1) / 2 * (1 + 12 * h / w) ** -0.5


def patch_dl(eps_eff, h, w):
    """Hammerstad's fringing extension of each radiating edge, m."""
    return 0.412 * h * (eps_eff + 0.3) * (w / h + 0.264) / ((eps_eff - 0.258) * (w / h + 0.8))


def patch_design(f0, eps_r, h):
    """The patch's width and resonant length for f0, m (Balanis 14-6 .. 14-7)."""
    w = C0 / (2 * f0) * sqrt(2 / (eps_r + 1))
    ee = patch_eps_eff(eps_r, h, w)
    length = C0 / (2 * f0 * sqrt(ee)) - 2 * patch_dl(ee, h, w)
    return w, length


def patch_freq(length, w, eps_r, h):
    """The resonance of a patch of these sizes, Hz (the model read the other way)."""
    ee = patch_eps_eff(eps_r, h, w)
    return C0 / (2 * (length + 2 * patch_dl(ee, h, w)) * sqrt(ee))


def patch_bandwidth(length, w, eps_r, h, f0):
    """The VSWR 2 fractional bandwidth (Jackson and Alexopoulos' thin-patch estimate)."""
    return 3.77 * (eps_r - 1) / eps_r ** 2 * (w / length) * (h * f0 / C0)


def _hpbw(pattern):
    """Twice the angle from broadside where the power pattern falls to half, deg."""
    th = 0.0
    while th < 90.0 and pattern(radians(th)) ** 2 > 0.5:
        th += 0.05
    return 2 * th


def patch_beamwidths(length, w, eps_r, h, f0):
    """E-plane and H-plane half-power beamwidths, deg (Balanis 14-43 cavity model over an infinite ground)."""
    k = 2 * pi * f0 / C0
    ee = patch_eps_eff(eps_r, h, w)
    leff = length + 2 * patch_dl(ee, h, w)
    e_plane = _hpbw(lambda t: cos(k * leff / 2 * sin(t)))

    def h_pat(t):
        x = k * w / 2 * sin(t)
        return cos(t) * (sin(x) / x if x else 1.0)

    return e_plane, _hpbw(h_pat)


def patch_directivity(length, w, eps_r, h, f0, steps=180):
    """The two-slot model's directivity over the half space above an infinite ground (Balanis 14.2.2):
    two slots W long, Leff apart; E_theta ~ cos(phi), E_phi ~ -cos(theta) sin(phi) for each; integrated
    numerically over the hemisphere. Returns the directivity as a ratio."""
    k = 2 * pi * f0 / C0
    ee = patch_eps_eff(eps_r, h, w)
    leff = length + 2 * patch_dl(ee, h, w)

    def u(t, p):
        a = k * w / 2 * sin(t) * sin(p)
        af = (sin(a) / a if abs(a) > 1e-9 else 1.0) * cos(k * leff / 2 * sin(t) * cos(p))
        return af ** 2 * (cos(p) ** 2 + cos(t) ** 2 * sin(p) ** 2)

    dt, dp = (pi / 2) / steps, (2 * pi) / (2 * steps)
    total = sum(u((i + 0.5) * dt, (j + 0.5) * dp) * sin((i + 0.5) * dt) * dt * dp
                for i in range(steps) for j in range(2 * steps))
    return 4 * pi * u(0.0, 0.0) / total


def patch_gain_dbi(directivity, efficiency):
    """The realised gain, dBi: the directivity times the radiation efficiency."""
    return 10 * log10(directivity * efficiency)


EPS_R = 4.4  # FR-4 (given)
TAN_D = 0.02  # FR-4 (typical)
EFFICIENCY = 0.55  # radiation efficiency of a 1.6mm FR-4 patch at 2.45GHz (assumed: 50 to 65% typical, its loss tangent)
TC_EPS = 100e-6  # 1/K, FR-4's dielectric constant drift (assumed: 50 to 200 ppm/K published)
RADOME_SHIFT = -0.004  # fractional: a 3mm PETG lid 12mm (0.1 lambda) over the patch (assumed: under 0.5% at that gap)


def patch_drift(dt, w, h):
    """The fractional resonance shift for a dt K rise: the patch grows with the board (FR-4's in-plane CTE)
    and the substrate's eps_r rises (TC_EPS), which reaches eps_eff by d(eps_eff)/d(eps_r) * eps_r / eps_eff."""
    ee = patch_eps_eff(EPS_R, h, w)
    d_ee = 0.5 + 0.5 * (1 + 12 * h / w) ** -0.5  # d(eps_eff)/d(eps_r)
    return -(ALPHA_FR4 + 0.5 * TC_EPS * d_ee * EPS_R / ee) * dt


__all__ = [n for n in dir() if not n.startswith("_") and n not in ("asin", "cos", "degrees", "log10", "pi",
                                                                      "radians", "sin", "sqrt")]
