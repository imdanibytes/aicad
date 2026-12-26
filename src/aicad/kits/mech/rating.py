"""Gear strength, shaft loads, bearing life and keys (the helical reducer, 2026-10-27): what a gear pair carries, not
only whether it meshes. Pure Python: analytic, from the specs and the duty, never imports OCP or `aicad.kernel`.

`Rating(mesh, torque=, speed=, width=)` rates a gear pair, external or a spur gear in a ring, to ISO 6336 (method B's tooth form and stress
factors, the load factors simplified and each one recorded with where it came from): the forces at the mesh, the
contact stress against pitting and each gear's root stress against bending, as safety factors against the minimums.
It passes on the torque and speed at b, so a second stage rates from the first:

    R1 = mech.Rating(STAGE1, torque=4.97 * N * m, speed=1440 * rpm, width=16 * mm)
    R2 = mech.Rating(STAGE2, torque=R1.torque_b, speed=R1.speed_b, width=22 * mm)
    yield from R1.checks()

`Shaft(...)` is one shaft's statics: the mesh forces of the gears on it (each a `Rating`'s a or b, where it sits along
the shaft and toward which side its mate is), two bearings, and their reactions; `checks()` holds each bearing's
L10 life (ISO 281's basic rating life, deep-groove ball bearings' X and Y) and its static safety (ISO 76) and the
thrust left on the shaft; with its steps, DIN 743's strength at its notches and its stiffness
(`aicad.kits.mech.shaft_strength`). `Shaft.of(assembly, shaft, train=, ratings=, bearings=)` reads all of it from
the model (`aicad.kits.mech.shaft_model`). `parallel_key(d)` is DIN 6885-1's parallel key for a shaft, and
`key_checks` its bearing
pressure.

Every figure that is not computed is a `Source`, kind "standard" or "typical", noting where it is from. The tables
were first transcribed from memory; on 2026-10-27 they were read against the sources that are open (ISO 6336-5's
Table 1 in the published sample of its 2003 edition, NSK's printing of ISO 281's X and Y, Ganter's and fasten.it's
DIN 6885-1 tables, the standards' tables of contents) and each Source names what was read. A figure no open source
gives still says it is unread, as aicad's rule for unread values asks."""
import math
from dataclasses import dataclass, field

from aicad.cards import Source
from aicad.core.datums import Datum
from aicad.core.features import Extrude
from aicad.core.part import Part
from aicad.core.sketch import Sketch
from aicad.core.sources import Factor
from aicad.core.units import Length, N, Quantity, is_number, m, mm, require, s, um, value_text
from aicad.errors import caller_source
from aicad.kits.mech.gear_loss import NASA_TP_1622, MeshLoss
from aicad.kits.mech.mesh import Mesh
from aicad.kits.mech.shaft_strength import (MIN_SAFETY as DIN_743_MIN, SHAFT_STEELS, ShaftBeam, NotchResult, ShaftSteel,
                                             circumferential_betas, k1, keyseat_betas, notch_safety, section_at)
from aicad.checks import check_of
from aicad.kits.mech.planet_stage import PlanetStage
from aicad.kits.mech.spec import GearError, GearSpec, inv
from aicad.kits.mech.tooth import ring_root_section

__all__ = ["GEAR_MATERIALS", "GearMaterial", "PARALLEL_KEYS", "ParallelKey", "PlanetaryRating", "Rating", "SHAFT_STEELS", "ShaftLoads",
           "ShaftSteel", "key_checks", "parallel_key"]

_UNREAD = "transcribed from memory of the standard; no open source gives it (checked 2026-10-27 and 2026-10-28)"
_UR_M56 = "https://raw.githubusercontent.com/kimghw/ontology_iacs/master/UR/UR_M_md/UR-M56-Rev.4-Corr.3-Sep-2025-CLN.md"
_M56_READ = ("read 2026-10-28 in IACS UR M56 Rev.4 (a classification rule built on ISO 6336's 2006 methods), IRClass's "
             "2017 marine-gear guidance and python-gearbox's ISO 6336 notes; the standard itself was not open")
_JTEKT = "https://www.jtekt.co.jp/products/bearing/en/support/bearing-knowledge/"
_ITEH_6336_5 = "https://cdn.standards.iteh.ai/samples/32503/46280fdc3865424a8d57a61d036bf354/ISO-6336-5-2003.pdf"

ISO_6336_2 = Source("ISO 6336-2:2006 Calculation of load capacity of spur and helical gears, surface durability",
                    "Z_H, Z_E, Z_epsilon, Z_beta = 1/sqrt(cos beta), the single pair tooth contact factors Z_B "
                    "(pinion) and Z_D (wheel) from M_1 and M_2, and each gear's contact stress sigma_H against its "
                    "own sigma_Hlim", "standard",
                    url=_UR_M56,
                    note=_M56_READ + ": sigma_H0, Z_H, Z_E and Z_epsilon match term by term; Z_beta was sqrt(cos "
                         "beta), DIN 3990's, which read sigma_H 3.5% low at 15deg (ISO 6336-2:2019 changes Z_beta "
                         "again, unread). Z_B and Z_D read 2026-12-18 in UR M56.2.3 (Z_B = Z_D = 1 was taken until "
                         "then, which read a small spur pinion's sigma_H low)")
ISO_6336_3 = Source("ISO 6336-3:2006 Calculation of load capacity of spur and helical gears, tooth bending strength",
                    "method B: Y_F and Y_S at the outer point of single tooth contact, Y_beta, Y_ST = 2", "standard",
                    url=_UR_M56,
                    note="Y_ST = 2.0 read in ISO 6336-5:2003 5.3.2 (sigma_FE = sigma_Flim Y_ST, the reference test "
                         "gear); method B's Y_F, Y_S and Y_beta " + _M56_READ + ": they match the 2006 forms (the "
                         "2019 edition adds f_eps to Y_F and divides Y_beta by cos^3 beta)")
ISO_6336_1 = Source("ISO 6336-1:2006 Basic principles and influence factors, and ISO 6336-6:2006 Annex B",
                    "K_A (ISO 6336-6's Annex B guide values, as DIN 3990's: a uniform driver, an electric motor, "
                    "driving a machine with moderate shocks, 1.50), K_Fbeta = K_Hbeta^N_F", "standard",
                    url="https://www.ondrives.com/images/uploaded/Ondrives%20General%20Gearbox%20Technical.pdf",
                    note="read 2026-10-27: the standards' tables of contents put the K_A guide values in ISO "
                         "6336-6:2006 Annex B (ISO 6336-1:2006's Annex B is crowning; ISO 6336-1:2019 5.3.2 holds "
                         "them now); the values as Ondrives' table prints them (the standard itself was not open): "
                         "a uniform driver 1.00, 1.25, 1.50, 1.75 for a uniform, light, moderate and heavy shock "
                         "driven machine. Was 1.25 for moderate shocks, light shocks' value. K_Fbeta = K_Hbeta^N_F, "
                         "N_F = (b/h)^2/(1 + b/h + (b/h)^2) with b/h at least 3, read 2026-10-28 in IACS UR M56 Rev.4 "
                         "1.6.4 and IRClass's guidance (the floor at 3 was missing)")
ISO_6336_5 = Source("ISO 6336-5:2003 Strength and quality of materials", "Table 1, MQ: through-hardened wrought "
                    "alloy steel (V 5, V 6) sigma_Hlim = 1.313 HV + 373, sigma_Flim = 0.425 HV + 187, HV 200 to 360; "
                    "case-hardened wrought steel (Eh 9, Eh 10) sigma_Hlim 1500MPa (HV 660 to 800), sigma_Flim 500MPa "
                    "with a core of at least 30HRC (425 and 461MPa at 25HRC)", "standard", url=_ITEH_6336_5,
                    note="read 2026-10-27 in the published sample of the 2003 edition (Table 1, pp. 6-7); the "
                         "2016 edition was not open")
AGMA_KV = Source("AGMA 2001-D04 dynamic factor (as Shigley, 9th ed., eq. 14-27, gives it)",
                 "K_v = ((A + sqrt(200 V))/A)^B, B = 0.25 (12 - Q_v)^(2/3), A = 50 + 56 (1 - B), V in m/s", "standard",
                 note="used in place of ISO 6336-1's K_v, whose methods need the gears' mass and stiffness; read "
                      "2026-10-28 only in two open programs quoting Shigley's eq. 14-27 and 14-28 (they match); "
                      "AGMA 2001 and the textbook unread, and V's limit (about 33m/s at Q_v 8) not checked")
TWO_WAY = Factor(0.7, Source("IACS UR M56 Rev.4, clause M56.3.9", "the design factor Y_d of an idler gear, its teeth "
                              "loaded on both flanks each turn: 0.7", "standard", url=_UR_M56, note="read 2026-12-26"))
RIM = Source("IACS UR M56 Rev.4, clause M56.3.6", "the rim thickness factor Y_B: an external gear's by rim over tooth "
             "height (1 from 1.2 up, not under 0.5), a ring's by rim over module (1 from 3.5 up, not under 1.75)",
             "standard", url=_UR_M56, note="read 2026-12-26; a simplified factor by its own words")
LOAD_SHARING = Source("IACS UR M56 Rev.4, clause M56.1.6.2", "K_gamma, the busiest planet's load over an even share: 1 to "
                      "3 planets 1.00, 4 planets 1.20, 5 planets 1.30, 6 and over 1.40", "standard", url=_UR_M56,
                      note="read 2026-12-26; its values where none was measured or worked out. It follows how truly "
                           "the parts are made and how freely the sun or ring can float: give load_sharing= when known")
SHARES = (1.0, 1.0, 1.0, 1.2, 1.3, 1.4)  # LOAD_SHARING's, for 1 to 6 planets and over
RING_SECTION = Factor(45.0, Source("NASA TM 107012, Bending strength model for internal spur gear teeth (1995)",
                                   "a ring tooth's critical section, where the fillet's tangent leans 45deg from the "
                                   "tooth's centre line (thick rims)", "public",
                                   url="https://ntrs.nasa.gov/citations/19950027487",
                                   note="read 2026-12-26: it quotes two studies, 42 to 59deg, both advising 45deg; from "
                                        "30 to 60deg this moves the stress by 4%. With ISO 6336-3's Y_S. Against the "
                                        "UH-60A's ring (NTRS 19870012802), the load shared evenly and no other factor: "
                                        "455MPa, 410MPa measured, 460MPa by its makers' simulation; that ring's fillet "
                                        "is not published (0.38 x module taken; 0.25 gives 557MPa)"))
FACE_LOAD = Source("K_Hbeta, the face load factor", "1.3 for gears between two bearings, b/d at most 1, hobbed and "
                   "not crowned", "typical", note="a judgement in ISO 6336-1 method C's range (1.1 to 1.5); give "
                   "face_load= from a measured contact pattern")
MIN_SAFETY = Source("Minimum safety factors", "S_Hmin 1.0, S_Fmin 1.4 for industrial gears", "typical", url=_UR_M56,
                    note="read 2026-10-28: ISO 6336-1 4.1.11 leaves the minimums to maker and customer, so no "
                         "standard gives these (they were called DIN 3990's and ISO 6336's usual ones); IACS UR M56 "
                         "asks S_H 1.15 to 1.40 and S_F 1.40 to 2.00 of a ship's gears. A judgement, kept")
MESH_EFFICIENCY = Source("Mesh efficiency", "0.98 per external helical stage, its bearings included", "typical",
                         note="hobbed and ground steel gears run 0.98 to 0.99 (Niemann; KHK)")
SHIGLEY_X_Y = Source("ISO 281:2007 Table 3 (as Shigley, 9th ed., Table 11-1, gives it with f0 = 12.3)",
                     "deep-groove ball bearings: e and Y by Fa/C0, X = 0.56 above e", "standard",
                     url="https://ais-industrialsupply.com/wp-content/uploads/2026/05/NSK-6X04-6X06.pdf",
                     note="read 2026-10-27 against NSK's catalogue table (ISO 281's): f0 Fa/C0 0.172 to 6.89, e 0.19 "
                          "to 0.44, Y 2.30 to 1.00, X 0.56; each of its nine rows is a row here at f0 = 12.3. Three "
                          "rows here (0.021, 0.042, 0.070) are Shigley's, between ISO's. The same pages give f0 13.1 "
                          "to 13.9 for the 6204 to 6206: at 12.3 the table reads a lower Fa/C0, so Y a little higher "
                          "and P a little conservative")
ISO_76 = Source("ISO 76:2006 Static load ratings", "P0 = max(Fr, 0.6 Fr + 0.5 Fa); s0 = C0/P0 at least 1 in normal "
                "operation", "standard",
                url="https://ais-industrialsupply.com/wp-content/uploads/2026/05/NSK-6X04-6X06.pdf",
                note="P0 read 2026-10-27 in NSK's catalogue (P0 = 0.6 Fr + 0.5 Fa, P0 = Fr when Fa/Fr <= 0.8); "
                     "s0 read 2026-10-28 in JTEKT's table 5-10 (" + _JTEKT + "5-5000.html): a ball bearing's 1 in "
                     "normal operation, 1.5 under impact, 2 where high accuracy (quiet running) is asked; the "
                     "wording was 'quiet running' at 1, which overstated it")
LIFE_TARGET = Source("Bearing life targets (Shigley, 9th ed., Table 11-4)", "machines for 8-hour service: 20000 to "
                     "30000 hours", "typical", url=_JTEKT + "5-2000.html",
                     note="read 2026-10-28 in JTEKT's (Koyo's) table 5-5, which Shigley's follows: 20000 to 30000h "
                          "for machines run more than 8 hours a day; Shigley's table itself unread")
BEARING_LOAD_FACTOR = Source("Bearing load factor for gearing (Shigley, 9th ed., Table 11-5)",
                             "1.1 to 1.3 for commercial gearing: 1.2 taken", "typical",
                             url=_JTEKT + "5-3000.html",
                             note="read 2026-10-28 in JTEKT's table 5-8: ordinary gears 1.1 to 1.3, a match; "
                                  "Shigley's table itself unread")
DIN_6885 = Source("DIN 6885-1:1968 parallel keys, form A", "b x h and the shaft (t1) and hub (t2) depths by shaft "
                  "diameter", "standard", url="https://fasten.it/en/norms/norm/din_6885-1",
                  note="read 2026-10-27: every row (6 to 65mm, 2x2 to 18x11) matches fasten.it's table of the 1968 "
                       "edition and, to 44mm, Ganter's GN 6885-1 sheet (live-katalog.ganternorm.com/pdf/ganter/en/"
                       "6885_1.pdf, its t4 and t2)")
KEY_PRESSURE = Source("Allowable key pressure", "100MPa on a steel hub, 50MPa on cast iron, steady loads "
                      "(Roloff/Matek's and Decker's ranges, 90 to 150 and 40 to 70MPa)", "typical", note=_UNREAD)
STEEL_ELASTIC = Source("Steel's elastic constants", "E 206000MPa, Poisson 0.3 (ISO 6336-2's Z_E 189.8 for a steel "
                       "pair)", "standard", note="Z_E = sqrt(E / (2 pi (1 - nu^2))) = 189.8 at these, computed; the "
                       "standard's own wording " + _UNREAD)

MPa = N / mm ** 2
HOUR = 3600 * s


@dataclass(frozen=True)
class GearMaterial:
    """A gear steel: `contact_limit` (sigma_Hlim, pitting) and `bending_limit` (sigma_Flim, the root's nominal
    endurance limit), its elastic modulus and Poisson's ratio, how it is treated, and its source."""

    name: str
    contact_limit: Quantity
    bending_limit: Quantity
    treatment: str
    youngs: Quantity = 206000 * MPa
    poisson: float = 0.3
    source: Source = field(default=ISO_6336_5, compare=False)


def _through_hardened(hv: float) -> tuple[Quantity, Quantity]:
    return (1.313 * hv + 373) * MPa, (0.425 * hv + 187) * MPa


GEAR_MATERIALS = {
    "42CrMo4": GearMaterial("42CrMo4", *_through_hardened(300), "quenched and tempered to 300HV, hobbed"),
    "34CrNiMo6": GearMaterial("34CrNiMo6", *_through_hardened(330), "quenched and tempered to 330HV, hobbed"),
    "18CrNiMo7-6": GearMaterial("18CrNiMo7-6", 1500 * MPa, 500 * MPa, "case hardened to 58 to 62HRC, its core at least "
                                "30HRC (assumed: the usual core of this steel), ground"),
}


def _material(value, what: str, source) -> GearMaterial:
    if isinstance(value, GearMaterial):
        return value
    if isinstance(value, str) and value in GEAR_MATERIALS:
        return GEAR_MATERIALS[value]
    raise GearError(f"{what} is a gear steel, one of {', '.join(GEAR_MATERIALS)}, or a mech.GearMaterial(...) of your "
                    f"own, got {value_text(value)}", source=source)


def _factor(value, what: str, low: float, source) -> float:
    if not is_number(value) or value < low:
        raise GearError(f"{what} is a number of {low:g} or more, got {value_text(value)}", source=source)
    return float(value)


# --- ISO 6336-3 method B: the tooth form factor and stress correction factor -----------------------------------------

def tooth_form(z: int, x: float, alpha_n: float, beta: float, d: float, da: float, m_n: float, h_fp: float,
               rho_fp: float, eps_alpha: float) -> tuple[float, float]:
    """(Y_F, Y_S): ISO 6336-3 method B for an external gear cut by a rack (no protuberance), loaded at the outer point
    of single tooth contact of its virtual spur gear. Angles in radians, lengths in mm, `h_fp` and `rho_fp` the
    cutter's addendum (the gear's dedendum) and tip radius."""
    beta_b = math.asin(math.sin(beta) * math.cos(alpha_n))
    zn = z / (math.cos(beta_b) ** 2 * math.cos(beta))
    e = math.pi / 4 * m_n - h_fp * math.tan(alpha_n) - (1 - math.sin(alpha_n)) * rho_fp / math.cos(alpha_n)
    g = rho_fp / m_n - h_fp / m_n + x
    h = 2 / zn * (math.pi / 2 - e / m_n) - math.pi / 3
    theta = math.pi / 6
    for _ in range(100):
        nxt = 2 * g / zn * math.tan(theta) - h
        if abs(nxt - theta) < 1e-12:
            theta = nxt
            break
        theta = nxt
    s_fn = (zn * math.sin(math.pi / 3 - theta) + math.sqrt(3) * (g / math.cos(theta) - rho_fp / m_n)) * m_n
    rho_f = (rho_fp / m_n + 2 * g * g / (math.cos(theta) * (zn * math.cos(theta) ** 2 - 2 * g))) * m_n
    eps_an = eps_alpha / math.cos(beta_b) ** 2
    dn = d / math.cos(beta_b) ** 2
    dbn = dn * math.cos(alpha_n)
    dan = dn + da - d
    den = 2 * math.sqrt((math.sqrt((dan / 2) ** 2 - (dbn / 2) ** 2)
                         - math.pi * d * math.cos(beta) * math.cos(alpha_n) / z * (eps_an - 1)) ** 2 + (dbn / 2) ** 2)
    alpha_en = math.acos(dbn / den)
    gamma_e = (0.5 * math.pi + 2 * x * math.tan(alpha_n)) / zn + inv(alpha_n) - inv(alpha_en)
    alpha_fen = alpha_en - gamma_e
    h_fe = 0.5 * ((math.cos(gamma_e) - math.sin(gamma_e) * math.tan(alpha_fen)) * den
                  - zn * math.cos(math.pi / 3 - theta) * m_n - (g / math.cos(theta) - rho_fp / m_n) * m_n)
    y_f = 6 * (h_fe / m_n) * math.cos(alpha_fen) / ((s_fn / m_n) ** 2 * math.cos(alpha_n))
    return y_f, stress_correction(s_fn, h_fe, rho_f)


def stress_correction(s_fn: float, h_fe: float, rho_f: float) -> float:
    """Y_S (ISO 6336-3, method B): a root section `s_fn` thick, loaded `h_fe` above it, its fillet `rho_f`."""
    big_l = s_fn / h_fe
    return (1.2 + 0.13 * big_l) * (s_fn / (2 * rho_f)) ** (1 / (1.21 + 2.3 / big_l))


def ring_tooth_form(ring: GearSpec, eps_alpha: float) -> tuple[float, float]:
    """(Y_F, Y_S) of a spur ring's tooth, loaded at its outer point of single tooth contact: the bending of the section
    where the fillet aicad draws leans `RING_SECTION` from the tooth's centre line. The load's line crosses that line
    at rb / cos(tan(alpha) + the tooth's half-angle at the base circle) (NASA TM 107012, its equation 7)."""
    _, rb, ri, _ = ring.radii()
    m = ring.module.value
    x, y, rho = ring_root_section(ring, math.radians(RING_SECTION.value))
    roll = math.sqrt(max(ri, rb) ** 2 - rb ** 2) / rb + (eps_alpha - 1) * 2 * math.pi / ring.teeth
    lean = roll + math.pi / ring.teeth - ring.space_half_angle(rb)
    s_fn, h_fe = 2 * x, y - rb / math.cos(lean)
    y_f = 6 * h_fe / m * math.cos(lean) / ((s_fn / m) ** 2 * math.cos(math.radians(ring.pressure_angle.value)))
    return y_f, stress_correction(s_fn, h_fe, rho)


def rim_factor(gear: GearSpec, rim: float) -> tuple[float, float, float]:
    """(Y_B, the rim's share, the least share allowed) for a `rim` mm thick behind the teeth: a ring's share is of its
    module, an external gear's of its tooth height (IACS UR M56.3.6). At or under the least share the formula ends."""
    if gear.internal:
        share, full, least, y = rim / gear.module.value, 3.5, 1.75, lambda r: 1.15 * math.log(8.324 / r)
    else:
        _, _, ra, rf = gear.radii()
        share, full, least, y = rim / (ra - rf), 1.2, 0.5, lambda r: 1.6 * math.log(2.242 / r)
    return (1.0 if share >= full else y(share)), share, least


def single_pair_factors(a, b, alpha_wt: float, eps_a: float, eps_b: float) -> tuple[float, float]:
    """(Z_B, Z_D): ISO 6336-2's single pair tooth contact factors of external gears `a` (the pinion) and `b`, at
    working transverse pressure angle `alpha_wt` (radians), transverse and overlap ratios `eps_a`, `eps_b`. They
    carry sigma_H from the pitch point to each gear's inner point of single pair contact: M_1 (the pinion's) and M_2
    for a spur pair, interpolated to 1 at an overlap ratio of 1, never under 1. A pair whose M has no real value (a
    tip that barely clears its single pair zone) is taken as 1."""
    (_, rb1, ra1, _), (_, rb2, ra2, _) = a.radii(), b.radii()
    s1 = math.sqrt(max((ra1 / rb1) ** 2 - 1, 0.0))
    s2 = math.sqrt(max((ra2 / rb2) ** 2 - 1, 0.0))
    p1, p2 = 2 * math.pi / a.teeth, 2 * math.pi / (-b.teeth if b.internal else b.teeth)

    def m(own_s, own_p, mate_s, mate_p):
        under = (own_s - own_p) * (mate_s - (eps_a - 1) * mate_p)
        return math.tan(alpha_wt) / math.sqrt(under) if under > 0 else 1.0

    m1, m2 = m(s1, p1, s2, p2), m(s2, p2, s1, p1)
    e = min(max(eps_b, 0.0), 1.0)
    return max(1.0, m1 - e * (m1 - 1)), 1.0 if b.internal else max(1.0, m2 - e * (m2 - 1))


def dynamic_factor(pitch_speed: float, accuracy: int) -> float:
    """AGMA 2001's K_v at a pitch-line speed in m/s and transmission accuracy Q_v (5 to 11; a hobbed steel gear 8)."""
    b = 0.25 * (12 - accuracy) ** (2 / 3)
    a = 50 + 56 * (1 - b)
    return ((a + math.sqrt(200 * pitch_speed)) / a) ** b


class Rating:
    """A gear pair `mesh` (two external gears, or a spur gear in a ring) carrying `torque` on its a at `speed`, over a common face `width` (ISO 6336,
    method B's tooth factors): `material` (both gears, or `material_b` for b; `GEAR_MATERIALS` or your own
    `GearMaterial`), `application` K_A (1.50: an electric motor driving moderate shocks), `accuracy` Q_v (8, hobbed),
    `face_load` K_Hbeta (1.3), `efficiency` (passed on to b's torque: 0.98 unless given, or a spur pair's own worked out
    from its `oil` at `oil_temp` C, `MeshLoss`, kept as `loss`), `life` (hours: its load cycles are
    reported; the limits are the long-life ones, conservative for fewer cycles) and the minimum safety factors.

    `ft`, `fr`, `fa`: the tangential, radial and axial forces at the mesh (nominal, at the reference circle);
    `contact_stresses` and `contact_safeties`, each an (a, b) pair (each gear's at its inner point of single pair
    contact, against its own material), `contact_stress` and `contact_safety` the governing gear's;
    `bending_stress` and `bending_safety`, each an (a, b) pair;
    `torque_b`, `speed_b`; `inputs` the factors with their sources. A rack pair is not rated yet (`bad-gear`).

    `rim_a`, `rim_b`: the metal behind each gear's teeth, a thin rim bending more (Y_B); a gear without one is taken as
    solid, and a ring must say its own. In a planetary stage (`Planetary.rating` fills these in): `load_sharing`
    K_gamma, the busiest planet's load over an even share; `two_way` the gears ("a", "b") whose teeth are pushed both
    ways each turn, as a planet's are (Y_d 0.7); `meets` how many times a turn each gear's tooth is loaded."""

    def __init__(self, mesh: Mesh, *, torque, speed, width, material="42CrMo4", material_b=None, application=1.5,
                 accuracy=8, face_load=1.3, efficiency=None, oil=None, oil_temp=None, life=20000 * HOUR, min_contact=1.0, min_bending=1.4,
                 rim_a=None, rim_b=None, load_sharing=1.0, two_way=(), meets=(1, 1)):
        source = caller_source()
        if not isinstance(mesh, Mesh):
            raise GearError(f"Rating takes a mech.Mesh of two gears, got {value_text(mesh)}", source=source)
        if mesh.rack:
            raise GearError(f"Rating rates a pair of gears; {mesh!r} is a rack pair, not rated yet: write a check() of "
                            f"its stresses", source=source)
        if mesh.internal and rim_b is None:
            raise GearError("Rating of a ring pair needs rim_b, the metal behind the ring's teeth: a thin rim bends "
                            "and its teeth carry less, like rim_b=8*mm", source=source)
        self.mesh = mesh
        self.torque = require(torque, "torque", "Rating torque", source)
        self.speed = require(speed, "angular speed", "Rating speed", source)
        self.width = require(width, "length", "Rating width", source)
        self.life = require(life, "time", "Rating life", source)
        for q, what in ((self.torque, "torque"), (self.speed, "speed"), (self.width, "width"), (self.life, "life")):
            if q.value <= 0:
                raise GearError(f"Rating {what} is over 0, got {q}", source=source)
        self.material_a = _material(material, "Rating material", source)
        self.material_b = _material(material_b if material_b is not None else material, "Rating material_b", source)
        self.application = _factor(application, "Rating application (K_A)", 1, source)
        if isinstance(accuracy, bool) or not isinstance(accuracy, int) or not 5 <= accuracy <= 11:
            raise GearError(f"Rating accuracy is AGMA's Q_v, a whole number from 5 to 11 (8: hobbed), got "
                            f"{value_text(accuracy)}", source=source)
        self.accuracy = accuracy
        self.face_load = _factor(face_load, "Rating face_load (K_Hbeta)", 1, source)
        if (oil is None and oil_temp is not None) or (oil is not None and efficiency is not None):
            raise GearError("Rating takes efficiency=, or oil= with its oil_temp= to work it out, one of them",
                            source=source)
        self.loss = None if oil is None else MeshLoss(mesh, torque=self.torque, speed=self.speed, width=self.width,
                                                      oil=oil, oil_temp=oil_temp)
        self._efficiency_source = MESH_EFFICIENCY if self.loss is None else NASA_TP_1622
        if efficiency is None:
            efficiency = 0.98 if self.loss is None else self.loss.efficiency
        self.efficiency = _factor(efficiency, "Rating efficiency", 0, source)
        if self.efficiency > 1:
            raise GearError(f"Rating efficiency is at most 1, got {efficiency}", source=source)
        self.rims = tuple(_limit(rim, "length", f"Rating rim_{end}", source) for end, rim in (("a", rim_a), ("b", rim_b)))
        self.load_sharing = _factor(load_sharing, "Rating load_sharing (K_gamma)", 1, source)
        if not (isinstance(two_way, (tuple, list)) and all(end in ("a", "b") for end in two_way)):
            raise GearError(f"Rating two_way is a tuple of the gears loaded both ways, \"a\" or \"b\", got "
                            f"{value_text(two_way)}", source=source)
        self.two_way = tuple(two_way)
        if not (isinstance(meets, (tuple, list)) and len(meets) == 2 and all(
                isinstance(k, int) and not isinstance(k, bool) and k > 0 for k in meets)):
            raise GearError(f"Rating meets is two whole numbers over 0, how often a turn each gear's tooth is loaded, "
                            f"got {value_text(meets)}", source=source)
        self.meets = tuple(meets)
        self.min_contact = _factor(min_contact, "Rating min_contact", 0, source)
        self.min_bending = _factor(min_bending, "Rating min_bending", 0, source)
        self._source = source
        self._rate()

    def __repr__(self) -> str:
        return f"Rating({self.mesh!r}, {self.torque}, {self.speed})"

    @property
    def label(self) -> str:
        return f"{self.mesh.a.teeth}/{self.mesh.b.teeth}T m{self.mesh.a.module.value:g}"

    def _rate(self) -> None:
        mesh, a, b = self.mesh, self.mesh.a, self.mesh.b
        m_t, alpha_t, _, _, _ = a._t()
        m_n = a.module.value
        alpha_n = math.radians(a.pressure_angle.value)
        beta = math.radians(a.helix_angle.value)
        beta_b = math.radians(a.base_helix_angle.value)
        alpha_wt = math.radians(mesh.working_pressure_angle.value)
        d1 = a.pitch_d.value  # sigma_H0 and F_t read the pinion's reference circle; the wheel enters by u alone
        u = b.teeth / a.teeth
        bw = self.width.value
        t1 = self.torque.value * 1000  # N·mm
        ft = 2 * t1 / d1
        self.ft, self.fr, self.fa = ft * N, ft * math.tan(alpha_wt) * N, ft * a.thrust_ratio * N
        v = math.pi * d1 / 1000 * self.speed.value / 60  # m/s
        self.pitch_speed = v * 1000 * mm / s
        eps_a = mesh.contact_ratio
        b_helix = a.helix_width(bw)  # a herringbone's halves each carry half the load on half the face
        eps_b = b_helix * math.sin(beta) / (math.pi * m_n)
        self.transverse_ratio, self.overlap_ratio = eps_a, eps_b
        k_v = dynamic_factor(v, self.accuracy)
        h = 2.25 * m_n
        bh = max(b_helix / h, 3.0)  # ISO 6336-1: b/h under 3 is taken as 3
        n_f = bh ** 2 / (1 + bh + bh ** 2)
        k_fb = self.face_load ** n_f
        load = self.application * self.load_sharing * k_v
        # contact (ISO 6336-2): at the pitch point, then each gear's at its inner point of single pair contact (Z_B
        # the pinion's, Z_D the wheel's)
        z_h = math.sqrt(2 * math.cos(beta_b) * math.cos(alpha_wt) / (math.cos(alpha_t) ** 2 * math.sin(alpha_wt)))
        ea, eb = self.material_a.youngs.value, self.material_b.youngs.value
        na, nb = self.material_a.poisson, self.material_b.poisson
        z_e = math.sqrt(1 / (math.pi * ((1 - na ** 2) / ea + (1 - nb ** 2) / eb)))
        z_eps = (math.sqrt(1 / eps_a) if eps_b >= 1 else
                 math.sqrt((4 - eps_a) / 3 * (1 - eps_b) + eps_b / eps_a))
        z_beta = 1 / math.sqrt(math.cos(beta))  # ISO 6336-2's (DIN 3990's sqrt(cos beta) was taken until 2026-10-28)
        sigma_h0 = z_h * z_e * z_eps * z_beta * math.sqrt(ft / (d1 * bw) * (u + (-1 if mesh.internal else 1)) / u)
        z_b, z_d = single_pair_factors(a, b, alpha_wt, eps_a, eps_b)
        sigma_hs = tuple(z * sigma_h0 * math.sqrt(load * self.face_load) for z in (z_b, z_d))
        limits_h = (self.material_a.contact_limit.value, self.material_b.contact_limit.value)
        self.contact_stresses = tuple(sh * MPa for sh in sigma_hs)
        self.contact_safeties = tuple(lim / sh for lim, sh in zip(limits_h, sigma_hs))
        worst = min((0, 1), key=lambda i: self.contact_safeties[i])
        self.contact_stress, self.contact_safety = self.contact_stresses[worst], self.contact_safeties[worst]
        self._contact_worst = worst
        # bending (ISO 6336-3 method B): each gear's own form
        y_beta = 1 - min(eps_b, 1.0) * min(math.degrees(beta), 30) / 120
        stresses, safeties, forms, rims, ways = [], [], [], [], []
        for end, g, mat, rim in (("a", a, self.material_a, self.rims[0]), ("b", b, self.material_b, self.rims[1])):
            if g.internal:
                y_f, y_s = ring_tooth_form(g, eps_a)
            else:
                rho = (g.root_fillet if g.root_fillet is not None else 0.38 * g.module).value
                _, _, ra, _ = g.radii()
                y_f, y_s = tooth_form(g.teeth, g.shift, math.radians(g.pressure_angle.value), beta, g.pitch_d.value,
                                      2 * ra, g.module.value, g.dedendum * g.module.value, rho, eps_a)
            rims.append(None if rim is None else rim_factor(g, rim))
            y_b = 1.0 if rim is None else rims[-1][0]
            ways.append(TWO_WAY.value if end in self.two_way else 1.0)
            # each gear's own reference circle: a pair written at two modules has two, of one push along the teeth
            own = ft * math.cos(math.radians(g.pressure_angle.value)) / math.cos(alpha_n)
            sigma_f = own / (bw * g.module.value) * y_f * y_s * y_beta * y_b * load * k_fb
            stresses.append(sigma_f * MPa)
            safeties.append(mat.bending_limit.value * 2 * ways[-1] / sigma_f)
            forms.append((y_f, y_s))
        self._rims, self._ways = tuple(rims), tuple(ways)
        self.bending_stress, self.bending_safety = tuple(stresses), tuple(safeties)
        self.torque_b = self.torque * u * self.efficiency
        self.speed_b = self.speed / u
        self.cycles = tuple(k * n.value * self.life.value / 60 for k, n in zip(self.meets, (self.speed, self.speed_b)))
        self.inputs = (
            ("K_A", self.application, ISO_6336_1), ("K_v", round(k_v, 3), AGMA_KV),
            ("K_gamma", self.load_sharing, LOAD_SHARING), ("K_Hbeta", self.face_load, FACE_LOAD), ("K_Fbeta", round(k_fb, 3), ISO_6336_1),
            ("K_Halpha = K_Falpha", 1.0, Source("K_alpha", "1.0: accurate helical gears", "typical",
                                                 note="not modelled")),
            ("Z_H", round(z_h, 3), ISO_6336_2), ("Z_E", round(z_e, 1), STEEL_ELASTIC),
            ("Z_epsilon", round(z_eps, 3), ISO_6336_2), ("Z_beta", round(z_beta, 3), ISO_6336_2),
            ("Z_B, Z_D", (round(z_b, 3), round(z_d, 3)), ISO_6336_2),
            ("Y_F, Y_S (a)", tuple(round(f, 3) for f in forms[0]), ISO_6336_3),
            ("Y_F, Y_S (b)", tuple(round(f, 3) for f in forms[1]), RING_SECTION.source if b.internal else ISO_6336_3),
            ("Y_B (a, b)", tuple(1.0 if r is None else round(r[0], 3) for r in rims), RIM), ("Y_d (a, b)", self._ways, TWO_WAY.source),
            ("Y_beta", round(y_beta, 3), ISO_6336_3),
            ("sigma_Hlim (a, b)", limits_h, self.material_a.source), ("efficiency", round(self.efficiency, 4), self._efficiency_source),
            ("S_Hmin, S_Fmin", (self.min_contact, self.min_bending), MIN_SAFETY))

    def checks(self, name: str | None = None):
        """Pitting (the contact safety against `min_contact`), each gear's root bending (against `min_bending`),
        and a helical pair's overlap ratio (a warning note under 1: the face too narrow for the helix to share the
        load smoothly)."""
        label = name or self.label
        ft = self.ft.value
        duty = f"{self.torque.to(N * m):.3g}N·m at {self.speed.value:.4g}rpm, Ft {ft:.0f}N"
        each = "; ".join(f"{g.teeth}T sigma_H {sh.value:.0f}MPa, S_H {sf:.2f}" for g, sh, sf in
                         zip((self.mesh.a, self.mesh.b), self.contact_stresses, self.contact_safeties))
        worst = (self.mesh.a, self.mesh.b)[self._contact_worst]
        yield check_of(f"{label}: pitting", self.contact_safety >= self.min_contact,
                       measured=f"S_H {self.contact_safety:.2f} (sigma_H {self.contact_stress.value:.0f}MPa, the "
                                f"{worst.teeth}T)",
                       expected=f">= {self.min_contact:g}",
                       note=f"{duty}: {each} (each at its inner point of single pair contact)",
                       fix=f"sigma_H {self.contact_stress.value:.0f}MPa: widen the face, raise the module or the "
                           f"centre distance, or a harder steel (case hardened: 18CrNiMo7-6)")
        for i, (gear, mat) in enumerate(((self.mesh.a, self.material_a), (self.mesh.b, self.material_b))):
            sf, sigma, way = self.bending_safety[i], self.bending_stress[i].value, self._ways[i]
            both = "" if way == 1 else f" x {way:g} (its teeth are pushed both ways)"
            yield check_of(f"{label}: {gear.teeth}T root bending", sf >= self.min_bending,
                           measured=f"S_F {sf:.2f} (sigma_F {sigma:.0f}MPa)", expected=f">= {self.min_bending:g}",
                           note=f"{duty}: sigma_F {sigma:.0f}MPa against {mat.bending_limit.value:.0f}MPa x 2{both}, "
                                f"S_F {sf:.2f}",
                           fix=f"sigma_F {sigma:.0f}MPa: raise the module, widen the face, or a stronger steel")
            if self._rims[i] is not None:
                y_b, share, least = self._rims[i]
                of, whole = (("module", gear.module.value) if gear.internal
                             else ("tooth height", self.rims[i] / share))
                yield check_of(f"{label}: {gear.teeth}T rim", share > least, measured=f"{self.rims[i]:.3g}mm",
                               expected=f"> {least * whole:.3g}mm ({least:g} x {of})",
                               note=f"the rim raises its root stress {y_b:.2f} times" if y_b > 1 else None,
                               fix=f"thicken the metal behind the teeth past {least * whole:.3g}mm: under it the rim "
                                   f"itself bends and the tooth stress is not known")
        if self.mesh.a.helical:
            note = None
            if self.overlap_ratio < 1:
                wide = self.width.value / self.overlap_ratio
                note = (f"warning: overlap ratio {self.overlap_ratio:.2f} under 1: widen the face to {wide:.1f}"
                        f"mm or raise the helix angle, so the helix shares the load across the face")
            yield check_of(f"{label}: overlap ratio", True, measured=round(self.overlap_ratio, 3), expected=">= 1",
                           note=note)


class PlanetaryRating:
    """A planetary stage's strength (`Planetary.rating`, or two Meshes of your own), its ring held and its sun driven
    with `torque` at `speed`, over a common face `width`: `sun_mesh` and `ring_mesh`, one planet's two `Rating`s at the
    speeds they mesh at, about the carrier.

    `ring_rim` the metal behind the ring's teeth, `planet_rim` between a planet's teeth and its bore (None: solid);
    `load_sharing` K_gamma, the busiest planet's load over an even share (None: by the count, `LOAD_SHARING`);
    `material` one steel for all, or three (sun, planet, ring); every other option is `Rating`'s own.

    `carrier_torque`, `carrier_speed` and `ring_torque` (what holds the ring) are before losses; `planet_bearing_load`
    is the busiest planet's, nominal (without K_A), turning at `planet_speed` in the carrier."""

    def __init__(self, sun_planet: Mesh, planet_ring: Mesh, *, planets: int, torque, speed, width, ring_rim,
                 planet_rim=None, load_sharing=None, material="42CrMo4", **options):
        source = caller_source()
        self.stage = stage = PlanetStage(sun_planet, planet_ring, planets=planets, torque=torque, speed=speed,
                                         what="PlanetaryRating")
        steels = tuple(material) if isinstance(material, (tuple, list)) else (material,) * 3
        if len(steels) != 3:
            raise GearError(f"PlanetaryRating material is one gear steel or three (sun, planet, ring), got "
                            f"{value_text(material)}", source=source)
        for own in ("material_b", "two_way", "meets", "rim_a", "rim_b", "efficiency"):
            if own in options:
                raise GearError(f"PlanetaryRating works out {own} itself: give material=(sun, planet, ring), ring_rim= "
                                f"and planet_rim=, and mech.PlanetaryLoss for the power lost", source=source)
        self.load_sharing = _factor(SHARES[min(planets, len(SHARES)) - 1] if load_sharing is None else load_sharing,
                                    "PlanetaryRating load_sharing (K_gamma)", 1, source)
        shared = {"width": width, "load_sharing": self.load_sharing, **options}
        self.sun_mesh = Rating(sun_planet, torque=stage.each_sun_torque, speed=stage.sun_speed, material=steels[0],
                               material_b=steels[1], rim_b=planet_rim, two_way=("b",), meets=(planets, 1), **shared)
        self.ring_mesh = Rating(planet_ring, torque=stage.each_planet_torque, speed=stage.planet_speed,
                                material=steels[1], material_b=steels[2], rim_a=planet_rim, rim_b=ring_rim,
                                two_way=("a",), meets=(1, planets), **shared)
        self.planet_bearing_load = stage.pull * self.load_sharing

    def __repr__(self) -> str:
        return f"PlanetaryRating({self.sun_mesh.label}, {self.ring_mesh.label}, {self.stage.planets} planets)"

    @property
    def carrier_torque(self) -> Quantity:
        return self.stage.carrier_torque

    @property
    def carrier_speed(self) -> Quantity:
        return self.stage.carrier_speed

    @property
    def ring_torque(self) -> Quantity:
        return self.stage.ring_torque

    @property
    def planet_speed(self) -> Quantity:
        return self.stage.planet_speed

    def checks(self, name: str | None = None):
        """Both meshes' checks (`Rating.checks`), the load sharing they were held to said first."""
        base = name or "planetary"
        yield check_of(f"{base}: load sharing", True, measured=self.load_sharing,
                       note=f"the busiest of {self.stage.planets} planets is rated at {self.load_sharing:g} times an "
                            f"even share; its bearing carries {self.planet_bearing_load.value:.0f}N at "
                            f"{self.planet_speed.value:.4g}rpm")
        yield from self.sun_mesh.checks(f"{base} sun-planet")
        yield from self.ring_mesh.checks(f"{base} planet-ring")


# --- shafts and bearings -------------------------------------------------------------------------------------------

# ISO 281 / Shigley Table 11-1: Fa/C0, e, Y (X = 0.56 above e)
_XY = ((0.014, 0.19, 2.30), (0.021, 0.21, 2.15), (0.028, 0.22, 1.99), (0.042, 0.24, 1.85), (0.056, 0.26, 1.71),
       (0.070, 0.27, 1.63), (0.084, 0.28, 1.55), (0.110, 0.30, 1.45), (0.17, 0.34, 1.31), (0.28, 0.38, 1.15),
       (0.42, 0.42, 1.04), (0.56, 0.44, 1.00))


def equivalent_load(fr: float, fa: float, c0: float) -> tuple[float, float, float]:
    """(P, e, Y): a deep-groove ball bearing's dynamic equivalent load (N) for radial `fr` and axial `fa` (N), its
    static rating `c0` (N); e and Y interpolated on Fa/C0, held at the table's ends."""
    if fa <= 0:
        return fr, _XY[0][1], 0.0
    r = fa / c0
    if r <= _XY[0][0]:
        e, y = _XY[0][1:]
    elif r >= _XY[-1][0]:
        e, y = _XY[-1][1:]
    else:
        lo, hi = next((p, q) for p, q in zip(_XY, _XY[1:]) if p[0] <= r <= q[0])
        t = (r - lo[0]) / (hi[0] - lo[0])
        e, y = lo[1] + t * (hi[1] - lo[1]), lo[2] + t * (hi[2] - lo[2])
    if fr > 0 and fa / fr <= e:
        return fr, e, 0.0
    return 0.56 * fr + y * fa, e, y


@dataclass(frozen=True)
class _Gear:
    rating: Rating
    role: str
    z: float
    toward: float
    label: str = ""


_NOTCH_KINDS = ("shoulder", "keyseat", "groove")


def _notch(item, source) -> tuple:
    """A typed notch: ("shoulder", z, r), ("keyseat", z0, z1) or ("groove", z, depth, r), in mm."""
    if isinstance(item, tuple) and item and item[0] in _NOTCH_KINDS:
        kind, *rest = item
        size = {"shoulder": 2, "keyseat": 2, "groove": 3}[kind]
        if len(rest) == size:
            return (kind, *(require(v, "length", f"Shaft notch {kind}", source).value for v in rest))
    raise GearError(f"a Shaft notch is ('shoulder', z, fillet r), ('keyseat', z0, z1) or ('groove', z, depth, root r), "
                    f"lengths along the shaft's own z, got {value_text(item)}", source=source)


def _limit(value, dim: str, what: str, source) -> float | None:
    if value is None:
        return None
    q = require(value, dim, what, source)
    if q.value <= 0:
        raise GearError(f"{what} is over 0, got {q}", source=source)
    return q.value


class ShaftLoads:
    """One shaft's loads (its own axes: the axis along +z): `gears`, each `(rating, "a" or "b", z, toward)` (a
    `Rating`'s pinion or wheel, its face's middle `z` along the shaft, and `toward` the direction from this shaft's
    axis to its mate's, an angle about +z); `bearings`, two `(z, spec)` (a `BallBearingSpec` with its load ratings,
    `mech`'s bearings: `mech.ball_bearing("6204")`); `speed`; `turning` "ccw" or "cw" about +z; how the
    bearings take thrust: "cross" (each held outward by a cap: thrust goes to the bearing it points at) or the
    index of the one locating bearing. Power flows from each Rating's a to its b.

    `Shaft.of(self, self.shaft, train=, ratings=, bearings=[self.bearing_a, self.bearing_b])` reads all of that from
    the model instead (the gears' and bearings' placements, the train's turning senses) and the shaft's `steps`
    from its own cylinders: the form for an assembly, kept in step with its layout.

    `reactions`: each bearing's (radial, axial) load in N; `checks(life=)`: each bearing's L10 life (ISO 281,
    90% reliability, a1 = 1, a_ISO = 1) at the nominal load times `load_factor` (1.2) against `life` (20000 hours),
    and its static safety (ISO 76) at the peak, K_A times the nominal.

    With its `steps` (`[(z0, z1, d)]`, solid round sections along its z; `Shaft.of` reads them) the checks also hold
    its strength and stiffness (`aicad.kits.mech.shaft_strength`): DIN 743's fatigue and static safety at each notch
    (each shoulder between steps, its fillet `fillet` (0.4mm, a turning insert's nose: the model's corners are
    sharp); each keyseat; any `notches=[("shoulder", z, r), ("keyseat", z0, z1), ("groove", z, depth, r)]`), the
    worst against 1.2, the fatigue loads K_A (`application`) times the nominal, the static `peak` (2: a motor's
    starting torque) times it, bending fully reversed and the torque steady (`reversing=True`: fully reversed);
    `material` a `SHAFT_STEELS` name or a `ShaftSteel`, `roughness` Rz (6.3um, fine turned), `bar` the bar it is
    turned from (its largest step) for DIN 743's K1; the slope at each bearing against `slope` (0.001rad, a
    deep-groove ball bearing's), the deflection at each gear against `deflection` (0.01 m_n of the gear); the twist
    between the torque's points (its gears, and `coupling` z, where a shaft's own torque enters or leaves), an
    information against 0.25deg/m unless `twist_per_m=` (the angle a metre of shaft may twist: 0.25*deg) asks it."""

    def __init__(self, *, gears, bearings, speed, turning="ccw", thrust="cross", load_factor=1.2, application=None,
                 name: str = "shaft", steps=None, notches=(), coupling=None, material="42CrMo4",
                 fillet=0.4 * mm, roughness=6.3 * um, peak=2.0, reversing=False, bar=None, slope=None,
                 deflection=None, twist_per_m=None):
        source = caller_source()
        self.name = name
        self._source = source
        self.speed = require(speed, "angular speed", "Shaft speed", source)
        if turning not in ("ccw", "cw"):
            raise GearError(f"Shaft turning is 'ccw' or 'cw' about the shaft's +z, got {value_text(turning)}",
                            source=source)
        self.turning = turning
        self.gears = []
        for item in gears:
            if not (isinstance(item, tuple) and len(item) in (4, 5) and isinstance(item[0], Rating)
                    and item[1] in ("a", "b")):
                raise GearError(f"a Shaft gear is (rating, 'a' or 'b', z, toward), got {value_text(item)}",
                                source=source)
            if item[0].mesh.internal:
                raise GearError(f"a Shaft does not take a ring pair's Rating yet ({item[0].mesh!r}): a planet's bearing "
                                f"load is Planetary.rating(...).planet_bearing_load", source=source)
            z = require(item[2], "length", "Shaft gear z", source).value
            toward = math.radians(require(item[3], "angle", "Shaft gear toward", source).value)
            label = item[4] if len(item) == 5 and isinstance(item[4], str) else ""
            self.gears.append(_Gear(item[0], item[1], z, toward, label))
        if not self.gears:
            raise GearError("a Shaft carries at least one gear: gears=[(rating, 'a', z, toward)]", source=source)
        if not (isinstance(bearings, (list, tuple)) and len(bearings) == 2):
            raise GearError(f"a Shaft has two bearings, [(z, spec), (z, spec)], got {value_text(bearings)}",
                            source=source)
        self.bearings = []
        for z, spec in bearings:
            z = require(z, "length", "Shaft bearing z", source).value
            if getattr(spec, "dynamic_load", None) is None or getattr(spec, "static_load", None) is None:
                raise GearError(f"Shaft bearing {getattr(spec, 'name', value_text(spec))} has no load ratings: give "
                                f"a bearing with dynamic_load and static_load (ball_bearing('6204'))", source=source)
            self.bearings.append((z, spec))
        if abs(self.bearings[0][0] - self.bearings[1][0]) < 1e-9:
            raise GearError("a Shaft's two bearings sit apart along it", source=source)
        if thrust != "cross" and thrust not in (0, 1):
            raise GearError(f"Shaft thrust is 'cross' or the locating bearing's index, 0 or 1, got "
                            f"{value_text(thrust)}", source=source)
        self.thrust = thrust
        self.load_factor = _factor(load_factor, "Shaft load_factor", 1, source)
        self.application = (max(g.rating.application for g in self.gears) if application is None
                            else _factor(application, "Shaft application", 1, source))
        self._strength_inputs(steps, notches, coupling, material, fillet, roughness, peak, reversing, bar, slope,
                              deflection, twist_per_m, source)
        self.read = None  # Shaft.of: what it read from the model, for the checks' notes
        self._solve()

    @classmethod
    def of(cls, assembly, shaft, *, train, ratings, bearings, input="ccw", speed=None, steps=None, notches=(),
           coupling=None, name: str | None = None, **options) -> "ShaftLoads":
        """The `Shaft` of `shaft` (a child part of `assembly`, a member of `train`) read from the model: each gear on
        it (the train's members on its shaft: itself and its `same_shaft` partners), its face's middle along the
        shaft (where its face and its mate's overlap, each `width` along its own +z from its origin: a `SpurGear`'s
        `width`, else its rating's), the direction to its mate's axis and the turning sense (the train's ratio from
        the input, which turns `input` about the train's axis: its frame's n), all from the parts' placements; each of
        `bearings` (two parts with a rated `spec`, a `BallBearing`) at its centre projected on the shaft's axis;
        `speed` from the ratings unless given; the steps from the shaft's own coaxial `Cylinder`s (a pinion cut on it at its root
        diameter) unless `steps=` is given; its keyseats from the `mech.Key`s jointed to its ports or built in its
        axes; `coupling` (the end where its own torque enters or leaves) the middle of its longest end beyond a
        bearing. `ratings` are the `Rating`s of the train's pairs. A gear or bearing off the shaft's axis is
        refused, naming how far. `options` are `Shaft`'s own (thrust, material, fillet, ...)."""
        from aicad.kits.mech.shaft_model import read_shaft

        source = caller_source()
        got = read_shaft(assembly, shaft, train=train, ratings=ratings, bearings=bearings, input=input, speed=speed,
                         steps=steps, notches=notches, coupling=coupling, source=source)
        read = got.pop("read")
        made = cls(**got, **options, name=name or getattr(shaft, "name", None) or "shaft")
        made.read = read
        return made

    def _strength_inputs(self, steps, notches, coupling, material, fillet, roughness, peak, reversing, bar, slope,
                         deflection, twist_per_m, source) -> None:
        if isinstance(material, str) and material in SHAFT_STEELS:
            material = SHAFT_STEELS[material]
        if not isinstance(material, ShaftSteel):
            raise GearError(f"Shaft material is a shaft steel, one of {', '.join(SHAFT_STEELS)}, or a "
                            f"mech.ShaftSteel(...) of your own, got {value_text(material)}", source=source)
        self.material = material
        self.steps = None
        if steps is not None:
            if not isinstance(steps, (list, tuple)) or not steps:
                raise GearError(f"Shaft steps is a list of (z0, z1, d), got {value_text(steps)}", source=source)
            made = []
            for item in steps:
                if not (isinstance(item, tuple) and len(item) == 3):
                    raise GearError(f"a Shaft step is (z0, z1, d), lengths, got {value_text(item)}", source=source)
                z0, z1, d = (require(v, "length", "Shaft step", source).value for v in item)
                if not (z1 > z0 and d > 0):
                    raise GearError(f"a Shaft step runs from z0 to a larger z1 at a diameter over 0, got "
                                    f"{value_text(item)}", source=source)
                made.append((z0, z1, d))
            self.steps = tuple(sorted(made))
            for (a0, a1, _), (b0, _, _) in zip(self.steps, self.steps[1:]):
                if b0 > a1 + 1e-6:
                    raise GearError(f"Shaft steps leave a gap from z {a1:g} to {b0:g}mm: give the section there",
                                    source=source)
                if b0 < a1 - 1e-6:
                    raise GearError(f"Shaft steps overlap from z {b0:g} to {a1:g}mm: give each length of the shaft "
                                    f"once, a step ending where the next begins", source=source)
        if not isinstance(notches, (list, tuple)):
            raise GearError(f"Shaft notches is a list, got {value_text(notches)}", source=source)
        self.notches = tuple(_notch(n, source) for n in notches)
        if self.steps is not None:
            changes = {round(a1, 6) for (_, a1, da), (_, _, db) in zip(self.steps, self.steps[1:])
                       if abs(da - db) > 1e-6}
            for n in self.notches:
                if n[0] == "shoulder" and round(n[1], 6) not in changes:
                    raise GearError(f"{self.name}: notch ('shoulder', z {n[1]:g}mm) is at no step of its diameters "
                                    f"(its "
                                    f"shoulders: {', '.join(f'{z:g}' for z in sorted(changes)) or 'none'}mm)",
                                    source=source)
        self.coupling = None if coupling is None else require(coupling, "length", "Shaft coupling", source).value
        self.fillet = _limit(fillet, "length", "Shaft fillet", source)
        self.roughness = _limit(roughness, "length", "Shaft roughness", source) * 1000  # um
        self.peak = _factor(peak, "Shaft peak", 1, source)
        self.reversing = bool(reversing)
        self.bar = _limit(bar, "length", "Shaft bar", source)
        self.slope_limit = math.radians(_limit(slope, "angle", "Shaft slope", source) or math.degrees(0.001))
        self.deflection_limit = _limit(deflection, "length", "Shaft deflection", source)
        self.twist_limit = _limit(twist_per_m, "angle", "Shaft twist_per_m (the twist a metre of shaft may take)",
                                  source)

    def _forces(self):
        """Each gear's force on the shaft and where it acts: ((fx, fy, fz), (px, py, pz)), N and mm."""
        s = 1.0 if self.turning == "ccw" else -1.0
        out = []
        for g in self.gears:
            r = g.rating
            spec = r.mesh.a if g.role == "a" else r.mesh.b
            ft = r.ft.value
            f = -s * ft if g.role == "a" else s * ft  # along k x e: the driver is held back, the driven pushed on
            ex, ey = math.cos(g.toward), math.sin(g.toward)
            tx, ty = -ey, ex  # k x e
            hand = 1.0 if spec.hand == "right" else -1.0
            axial = -hand * f * spec.thrust_ratio
            fr = r.fr.value
            radius = r.mesh.a.pitch_d.value / 2 * spec.teeth / r.mesh.a.teeth  # where `ft` acts
            force = (f * tx - fr * ex, f * ty - fr * ey, axial)
            out.append((force, (radius * ex, radius * ey, g.z)))
        return out

    def _solve(self) -> None:
        (za, _), (zb, _) = self.bearings
        span = zb - za
        fx = fy = fz = mx = my = 0.0
        for (gx, gy, gz), (px, py, pz) in self._forces():
            fx, fy, fz = fx + gx, fy + gy, fz + gz
            dz = pz - za  # moments about bearing a's centre
            mx += py * gz - dz * gy
            my += dz * gx - px * gz
        # bearing b's reaction (rbx, rby) at span along z: moment span*k x R_b = (-span*rby, span*rbx, 0)
        rbx, rby = -my / span, mx / span
        rax, ray = -fx - rbx, -fy - rby
        self.reaction_vectors = ((rax, ray), (rbx, rby))
        radial = [math.hypot(rax, ray), math.hypot(rbx, rby)]
        if self.thrust == "cross":
            # +z thrust on the shaft is held by the bearing at the +z end
            end = 0 if (fz > 0) == (za > zb) else 1
        else:
            end = self.thrust
        axial = [0.0, 0.0]
        axial[end] = abs(fz)
        self.thrust_on = end
        self.net_thrust = fz * N
        self.reactions = tuple((radial[i] * N, axial[i] * N) for i in range(2))

    def lives(self) -> list[tuple[float, float, float]]:
        """Each bearing's (P in N, L10 in hours, s0)."""
        out = []
        for (z, spec), (fr, fa) in zip(self.bearings, self.reactions):
            c, c0 = spec.dynamic_load.value, spec.static_load.value
            fr_, fa_ = fr.value * self.load_factor, fa.value * self.load_factor
            p, _, _ = equivalent_load(fr_, fa_, c0)
            l10 = (c / p) ** 3 * 1e6 / (60 * self.speed.value) if p > 0 else math.inf
            peak_r, peak_a = fr.value * self.application, fa.value * self.application
            p0 = max(peak_r, 0.6 * peak_r + 0.5 * peak_a)
            out.append((p, l10, c0 / p0 if p0 > 0 else math.inf))
        return out

    # --- strength and stiffness (DIN 743, the stepped beam) -------------------------------------------------------

    def beam(self) -> ShaftBeam:
        """The shaft as a `shaft_strength.ShaftBeam`: its steps, the gears' forces and the bearings' reactions (the
        thrust on the bearing that takes it), the coupling's torque (what the gears leave over), the bearings as its
        pins. Needs `steps`."""
        if self.steps is None:
            raise GearError(f"{self.name}: its strength and stiffness need its steps: Shaft.of(...) reads them from "
                            f"the part, or give steps=[(z0, z1, d)]", source=self._source)
        forces = list(self._forces())
        fz = self.net_thrust.value
        for i, ((z, _), (rx, ry)) in enumerate(zip(self.bearings, self.reaction_vectors)):
            forces.append(((rx, ry, -fz if i == self.thrust_on else 0.0), (0.0, 0.0, z)))
        torques = []
        if self.coupling is not None:
            gear_t = sum(px * f[1] - py * f[0] for f, (px, py, _) in self._forces())
            torques.append((self.coupling, -gear_t))
        lo, hi = self.steps[0][0], self.steps[-1][1]
        for _, (_, _, z) in forces:
            if not lo - 1e-6 <= z <= hi + 1e-6:
                raise GearError(f"{self.name}: a load at z {z:g}mm lies off its steps ({lo:g} to {hi:g}mm)",
                                source=self._source)
        return ShaftBeam(self.steps, forces, torques, (self.bearings[0][0], self.bearings[1][0]), self.material.youngs,
                    self.material.shear)

    def _all_notches(self) -> list:
        """(kind, z, d, label, betas) of every notch: each shoulder between steps (its fillet the typed one at that
        z, else `fillet`), each keyseat, each groove."""
        steel = self.material
        d_eff = self.bar or max(d for _, _, d in self.steps)
        k1m, k1e = k1(d_eff)
        rm_d, re_d = k1m * steel.tensile, k1e * steel.yield_strength
        typed_r = {round(z, 6): r for kind, z, r in (n for n in self.notches if n[0] == "shoulder")}
        out = []
        for (a0, a1, da), (b0, b1, db) in zip(self.steps, self.steps[1:]):
            if abs(da - db) < 1e-6:
                continue
            z = a1
            r = typed_r.pop(round(z, 6), None) or self.fillet
            d, big = min(da, db), max(da, db)
            out.append(("shoulder", z, d, f"shoulder at z {z:g}mm (Ø{d:g}/{big:g}, r {r:g})",
                        circumferential_betas("shoulder", d, big, r, re_d)))
        for n in self.notches:
            if n[0] == "keyseat":
                z0, z1 = sorted(n[1:])
                d = min(section_at(self.steps, z) or math.inf for z in (z0, z1, (z0 + z1) / 2))
                if not math.isfinite(d):
                    raise GearError(f"{self.name}: its keyseat from z {z0:g} to {z1:g}mm lies off its steps",
                                    source=self._source)
                out.append(("keyseat", (z0, z1), d, f"keyseat z {z0:g} to {z1:g}mm (Ø{d:g})",
                            keyseat_betas(d, rm_d)))
            elif n[0] == "groove":
                _, z, depth, r = n
                big = section_at(self.steps, z)
                if big is None or depth >= big / 2:
                    raise GearError(f"{self.name}: its groove at z {z:g}mm lies off its steps or cuts past the "
                                    f"axis", source=self._source)
                d = big - 2 * depth
                out.append(("groove", z, d, f"groove at z {z:g}mm (Ø{d:g} in Ø{big:g}, r {r:g})",
                            circumferential_betas("groove", d, big, r, re_d)))
        return out

    def notch_results(self) -> list[NotchResult]:
        """DIN 743's reading at every notch (`shaft_strength.NotchResult`), the worst fatigue safety first."""
        beam = self.beam()
        d_eff = self.bar or max(d for _, _, d in self.steps)
        out = []
        plain = []  # each step's plain section where it bends most (beta 1): a thin shaft fails between its notches
        for z0, z1, d in self.steps:
            zs = [p for p in beam.points if z0 - 1e-9 <= p <= z1 + 1e-9]
            z = max(zs, key=lambda p: (max(math.hypot(*beam.at(p, left)[:2]) for left in (False, True)),
                                       beam.torque(p)))
            plain.append(("plain", z, d, f"plain Ø{d:g} at z {z:g}mm", (1.0, 1.0, 1.0)))
        for kind, where, d, label, betas in self._all_notches() + plain:
            if kind == "keyseat":
                z0, z1 = where
                zs = [z0, z1] + [p for p in beam.points if z0 < p < z1]
            else:
                zs = [where]
            m = t = n = 0.0
            for z in zs:
                for left in (False, True):
                    mx, my, _, nz = beam.at(z, left)
                    m, t = max(m, math.hypot(mx, my)), max(t, beam.torque(z, left))
                    if abs(nz) > abs(n):
                        n = -nz  # the section's axial force, + in tension: the -z side's forces on it reversed
            z = where if kind != "keyseat" else (where[0] + where[1]) / 2
            out.append(notch_safety(kind, z, d, label, betas, self.material, d_eff, self.roughness, m, t, n,
                                    application=self.application, peak=self.peak, reversing=self.reversing))
        return sorted(out, key=lambda r: r.fatigue)

    def stiffness(self) -> dict:
        """{"bearings": [(z, slope rad)], "gears": [(gear, z, deflection mm, slope rad)], "twist": (rad, length mm,
        z0, z1) or None}."""
        beam = self.beam()
        bent = beam.deflection()
        bearings = [(z, math.hypot(*bent[z][1])) for z, _ in self.bearings]
        gears = [(g, g.z, math.hypot(*bent[g.z][0]), math.hypot(*bent[g.z][1])) for g in self.gears]
        points = sorted({g.z for g in self.gears} | ({self.coupling} if self.coupling is not None else set()))
        twist = None
        if len(points) >= 2:
            twist = (beam.twist(points[0], points[-1]), points[-1] - points[0], points[0], points[-1])
        return {"bearings": bearings, "gears": gears, "twist": twist}

    def strength_checks(self):
        """DIN 743's fatigue and static safety at the worst notch against S_min 1.2 (every notch in the note)."""
        results = self.notch_results()
        if not results:
            return
        listed = "; ".join(f"{r.label} S {r.fatigue:.2f} / {r.static:.2f}" if math.isfinite(r.fatigue)
                           else f"{r.label} S - / {r.static:.2f}" for r in results[:4])
        duty = (f"fatigue at K_A {self.application:g} x the nominal (bending reversed, torque "
                f"{'reversed' if self.reversing else 'steady'}), static at {self.peak:g} x; {self.material.name}, "
                f"Rz {self.roughness:g}um")
        worst = results[0]
        sf = worst.fatigue
        yield check_of(f"{self.name}: fatigue (DIN 743)", sf >= DIN_743_MIN,
                       measured=f"S {sf:.2f} at the {worst.label}" if math.isfinite(sf) else "unloaded",
                       expected=f">= {DIN_743_MIN:g}",
                       note=f"{duty}: {listed} (fatigue / static)" + self._read_note(),
                       fix=f"the {worst.label}: sigma_ba {worst.bending:.0f}MPa, beta {worst.betas[1]:.2f}: a larger "
                           f"fillet radius, a larger diameter there, or a stronger steel")
        worst_s = min(results, key=lambda r: r.static)
        yield check_of(f"{self.name}: static strength (DIN 743)", worst_s.static >= DIN_743_MIN,
                       measured=f"S {worst_s.static:.2f} at the {worst_s.label}" if math.isfinite(worst_s.static)
                       else "unloaded", expected=f">= {DIN_743_MIN:g}",
                       fix=f"the {worst_s.label}: a larger diameter there, or a stronger steel")

    def stiffness_checks(self):
        """The slope at the bearings, the deflection at the gears and the twist (an information unless
        `twist_per_m=`)."""
        got = self.stiffness()
        z, worst = max(got["bearings"], key=lambda b: b[1])
        both = ", ".join(f"{math.degrees(s) * 60:.2f}' at z {zz:g}" for zz, s in got["bearings"])
        yield check_of(f"{self.name}: slope at the bearings", worst <= self.slope_limit,
                       measured=f"{math.degrees(worst) * 60:.2f} arcmin ({worst * 1000:.3f}mrad) at z {z:g}mm",
                       expected=f"<= {math.degrees(self.slope_limit) * 60:.2f} arcmin",
                       note=f"each bearing: {both} (a deep-groove ball bearing: 2 to 10 arcmin)",
                       fix="a stiffer shaft (a larger diameter between the bearings) or the bearings nearer the gears")
        rows, ok, worst_ratio = [], True, 0.0
        for g, zz, w, s in got["gears"]:
            spec = g.rating.mesh.a if g.role == "a" else g.rating.mesh.b
            limit = self.deflection_limit or 0.01 * spec.module.value
            worst_ratio = max(worst_ratio, w / limit)
            ok = ok and w <= limit
            misalign = s * g.rating.width.value * 1000
            rows.append(f"{g.label or spec.label} at z {zz:g}: {w * 1000:.1f}um against {limit * 1000:.0f}um, slope "
                        f"{s * 1000:.3f}mrad, {misalign:.1f}um across its face (f_sh; K_Hbeta "
                        f"{g.rating.face_load:g} assumed)")
        yield check_of(f"{self.name}: deflection at the gears", ok, measured=f"{worst_ratio:.2f} of the limit",
                       expected="<= 1 (0.01 m_n)" if self.deflection_limit is None else
                       f"<= {self.deflection_limit:g}mm", note="; ".join(rows),
                       fix="a stiffer shaft (a larger diameter under the gear) or the bearings nearer it")
        if got["twist"] is not None:
            angle, length, z0, z1 = got["twist"]
            rate = math.degrees(angle) / length * 1000
            limit = self.twist_limit or 0.25
            text = f"{math.degrees(angle) * 60:.1f} arcmin over {length:g}mm (z {z0:g} to {z1:g}): {rate:.2f}deg/m"
            if self.twist_limit is None:
                note = (f"info: {text}; a machine shaft's usual limit is 0.25deg/m (give twist_per_m= to check it)"
                        if rate > limit else f"{text}, within 0.25deg/m")
                yield check_of(f"{self.name}: twist", True, measured=f"{rate:.2f}deg/m", expected="info", note=note)
            else:
                yield check_of(f"{self.name}: twist", rate <= limit, measured=f"{rate:.2f}deg/m",
                               expected=f"<= {limit:g}deg/m", note=text, fix="a larger diameter between the gears")

    def _read_note(self) -> str:
        return f"; read from the model: {self.read}" if self.read else ""

    def checks(self, life=20000 * HOUR, min_static=1.0):
        """Each bearing's L10 life against `life` and its static safety s0 against `min_static`; the thrust's
        size and which bearing takes it is in the life check's note. With the shaft's steps, its strength
        (`strength_checks`) and stiffness (`stiffness_checks`) too."""
        source = caller_source()
        life = require(life, "time", "Shaft.checks life", source)
        hours = life.value / 3600
        for i, ((z, spec), (p, l10, s0)) in enumerate(zip(self.bearings, self.lives())):
            fr, fa = self.reactions[i]
            where = f"{self.name} bearing {i} ({spec.name} at z {z:g}mm)"
            loads = f"Fr {fr.value:.0f}N, Fa {fa.value:.0f}N, x{self.load_factor:g}: P {p:.0f}N"
            l10_text = "unloaded" if math.isinf(l10) else f"{l10:,.0f}h"
            yield check_of(f"{where}: L10 life", l10 >= hours, measured=l10_text, expected=f">= {hours:,.0f}h",
                           note=f"{loads}, L10 {l10_text} at {self.speed.value:.4g}rpm",
                           fix=f"{loads}: a larger bearing (C {spec.dynamic_load.value / 1000:.3g}kN now), or move "
                               f"it nearer the gear's load")
            yield check_of(f"{where}: static safety", s0 >= min_static,
                           measured=f"s0 {s0:.1f}" if s0 < 1e9 else "unloaded",
                           expected=f">= {min_static:g}", fix="a larger bearing")
        if self.steps is not None:
            yield from self.strength_checks()
            yield from self.stiffness_checks()


# --- keys ----------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class ParallelKey:
    """A DIN 6885-1 form A parallel key's section: width `b` x height `h`, the shaft's keyseat depth `t1` and the
    hub's `t2`, for shafts over `over` up to `up_to`."""

    b: Quantity
    h: Quantity
    t1: Quantity
    t2: Quantity
    over: Quantity
    up_to: Quantity
    source: Source = field(default=DIN_6885, compare=False)

    @property
    def name(self) -> str:
        return f"{self.b.value:g}x{self.h.value:g}"


PARALLEL_KEYS = tuple(ParallelKey(b * mm, h * mm, t1 * mm, t2 * mm, lo * mm, hi * mm) for lo, hi, b, h, t1, t2 in (
    (6, 8, 2, 2, 1.2, 1.0), (8, 10, 3, 3, 1.8, 1.4), (10, 12, 4, 4, 2.5, 1.8), (12, 17, 5, 5, 3.0, 2.3),
    (17, 22, 6, 6, 3.5, 2.8), (22, 30, 8, 7, 4.0, 3.3), (30, 38, 10, 8, 5.0, 3.3), (38, 44, 12, 8, 5.0, 3.3),
    (44, 50, 14, 9, 5.5, 3.8), (50, 58, 16, 10, 6.0, 4.3), (58, 65, 18, 11, 7.0, 4.4)))


def parallel_key(d) -> ParallelKey:
    """The DIN 6885-1 key for a shaft of diameter `d` (over 6 up to 65mm)."""
    source = caller_source()
    d = require(d, "length", "parallel_key d", source).value
    for k in PARALLEL_KEYS:
        if k.over.value < d <= k.up_to.value:
            return k
    raise GearError(f"parallel_key: DIN 6885-1 here covers shafts over 6 up to 65mm, got {d:g}mm", source=source)


def key_checks(d, torque, length, *, hub="steel", name: str | None = None):
    """The key for shaft `d` carrying `torque`, its straight `length` (a form A key's length less its width):
    the pressure on the hub's side, 2T / (d (h - t1) l), against 100MPa on steel (50 on cast iron)."""
    source = caller_source()
    key = parallel_key(d)
    d = require(d, "length", "key_checks d", source).value
    t = require(torque, "torque", "key_checks torque", source).to(N * m) * 1000
    l = require(length, "length", "key_checks length", source).value
    if hub not in ("steel", "cast iron"):
        raise GearError(f"key_checks hub is 'steel' or 'cast iron', got {value_text(hub)}", source=source)
    allow = 100.0 if hub == "steel" else 50.0
    p = 2 * t / (d * (key.h.value - key.t1.value) * l)
    label = name or f"key {key.name} on Ø{d:g}"
    yield check_of(f"{label}: pressure", p <= allow, measured=f"{p:.0f}MPa", expected=f"<= {allow:g}MPa ({hub} hub)",
                   note=f"{t / 1000:.3g}N·m over {l:g}mm: {p:.0f}MPa",
                   fix=f"{p:.0f}MPa: a longer key (or hub), or two keys at 180deg")


class Key(Part):
    """A DIN 6885-1 form A parallel key (round ends) for a shaft of `d`, `length` long overall: `parallel_key(d)`'s
    b x h along z, its `seat` port the middle of its bottom face (normal +y). Pressed into its shaft: joint the seat
    to the keyseat's floor with `flip=True` (`joint(self.shaft.key_seat, self.key.seat, flip=True)`); its trait "key"
    then takes it off with its shaft in the build order, through the hub it also touches. A key fitted last and
    taken off first (a coupling's, on the shaft's end): `middle=` builds it in its shaft's own axes, its seat at
    (0, d/2 - t1, middle), to place at the shaft's own placement, not jointed. Bought in, steel."""

    process = "none"
    material = "steel"
    traits = frozenset({"key"})  # `aicad.traits`
    d: Length = 25 * mm
    length: Length = 16 * mm

    def __init__(self, d=None, length=None, middle=None, **params):
        if d is not None:
            params["d"] = d
        if length is not None:
            params["length"] = length
        super().__init__(**params)
        self.middle = None if middle is None else require(middle, "length", "Key middle", caller_source())

    def build(self):
        key = parallel_key(self.d)
        at = (0 * mm, 0 * mm, 0 * mm) if self.middle is None else (0 * mm, self.d / 2 - key.t1, self.middle)
        self.floor = Datum.frame(at=at, normal="+y")
        self.body = Extrude(Sketch.slot(self.length, key.b, along="v").on(self.floor), key.h)
        self.port("seat", self.floor)
