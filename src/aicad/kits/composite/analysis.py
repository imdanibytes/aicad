"""A wound vessel's strength (the COPV, 2026-10-28): netting, the cylinder's layers sharing the pressure with a
yielding liner (autofrettage), its burst, the standards' fibre stress ratio and the liner's fatigue.

**Netting** (fibres alone, the resin and the liner carrying nothing): on the cylinder the helical plies at a carry
the axial load, sigma_h = p R / (2 t_h cos²a), and the hoop plies the rest of the hoop load, sigma_c = (p R - sigma_h
t_h sin²a) / t_c. On a dome the helical plies alone carry N_phi = p r / (2 cos gamma) along the meridian; its hoop
load N_theta = (r / cos gamma) (p - N_phi k_m) (k_m the meridian's curvature) should be the fibres' N_phi tan²a, and
the difference, over p r, is the dome's imbalance: 0 on an isotensoid, the resin's share elsewhere.

**The cylinder's layers** (`Cylinder`): the liner, the helical plies (+a and -a, balanced), the hoop and the cover
plies, each a thin ring at its own radius, share one axial strain and one radial displacement u (the hoop strain u/r
in each). The plies are linear (classical lamination: each ply's reduced stiffness turned to the axes); the liner is
elastic and perfectly plastic (von Mises in plane stress, return mapping). The pressure is stepped along a path (up to
the autofrettage pressure and back, then the working and test pressures, then on until a ply's fibre stress reaches
its wound strength: the burst), so the liner's residual compression after autofrettage is carried into every later
state.

What it leaves out: the liner's and the plies' own bending at the dome-cylinder joint and the hoop plies' drop-offs,
the neck and its thread, the dome's liner (only the cylinder is modelled), the resin's cracking (the plies' E2 is
kept whole), temperature and creep (stress rupture), and damage; and the burst is the first fibre break, a ply's
coupon strength times the wound share (`Lamina.realised`).

Pure Python: never imports OCP or aicad.kernel."""
import math
from dataclasses import dataclass

from aicad.cards._core import Source
from aicad.kits.composite.materials import CompositeError, Lamina
from aicad.kits.composite.vessel import GAP, Vessel
from aicad.kits.mech.spec import check_of

ISO_11119_2 = Source("ISO 11119-2:2020", "7.1.3 fibre stress ratio (carbon 2.4, aramid 3.1, glass 3.6: the stress at "
                     "the design minimum burst over that at 2/3 of the test pressure); 7.2.4 e) working pressure at "
                     "most 0.67 ph", "standard", url="https://cdn.standards.iteh.ai/samples/75816/"
                     "62ce7dca229f4ebf9a4ce4b47310e63c/ISO-11119-2-2020.pdf",
                     note="read from the standard's public sample")
BURST = Source("ISO 11119-2 and EN 12245, the minimum burst pressure", "at least twice the test pressure; the failure "
               "in the cylinder's side wall", "typical",
               note="from memory (the sample stops before the clause); DOT-CFFC asks 3.4 x the service pressure for "
                    "carbon and a side-wall failure (read: PHMSA's FRP-1 CFFC form)")
LINER_LIMITS = Source("a load-sharing liner's stress limits", "after autofrettage: compression at zero pressure at "
                      "most 0.95 of the yield (no reverse yield), the stress at the working pressure at most 0.6 of "
                      "it, and the test pressure below the autofrettage pressure", "typical",
                      note="from memory: the limits DOT-CFFC, NGV2 and the COPV literature put on aluminium liners")
CYCLES = Source("pressure cycling", "DOT-CFFC 10 000 cycles at the service pressure and 30 at the test pressure "
                "(read: PHMSA's FRP-1 CFFC form); ISO 11119-2 8.5.5 cycles to the test pressure (from memory)",
                "typical")
FIBRE_RATIO = {"carbon_epoxy": 2.4, "aramid_epoxy": 3.1, "glass_epoxy": 3.6}


# --- netting --------------------------------------------------------------------------------------------------------
def _mid(vessel: Vessel) -> float:
    """The composite's mid radius on the cylinder (mm)."""
    inner = vessel.radius + GAP
    outer = (vessel.cover_r()[1] if vessel.cover else vessel.hoop_r()[1] if vessel.hoop else
             inner + vessel.helical.total)
    return (inner + outer) / 2


def netting(vessel: Vessel, p: float) -> dict:
    """The fibre stresses (MPa) at a pressure `p` (MPa) by netting: `helical` and `hoop` on the cylinder, `dome` the
    helical plies' highest on the dome, and `imbalance`, the dome's largest (N_theta - N_phi tan²a) / (p r) outside a
    band width of its opening."""
    R = _mid(vessel)
    a = vessel.angle()
    th = vessel.helical.total
    s_h = p * R / (2 * th * math.cos(a) ** 2)
    s_c = (p * R - s_h * th * math.sin(a) ** 2) / vessel.hoop.total if vessel.hoop else math.inf
    dome = vessel.dome
    worst, imbalance = 0.0, 0.0
    for (r, _), g, k in zip(dome.points, dome.gamma, dome.curvature):
        if r < dome.polar + vessel.band or math.cos(g) < 1e-6:
            continue
        al = vessel.angle(r)
        n_phi = p * r / (2 * math.cos(g))
        worst = max(worst, n_phi / (vessel.helical_t(r) * math.cos(al) ** 2))
        n_theta = r / math.cos(g) * (p - n_phi * k)
        imbalance = max(imbalance, abs(n_theta - n_phi * math.tan(al) ** 2) / (p * r), key=abs)
    return {"helical": s_h, "hoop": s_c, "dome": worst, "imbalance": imbalance}


def bridging(vessel: Vessel) -> tuple[float, float]:
    """The least normal curvature (1/mm) of the helical fibres' path over the mandrel, and the radius where it is:
    k_m cos²a + (cos gamma / r) sin²a. Below 0 the fibres lift off the surface (they bridge a hollow)."""
    dome = vessel.dome
    least, where = math.inf, dome.radius
    for (r, _), g, k in zip(dome.points, dome.gamma, dome.curvature):
        if r < dome.polar + vessel.band:
            continue
        al = vessel.angle(r)
        kn = k * math.cos(al) ** 2 + math.cos(g) / r * math.sin(al) ** 2
        if kn < least:
            least, where = kn, r
    return least, where


# --- the cylinder's layers ------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class WallLayer:
    """One ring of the cylinder's wall: `name`, its mid radius `r` and thickness `t` (mm), and its lamina and fibre
    angle from the axis (radians; None for the liner)."""

    name: str
    r: float
    t: float
    lamina: Lamina | None = None
    angle: float = 0.0


def _qbar(lamina: Lamina, a: float) -> tuple[float, float, float]:
    """A balanced pair of plies at +a and -a from the axis: their stiffness in the axes (Q11, Q12, Q22, MPa); the
    shear couplings cancel."""
    q11, q22, q12, q66 = lamina.q()
    c, s = math.cos(a), math.sin(a)
    c2, s2 = c * c, s * s
    Q11 = q11 * c2 * c2 + 2 * (q12 + 2 * q66) * s2 * c2 + q22 * s2 * s2
    Q22 = q11 * s2 * s2 + 2 * (q12 + 2 * q66) * s2 * c2 + q22 * c2 * c2
    Q12 = (q11 + q22 - 4 * q66) * s2 * c2 + q12 * (s2 * s2 + c2 * c2)
    return Q11, Q12, Q22


def fibre_stress(lamina: Lamina, a: float, ex: float, et: float) -> float:
    """The stress along the fibres (MPa) of a ply at `a` from the axis, under axial and hoop strains `ex`, `et`."""
    q11, _, q12, _ = lamina.q()
    c2, s2 = math.cos(a) ** 2, math.sin(a) ** 2
    e1, e2 = ex * c2 + et * s2, ex * s2 + et * c2
    return q11 * e1 + q12 * e2


@dataclass(frozen=True)
class State:
    """The cylinder at pressure `p` (MPa): its axial strain, radial displacement (mm), the liner's axial and hoop
    stress (MPa) and plastic strain so far, and each ply family's fibre stress (MPa)."""

    p: float
    ex: float
    u: float
    liner: tuple[float, float]
    plastic: tuple[float, float]
    fibres: dict

    @property
    def mises(self) -> float:
        """The liner's von Mises stress (MPa)."""
        sx, st = self.liner
        return math.sqrt(max(sx * sx - sx * st + st * st, 0.0))


class VesselCylinder:
    """The vessel's cylinder as rings sharing the pressure (the module's docstring)."""

    def __init__(self, vessel: Vessel):
        self.vessel = vessel
        metal = vessel.liner.metal
        self.metal = metal
        R = vessel.radius
        self.inner = R - vessel.liner.wall  # the pressure acts here
        layers = [WallLayer("liner", R - vessel.liner.wall / 2, vessel.liner.wall)]
        r = R + GAP
        layers.append(WallLayer("helical", r + vessel.helical.total / 2, vessel.helical.total, vessel.helical.lamina,
                            vessel.angle()))
        if vessel.hoop:
            r0 = vessel.hoop_r()[0]
            layers.append(WallLayer("hoop", r0 + vessel.hoop.total / 2, vessel.hoop.total, vessel.hoop.lamina, math.pi / 2))
        if vessel.cover:
            r0 = vessel.cover_r()[0]
            layers.append(WallLayer("cover", r0 + vessel.cover.total / 2, vessel.cover.total, vessel.cover.lamina,
                                math.pi / 2))
        self.layers = layers
        e, nu = metal.e, metal.nu
        f = e / (1 - nu * nu)
        self.d = ((f, f * nu), (f * nu, f))  # the liner's plane-stress stiffness (axial, hoop)

    # the liner's return mapping: von Mises in plane stress, perfectly plastic
    def _liner(self, sigma, plastic, ex, et):
        """The liner's stress and plastic strain for total strains (ex, et), from its committed state."""
        (d11, d12), (_, d22) = self.d
        ee = (ex - plastic[0], et - plastic[1])
        trial = (d11 * ee[0] + d12 * ee[1], d12 * ee[0] + d22 * ee[1])
        y = self.metal.yield_

        def mises(s):
            return math.sqrt(max(s[0] * s[0] - s[0] * s[1] + s[1] * s[1], 0.0))

        if mises(trial) <= y:
            return trial, plastic

        def stress(lam):
            # (I + lam D M) s = trial, M = [[1, -1/2], [-1/2, 1]]
            a11 = 1 + lam * (d11 * 1 + d12 * -0.5)
            a12 = lam * (d11 * -0.5 + d12 * 1)
            a21 = lam * (d12 * 1 + d22 * -0.5)
            a22 = 1 + lam * (d12 * -0.5 + d22 * 1)
            det = a11 * a22 - a12 * a21
            return ((a22 * trial[0] - a12 * trial[1]) / det, (a11 * trial[1] - a21 * trial[0]) / det)

        lo, hi = 0.0, 1.0 / d11
        while mises(stress(hi)) > y:
            hi *= 2
        for _ in range(80):
            mid = (lo + hi) / 2
            if mises(stress(mid)) > y:
                lo = mid
            else:
                hi = mid
        s = stress(hi)
        dp = (hi * (s[0] - 0.5 * s[1]), hi * (s[1] - 0.5 * s[0]))
        return s, (plastic[0] + dp[0], plastic[1] + dp[1])

    def _forces(self, ex, u, sigma, plastic):
        """The axial force over 2 pi and the hoop force per length (N/mm) the rings carry at (ex, u), and the liner's
        state there."""
        fa = fh = 0.0
        liner_state = None
        for layer in self.layers:
            et = u / layer.r
            if layer.lamina is None:
                s, pl = self._liner(sigma, plastic, ex, et)
                liner_state = (s, pl)
                sx, st = s
            else:
                Q11, Q12, Q22 = _qbar(layer.lamina, layer.angle)
                sx, st = Q11 * ex + Q12 * et, Q12 * ex + Q22 * et
            fa += sx * layer.t * layer.r
            fh += st * layer.t
        return fa, fh, liner_state

    def _solve(self, p, guess, sigma, plastic):
        """(ex, u) carrying pressure `p`: Newton on the two equilibria, by a finite-difference Jacobian."""
        ri = self.inner
        target = (p * ri * ri / 2, p * ri)
        ex, u = guess
        for _ in range(60):
            fa, fh, _ = self._forces(ex, u, sigma, plastic)
            ra, rh = fa - target[0], fh - target[1]
            if abs(ra) < 1e-6 * (1 + abs(target[0])) and abs(rh) < 1e-6 * (1 + abs(target[1])):
                break
            h1, h2 = 1e-8, 1e-8 * self.inner
            fa1, fh1, _ = self._forces(ex + h1, u, sigma, plastic)
            fa2, fh2, _ = self._forces(ex, u + h2, sigma, plastic)
            j11, j21 = (fa1 - fa) / h1, (fh1 - fh) / h1
            j12, j22 = (fa2 - fa) / h2, (fh2 - fh) / h2
            det = j11 * j22 - j12 * j21
            ex -= (j22 * ra - j12 * rh) / det
            u -= (j11 * rh - j21 * ra) / det
        return ex, u

    def path(self, pressures: list[float], step: float = 0.5) -> list[State]:
        """The states at each pressure of `pressures` (MPa), stepped there from 0 by at most `step` MPa, the liner's
        plastic strain carried along."""
        sigma, plastic = (0.0, 0.0), (0.0, 0.0)
        ex, u, p = 0.0, 0.0, 0.0
        out = []
        for target in pressures:
            n = max(1, math.ceil(abs(target - p) / step))
            for i in range(1, n + 1):
                q = p + (target - p) * i / n
                ex, u = self._solve(q, (ex, u), sigma, plastic)
                _, _, (sigma, plastic) = self._forces(ex, u, sigma, plastic)
            p = target
            out.append(self._state(p, ex, u, sigma, plastic))
        return out

    def _state(self, p, ex, u, sigma, plastic) -> State:
        fibres = {layer.name: fibre_stress(layer.lamina, layer.angle, ex, u / layer.r) for layer in self.layers
                  if layer.lamina is not None}
        return State(p, ex, u, sigma, plastic, fibres)

    def burst(self, after: list[float], step: float = 0.5, limit: float = 1000.0) -> tuple[float, str]:
        """The pressure (MPa) at which a ply first reaches its wound strength along its fibres, and which (`"hoop"`
        ...), loading on from zero after the pressures `after` (the autofrettage cycle)."""
        sigma, plastic = (0.0, 0.0), (0.0, 0.0)
        ex, u, p = 0.0, 0.0, 0.0
        for target in [*after, 0.0]:
            n = max(1, math.ceil(abs(target - p) / step))
            for i in range(1, n + 1):
                q = p + (target - p) * i / n
                ex, u = self._solve(q, (ex, u), sigma, plastic)
                _, _, (sigma, plastic) = self._forces(ex, u, sigma, plastic)
            p = target
        prev = self._state(p, ex, u, sigma, plastic)
        while p < limit:
            q = p + step
            ex, u = self._solve(q, (ex, u), sigma, plastic)
            _, _, (sigma, plastic) = self._forces(ex, u, sigma, plastic)
            state = self._state(q, ex, u, sigma, plastic)
            broken = []  # how far through the step each ply breaks in it, and which: the first is the burst
            for layer in self.layers:
                if layer.lamina is not None and state.fibres[layer.name] >= layer.lamina.strength:
                    a, b = prev.fibres[layer.name], state.fibres[layer.name]
                    broken.append(((layer.lamina.strength - a) / (b - a) if b > a else 1.0, layer.name))
            if broken:
                w, name = min(broken)
                return p + step * w, name
            prev, p = state, q
        raise CompositeError(f"no ply breaks below {limit:g}MPa: the cylinder's plies or their strengths are wrong")


# --- the checks -----------------------------------------------------------------------------------------------------
def _bar(p: float) -> str:
    return f"{p * 10:.0f}bar"


def vessel_checks(vessel: Vessel, *, working: float, test: float, autofrettage: float, burst: float | None = None,
                  cycles: int = 10000, name: str = "vessel"):
    """The vessel's checks (pressures in MPa): yields each `Check`."""
    burst = 2 * test if burst is None else burst
    cyl = VesselCylinder(vessel)
    zero, work, proof = 0.0, working, test
    states = cyl.path([autofrettage, zero, work, zero, proof, zero, burst])
    s_auto, s_zero, s_work, _, s_test, _, s_burst = states
    y = vessel.liner.metal.yield_
    fails, where = cyl.burst([autofrettage])
    net = netting(vessel, 1.0)
    net_burst = min(vessel.helical.lamina.strength / net["helical"],
                    vessel.hoop.lamina.strength / net["hoop"] if vessel.hoop else math.inf)

    # the burst: the first ply to break, against the design minimum
    yield check_of(f"{name}: burst", fails >= burst, measured=_bar(fails), expected=f">= {_bar(burst)}",
                   fix="more hoop or helical plies, or a stronger fibre",
                   note=f"the {where} plies break first (their fibres at {_lamina_of(cyl, where).strength:.0f}MPa, "
                        f"{_lamina_of(cyl, where).realised:.0%} of the coupon's); netting (fibres alone) "
                        f"{_bar(net_burst)}; {BURST.where} ({BURST.title}, {BURST.kind})")
    # a side-wall burst: the hoop plies break before the helical ones, so it splits along, not across or at a dome
    if vessel.hoop:
        hel = s_burst.fibres["helical"] / vessel.helical.lamina.strength
        hoo = s_burst.fibres["hoop"] / vessel.hoop.lamina.strength
        yield check_of(f"{name}: side-wall failure", hoo > hel, measured=f"hoop {hoo:.0%}, helical {hel:.0%} of "
                       "their strength", expected=f"the hoop's the higher at {_bar(burst)}",
                       fix="fewer hoop plies or more helical ones, so the hoop plies break first",
                       note=f"at the design burst, {_bar(burst)}; a burst that starts in the helical plies can open a "
                            "dome")
    # the fibre stress ratio, ISO 11119-2 7.1.3
    need = FIBRE_RATIO.get(vessel.helical.lamina.material)
    if need is not None:
        s_ref = cyl.path([autofrettage, zero, 2 * test / 3])[-1]
        ratios = {k: s_burst.fibres[k] / s_ref.fibres[k] for k in s_ref.fibres
                  if _lamina_of(cyl, k).material == vessel.helical.lamina.material and s_ref.fibres[k] > 0}
        least = min(ratios, key=ratios.get)
        yield check_of(f"{name}: fibre stress ratio", ratios[least] >= need, measured=f"{ratios[least]:.2f}",
                       expected=f">= {need:g}", fix="more plies of fibre (the stress at 2/3 of the test pressure "
                       "lower) or a later autofrettage",
                       note=f"the {least} plies' fibre stress at {_bar(burst)} over that at {_bar(2 * test / 3)}: "
                            + ", ".join(f"{k} {v:.2f}" for k, v in ratios.items())
                            + f" ({ISO_11119_2.title} 7.1.3, read)")
    # the liner through its autofrettage
    yield check_of(f"{name}: autofrettage", autofrettage > test and s_auto.plastic != (0.0, 0.0),
                   measured=f"{_bar(autofrettage)}, the liner's hoop plastic strain "
                            f"{s_auto.plastic[1] * 100:.2f}%", expected=f"above the test pressure, {_bar(test)}, "
                   "yielding the liner", fix="an autofrettage pressure above the test pressure that yields the liner",
                   note="the liner yields and is left in compression by the plies when the pressure comes off")
    yield check_of(f"{name}: liner at zero", s_zero.mises <= 0.95 * y and s_zero.plastic == s_auto.plastic,
                   measured=f"{s_zero.mises:.0f}MPa (hoop {s_zero.liner[1]:.0f}, axial {s_zero.liner[0]:.0f})",
                   expected=f"<= {0.95 * y:.0f}MPa, no reverse yield", fix="a lower autofrettage pressure, or "
                   "a thicker liner", note=f"0.95 x {y:g}MPa ({LINER_LIMITS.title}, {LINER_LIMITS.kind})")
    yield check_of(f"{name}: liner at working pressure", s_work.mises <= 0.6 * y,
                   measured=f"{s_work.mises:.0f}MPa (hoop {s_work.liner[1]:.0f}, axial {s_work.liner[0]:.0f})",
                   expected=f"<= {0.6 * y:.0f}MPa", fix="a higher autofrettage pressure or more plies",
                   note=f"at {_bar(working)}: 0.6 x {y:g}MPa ({LINER_LIMITS.title}, {LINER_LIMITS.kind})")
    yield check_of(f"{name}: liner at test pressure", s_test.plastic == s_auto.plastic,
                   measured=f"{s_test.mises:.0f}MPa", expected=f"elastic, below {y:g}MPa",
                   fix="a higher autofrettage pressure", note=f"at {_bar(test)}: no yield beyond the autofrettage's")
    # the liner's fatigue, cycled from zero
    metal = vessel.liner.metal

    def life(top: State) -> float:
        """Cycles from zero to `top`: the liner's hoop stress swings from its residual to its peak."""
        smax, smin = top.liner[1], s_zero.liner[1]
        return metal.life(smax, (smax - smin) / 2)

    n_test, n_work = life(s_test), life(s_work)
    yield check_of(f"{name}: liner fatigue", n_test >= cycles, measured=f"{_count(n_test)} cycles to {_bar(test)}",
                   expected=f">= {cycles:,}", fix="a higher autofrettage pressure (more residual compression) or a "
                   "thicker liner",
                   note=f"{_count(n_work)} cycles to {_bar(working)}; the hoop stress's swing from zero on "
                        f"{metal.name} fatigue (Basquin, {metal.source.kind}), smooth metal: the neck's thread and the "
                        f"dome are not modelled ({CYCLES.where})")
    # the domes
    yield check_of(f"{name}: dome shape", abs(net["imbalance"]) <= 0.05,
                   measured=f"{net['imbalance']:+.1%} of p r", expected="within ±5% (the netting dome's 0)",
                   fix="Dome.isotensoid for the opening, or hoop plies on the dome",
                   note=f"the helical plies' hoop load against the dome's own, worst outside a band width of the "
                        f"opening; the plies' stress on the dome at most {net['dome'] / net['helical']:.0%} of the "
                        "cylinder's")
    kn, at = bridging(vessel)
    yield check_of(f"{name}: no bridging", kn >= 0, measured=f"{kn:.2e}/mm at r {at:.1f}mm", expected=">= 0",
                   fix="a dome with no hollow, or a wider opening (a steeper winding angle)",
                   note="the helical fibres' normal curvature on the liner; below 0 they lift off it")


def _lamina_of(cyl: VesselCylinder, name: str) -> Lamina:
    return next(layer.lamina for layer in cyl.layers if layer.name == name)


def _count(n: float) -> str:
    return "unlimited" if math.isinf(n) or n > 1e9 else f"{n:,.0f}"
