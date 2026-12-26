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
  It goes as the fourth power of both temperatures (`radiated`).

Air's figures are those of its film, half way between the skin and the air it meets. What skin gives off depends on its temperature, and that
on what it gives off, so the network is solved until they agree (`thermal_network.Shedding`). A gap between two
parts is not read here, only one part's own. Sources: docs/sources/2026-11-15-thermal-defaults.md, "Natural convection".

In another gas, thinner air or another gravity (`aicad.core.surroundings`) the same formulas hold with that one's figures (`StillAir`),
as long as it flows round the part at all (`THINNEST`).

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass
from functools import lru_cache
from typing import NamedTuple

import numpy as np

from aicad.core.surroundings import STANDARD_GRAVITY, ZERO, AirState, Surroundings, SurroundingsError

# air at a 40°C film: k, W/(m·K), ν and α, m²/s, β = 1/T, 1/K
CONDUCTIVITY, VISCOSITY, DIFFUSIVITY, EXPANSION = 0.0271, 1.70e-5, 2.40e-5, 1 / 313.15
SIGMA = 5.670374419e-8  # W/(m²·K⁴), Stefan-Boltzmann (CODATA 2018, exact by the SI's definition)
DRIVE = STANDARD_GRAVITY * EXPANSION / (VISCOSITY * DIFFUSIVITY)  # 1/(m³·K): Ra is this times ΔT·L³, El this times ΔT·s⁴·H/L²
PRANDTL = VISCOSITY / DIFFUSIVITY
NARROW, OPEN = 576.0, 2.873
LEAST_RISE = 0.01  # K: skin nearer the air's temperature gives nothing worth reading


@dataclass(frozen=True)
class StillAir:
    """What stands round a part, by what its film does: `films`, rising, `(film's temperature K, conductivity W/(m·K), drive (`DRIVE`'s of it),
    prandtl)`; between two it is read as a power of the temperature. None where there is no air."""

    films: tuple = ()

    def at(self, film) -> tuple:
        """`(conductivity, drive, prandtl)` of a film at `film`, °C (a number or an array): past the ends of what is known, the end's."""
        if not self.films:
            return 0.0, 0.0, PRANDTL
        kelvin, *figures = np.log(np.array(self.films)).T
        at = np.log(np.maximum(np.asarray(film, float) + ZERO, 1.0))
        return tuple(np.exp(np.interp(at, kelvin, f)) for f in figures)


FILM = 40.0  # °C: the film the figures above are at, round parts in a room at 25°C
ROOM = 25.0
THINNEST = 1e-3  # m: the smallest skin the formulas are asked about; they hold while its air flows


SPOTS = 0.2  # of a joint's least conductance that is left with no gas in it, through the spots that touch (assumed: no table was read)
JOINT = 5e-6  # m: how far apart the faces of a joint are between those spots (assumed: as rough as ground faces)


@dataclass(frozen=True)
class AirRound:
    """What surroundings do to a warm part, beside a room's air: its `still` air; `draught` and `joints`, what a stated convection coefficient
    and a joint's conductance are times there, `(nominal, low, high)`; and `carries`, what its heat capacity by volume is times. All 1 in a room."""

    still: StillAir
    draught: tuple = (1.0, 1.0, 1.0)
    joints: tuple = (1.0, 1.0, 1.0)
    carries: float = 1.0


def _between(a: float, b: float) -> tuple:
    return math.sqrt(a * b), min(a, b), max(a, b)


def _ratios(now: AirState, room: AirState) -> tuple:
    """How many times `room`'s conductivity, kinematic viscosity and thermal diffusivity `now`'s are."""
    return tuple(figure(now) / figure(room) for figure in (
        lambda a: a.conductivity, lambda a: a.viscosity / a.density, lambda a: a.conductivity / a.density / a.heat_capacity))


FILMS = tuple(90 * 1.08 ** k for k in range(32))  # K: up to 700°C


@lru_cache(maxsize=64)
def still_air(around: Surroundings = Surroundings()) -> StillAir:
    """The still air of `around`, its film at every temperature its gas's figures are known for: a room's textbook figures in the
    proportion that gas, pressure and gravity stand to them."""
    room, films = Surroundings().air(FILM), []
    for kelvin in FILMS:
        try:
            now = around.air(kelvin - ZERO)
        except SurroundingsError:  # too cold or too hot for its figures
            continue
        if now is None:
            break
        conducts, thickens, spreads = _ratios(now, room)
        films.append((kelvin, CONDUCTIVITY * conducts, DRIVE * around.pull / STANDARD_GRAVITY * room.kelvin / kelvin / (thickens * spreads),
                      PRANDTL * thickens / spreads))
    return StillAir(tuple(films))


def air_round(around: Surroundings) -> AirRound:
    """What `around` does round a warm part: every figure of a room's air, in the proportion its gas, pressure and gravity stand to that.

    A draught of the same speed gives a coefficient that goes as k·Pr^⅓·ν^-½ where it is smooth and as ν^-⅘ where it is rough. The gas in a
    joint carries heat beside the spots that touch: less of it takes from the joint's least, a better one adds to its most."""
    if around.empty:
        return AirRound(StillAir(), (0.0, 0.0, 0.0), _between(SPOTS, 1.0), 0.0)
    warm = around.celsius if around.temperature is not None or around.planet is not None else ROOM
    now, room = around.air_past(THINNEST, None if warm is None else warm + FILM - ROOM), Surroundings().air(FILM)

    def across(air: AirState) -> float:  # a gap so narrow that a molecule crosses it in few knocks: Kennard's jump at both faces
        return air.conductivity / (1 + 4 * air.free_path / JOINT)
    (conducts, thickens, spreads), gas = _ratios(now, room), across(now) / across(room)
    blown = conducts * (thickens / spreads) ** (1 / 3)
    return AirRound(
        still_air(around),
        _between(blown * thickens ** -0.5, blown * thickens ** -0.8), _between(SPOTS + (1 - SPOTS) * min(gas, 1.0), max(gas, 1.0)),
        conducts / spreads)


class StillSkin(NamedTuple):
    """Some of a part's skin: its `share` of what is exposed, the way it `faces` (1 up, -1 down, 0 upright), the `length`
    air runs along it (m), the share of gravity that drives it (`pull`) and, across a gap from its own part, the gap's
    Elenbaas number per K of rise in a room's air (`gap`; inf: open)."""

    share: float
    faces: int
    length: float
    pull: float = 1.0
    gap: float = np.inf


def passing(elenbaas):
    """The share of open skin's convection a gap leaves, from its Elenbaas number."""
    el = np.maximum(elenbaas, 1e-9)
    return np.where(np.asarray(elenbaas) > 1e-9, (1.0 + NARROW / OPEN * el ** -1.5) ** -0.5, 0.0)


def opened(faces, length, pull, rise, air: tuple) -> np.ndarray:
    """Open skin's coefficient, W/(m²·K), `rise` K over the air (under it: negative), `air` what `StillAir.at` says of the film."""
    conductivity, drive, prandtl = air
    faces, length = np.asarray(faces), np.asarray(length, float)
    ra = drive * np.maximum(np.abs(rise), LEAST_RISE) * length ** 3
    upright = (0.825 + 0.387 / (1 + (0.492 / prandtl) ** (9 / 16)) ** (8 / 27) * np.cbrt(np.sqrt(ra * pull))) ** 2
    quarter = np.sqrt(np.sqrt(ra))
    leaves, held = np.maximum(0.54 * quarter, 0.15 * np.cbrt(ra)), 0.27 * quarter
    level = np.where(faces * np.where(np.asarray(rise) < 0, -1, 1) > 0, leaves, held)
    return np.where(faces == 0, upright, level) * conductivity / length


class StillSkins:
    """Many nodes' `StillSkin`s as arrays: every one's coefficient over its whole exposed skin at once."""

    def __init__(self, each: list, air: StillAir):
        self.air = air
        self.n = len(each)
        self.whose = np.array([i for i, skins in enumerate(each) for _ in skins], int)
        self.share, self.faces, self.length, self.pull, self.gap = np.array(
            [s for skins in each for s in skins], float).reshape(-1, 5).T
        self.shut = np.flatnonzero(np.isfinite(self.gap))

    def coefficients(self, rises, around, gaps: bool = True) -> np.ndarray:
        """Each node's, W/(m²·K), at its rise, K, over air of `around` °C (`gaps=False`: as if none held the air back)."""
        rise = np.asarray(rises, float)[self.whose]
        film = self.air.at(np.broadcast_to(around, self.n)[self.whose] + rise / 2)
        h = opened(self.faces, self.length, self.pull, rise, film)
        if gaps:
            shut, drive = self.shut, np.broadcast_to(film[1], rise.shape)
            h[shut] *= passing(drive[shut] / DRIVE * self.gap[shut] * np.maximum(np.abs(rise[shut]), LEAST_RISE))
        return np.bincount(self.whose, self.share * h, self.n)


def coefficient(skin: tuple, rise: float, around: float, air: StillAir) -> float:
    """One node's (`StillSkins.coefficients`)."""
    return float(StillSkins([skin], air).coefficients([rise], around)[0])


def emitted(emissivity: float, sees: tuple) -> float:
    """The emissivity its whole exposed skin has to the room, `sees` its `ThermalNode.sees`."""
    if emissivity <= 0:
        return 0.0
    return emissivity * (1.0 - sum(share * (1.0 - room / (room + emissivity * (1.0 - room))) for share, room in sees))


def radiated(emits, rise, around):
    """What skin of emissivity `emits` radiates per K of its `rise` over what it faces, at `around` °C: W/(m²·K), εσ(T⁴ - T₀⁴) over it."""
    cold = np.asarray(around, float) + ZERO
    warm = np.maximum(cold + rise, 0.0)
    return emits * SIGMA * (warm ** 2 + cold ** 2) * (warm + cold)


__all__ = ["DRIVE", "ROOM", "AirRound", "StillAir", "StillSkin", "StillSkins", "coefficient", "emitted", "opened", "passing", "radiated", "air_round", "still_air"]
