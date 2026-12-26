"""The rf kit's feed losses: what an array's printed feed lines take between its connector and its elements. Pure numpy.

- `line(z0, er, h)`: a microstrip's width (mm) and εeff at an impedance (Hammerstad and Jensen 1980, static, thin copper).
- `loss_per_mm(...)`: its loss in dB/mm. The conductor's is Rs/(Z·W)·Kr·Ki, with Ki = exp(−1.2(Z/η₀)^0.7) and Kr = 1 +
  (2/π)·atan(1.4(Δ/δ)²) for a foil of RMS roughness Δ at a skin depth δ (Hammerstad and Jensen 1980); the board's is
  π/λ₀·tanδ·εr/√εeff·(εeff − 1)/(εr − 1). Rogers' split of a 50Ω line on RO4350B at 10GHz (0.14 + 0.14dB/in on 20mil,
  0.27 + 0.13 on 10mil, 0.42 + 0.13 on 6.6mil) is what they are tested against.
- `PrintedFeed`: lines from the array's middle along y, then along x. Along an axis they are in "series" (one line past
  each element in turn: its length is the element's distance from the middle), a "tree" (every element at the same
  length, half the array's) or "apart" (each fed by a connector of its own: no line). The lengths are the shortest
  that reach, so the loss is the least such a feed has.
- `StatedLoss`: a loss measured or known, from and to, in dB.

Not counted unless stated (`PrintedFeed.beyond`): splitters, bends, mismatch, the coupling to the patches and the
patches' own loss."""
import math
from dataclasses import dataclass
from typing import ClassVar

import numpy as np

from aicad.kits.rf.patch import C_MM

ETA = 376.730313668  # Ω, free space
MU = 4e-7 * math.pi
COPPER = 1.724e-8  # Ω·m, annealed copper at 20°C (IEC 60028)
NP = 20 / math.log(10)  # dB per neper
ROUTES = ("series", "tree", "apart")

# loss tangents: (tan δ, its source); a project's [materials.<name>] loss_tangent = takes the place of these
LOSS_TANGENTS = {
    "ro4003c": (0.0027, "Rogers RO4003C data sheet: 0.0027 at 10 GHz, 23°C"),
    "ro4350b": (0.0037, "Rogers RO4350B data sheet: 0.0037 at 10 GHz, 23°C"),
    "rt5880": (0.0009, "Rogers RT/duroid 5880 data sheet: 0.0009 at 10 GHz"),
}
# the RMS roughness (µm) of a laminate's standard half-ounce foil, on the board's side
FOIL_ROUGHNESS = {"ro4003c": 2.8, "ro4350b": 2.8, "rt5880": 2.0}
FOIL_SOURCE = "Rogers, Copper Foils for High Frequency Circuit Materials, table 1: standard ED foil, half-ounce"


def loss_tangent_of(material) -> tuple | None:
    """`[materials.<name>] loss_tangent`'s default: the kit's table."""
    return LOSS_TANGENTS.get(material)


def parse_loss_tangent(raw) -> float:
    if isinstance(raw, bool) or not isinstance(raw, (int, float)) or not 0 <= raw <= 0.5:
        raise ValueError(f"expected a loss tangent as a plain number from 0 to 0.5, like 0.0027 (RO4003C's), got "
                         f"{raw!r}")  # builtin-ok: the profile makes it a bad-profile error
    return float(raw)


def _static(u: float, er: float) -> tuple:
    """(Z, εeff) of a line u = W/h wide."""
    a = 1 + math.log((u ** 4 + (u / 52) ** 2) / (u ** 4 + 0.432)) / 49 + math.log(1 + (u / 18.1) ** 3) / 18.7
    b = 0.564 * ((er - 0.9) / (er + 3)) ** 0.053
    eff = (er + 1) / 2 + (er - 1) / 2 * (1 + 10 / u) ** (-a * b)
    f = 6 + (2 * math.pi - 6) * math.exp(-(30.666 / u) ** 0.7528)
    return ETA / (2 * math.pi) * math.log(f / u + math.sqrt(1 + (2 / u) ** 2)) / math.sqrt(eff), eff


def line(z0: float, er: float, h: float) -> tuple:
    """(W, εeff) of a microstrip of `z0` Ω on `h` mm of εr `er`: the impedance falls as the line widens."""
    lo, hi = 1e-3, 1e3
    for _ in range(80):
        mid = math.sqrt(lo * hi)
        lo, hi = (mid, hi) if _static(mid, er)[0] > z0 else (lo, mid)
    return lo * h, _static(lo, er)[1]


def loss_per_mm(freq: float, z0: float, er: float, h: float, tan_d: float, rough: float) -> tuple:
    """(conductor, board) loss in dB/mm at `freq` Hz; `rough` the foil's RMS roughness in µm (0: smooth, inf: the most
    the formula gives, twice smooth)."""
    w, eff = line(z0, er, h)
    rs = math.sqrt(math.pi * freq * MU * COPPER)
    skin = COPPER / rs * 1e6  # µm
    kr = 1 + 2 / math.pi * math.atan(1.4 * (rough / skin) ** 2)
    ki = math.exp(-1.2 * (z0 / ETA) ** 0.7)
    board = 0.0 if er == 1 else math.pi * freq / C_MM * tan_d * er / math.sqrt(eff) * (eff - 1) / (er - 1)
    return NP * rs / (z0 * w) * kr * ki, NP * board


@dataclass(frozen=True)
class StatedLoss:
    """A feed's loss as stated, `least` to `most` dB."""

    least: float
    most: float
    sources: ClassVar[str] = "rf.feed_loss"

    def losses(self, freq: float, xs, ys, amplitude) -> tuple:
        return self.least, (self.least + self.most) / 2, self.most

    @property
    def text(self) -> str:
        return f"{self.least:g} to {self.most:g} dB, stated"


@dataclass(frozen=True)
class PrintedFeed:
    """A printed feed: its `routes` along x and along y, the `board` its lines are on, `thickness` mm, `impedance` Ω, the
    foil's `roughness` in µm (None: its laminate's standard foil), the loss stated `beyond` the lines and, once the
    kernel has read them, the board's `er` and `tan_d` with their sources."""

    routes: tuple
    board: str
    thickness: float
    impedance: float
    roughness: float | None = None
    beyond: StatedLoss | None = None
    er: float = 0.0
    tan_d: float = 0.0
    sources: str = ""

    @property
    def rough(self) -> float:
        """µm; a foil nobody gives is taken as the roughest."""
        return self.roughness if self.roughness is not None else FOIL_ROUGHNESS.get(self.board, math.inf)

    def losses(self, freq: float, xs, ys, amplitude) -> tuple:
        """(least, likely, most) dB: smooth copper, the foil's roughness, and the roughest the formula knows. Each
        element gets its `amplitude` (ny x nx) whatever its line loses, so the power in is each element's over what its
        own line lets through."""
        along = [{"series": np.abs(p), "tree": np.full(len(p), np.abs(p).max()), "apart": np.zeros(len(p))}[r]
                 for r, p in zip(self.routes, (np.asarray(xs), np.asarray(ys)))]
        length = along[1][:, None] + along[0][None, :]
        power = np.abs(amplitude) ** 2

        def total(rough) -> float:
            per = sum(loss_per_mm(freq, self.impedance, self.er, self.thickness, self.tan_d, rough))
            return 10 * math.log10(float((power * 10 ** (per * length / 10)).sum() / power.sum()))
        extra = (0.0, 0.0, 0.0) if self.beyond is None else self.beyond.losses(freq, xs, ys, amplitude)
        return tuple(total(r) + e for r, e in zip((0.0, self.rough, math.inf), extra))

    @property
    def text(self) -> str:
        foil = "" if self.rough == math.inf else f", foil {self.rough:g} µm rough"
        rest = "no splitter, mismatch or patch loss" if self.beyond is None else f"and {self.beyond.text}, beyond them"
        return (f"printed lines of {self.impedance:g} Ω on {self.thickness:g} mm {self.board}, {self.routes[0]} along x, "
                f"{self.routes[1]} along y{foil}; {rest}")
