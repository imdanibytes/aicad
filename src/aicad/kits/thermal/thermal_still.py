"""What still air and the room take from a part's skin, by how it stands, its size and its rise.

- **Open skin.** Skin that is not level by Churchill and Chu (1975), Nu = (0.825 + 0.324·Ra^(1/6))² in air, its length
  the way air runs up it and gravity the share along it (published to 60° from upright; on to 80°, assumed); level skin by McAdams, Nu = 0.54·Ra^(1/4), or 0.15·Ra^(1/3) where that is more (published from 1e7 up),
  where the air leaves it (warm skin facing up, cold skin facing down) and 0.27·Ra^(1/4) where it is held against it, its length its
  area over its rim. Ra = g·β·ΔT·L³/(ν·α), h = Nu·k/L.
- **Skin across a gap from its own part** (fins and the base between them, a slot, a hollow). Air between two upright faces a gap s apart rises by its own
  warmth and is held back by both. Bar-Cohen and Rohsenow (1984) join the two limits of Elenbaas' plates at one temperature: a
  narrow gap's Nu = El/24 and an open plate's Nu = 0.59·El^(1/4), as Nu = (576/El² + 2.873/El^(1/2))^(-1/2), where
  El = g·β·ΔT·s⁴/(ν·α·L), L the way the air goes. Over the open plate's alone that is `passing`: the share a gap leaves of what
  the same skin gives in the open. The air is driven by the height H it climbs, so where its way is not straight up El has H/L²
  for 1/L (`thermal_openings`).
- **Radiation.** Skin that sees a share F of the room, and its own part at its own temperature in the rest, gives off
  ε·F/(F + ε·(1 - F)) of a black plate's: the exchange between a grey hollow and what is outside its mouth.

A coefficient depends on the rise, and the rise on it, so the network is solved until they agree (`settled`). A gap between two
parts is not read here, only one part's own. Sources: docs/sources/2026-11-15-thermal-defaults.md, "Natural convection".

Pure Python: never imports OCP or `aicad.kernel`."""
from typing import NamedTuple

import numpy as np

# air at a 40°C film: k, W/(m·K), ν and α, m²/s, β = 1/T, 1/K
CONDUCTIVITY, VISCOSITY, DIFFUSIVITY, EXPANSION = 0.0271, 1.70e-5, 2.40e-5, 1 / 313.15
DRIVE = 9.80665 * EXPANSION / (VISCOSITY * DIFFUSIVITY)  # 1/(m³·K): Ra is this times ΔT·L³, El this times ΔT·s⁴·H/L²
PRANDTL = VISCOSITY / DIFFUSIVITY
UPRIGHT = 0.387 / (1 + (0.492 / PRANDTL) ** (9 / 16)) ** (8 / 27)
NARROW, OPEN = 576.0, 2.873
LEAST_RISE = 0.01  # K: skin nearer the air's temperature gives nothing worth reading
FIRST_RISE = 10.0  # K: where `settled` begins
ROUNDS, STEP, SETTLED = 50, 1e-5, 1e-6  # `settled`'s: K


class StillSkin(NamedTuple):
    """Some of a part's skin: its `share` of what is exposed, the way it `faces` (1 up, -1 down, 0 upright), the `length`
    air runs along it (m), the share of gravity that drives it (`pull`) and, across a gap from its own part, the gap's
    Elenbaas number per K of rise (`gap`; inf: open)."""

    share: float
    faces: int
    length: float
    pull: float = 1.0
    gap: float = np.inf


def passing(elenbaas):
    """The share of open skin's convection a gap leaves, from its Elenbaas number."""
    el = np.maximum(elenbaas, 1e-9)
    return np.where(np.asarray(elenbaas) > 1e-9, (1.0 + NARROW / OPEN * el ** -1.5) ** -0.5, 0.0)


def opened(faces, length, pull, rise) -> np.ndarray:
    """Open skin's coefficient, W/(m²·K), `rise` K over the air (under it: negative)."""
    faces, length = np.asarray(faces), np.asarray(length, float)
    ra = DRIVE * np.maximum(np.abs(rise), LEAST_RISE) * length ** 3
    upright = (0.825 + UPRIGHT * (ra * pull) ** (1 / 6)) ** 2
    leaves = np.maximum(0.54 * ra ** 0.25, 0.15 * ra ** (1 / 3))
    held = 0.27 * ra ** 0.25
    level = np.where(faces * np.where(np.asarray(rise) < 0, -1, 1) > 0, leaves, held)
    return np.where(faces == 0, upright, level) * CONDUCTIVITY / length


class StillSkins:
    """Many nodes' `StillSkin`s as arrays: every one's coefficient over its whole exposed skin at once."""

    def __init__(self, each: list):
        self.n = len(each)
        self.whose = np.array([i for i, skins in enumerate(each) for _ in skins], int)
        self.share, self.faces, self.length, self.pull, self.gap = np.array(
            [s for skins in each for s in skins], float).reshape(-1, 5).T

    def coefficients(self, rises, gaps: bool = True) -> np.ndarray:
        """Each node's, W/(m²·K), at its rise, K (`gaps=False`: as if none held the air back)."""
        rise = np.asarray(rises, float)[self.whose]
        h = opened(self.faces, self.length, self.pull, rise)
        if gaps:
            h = h * passing(self.gap * np.maximum(np.abs(rise), LEAST_RISE))
        return np.bincount(self.whose, self.share * h, self.n)


def coefficient(skin: tuple, rise: float) -> float:
    """One node's (`StillSkins.coefficients`)."""
    return float(StillSkins([skin]).coefficients([rise])[0])


def emitted(emissivity: float, sees: tuple) -> float:
    """The emissivity its whole exposed skin has to the room, `sees` its `ThermalNode.sees`."""
    if emissivity <= 0:
        return 0.0
    return emissivity * (1.0 - sum(share * (1.0 - room / (room + emissivity * (1.0 - room))) for share, room in sees))


def settled(skins: StillSkins, rises) -> np.ndarray:
    """The coefficient of each of `skins` at the rise it leads to. `rises(slope, given)`: each one's rise, K, where it gives off
    `given + slope·rise`, W/m². What skin gives off climbs ever faster with its rise, so Newton's steps come down on the
    answer from one side and do not swing about it."""
    rise = np.full(skins.n, FIRST_RISE)
    for _ in range(ROUNDS):
        now = skins.coefficients(rise)
        slope = np.maximum(((1 + STEP) * skins.coefficients(rise * (1 + STEP)) - now) / STEP, now)
        was, rise = rise, rises(np.maximum(slope, 1e-12), (now - slope) * rise)
        if np.abs(rise - was).max() < SETTLED:
            break
    return skins.coefficients(rise)


__all__ = ["DRIVE", "StillSkin", "StillSkins", "coefficient", "emitted", "opened", "passing", "settled"]
