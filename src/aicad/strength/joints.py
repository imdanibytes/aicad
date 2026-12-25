"""Joints that carry load (E1 spec §4): a screw group's forces shared among its screws (an elastic bolt group;
prying about its contact's far edge; a lap's moment about its row the couple across its plies), and each screw
checked against what a printed part holds: pull-out (inserts, direct screws, nut traps: `data.capacity`), its head
bearing on the plastic, its shear by friction (preload T/(K·d) at the torque cap, less a week's creep) or else by
the shank bearing on the plies; the torque cap reported. Each capacity ÷ the safety factor. N, mm. Pure."""
import math
from dataclasses import dataclass, field

from aicad.strength import data as d
from aicad.core.units import newtons_text as _n


NOISE = 1e-6  # N: a share this small is the solver's float noise, not a load (numeric tolerance, not data)
# a joint with no printed ply (a bracket into a T-nut, a BK10 on a plate): what `rate` rates is the
# plastic's hold, so neither its pull nor its shear is rated
METAL_UNKNOWN = ("metal on metal: capacity unknown (the screw's own strength, its thread's and the parts' are not "
                 "rated: tip_ok reads a face-to-face joint's slip and decompression (R2), not its proof load): check "
                 "the screw's proof load and its thread's strip-out against this load from their makers' data")


def crush_symbol(m) -> str:
    """Where a printed material's compressive strength comes from."""
    return ("σ_c, Amza 2021" if m.s_c is not None else "its σ_XY for σ_c: none sourced") + (
        f", at its temperature{m.warm}" if m.warm else "")


def _use(load: float, capacity: float) -> float:
    """`load` as a share of `capacity`: infinite where heat leaves none."""
    return load / capacity if capacity > 0 else math.inf


@dataclass(frozen=True)
class Share:
    """One screw's share of a joint's load: `tension` along it (N, pulling the two parts apart along the screw),
    `shear` across it (N)."""

    tension: float
    shear: float


def shares(points, force, moment, edge=None, lap: bool = False) -> list[Share]:
    """Each screw's share of a group's `force` (Fn along the screws, from the head's part into the other; Fu, Fv
    across, along the group's rows u and v) and `moment` (Mn about the screws' axis, Mu and Mv about u and v), its
    screws at `points` (u, v) from their centroid. Tension: the pull apart (−Fn) shared evenly, plus prying: a moment
    about an in-plane axis turns the joint about an edge of its contact patch (`edge` (u_min, u_max, v_min, v_max)
    from the centroid: the edge that loads the worst screw most; None: about the screws' own centroid, every screw
    then counted in tension whichever side it is on, conservative), each screw taking |M|·c/Σc² (c its distance from
    that edge); a lap's moment about its row (Mu) is carried as the couple across its plies instead, which the frame
    puts into shear. Shear: the in-plane force shared evenly plus the twist Mn·r/Σr². The points are taken from their
    own centroid whatever they are given from."""
    from aicad.errors import AicadError

    n = len(points)
    if n == 0:
        raise AicadError("shares() takes the screws' points (u, v): a group of none carries nothing",
                         code="bad-check-args")
    cu, cv = sum(p[0] for p in points) / n, sum(p[1] for p in points) / n
    points = [(p[0] - cu, p[1] - cv) for p in points]
    fn, fu, fv = force
    mn, mu, mv = moment
    tensions = [max(0.0, -fn) / n] * n
    for m, axis in ((mu, 1), (mv, 0)):  # Mu turns about u: its lever is each screw's v (and Mv's its u)
        if abs(m) < 1e-9 or (lap and axis == 1):
            continue
        coord = [p[axis] for p in points]
        options = ([[abs(x - toe) for x in coord] for toe in (edge[2 * axis], edge[2 * axis + 1])] if edge else
                   [[abs(x) for x in coord]])
        options = [c for c in options if sum(x * x for x in c) > 1e-9]
        if not options:
            continue
        c = max(options, key=lambda c: max(c) / sum(x * x for x in c))
        sumc = sum(x * x for x in c)
        tensions = [t + abs(m) * x / sumc for t, x in zip(tensions, c)]
    r2 = sum(u * u + v * v for u, v in points)
    out = []
    for (u, v), t in zip(points, tensions):
        su, sv = fu / n, fv / n
        if r2 > 1e-9:
            su, sv = su - mn * v / r2, sv + mn * u / r2
        out.append(Share(t, math.hypot(su, sv)))
    return out


@dataclass
class ScrewRating:
    """A screw's rating: its utilisation (`use`, the worst of its checks), what governs it, each check's line, and
    whether some capacity is unknown (no data)."""

    use: float
    governs: str
    lines: list = field(default_factory=list)
    unknown: str = ""


def _sf(sf) -> str:
    """The safety factor as a line names it: `SF 4 (design choice)`, or the project's."""
    why = "design choice" if sf.source is d.SAFETY else "[fdm] safety, declared"
    return f"SF {sf.value:g} ({why})"


def boss_share(walls_t: float, infill: float, d_mm: float) -> float:
    """The share of an insert's or a pilot's pull-out its boss keeps (SPIROL: performance linear in infill, a solid
    boss 1.5 to 2x the knurl): 1 for walls at least a quarter of its hole (about 1.33 x d) thick, its infill with no
    walls, and between them linear in the walls (design choice: no step at the solid boss's walls; an M4's 1.2mm, 0.13mm
    short of them, kept 0.4)."""
    return infill + (1.0 - infill) * min(1.0, walls_t / (0.25 * 1.33 * d_mm))


def rate(share: Share, *, kind: str, screw, into, through, case_kind: str, profile, t_through: float,
         t_into: float, slot: bool = False, boss: float = 1.0, wall: float | None = None) -> ScrewRating:
    """Rate one screw's `share` (spec §4): `kind` the hole it is driven into (insert, pilot, nut_trap, tapped,
    clearance: a nut beyond), `screw` the catalog Bolt, `into` and `through` the two parts' `Printed` (or `Metal`, or
    None), `t_through` and `t_into` the plies' thickness at the screw (mm; the shank bears on the plastic: for an
    insert or a nut, `t_into` stands in for the plastic round the metal), `boss` the share of pull-out its boss keeps,
    `wall` (a nut trap) the plastic between its nut and the part's face toward the head (None: not read).

    Pull: pull-out (`data.capacity` x boss, x a week's creep when sustained; a nut trap's the test's nut in solid
    plastic, its wall named, not rated) and the head's bearing (σ_c x the area under it: solid within the profile's
    walls round the hole, the ring beyond them on infill (`data.infill_strength`), x a week's creep when sustained; a
    countersunk head's cone by its projected area, the wedge's splitting not rated). Shear: friction, μ x the clamp (the least of T/(K·d) at the torque cap, the pull-out and the head's
    bearing: the plastic limits it) x a week's creep, less the pull, else the shank's bearing (σ_c x d x t). Pull and
    shear together: (P/Pa)² + (V/Va)² ≤ 1 (design choice). Each ÷ the safety factor, and each at its part's
    temperature (`k_temp`, with the strength it goes with); each line names its sources."""
    from aicad.hole.checks import size_name

    # a share of float noise (a seam's pull of 1e-8N) is none: no line for it, and it governs nothing (the final
    # review's m3)
    share = Share(share.tension if share.tension >= NOISE else 0.0, share.shear if share.shear >= NOISE else 0.0)
    sf = d.safety(case_kind, profile)
    size = size_name(screw)
    dia = screw.d.value
    lines, unknown = [], ""
    tension, shear = [], []
    printed_into = into if isinstance(into, d.Printed) else None
    printed_through = through if isinstance(through, d.Printed) else None
    mats = [m for m in (printed_into, printed_through) if m is not None]
    if not mats:  # no printed ply, so nothing here rates it: never "x0 of its capacity"
        return ScrewRating(0.0, "", [], METAL_UNKNOWN)
    cap = d.capacity(kind if kind != "clearance" else "nut_trap", size,
                     (printed_into or printed_through).name if mats else "petg", slot)
    pull_cap = cap.pull * boss * printed_into.k_temp.value if (cap.pull is not None and printed_into is not None and kind != "clearance") else None
    head = None
    if printed_through is not None:
        found = (getattr(screw, "clearances", None) or {}).get("normal")
        hole = found.value if found is not None else dia * 1.1
        r_hole, r_head = hole / 2, screw.head_d.value / 2
        from aicad.process import printer_settings

        fdm = printer_settings(profile)
        r_walls = r_hole + fdm.walls * fdm.nozzle.value  # the perimeters round the hole: solid
        solid = math.pi * (min(r_head, r_walls) ** 2 - r_hole ** 2)
        ring = math.pi * max(r_head ** 2 - r_walls ** 2, 0.0)  # beyond them, on infill
        k_in = d.infill_strength(fdm.infill)
        head = (printed_through.compressive.value * (solid + k_in.value * ring), solid + ring, ring, k_in)
    sc_text = crush_symbol(printed_through) if printed_through is not None else "σ_c"
    if share.tension > 0:
        if kind != "clearance" and printed_into is not None:  # a nut beyond, or metal: the plastic round the head
            creep = printed_into.creep if printed_into.creep is not None else d.CREEP_ASSUMED
            if cap.pull is None:
                unknown = f"{cap.note}: capacity unknown"
            else:
                allow = pull_cap * (creep.value if case_kind == "sustained" else 1.0) / sf.value
                tension.append((_use(share.tension, allow), "pull-out"))
                crept = (f" x{creep.value:g} creep (derived: a week of clamp loss, Amza, read as a pull-out derating)"
                         if case_kind == "sustained" else "")
                walled = ""
                if kind == "nut_trap":
                    under = f"the nut under {wall:.3g}mm of wall" if wall is not None else "the wall over the nut not read"
                    walled = (f"; {under} (the test's nut held in solid plastic: a thinner wall may punch through "
                              f"first, not rated; the research: wall thickness governs an embedded nut at high loads, "
                              f"Ongul 2024)")
                lines.append(f"pull-out {_n(share.tension)} against {_n(cap.pull)} ({cap.source.title}, "
                             f"{cap.source.kind}{'; ' + cap.note if cap.note else ''}) x{boss:.2g} boss (SPIROL){printed_into.warm}"
                             f"{crept} / {_sf(sf)} = {_n(allow)}{walled}")
        if head is not None:
            creep = printed_through.creep if printed_through.creep is not None else d.CREEP_ASSUMED
            held = creep.value if case_kind == "sustained" else 1.0
            allow = head[0] * held / sf.value
            tension.append((_use(share.tension, allow), "head bearing"))
            beyond = (f", {head[2]:.3g}mm² of it beyond the walls on x{head[3].value:.2g} infill (Krawulski's share, "
                      f"assumed for compression)" if head[2] > 0 else "")
            cone = " (a countersunk cone: its projected area; the wedge's splitting not rated)" \
                if screw.head in ("flat", "oval") else ""
            crept = (f" x{creep.value:g} creep (derived: a week of clamp loss, Amza, read as a bearing derating)"
                     if case_kind == "sustained" else "")
            lines.append(f"head bearing {_n(share.tension)} on {head[1]:.3g}mm²{cone} at "
                         f"{printed_through.compressive.value:g}MPa ({sc_text}){beyond}{crept} / {_sf(sf)} = "
                         f"{_n(allow)}")
    if cap.cap is not None and share.tension > 0 and kind != "clearance" and printed_into is not None:
        lines.append(f"torque cap {cap.cap:g}N·m ({cap.cap_source.note or cap.cap_source.where})")
    if share.shear > 0:
        mu = min((m.mu if m.mu is not None else d.MU_ASSUMED).value for m in mats) if mats else d.MU_ASSUMED.value
        creep = min((m.creep if m.creep is not None else d.CREEP_ASSUMED).value for m in mats) if mats else 1.0
        plies = [(m, t) for m, t in ((printed_through, t_through), (printed_into, t_into)) if m is not None and t > 0]
        weaker = min(plies, key=lambda mt: mt[0].compressive.value * mt[1]) if plies else None
        bearing = weaker[0].compressive.value * dia * weaker[1] / sf.value if plies else None
        slip = 0.0
        if cap.cap is None:
            unknown = unknown or (f"no torque cap for an {size} {kind} (none sourced): its clamp, so its friction, "
                                  f"unknown; its shear rated on its shank's bearing alone")
            clamp_text = ""
        else:
            torqued = d.preload(cap.cap, dia)
            limits = [(torqued, f"T/(K·d) {_n(torqued)} at {cap.cap:g}N·m (the torque cap assumed; K "
                                f"{d.K_NUT.value:g}, Amza)")]
            if pull_cap is not None:
                limits.append((pull_cap, f"its pull-out {_n(pull_cap)}"))
            if head is not None:
                limits.append((head[0], f"its head's bearing {_n(head[0])}"))
            clamp = min(v for v, _ in limits)
            left = max(clamp * creep - share.tension, 0.0)
            slip = mu * left / sf.value
            clamp_text = (f"μ {mu:g} (Gkougkousi: against steel, no printed-on-printed figure) x clamp {_n(clamp)} "
                          f"(the plastic limits it: the least of {', '.join(t for _, t in limits)}) x{creep:g} creep "
                          f"(derived: a week of clamp loss, Amza)"
                          f"{f' less its pull {_n(share.tension)}' if share.tension > 0 else ''} / {_sf(sf)} = "
                          f"{_n(slip)}")
        sc = crush_symbol(weaker[0]) if weaker else "σ_c"
        if share.shear <= slip:
            lines.append(f"shear {_n(share.shear)} held by friction: {clamp_text}")
        elif bearing is None:  # no printed ply at the screw: its shank's bearing is not rated
            unknown = unknown or "no printed ply at the screw: its shank's bearing unknown"
            lines.append(f"shear {_n(share.shear)} past friction's {_n(slip)}{': ' + clamp_text if clamp_text else ''}"
                         f"; no printed ply at the screw, so the shank's bearing is not rated")
        else:
            shear.append((_use(share.shear, bearing), "shank bearing"))
            t_text = ", ".join(f"{t:.3g}mm" for _, t in plies)
            lines.append(f"shear {_n(share.shear)} past friction's {_n(slip)}{': ' + clamp_text if clamp_text else ''}"
                         f"; the shank bears on the plies, {_n(bearing)} ({sc} x d {dia:g}mm x t "
                         f"{t_text} / {_sf(sf)})")
    use, governs = max([*tension, *shear], default=(0.0, ""))
    if tension and shear:
        p, v = max(tension)[0], max(shear)[0]
        both = (p ** d.INTERACTION.value + v ** d.INTERACTION.value) ** (1 / d.INTERACTION.value)
        lines.append(f"pull and shear together: (P/Pa)² + (V/Va)² = {both ** 2:.3g} ({d.INTERACTION.source.note})")
        if both > use * (1 + 1e-9):  # more than rounding over the worse alone
            use, governs = both, "pull and shear"
    return ScrewRating(use, governs, lines, unknown)


def tab_stress(tension: float, lever: float, width: float, thickness: float) -> float:
    """The bending stress (MPa) in a tab `thickness` thick and `width` wide whose screw pulls `tension` (N) at `lever`
    (mm) from where it leaves its member: 6·T·e / (w·t²) (derived: a plain cantilever, no prying amplification; the
    research has no prying figure)."""
    return 6 * tension * lever / (width * thickness ** 2)
