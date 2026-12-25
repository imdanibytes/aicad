"""A wound vessel's strength (the COPV, 2026-10-28): netting, the whole wall sharing the pressure with a yielding liner
(autofrettage) and cracking resin, its burst, how much it stretches for good, the standards' fibre stress ratio and
the liner's fatigue.

**Netting** (fibres alone, the resin and the liner carrying nothing): on the cylinder the helical plies at a carry
the axial load, sigma_h = p R / (2 t_h cos²a), and the hoop plies the rest of the hoop load, sigma_c = (p R - sigma_h
t_h sin²a) / t_c. On a dome the helical plies alone carry N_phi = p r / (2 cos gamma) along the meridian; its hoop
load N_theta = (r / cos gamma) (p - N_phi k_m) (k_m the meridian's curvature) should be the fibres' N_phi tan²a, and
the difference, over p r, is the dome's imbalance: 0 on an isotensoid, the resin's and the liner's share elsewhere.

**The wall** (`VesselShell`): the liner and its plies as one shell along the whole meridian, both ends included
(`aicad.kits.composite.shell`), each helical ply at its own angle and thickness on the domes and the hoop plies where
they stop. The liner yields; the plies are linear along their fibres, and where the stress across them passes the
lamina's `yt` the resin cracks and carries nothing across them again (a real one still carries a little: the burst is
read on the weak side, and how far the vessel stretches lies between this and `cracks=False`). The wall starts as
winding leaves it: cooled from the `cure`, the liner shrinking more than the plies, and the fibres wound under
`tension`. The pressure is stepped along a path (up to the autofrettage pressure and back, then on), so the liner's
plastic strain and the cracks are carried into every later state.
The burst is where a ply's fibre stress (its mean through the ply) first reaches its wound strength, anywhere on the
vessel.

What it leaves out: the metal inside a band's width of each opening, held as a stiff boss; the neck and its thread; the
liner and the plies pulling apart; the order in which helical and hoop plies alternate (all the helical ones lie under
all the hoop ones); temperature in service and creep (stress rupture); and a ply's strength is a coupon's times the
wound share (`Lamina.realised`).

Never imports OCP or aicad.kernel."""
import math
from dataclasses import dataclass

from aicad.cards import Source
from aicad.kits.composite.materials import CompositeError
from aicad.kits.composite.vessel import GAP, ROOM, Vessel
from aicad.checks import check_of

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
    worst, imbalance = 0.0, 0.0
    for dome in {vessel.aft, vessel.dome}:
        for (r, _), g, k in zip(dome.points, dome.gamma, dome.curvature):
            if r < dome.polar + vessel.band or math.cos(g) < 1e-6:
                continue
            al = vessel.angle(r, dome)
            n_phi = p * r / (2 * math.cos(g))
            worst = max(worst, n_phi / (vessel.helical_t(r, dome) * math.cos(al) ** 2))
            n_theta = r / math.cos(g) * (p - n_phi * k)
            imbalance = max(imbalance, (n_theta - n_phi * math.tan(al) ** 2) / (p * r), key=abs)
    return {"helical": s_h, "hoop": s_c, "dome": worst, "imbalance": imbalance}


def bridging(vessel: Vessel) -> tuple[float, float]:
    """The least normal curvature (1/mm) of the helical fibres' path over the mandrel, and the radius where it is:
    k_m cos²a + (cos gamma / r) sin²a. Below 0 the fibres lift off the surface (they bridge a hollow)."""
    least, where = math.inf, vessel.radius
    for dome in {vessel.aft, vessel.dome}:
        for (r, _), g, k in zip(dome.points, dome.gamma, dome.curvature):
            if r < dome.polar + vessel.band:
                continue
            al = vessel.angle(r, dome)
            kn = k * math.cos(al) ** 2 + math.cos(g) / r * math.sin(al) ** 2
            if kn < least:
                least, where = kn, r
    return least, where


# --- the wall --------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class State:
    """The vessel at pressure `p` (MPa). At the middle of the cylinder: its axial strain `ex` and radial displacement
    `u` (mm) from its size as wound, the liner's axial and hoop stress (MPa) and plastic strain so far, and each ply
    family's fibre stress (MPa). Of the whole vessel: each family's `highest` fibre stress and the height z (mm) where
    it is, and the volumes (mm³) `held` inside and `within` its outside, both but for a constant."""

    p: float
    ex: float
    u: float
    liner: tuple[float, float]
    plastic: tuple[float, float]
    fibres: dict
    highest: dict
    held: float
    within: float

    @property
    def mises(self) -> float:
        """The liner's von Mises stress (MPa)."""
        sx, st = self.liner
        return math.sqrt(max(sx * sx - sx * st + st * st, 0.0))


@dataclass(frozen=True)
class Stretch:
    """How far a new vessel's volume (mm³) grows under a pressure and how much of that it keeps: `gained` and `kept` of
    what it holds, and `outside_gained` and `outside_kept` of the water it displaces, which a water-jacket test
    measures (more, by what the cracks in the resin open)."""

    p: float
    gained: float
    kept: float
    outside_gained: float
    outside_kept: float

    @property
    def share(self) -> float:
        """The share of the growth a water-jacket test reads as permanent."""
        return self.outside_kept / self.outside_gained


class VesselShell:
    """The vessel's wall as one shell of layers along its meridian (the module's docstring), `names` its ply families
    from the liner out. The resin cracks unless `cracks` is False: a cracked ply is read as carrying nothing across its
    fibres, where a real one still carries some, so the wall it makes is the weakest and stretches the furthest."""

    def __init__(self, vessel: Vessel, *, cracks: bool = True):
        import numpy as np

        self.vessel, self.cracks = vessel, cracks
        plies = [("helical", vessel.helical), ("hoop", vessel.hoop), ("cover", vessel.cover)]
        self.plies = {name: p for name, p in plies if p is not None}
        thick = vessel.liner.wall + sum(p.total for p in self.plies.values())
        size = min(math.sqrt(vessel.radius * thick) / 12, vessel.radius / 20)  # a bend dies out over sqrt(R t)
        ends = [self._end(d, size) for d in (vessel.aft, vessel.dome)]
        n = max(2, math.ceil(vessel.length / size))
        (ra, za, ga), (rf, zf, gf) = ends
        middle = np.linspace(0, vessel.length, n + 1)[1:-1] if vessel.length > 0 else np.empty(0)
        first = 0 if vessel.length > 0 else 1  # no cylinder: the domes share their equator
        r = np.r_[ra[::-1], np.full(len(middle), vessel.radius), rf[first:]]
        z = np.r_[-za[::-1], middle, vessel.length + zf[first:]]
        g = np.r_[-ga[::-1], 0 * middle, gf[first:]]
        self.r, self.z = (r[1:] + r[:-1]) / 2, (z[1:] + z[:-1]) / 2
        self._ends = np.minimum(z[1:], z[:-1]), np.maximum(z[1:], z[:-1])
        self.mid = int(np.abs(self.z - vessel.length / 2).argmin())
        self.at = r, z, g
        # small steps on the way to a pressure it has not seen: a twentieth of the fibres' burst alone
        net = netting(vessel, 1.0)
        self.step = min(p.lamina.strength / net[name] for name, p in self.plies.items() if name in net) / 20

    def _end(self, dome, size: float):
        """A dome's meridian from the equator to a band's width out from its opening, a node about every `size`."""
        import numpy as np

        pts = np.array(dome.points)
        s = np.r_[0.0, np.cumsum(np.hypot(*np.diff(pts, axis=0).T))]
        out = np.nonzero(pts[:, 0] < dome.polar + self.vessel.band)[0]
        top = s[out[0]] if len(out) else s[-1]
        at = np.linspace(0, top, max(8, math.ceil(top / size)) + 1)
        return np.interp(at, s, pts[:, 0]), np.interp(at, s, pts[:, 1]), np.interp(at, s, dome.gamma)

    def _start(self) -> None:
        """The wall as cured, at no pressure."""
        import numpy as np

        from aicad.kits.composite.shell import LayeredShell, WallMetal, WallPly

        v, metal, cooled = self.vessel, self.vessel.liner.metal, ROOM - self.vessel.cure
        domes = [v.aft if z < v.length / 2 else v.dome for z in self.z]
        wall = np.array([v.wall(r, d) for r, d in zip(self.r, domes)])
        layers = [WallMetal(-wall, 0 * wall, metal.e, metal.nu, metal.yield_, metal.plastic_slope, metal.a * cooled)]
        # the helical angle on the cylinder goes evenly from one end's to the other's
        along = np.clip(self.z / v.length, 0, 1) if v.length > 0 else np.zeros(len(self.z))
        aft, fore = v.angle(dome=v.aft), v.angle()
        turns = np.array([aft + (fore - aft) * k if 0 < k < 1 else v.angle(r, d)
                          for k, r, d in zip(along, self.r, domes)])
        self.shown = {}
        lo = 0 * wall
        for name, plies in self.plies.items():
            if name == "helical":
                t, angle = np.array([v.helical_t(r, d) for r, d in zip(self.r, domes)]), turns
            else:
                t, angle = self._cover_of(name, plies), np.full(len(self.z), math.pi / 2)
            m = plies.lamina
            self.shown[name] = t > 0.02 * t.max()
            t = np.maximum(t, 1e-6 * v.radius)
            pull = v.tension / m.e1
            layers.append(WallPly(lo, lo + t, angle, m.e1, m.e2, m.g12, m.nu12, m.yt if self.cracks else math.inf,
                              m.a1 * cooled - pull, m.a2 * cooled + m.nu12 * pull))
            lo = lo + t
        self.shell = LayeredShell(*self.at, layers)
        self.top = 0.0
        self._load(0.0)

    def _cover_of(self, name: str, plies):
        """A hoop or cover band's thickness (mm) on each element: its plies over the share of it each covers."""
        import numpy as np

        low, high = self._ends
        t = np.zeros(len(low))
        for k in range(plies.count):
            z0, z1 = self.vessel.span(name, k)
            t += plies.thickness * np.clip((np.minimum(high, z1) - np.maximum(low, z0)) / (high - low), 0, 1)
        return t

    def _load(self, p: float) -> None:
        from aicad.kits.composite.shell import WallUnsolved

        try:
            back = min(p, self.top)
            if self.shell.p != back:
                self.shell.load(back, max(self.top / 3, self.step))  # where it has been before, by long steps
            self.shell.load(p, self.step)
        except WallUnsolved as e:
            raise CompositeError(f"the vessel's wall gives way at {e.p:.4g}MPa: aicad finds no balance past it, on the "
                                 f"way to {p:.4g}MPa", source=self.vessel.source) from None
        self.top = max(self.top, p)

    def _fibres(self) -> dict:
        return {name: self.shell.fibres(k) for k, name in enumerate(self.plies, 1)}

    def _state(self) -> State:
        s, i = self.shell, self.mid
        w = s.weight[i, s.span[0]]
        w = w / w.sum()
        fibres, highest = self._fibres(), {}
        for name, f in fibres.items():
            most = f[self.shown[name]].max()
            k = int((self.shown[name] & (f >= most - 1e-6 * abs(most))).argmax())  # of two alike ends, the aft one
            highest[name] = (float(f[k]), float(self.z[k]))
        held, within = s.volumes()
        return State(s.p, float(s.es[i, s.span[0].stop - 1]), float(s.moved[3 * i] + s.moved[3 * i + 3]) / 2,
                     tuple(float(x) for x in w @ s.stress[i, s.span[0]]),
                     tuple(float(x) for x in w @ s.plastic[i, s.span[0]]),
                     {name: float(f[i]) for name, f in fibres.items()}, highest, held, within)

    def path(self, pressures: list[float]) -> list[State]:
        """A new vessel's states at each pressure of `pressures` (MPa), taken there one after another."""
        self._start()
        out = []
        for p in pressures:
            self._load(p)
            out.append(self._state())
        return out

    def stretch(self, p: float) -> Stretch:
        """What a new vessel's first pressure `p` (MPa) does to its volume."""
        new, up, down = self.path([0.0, p, 0.0])
        return Stretch(p, up.held - new.held, down.held - new.held, up.within - new.within, down.within - new.within)

    def burst(self, after: list[float], limit: float = 1000.0) -> tuple[float, str, float]:
        """The pressure (MPa) at which a ply first reaches its wound strength along its fibres, loading a new vessel on
        from zero after the pressures `after` (the autofrettage cycle); which family's (`"hoop"` ...), and the height z
        (mm) where it does."""
        self.path([*after, 0.0])
        prev, p = self._fibres(), 0.0
        while p < limit:
            self._load(p + self.step)
            now = self._fibres()
            broken = []  # how far through the step each place breaks in it: the first is the burst
            for name, f in now.items():
                strong = self.plies[name].lamina.strength
                for k in (self.shown[name] & (f >= strong)).nonzero()[0]:
                    a, b = prev[name][k], f[k]
                    broken.append((round((strong - a) / (b - a), 6) if b > a else 1.0, name, float(self.z[k])))
            if broken:
                w, name, z = min(broken)
                return float(p + self.step * max(w, 0.0)), name, z
            prev, p = now, p + self.step
        raise CompositeError(f"no ply breaks below {limit:g}MPa: the vessel's plies or their strengths are wrong")


# --- the checks -----------------------------------------------------------------------------------------------------
def _bar(p: float) -> str:
    return f"{p * 10:.0f}bar"


def vessel_checks(vessel: Vessel, *, working: float, test: float, autofrettage: float, burst: float | None = None,
                  cycles: int = 10000, name: str = "vessel"):
    """The vessel's checks (pressures in MPa): yields each `Check`."""
    burst = 2 * test if burst is None else burst
    shell = VesselShell(vessel)
    y = vessel.liner.metal.yield_
    fails, where, at = shell.burst([autofrettage])
    s_new, s_auto, s_zero, s_work, s_ref, s_test, s_burst = shell.path(
        [0.0, autofrettage, 0.0, working, 2 * test / 3, test, min(burst, fails)])
    first = shell.plies[where].lamina
    whole = VesselShell(vessel, cracks=False).stretch(autofrettage)
    kept = [k / 1000 for k in (whole.kept, s_zero.held - s_new.held)]
    net = netting(vessel, 1.0)
    net_burst = min(vessel.helical.lamina.strength / net["helical"],
                    vessel.hoop.lamina.strength / net["hoop"] if vessel.hoop else math.inf)

    # the burst: the first ply to break, against the design minimum
    yield check_of(f"{name}: burst", fails >= burst, measured=_bar(fails), expected=f">= {_bar(burst)}",
                   fix="more hoop or helical plies, or a stronger fibre",
                   note=f"the {where} plies break first, {_place(vessel, at)} (their fibres at {first.strength:.0f}MPa, "
                        f"{first.realised:.0%} of the coupon's); netting (fibres alone) "
                        f"{_bar(net_burst)}; {BURST.where} ({BURST.title}, {BURST.kind})")
    # a side-wall burst: a hoop ply breaks first, on the cylinder, so it splits along, not across or at a dome
    if vessel.hoop:
        most = {k: (f / shell.plies[k].lamina.strength, z) for k, (f, z) in s_burst.highest.items()}
        yield check_of(f"{name}: side-wall failure", where != "helical" and 0 <= at <= vessel.length,
                       measured=f"the {where} plies, {_place(vessel, at)}", expected="hoop plies, on the cylinder",
                       fix="more helical plies, or hoop plies that reach further over the domes (Plies(reach=)), so the "
                           "hoop plies on the cylinder break first",
                       note=f"at {_bar(s_burst.p)} each is at most at " + ", ".join(
                           f"{k} {f:.0%} of its strength ({_place(vessel, z)})" for k, (f, z) in most.items())
                            + "; a burst that starts in the helical plies can open a dome")
    # the fibre stress ratio, ISO 11119-2 7.1.3
    need = FIBRE_RATIO.get(vessel.helical.lamina.material)
    if need is not None:
        ratios = {k: s_burst.fibres[k] / s_ref.fibres[k] for k in s_ref.fibres
                  if shell.plies[k].lamina.material == vessel.helical.lamina.material and s_ref.fibres[k] > 0}
        least = min(ratios, key=ratios.get)
        yield check_of(f"{name}: fibre stress ratio", ratios[least] >= need, measured=f"{ratios[least]:.2f}",
                       expected=f">= {need:g}", fix="more plies of fibre (the stress at 2/3 of the test pressure "
                       "lower) or a later autofrettage",
                       note=f"the {least} plies' fibre stress at {_bar(s_burst.p)} over that at {_bar(2 * test / 3)}: "
                            + ", ".join(f"{k} {v:.2f}" for k, v in ratios.items())
                            + f" ({ISO_11119_2.title} 7.1.3, read)")
    # the liner through its autofrettage
    yield check_of(f"{name}: autofrettage", autofrettage > test and s_auto.plastic != (0.0, 0.0),
                   measured=f"{_bar(autofrettage)}, the liner's hoop plastic strain "
                            f"{s_auto.plastic[1] * 100:.2f}%", expected=f"above the test pressure, {_bar(test)}, "
                   "yielding the liner", fix="an autofrettage pressure above the test pressure that yields the liner",
                   note="the liner yields and is left in compression by the plies when the pressure comes off; the "
                        f"vessel then holds {min(kept):.3g} to {max(kept):.3g}cm³ more for good (its resin whole, and "
                        "cracked through)")
    yield check_of(f"{name}: liner at zero", s_zero.mises <= 0.95 * y and _same(s_zero.plastic, s_auto.plastic),
                   measured=f"{s_zero.mises:.0f}MPa (hoop {s_zero.liner[1]:.0f}, axial {s_zero.liner[0]:.0f})",
                   expected=f"<= {0.95 * y:.0f}MPa, no reverse yield", fix="a lower autofrettage pressure, or "
                   "a thicker liner", note=f"0.95 x {y:g}MPa ({LINER_LIMITS.title}, {LINER_LIMITS.kind})")
    yield check_of(f"{name}: liner at working pressure", s_work.mises <= 0.6 * y,
                   measured=f"{s_work.mises:.0f}MPa (hoop {s_work.liner[1]:.0f}, axial {s_work.liner[0]:.0f})",
                   expected=f"<= {0.6 * y:.0f}MPa", fix="a higher autofrettage pressure or more plies",
                   note=f"at {_bar(working)}: 0.6 x {y:g}MPa ({LINER_LIMITS.title}, {LINER_LIMITS.kind})")
    yield check_of(f"{name}: liner at test pressure", _same(s_test.plastic, s_auto.plastic),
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
                        f"{metal.name} fatigue (Basquin, {metal.source.kind}), smooth metal, on the cylinder: the "
                        f"neck's thread and the domes are not read ({CYCLES.where})")
    # the domes: their strength is the burst's, read all over the vessel
    kn, at = bridging(vessel)
    yield check_of(f"{name}: no bridging", kn >= 0, measured=f"{kn:.2e}/mm at r {at:.1f}mm", expected=">= 0",
                   fix="a dome with no hollow, or a wider opening (a steeper winding angle)",
                   note="the helical fibres' normal curvature on the liner; below 0 they lift off it")


def _same(a, b) -> bool:
    """Whether two plastic strains are one: to a millionth, what the solver settles to."""
    return all(abs(x - y) < 1e-6 for x, y in zip(a, b))


def _place(vessel: Vessel, z: float) -> str:
    """Where a height is on the vessel, in words."""
    if z < 0:
        return f"on the aft dome {-z:.0f}mm below the cylinder"
    if z > vessel.length:
        return f"on the fore dome {z - vessel.length:.0f}mm above the cylinder"
    return f"on the cylinder {min(z, vessel.length - z):.0f}mm from its {'aft' if z < vessel.length / 2 else 'fore'} end"


def _count(n: float) -> str:
    return "unlimited" if math.isinf(n) or n > 1e9 else f"{n:,.0f}"
