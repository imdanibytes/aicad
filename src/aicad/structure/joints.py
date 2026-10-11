"""Joints that carry load (E1 spec §4): a screw group's forces shared among its screws (an elastic bolt group;
prying about its contact's far edge; a lap's moment about its row the couple across its plies), and each screw
checked against what a printed part holds: pull-out (inserts, direct screws, nut traps: `data.capacity`), its head
bearing on the plastic, its shear by friction (preload T/(K·d) at the torque cap, less a week's creep) or else by
the shank bearing on the plies; the torque cap reported. Each capacity ÷ the safety factor. N, mm. Pure."""
import math
from dataclasses import dataclass, field

from aicad.structure import data as d


@dataclass(frozen=True)
class Share:
    """One screw's share of a joint's load: `tension` along it (N, pulling its head toward the part it is driven
    into's far side), `shear` across it (N)."""

    tension: float
    shear: float


def shares(points, force, moment, edge=None, lap: bool = False) -> list[Share]:
    """Each screw's share of a group's `force` (Fn along the screws, from the head's part into the other; Fu, Fv
    across, along the group's rows u and v) and `moment` (Mn about the screws' axis, Mu and Mv about u and v), its
    screws at `points` (u, v) from their centroid. Tension: the pull apart (−Fn) shared evenly, plus prying: a moment
    about an in-plane axis turns the joint about an edge of its contact patch (`edge` (u_min, u_max, v_min, v_max)
    from the centroid: the edge that loads the worst screw most; None: about the screws' own centroid), each screw
    taking |M|·c/Σc² (c its distance from that edge); a lap's moment about its row (Mu) is carried as the couple
    across its plies instead, which the frame puts into shear. Shear: the in-plane force shared evenly plus the twist
    Mn·r/Σr²."""
    n = len(points)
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
class Rating:
    """A screw's rating: its utilisation (`use`, the worst of its checks), what governs it, each check's line, and
    whether some capacity is unknown (no data)."""

    use: float
    governs: str
    lines: list = field(default_factory=list)
    unknown: str = ""


def rate(share: Share, *, kind: str, screw, into, through, case_kind: str, profile, t_through: float,
         t_into: float, slot: bool = False, boss: float = 1.0) -> Rating:
    """Rate one screw's `share` (spec §4): `kind` the hole it is driven into (insert, pilot, nut_trap, tapped,
    clearance: a nut beyond), `screw` the catalog Bolt, `into` and `through` the two parts' `Printed` (or `Metal`, or
    None), `t_through` and `t_into` the plies' thickness at the screw (mm), `boss` the share of pull-out its boss keeps
    (SPIROL: linear in infill, 1 for a solid boss)."""
    from aicad.hole.checks import size_name

    sf = d.safety(case_kind, profile)
    size = size_name(screw)
    dia = screw.d.value
    lines, uses, unknown = [], [], ""
    printed_into = into if isinstance(into, d.Printed) else None
    printed_through = through if isinstance(through, d.Printed) else None
    if share.tension > 0:
        if kind == "clearance":  # a nut beyond: bearing under the nut on the into part
            pass
        elif printed_into is None:
            pass  # metal: its thread holds far more than the plastic around the head
        else:
            cap = d.capacity(kind, size, printed_into.name, slot)
            creep = printed_into.creep if printed_into.creep is not None else d.CREEP_ASSUMED
            if cap.pull is None:
                unknown = f"{cap.note}: capacity unknown"
            else:
                allow = cap.pull * boss * (creep.value if case_kind == "sustained" else 1.0) / sf.value
                uses.append((share.tension / allow, "pull-out"))
                lines.append(f"pull-out {share.tension:.3g}N against {cap.pull:g}N ({cap.source.title}"
                             f"{'; ' + cap.note if cap.note else ''}) x{boss:.2g} boss"
                             f"{f' x{creep.value:g} creep' if case_kind == 'sustained' else ''} / {sf.value:g} = "
                             f"{allow:.3g}N")
            if cap.cap is not None:
                lines.append(f"torque cap {cap.cap:g}N·m ({cap.cap_source.note or cap.cap_source.where})")
        if printed_through is not None:
            found = (getattr(screw, "clearances", None) or {}).get("normal")
            hole = found.value if found is not None else dia * 1.1
            area = math.pi / 4 * (screw.head_d.value ** 2 - hole ** 2)
            allow = printed_through.compressive.value * area / sf.value
            uses.append((share.tension / allow, "head bearing"))
            lines.append(f"head bearing {share.tension:.3g}N on {area:.3g}mm² at {printed_through.compressive.value:g}"
                         f"MPa / {sf.value:g} = {allow:.3g}N")
    if share.shear > 0:
        mats = [m for m in (printed_into, printed_through) if m is not None]
        mu = min((m.mu if m.mu is not None else d.MU_ASSUMED).value for m in mats) if mats else d.MU_ASSUMED.value
        creep = min((m.creep if m.creep is not None else d.CREEP_ASSUMED).value for m in mats) if mats else 1.0
        cap = d.capacity(kind if kind != "clearance" else "nut_trap", size, (printed_into or printed_through).name
                         if mats else "petg")
        torque = cap.cap if cap.cap is not None else 0.5
        slip = mu * d.preload(torque, dia) * creep / sf.value
        plies = [(m, t) for m, t in ((printed_through, t_through), (printed_into, t_into)) if m is not None and t > 0]
        bearing = min(m.compressive.value * dia * t for m, t in plies) / sf.value if plies else math.inf
        if share.shear <= slip:
            lines.append(f"shear {share.shear:.3g}N held by friction: μ {mu:g} (against steel: no printed-on-printed "
                         f"figure) x preload {d.preload(torque, dia):.3g}N ({torque:g}N·m, K {d.K_NUT.value:g}) x{creep:g} "
                         f"creep / {sf.value:g} = {slip:.3g}N")
        else:
            uses.append((share.shear / bearing, "shank bearing"))
            lines.append(f"shear {share.shear:.3g}N past friction's {slip:.3g}N: the shank bears on the plies, "
                         f"{bearing:.3g}N (σ_c x d x t / {sf.value:g})")
    use, governs = max(uses, default=(0.0, ""))
    return Rating(use, governs, lines, unknown)


def tab_stress(tension: float, lever: float, width: float, thickness: float) -> float:
    """The bending stress (MPa) in a tab `thickness` thick and `width` wide whose screw pulls `tension` (N) at `lever`
    (mm) from where it leaves its member: 6·T·e / (w·t²)."""
    return 6 * tension * lever / (width * thickness ** 2)
