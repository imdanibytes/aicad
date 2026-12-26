"""What a coil is wound on (`CoilCore`), and how its inductance falls and what its core loses as it carries current (`Coil`).

A coil's datasheet inductance is the one at no current. A powder core gives up some of it as the current grows, a ferrite one nearly
all of it at once; the current's ripple grows by as much, and the output's with it. A `CoilCore` has its maker's two curves: the share of
its permeability left at a magnetizing force, and the watts a volume of it turns into heat at a swing and a frequency.

Pure Python and numpy: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass
from functools import lru_cache

import numpy as np

LEAST_SHARE = 0.2  # of its inductance: as far as makers draw their curves
POINTS = 32  # of a coil's flux over its amps, on each side of none
OERSTED = 0.4 * math.pi / 0.1  # Oe of an ampere-turn along a millimetre


@dataclass(frozen=True)
class GaussLoss:
    """Micrometals' form: f / (a/B³ + b/B^2.3 + c/B^1.65) + d·f²·B², in mW/cm³, B the peak flux density in gauss, f in Hz."""

    a: float
    b: float
    c: float
    d: float

    def density(self, tesla: float, hertz: float) -> float:
        gauss = tesla * 1e4
        return hertz / (self.a / gauss**3 + self.b / gauss**2.3 + self.c / gauss**1.65) + self.d * (hertz * gauss) ** 2


@dataclass(frozen=True)
class PowerLoss:
    """Steinmetz' form, as Magnetics gives it: k·B^m·f^n, in mW/cm³, B the peak flux density in tesla, f in kHz."""

    k: float
    m: float
    n: float

    def density(self, tesla: float, hertz: float) -> float:
        return self.k * tesla**self.m * (hertz / 1e3) ** self.n


@dataclass(frozen=True)
class CoilCore:
    """A magnetic core by its maker's datasheet: `nanohenries` a turn squared (AL) and the share `within` it is held to, its
    effective `area_mm2`, `path_mm` and `volume_mm3`; `bias` (a, b, c), the percentage of its permeability left at H oersted being
    1 / (a + b·H^c); its `loss` (`GaussLoss`, `PowerLoss`), at most `loss_most` times that."""

    name: str
    nanohenries: float
    within: float
    area_mm2: float
    path_mm: float
    volume_mm3: float
    bias: tuple
    loss: object
    loss_most: float = 1.0
    source: str = ""

    def share(self, turns: float, amps: float) -> float:
        """The share of its inductance left at `amps` in `turns`."""
        a, b, c = self.bias
        return 0.01 / (a + b * (OERSTED * turns * abs(amps) / self.path_mm) ** c)

    def watts(self, turns: float, swing: float, hertz: float) -> float:
        """What it turns into heat where its flux linkage swings by `swing` (V·s, from least to most) `hertz` times a second."""
        tesla = swing / 2 / (turns * self.area_mm2 * 1e-6)
        return self.loss.density(tesla, hertz) * self.volume_mm3 * 1e-6 if tesla > 0 else 0.0


@dataclass(frozen=True)
class Coil:
    """How a coil's flux grows with its current: `flux`, at each of `amps` from none up, in amps of the inductance it begins with.
    Past the last it isn't known. `core` with its `turns`, where it is said."""

    amps: tuple
    flux: tuple
    core: CoilCore | None = None
    turns: float = 0.0

    @property
    def both_ways(self) -> tuple:
        """`(amps, flux)` for a current either way, and on past what is known by the last slope, so that a search may pass through."""
        slope = (self.flux[-1] - self.flux[-2]) / (self.amps[-1] - self.amps[-2])
        far = self.amps[-1] * 1e3
        amps, flux = (*self.amps[1:], far), (*self.flux[1:], self.flux[-1] + slope * (far - self.amps[-1]))
        return tuple(tuple(-x for x in reversed(one)) + (0.0,) + one for one in (amps, flux))

    def flux_at(self, amps):
        return np.interp(amps, *self.both_ways)

    def watts(self, swing: float, hertz: float) -> float:
        return self.core.watts(self.turns, swing, hertz) if self.core else 0.0


def _coil(share, last: float, **more) -> Coil:
    amps = np.linspace(0.0, last, POINTS * 16 + 1)
    left = np.array([share(i) for i in amps])
    flux = np.concatenate([[0.0], np.cumsum((left[1:] + left[:-1]) / 2 * np.diff(amps))])
    return Coil(tuple(map(float, amps[::16])), tuple(map(float, flux[::16])), **more)


@lru_cache(maxsize=256)
def coil_on(core: CoilCore, turns: float) -> Coil:
    """A coil of `turns` on `core`, known to where `LEAST_SHARE` of its inductance is left."""
    a, b, c = core.bias
    last = ((0.01 / LEAST_SHARE - a) / b) ** (1 / c) * core.path_mm / (OERSTED * turns)
    return _coil(lambda i: core.share(turns, i), last, core=core, turns=turns)


@lru_cache(maxsize=256)
def coil_by(points: tuple) -> Coil:
    """A coil by its datasheet's curve: `(amps, the share of its inductance left)`, rising from none, straight between."""
    amps, left = zip((0.0, 1.0), *points)
    return _coil(lambda i: float(np.interp(i, amps, left)), amps[-1])


_MIX_26 = {"within": 0.10, "bias": (1e-2, 9.7e-6, 1.72), "loss": GaussLoss(1e9, 1.1e8, 1.9e6, 1.9e-13), "loss_most": 95 / 83}
T90_26 = CoilCore("T90-26", 70.0, area_mm2=39.5, path_mm=57.8, volume_mm3=2280.0, source="Micrometals' T90-26 datasheet, 2022", **_MIX_26)
T106_26 = CoilCore("T106-26", 93.0, area_mm2=65.9, path_mm=64.9, volume_mm3=4280.0, source="Micrometals' T106-26 datasheet, 2019", **_MIX_26)

__all__ = ["Coil", "CoilCore", "GaussLoss", "PowerLoss", "T106_26", "T90_26", "coil_by", "coil_on"]
