"""What still air and the room take from skin that faces more of its own part: fins, a slot, a hollow.

- **Convection.** Air between two upright faces a gap s apart rises by its own warmth and is held back by both. Bar-Cohen
  and Rohsenow (1984) join the two limits of Elenbaas' plates at one temperature: a narrow gap's Nu = El/24 and an open
  plate's Nu = 0.59·El^(1/4), as Nu = (576/El² + 2.873/El^(1/2))^(-1/2), where El = g·β·ΔT·s⁴/(ν·α·L), L the way the
  air goes. Over the open plate's alone that is `passing`: the share a gap leaves of what the same skin gives in the open.
  The air is driven by the height H it climbs, so where its way is not straight up El has H/L² for 1/L (`thermal_openings`).
  It depends on the rise, and the rise on it, so the network is solved until they agree (`settled`).
- **Radiation.** Skin that sees a share F of the room, and its own part at its own temperature in the rest, gives off
  ε·F/(F + ε·(1 - F)) of a black plate's: the exchange between a grey hollow and what is outside its mouth.

A gap between two parts is not read here, only one part's own.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import replace

# air at a 40°C film (docs/sources/2026-11-15-thermal-defaults.md, "Natural convection"): ν and α, m²/s, β = 1/T, 1/K
VISCOSITY, DIFFUSIVITY, EXPANSION = 1.70e-5, 2.40e-5, 1 / 313.15
DRIVE = 9.80665 * EXPANSION / (VISCOSITY * DIFFUSIVITY)  # 1/(m³·K): El is this times ΔT·s⁴·H/L²
NARROW, OPEN = 576.0, 2.873
LEAST_RISE = 0.01  # K: skin nearer the air's temperature gives nothing worth reading
ROUNDS, DAMPED, SETTLED = 200, 0.6, 1e-7


def passing(elenbaas: float) -> float:
    """The share of open skin's convection a gap leaves, from its Elenbaas number."""
    return (1.0 + NARROW / OPEN * elenbaas ** -1.5) ** -0.5 if elenbaas > 1e-9 else 0.0


def passes(gaps: tuple, rise: float) -> float:
    """The same over a part's whole exposed skin, `gaps` its `ThermalNode.gaps`, `rise` K over the air."""
    rise = max(abs(rise), LEAST_RISE)
    return 1.0 - sum(share * (1.0 - passing(per * rise)) for share, per in gaps)


def emitted(emissivity: float, sees: tuple) -> float:
    """The emissivity its whole exposed skin has to the room, `sees` its `ThermalNode.sees`."""
    if emissivity <= 0:
        return 0.0
    return emissivity * (1.0 - sum(share * (1.0 - room / (room + emissivity * (1.0 - room))) for share, room in sees))


def settled(nodes: dict, around, solve) -> dict:
    """`nodes` with each part's `passes` at the rise it leads to: `solve(nodes)` the temperatures, `around(key,
    temperatures)` the air's round a part. The same nodes where none has a gap."""
    narrow = [k for k, nd in nodes.items() if nd.gaps]
    if not narrow:
        return nodes
    now = {k: passes(nodes[k].gaps, 10.0) for k in narrow}
    for _ in range(ROUNDS):
        held = {**nodes, **{k: replace(nodes[k], passes=p) for k, p in now.items()}}
        temps = solve(held)
        found = {k: passes(nodes[k].gaps, temps[k] - around(k, temps)) for k in narrow}
        if max(abs(found[k] - now[k]) for k in narrow) < SETTLED:
            break
        # more air makes a smaller rise and so less air: steps short of the whole way do not swing about the answer
        now = {k: math.exp((1 - DAMPED) * math.log(max(now[k], 1e-12)) + DAMPED * math.log(max(found[k], 1e-12)))
               for k in narrow}
    return held


__all__ = ["DRIVE", "emitted", "passes", "passing", "settled"]
