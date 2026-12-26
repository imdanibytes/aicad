"""The rf kit's array maths (analysis layer spec §4.1): a planar array's far field as an element pattern times an array
factor, its directivity, beamwidths, sidelobe level and pointing. Pure numpy: no OCP, no `aicad.kernel`.

The antenna's own frame: elements in its xy-plane, boresight +z over a ground plane (nothing radiates behind it),
θ from +z, φ from +x. Lengths in mm, frequencies in Hz, angles in degrees at the edges and radians inside.

- Tapers (`Taper`): uniform, Taylor (one-parameter n̄, sampled) and Dolph-Chebyshev, each a real amplitude per element
  along one axis; a planar array's is the product of its two axes'.
- Elements (`ElementPattern`): `isotropic` (1 over the front hemisphere), `aperture` (the ideal cell of an infinite array,
  field √cos θ: an array of them at spacing dx·dy has directivity 4πA/λ² at broadside) and `patch` (the cavity
  model's two radiating slots, Balanis §14.2, h → 0: E-plane cos(kL/2·sinθcosφ), H-plane sinc(kW/2·sinθsinφ)·cosθ).
- Steering: each element's phase −k₀(x·u₀ + y·v₀) at the design frequency (phase shifters, quantised to `bits` when
  given), so the main lobe sits at sin θ₀ there and squints off it at another frequency.
- Displacements (`shifts`): each element where it is, its excitation as designed for where it was drawn: a moved
  element's phase error is k·δ·r̂ in every direction (the growth kit's `shift[port]`, read by facet name).

Only the array factor: no mutual coupling, no scan blindness, no full-wave field (spec §4.1)."""
import math
from dataclasses import dataclass

import numpy as np
from scipy.ndimage import label
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

C_MM = 299_792_458_000.0  # the speed of light, mm/s
FLOOR_DB = 80.0  # a pattern grid's cells are floored this far under its peak (a null is -inf)
CHUNK = 1 << 22  # directions x elements evaluated at once (complex128: 64 MB)


def wavelength(freq: float) -> float:
    """λ in mm at `freq` Hz."""
    return C_MM / freq


# --- tapers ---------------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Taper:
    """An amplitude taper along one axis: `kind` "uniform", "taylor" (`sll` dB under the peak, `nbar`) or
    "chebyshev" (`sll`)."""

    kind: str = "uniform"
    sll: float = -30.0
    nbar: int = 4

    def __post_init__(self):
        if self.kind not in ("uniform", "taylor", "chebyshev"):
            raise ValueError(f"a taper is uniform, taylor or chebyshev, got {self.kind!r}")  # builtin-ok: the kit's spelling raises ModelError first
        if self.kind != "uniform" and not (-120.0 <= self.sll < -13.3):
            raise ValueError(f"a {self.kind} taper's sll is in dB under the peak, from -13.3 (uniform's) down to "
                             f"-120, got {self.sll!r}")  # builtin-ok: as above
        if self.kind == "taylor" and not (isinstance(self.nbar, int) and 2 <= self.nbar <= 20):
            raise ValueError(f"a taylor taper's nbar is a whole number from 2 to 20, got {self.nbar!r}")  # builtin-ok

    def weights(self, n: int) -> np.ndarray:
        """`n` amplitudes, the largest 1."""
        if n == 1 or self.kind == "uniform":
            return np.ones(n)
        w = taylor_weights(n, self.sll, self.nbar) if self.kind == "taylor" else chebyshev_weights(n, self.sll)
        return w / w.max()

    @property
    def text(self) -> str:
        if self.kind == "uniform":
            return "uniform"
        if self.kind == "taylor":
            return f"Taylor {self.sll:g} dB, n̄ {self.nbar}"
        return f"Chebyshev {self.sll:g} dB"


@dataclass(frozen=True)
class TaperRange:
    """A taper known only to lie between two: `likely`, and the `ends`, each solved."""

    likely: Taper
    ends: tuple

    @property
    def text(self) -> str:
        return f"{self.likely.text} (from {self.ends[0].text} to {self.ends[1].text})"


def taylor_weights(n: int, sll: float, nbar: int) -> np.ndarray:
    """Taylor's one-parameter n̄ line source sampled at `n` elements (Taylor 1955; Mailloux, Phased Array Antenna
    Handbook §3.1): A = arccosh(10^(−sll/20))/π, σ² = n̄²/(A² + (n̄ − ½)²), the coefficients F_m for m < n̄, the
    amplitude 1 + 2ΣF_m cos(2πm·x/N) at element x from the middle."""
    r = 10 ** (-sll / 20)
    a = math.acosh(r) / math.pi
    s2 = nbar ** 2 / (a ** 2 + (nbar - 0.5) ** 2)
    ms = np.arange(1, nbar)
    f = np.empty(nbar - 1)
    for i, m in enumerate(ms):
        num = np.prod(1 - m ** 2 / (s2 * (a ** 2 + (ms - 0.5) ** 2)))
        den = np.prod([1 - m ** 2 / j ** 2 for j in ms if j != m])
        f[i] = (-1) ** (m + 1) * num / (2 * den)
    x = (np.arange(n) - (n - 1) / 2) / n
    return 1 + 2 * np.sum(f[:, None] * np.cos(2 * np.pi * ms[:, None] * x[None, :]), axis=0)


def chebyshev_weights(n: int, sll: float) -> np.ndarray:
    """Dolph-Chebyshev amplitudes for `n` elements, every sidelobe at `sll` dB (Dolph 1946): the pattern T_{n−1}(x₀
    cos(πk/n)) sampled and transformed back (the window as scipy's chebwin makes it)."""
    order = n - 1
    r = 10 ** (-sll / 20)
    beta = math.cosh(math.acosh(r) / order)
    k = np.arange(n)
    x = beta * np.cos(np.pi * k / n)
    p = np.where(np.abs(x) > 1, np.cosh(order * np.arccosh(np.maximum(np.abs(x), 1.0))),
                 np.cos(order * np.arccos(np.clip(x, -1.0, 1.0))))
    p = np.where((x < -1) & (order % 2 == 1), -p, p)
    if n % 2:
        w = np.real(np.fft.fft(p))
        half = (n + 1) // 2
        w = w[:half]
        return np.concatenate((w[half - 1:0:-1], w))
    p = p * np.exp(1j * np.pi / n * k)
    w = np.real(np.fft.fft(p))
    half = n // 2 + 1
    return np.concatenate((w[half - 1:0:-1], w[1:half]))


# --- elements -------------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class ElementPattern:
    """An element's pattern: `kind` "isotropic", "aperture" or "patch" (its radiating length `length` and width
    `width` in mm: the effective length L + 2ΔL across which the two slots sit)."""

    kind: str = "aperture"
    length: float = 0.0
    width: float = 0.0

    def field(self, k: float, d: np.ndarray) -> np.ndarray:
        """The field amplitude in the unit directions `d` (D x 3) at wavenumber `k` (rad/mm): 1 at broadside, 0
        behind the ground plane."""
        z = d[:, 2]
        front = z > 0
        if self.kind == "isotropic":
            return front.astype(float)
        if self.kind == "aperture":
            return np.sqrt(np.clip(z, 0.0, None))
        u, v = d[:, 0], d[:, 1]  # sinθcosφ, sinθsinφ
        e_plane = np.cos(k * self.length / 2 * u)
        h_plane = np.sinc(k * self.width / 2 * v / np.pi)
        s2 = u * u + v * v
        with np.errstate(invalid="ignore", divide="ignore"):
            cos2 = np.where(s2 > 0, u * u / s2, 1.0)  # cos²φ
        pol = np.sqrt(cos2 + z * z * (1 - cos2))  # |(cosφ, −cosθ sinφ)|
        return np.where(front, np.abs(e_plane * h_plane) * pol, 0.0)


# --- the array ------------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Array:
    """A planar array as designed: `freq` its design frequency (Hz), `nx` x `ny` elements at `dx`, `dy` (mm), its
    `element`, the tapers along x and y, `steer` (θ₀, φ₀) in degrees, `bits` its phase shifters' resolution (None:
    exact), and `shifts`: each element's displacement (mm, the antenna's frame), in the order x fastest, or ()."""

    freq: float
    nx: int
    ny: int
    dx: float
    dy: float
    element: ElementPattern = ElementPattern()
    taper_x: Taper = Taper()
    taper_y: Taper = Taper()
    steer: tuple = (0.0, 0.0)
    bits: int | None = None
    shifts: tuple = ()

    @property
    def n(self) -> int:
        return self.nx * self.ny

    def lattice(self) -> tuple:
        """The drawn element positions along x and along y (mm), centred."""
        return ((np.arange(self.nx) - (self.nx - 1) / 2) * self.dx, (np.arange(self.ny) - (self.ny - 1) / 2) * self.dy)

    def positions(self) -> np.ndarray:
        """Each element's drawn position (n x 3, x fastest)."""
        xs, ys = self.lattice()
        gx, gy = np.meshgrid(xs, ys)  # ny x nx
        return np.stack((gx.ravel(), gy.ravel(), np.zeros(self.n)), axis=1)

    def excitation(self) -> np.ndarray:
        """Each element's complex weight (ny x nx): the tapers' amplitudes, the steering phase at the design
        frequency (quantised to `bits`)."""
        xs, ys = self.lattice()
        k0 = 2 * math.pi / wavelength(self.freq)
        t0, p0 = math.radians(self.steer[0]), math.radians(self.steer[1])
        u0, v0 = math.sin(t0) * math.cos(p0), math.sin(t0) * math.sin(p0)
        phase = -k0 * (xs[None, :] * u0 + ys[:, None] * v0)
        if self.bits is not None:
            step = 2 * math.pi / 2 ** self.bits
            phase = np.round(phase / step) * step
        amp = self.taper_y.weights(self.ny)[:, None] * self.taper_x.weights(self.nx)[None, :]
        return amp * np.exp(1j * phase)

    def factor(self, freq: float, d: np.ndarray) -> np.ndarray:
        """The array factor (complex, D) in the unit directions `d` (D x 3) at `freq`."""
        k = 2 * math.pi / wavelength(freq)
        w = self.excitation()
        out = np.empty(len(d), dtype=complex)
        if not self.shifts:  # a regular lattice: the factor separates, AF = ex(u)ᵀ·W·ey(v)
            xs, ys = self.lattice()
            step = max(1, CHUNK // max(self.nx, self.ny))
            for i in range(0, len(d), step):
                c = d[i:i + step]
                ex = np.exp(1j * k * c[:, 0:1] * xs[None, :])  # D x nx
                ey = np.exp(1j * k * c[:, 1:2] * ys[None, :])  # D x ny
                out[i:i + step] = np.sum((ey @ w) * ex, axis=1)
            return out
        pos = self.positions() + np.asarray(self.shifts, dtype=float).reshape(self.n, 3)
        wf = w.ravel()
        step = max(1, CHUNK // self.n)
        for i in range(0, len(d), step):
            c = d[i:i + step]
            out[i:i + step] = np.exp(1j * k * (c @ pos.T)) @ wf
        return out

    def power(self, freq: float, d: np.ndarray) -> np.ndarray:
        """The radiated power per steradian, unnormalised (D): |element|²·|AF|²."""
        k = 2 * math.pi / wavelength(freq)
        return (self.element.field(k, d) * np.abs(self.factor(freq, d))) ** 2


def direction(theta, phi) -> np.ndarray:
    """Unit vectors (… x 3) at θ, φ in radians."""
    st = np.sin(theta)
    return np.stack(np.broadcast_arrays(st * np.cos(phi), st * np.sin(phi), np.cos(theta)), axis=-1)


def angles(d) -> tuple:
    """(θ, φ) in degrees of the unit vector `d`, φ in [0, 360) (0 at broadside)."""
    t = math.degrees(math.acos(max(-1.0, min(1.0, float(d[2])))))
    p = math.degrees(math.atan2(float(d[1]), float(d[0]))) % 360.0 if t > 1e-9 else 0.0
    return t, p


# --- what a pattern gives -------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class BeamFigures:
    """A pattern's figures at one frequency: `gain` its directivity in dBi (lossless), `pointing` (θ, φ) in degrees
    of its peak, `beamwidth` its half-power widths (degrees) along the array's x and along its y (cuts through the
    peak in direction cosines: at a scan off both axes, not the principal planes of the scan),
    `sidelobe` its highest lobe outside the main one in dB under the peak (−inf: none), `grid` the pattern in dBi
    over `GRID_THETA` x `GRID_PHI`, and `step` the integration grid's step (degrees)."""

    gain: float
    pointing: tuple
    beamwidth: tuple
    sidelobe: float
    grid: tuple
    step: float


GRID_THETA = tuple(range(0, 91, 2))  # the pattern facet's θ cells, degrees
GRID_PHI = tuple(range(0, 360, 5))  # and its φ cells
STEP = 0.9  # a lobe stands this share or less down to the saddle that parts it from a higher one: 0.46dB


def _estimate(arr: Array, freq: float) -> float:
    """A first guess at the narrowest half-power width (radians): 0.886λ/(N·d) on the larger aperture."""
    lam = wavelength(freq)
    return 0.886 * lam / max(arr.nx * arr.dx, arr.ny * arr.dy, lam)


def _integration_grid(step: float) -> tuple:
    """Midpoints over the front hemisphere at `step` radians: directions (D x 3), each cell's solid angle, and the
    grid's shape (θ x φ)."""
    nt = max(8, math.ceil((math.pi / 2) / step))
    npp = max(16, math.ceil(2 * math.pi / step))
    t = (np.arange(nt) + 0.5) * (math.pi / 2) / nt
    p = (np.arange(npp) + 0.5) * 2 * math.pi / npp
    tt, pp = np.meshgrid(t, p, indexing="ij")
    d = direction(tt.ravel(), pp.ravel())
    w = (np.sin(tt) * (math.pi / 2 / nt) * (2 * math.pi / npp)).ravel()
    return d, w, (nt, npp)


def _lobes(level: np.ndarray) -> np.ndarray:
    """The connected regions of the integration grid where `level` (θ x φ) is true, numbered from 1: φ runs round, and
    the cells round the pole meet there."""
    marks, n = label(level, np.ones((3, 3)))
    seam = [(marks[:, 0], np.roll(marks[:, -1], k)) for k in (0, 1, -1)]
    pole = marks[0][marks[0] > 0]
    a, b = np.concatenate([np.stack(s) for s in seam] + [np.stack((pole, np.roll(pole, 1)))], axis=1)
    met = (a > 0) & (b > 0)
    _, whole = connected_components(coo_matrix((np.ones(met.sum()), (a[met], b[met])), shape=(n + 1, n + 1)))
    return np.where(marks > 0, whole[marks] + 1, 0)


def _sidelobe(arr: "Array", freq: float, d: np.ndarray, pw: np.ndarray, shape: tuple, peak, top: float,
              step: float) -> float:
    """The highest lobe but the one `peak` stands on, over `top` (0: none within `FLOOR_DB`): the level is lowered until
    a second region stands clear of the main one, whatever the main lobe's shape (a tilted line's is a curved ridge),
    and that lobe's own top is climbed to. A rise less than `STEP` over the saddle round it is the grid's ripple."""
    main, level = int(np.argmax(d @ peak)), 1.0
    while level > 10 ** (-FLOOR_DB / 10):
        level *= STEP
        marks = _lobes(pw.reshape(shape) > level * top).ravel()
        others = (marks > 0) & (marks != marks[main]) & (pw > level / STEP * top)
        if marks[main] and others.any():
            return _peak(arr, freq, d[int(np.argmax(np.where(others, pw, 0.0)))], step, free=True)[1] / top
    return 0.0


def _peak(arr: Array, freq: float, start, step: float, free: bool = False):
    """A lobe's peak by a shrinking local search from `start` in direction cosines (unit vector, its power).
    A linear array's factor is a ridge across its line: the search there moves along the line only, so the peak
    stays in its steer's plane (the element pattern alone would decide where on the ridge it is), unless it is
    `free` to: a sidelobe's highest point is wanted, wherever it is."""
    best = np.asarray(start, dtype=float)
    best_p = float(arr.power(freq, best[None, :])[0])
    s = step
    du = (0,) if not free and arr.nx == 1 and arr.ny > 1 else (-2, -1, 0, 1, 2)
    dv = (0,) if not free and arr.ny == 1 and arr.nx > 1 else (-2, -1, 0, 1, 2)
    offs = np.array([(a, b) for a in du for b in dv], dtype=float)
    while s > 1e-9:
        uv = best[None, :2] + offs * s
        r2 = np.sum(uv * uv, axis=1)
        uv = uv[r2 < 1.0]
        cand = np.column_stack((uv, np.sqrt(1.0 - np.sum(uv * uv, axis=1))))
        pw = arr.power(freq, cand)
        i = int(np.argmax(pw))
        if pw[i] > best_p:
            best, best_p = cand[i], float(pw[i])
        else:
            s /= 4
    return best, best_p


def _at(uv) -> np.ndarray:
    uv = np.atleast_2d(uv)
    return np.column_stack((uv, np.sqrt(np.clip(1.0 - np.sum(uv * uv, axis=1), 0.0, None))))


def _cut(arr: Array, freq: float, peak, axis: int, top: float, step: float) -> float:
    """The cut through `peak` along the array's x (`axis` 0) or y (1) in direction cosines: each side's half-power
    direction, and the angle between them (degrees): the half-power width. A side that reaches the horizon first stops
    there."""
    ends = []
    e = np.zeros(2)
    e[axis] = 1.0
    p0 = peak[:2]
    for sign in (1.0, -1.0):
        s = np.arange(1, int(2.0 / step) + 2) * step
        uv = p0[None, :] + sign * s[:, None] * e[None, :]
        n = int(np.argmax(np.sum(uv * uv, axis=1) >= 1.0)) if np.any(np.sum(uv * uv, axis=1) >= 1.0) else len(s)
        s, uv = s[:n], uv[:n]
        p = arr.power(freq, _at(uv)) / top if n else np.zeros(0)
        below = np.nonzero(p < 0.5)[0]
        if len(below):  # bisect the half-power crossing
            i = int(below[0])
            lo, hi = (s[i - 1] if i else 0.0), s[i]
            for _ in range(50):
                mid = (lo + hi) / 2
                if arr.power(freq, _at(p0 + sign * mid * e))[0] / top >= 0.5:
                    lo = mid
                else:
                    hi = mid
            half = (lo + hi) / 2
        else:  # never under half before the horizon
            half = float(s[-1]) if n else 0.0
        ends.append(_at(p0 + sign * half * e)[0])
    return math.degrees(math.acos(max(-1.0, min(1.0, float(ends[0] @ ends[1])))))


def beam(arr: Array, freq: float | None = None) -> BeamFigures:
    """`arr`'s figures at `freq` (its design frequency by default)."""
    freq = arr.freq if freq is None else freq
    step = min(math.radians(1.0), max(math.radians(0.05), _estimate(arr, freq) / 12))
    d, w, shape = _integration_grid(step)
    pw = arr.power(freq, d)
    total = float(np.sum(pw * w))
    t0, p0 = (math.radians(x) for x in arr.steer)
    guess = direction(t0, p0)
    if (arr.nx == 1) != (arr.ny == 1):  # a linear array's beam is looked for along its line, in its steer's plane
        axis = 0 if arr.ny == 1 else 1
        uv = np.tile(guess[:2], (2 * math.ceil(1 / step) + 1, 1))
        uv[:, axis] = np.linspace(-1.0, 1.0, len(uv))
        seen = _at(uv[np.sum(uv * uv, axis=1) < 1.0])
        found = arr.power(freq, seen)
    else:
        seen, found = d, pw
    # where it is steered, unless squint or its elements' shifts took the main lobe away: a search from there would
    # climb a sidelobe
    steered = guess[2] > 0 and float(arr.power(freq, guess[None, :])[0]) >= float(found.max()) * 0.5
    start = guess if steered else seen[int(np.argmax(found))]
    peak, top = _peak(arr, freq, start, step)
    widths = tuple(_cut(arr, freq, peak, axis, top, step / 8) for axis in (0, 1))
    lobe = _sidelobe(arr, freq, d, pw, shape, peak, top, step)
    sidelobe = 10 * math.log10(lobe) if lobe > 0 else -math.inf
    gain = 10 * math.log10(4 * math.pi * top / total)
    gt, gp = np.meshgrid(np.radians(GRID_THETA), np.radians(GRID_PHI), indexing="ij")
    cells = arr.power(freq, direction(gt.ravel(), gp.ravel())) * 4 * math.pi / total
    with np.errstate(divide="ignore"):
        db = 10 * np.log10(cells)
    db = np.maximum(db, gain - FLOOR_DB).reshape(len(GRID_THETA), len(GRID_PHI))
    grid = tuple(tuple(round(float(x), 4) for x in row) for row in db)
    return BeamFigures(gain, angles(peak), widths, sidelobe, grid, math.degrees(step))


def ruze(rms_mm: float, freq: float) -> float:
    """An array's gain ratio under random element displacements of `rms_mm` along the beam (Ruze 1966, one way: the
    phase error is k·δ, half a reflector's): exp(−(2π·rms/λ)²)."""
    return math.exp(-(2 * math.pi * rms_mm / wavelength(freq)) ** 2)


def grating_limit(freq: float, along: float, across: float = 0.0) -> float:
    """The spacing (mm) a rectangular lattice stays under along one axis to keep every grating lobe out of visible
    space, its beam at direction cosines `along` that axis and `across` it: the nearest lobe, at |along| − λ/d, clears
    the unit circle where it passes `across`, so d < λ/(√(1 − across²) + |along|) (λ/(1 + |sin θ₀|) in the axis's own
    plane). Both axes under theirs, a lobe off both is out too: it lies further out than one of them."""
    return wavelength(freq) / (math.sqrt(max(0.0, 1.0 - across * across)) + abs(along))
