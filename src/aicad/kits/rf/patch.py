"""The rf kit's patch maths (analysis layer spec §4 row P6): a rectangular microstrip patch by the transmission-line
model (Balanis, Antenna Theory, 4th ed., §14.2.1), its resonance under temperature and strain, and the substrates
the kit knows. Pure Python.

- `design(freq, er, h)`: the patch's width W = c/(2f)·√(2/(εr+1)) and length L = c/(2f√εeff) − 2ΔL, with
  εeff = (εr+1)/2 + (εr−1)/2·(1 + 12h/W)^−½ and the fringe ΔL = 0.412h(εeff+0.3)(W/h+0.264)/((εeff−0.258)(W/h+0.8)).
- `resonance(length, width, h, er)`: f = c/(2(L+2ΔL)√εeff), the design's inverse (exactly: `design` then `resonance`
  gives `freq` back).
- Under a strain ε every length of the patch grows by (1+ε): εeff depends on h/W alone, ΔL scales with h, so
  f → f₀/(1+ε), the slope −f₀ per unit strain (Yi et al., SPIE 2011, R§3 of the coupling research).
- Under a temperature T the substrate's permittivity drifts by its TCεr: εr(T) = εr·(1 + TCεr·(T − T_ref)).
- `MEASURED_RATIO`: Yi measured 0.73 to 0.79 kHz/µε against a predicted 0.92 kHz/µε (a 920 MHz patch); the gap is
  how εr changes with strain. A strain's shift is banded from 0.73/0.92 of the prediction to all of it."""
import math

from aicad.core.graph import ModelError

C_MM = 299_792_458_000.0  # mm/s

MEASURED_RATIO = (0.73 / 0.92, 1.0)  # a strain's measured shift over the prediction, Yi 2011's least to the model's


def effective(er: float, h: float, w: float) -> float:
    """εeff of a microstrip of width `w` on a substrate `h` thick (mm), εr `er`."""
    return (er + 1) / 2 + (er - 1) / 2 / math.sqrt(1 + 12 * h / w)


def fringe(er: float, h: float, w: float) -> float:
    """ΔL (mm): how far each radiating edge's fringing field reaches past it."""
    e = effective(er, h, w)
    return 0.412 * h * (e + 0.3) * (w / h + 0.264) / ((e - 0.258) * (w / h + 0.8))


def design(freq: float, er: float, h: float) -> tuple:
    """`(L, W)` in mm of a patch resonant at `freq` Hz on a substrate of εr `er`, `h` mm thick; refused where the
    substrate is so thick that its fringes alone are half a wave."""
    w = C_MM / (2 * freq) * math.sqrt(2 / (er + 1))
    length = C_MM / (2 * freq * math.sqrt(effective(er, h, w))) - 2 * fringe(er, h, w)
    if length <= 0:
        raise ModelError(f"no patch resonates at {freq / 1e9:g} GHz on {h:g} mm of εr {er:g}: its fringing fields alone "
                         f"are over half a wave long: a thinner substrate", code="bad-part")
    return length, w


def resonance(length: float, width: float, h: float, er: float) -> float:
    """The resonant frequency (Hz) of a patch `length` x `width` mm on `h` mm of εr `er`."""
    return C_MM / (2 * (length + 2 * fringe(er, h, width)) * math.sqrt(effective(er, h, width)))


def radiating_length(length: float, width: float, h: float, er: float) -> float:
    """L + 2ΔL (mm): the distance between the two radiating slots of the cavity model."""
    return length + 2 * fringe(er, h, width)


def resonance_at(length: float, width: float, h: float, er: float, *, strain: float = 0.0,
                 tc: float = 0.0, dt: float = 0.0) -> float:
    """The resonance (Hz) at a strain `strain` (every length x (1+ε)) and a temperature `dt` K from the reference
    (εr x (1 + `tc`·dt))."""
    s = 1.0 + strain
    return resonance(length * s, width * s, h * s, er * (1.0 + tc * dt))


# substrates: (εr, its source), (TCεr 1/K, its source); a project's [materials.<name>] permittivity = and
# permittivity_tc = take the place of these
SUBSTRATES = {
    "ro4003c": ((3.55, "Rogers RO4003C data sheet: design Dk 3.55 (process Dk 3.38 ± 0.05), 8 to 40 GHz"),
                (40e-6, "Rogers RO4003C data sheet: TCDk +40 ppm/°C, -50 to 150°C")),
    "ro4350b": ((3.66, "Rogers RO4350B data sheet: design Dk 3.66 (process Dk 3.48 ± 0.05)"),
                (50e-6, "Rogers RO4350B data sheet: TCDk +50 ppm/°C, -50 to 150°C")),
    "rt5880": ((2.20, "Rogers RT/duroid 5880 data sheet: Dk 2.20 ± 0.02"),
               (-125e-6, "Rogers RT/duroid 5880 data sheet: TCDk -125 ppm/°C, -50 to 150°C")),
    "fr4": ((4.4, "typical FR-4 at 1 MHz (4.2 to 4.7 by laminate; lower at GHz)"), None),
}


def permittivity_of(material) -> tuple | None:
    """`[materials.<name>] permittivity`'s default: the kit's table."""
    found = SUBSTRATES.get(material) if material is not None else None
    return None if found is None else found[0]


def permittivity_tc_of(material) -> tuple | None:
    """`[materials.<name>] permittivity_tc`'s default: the kit's table (FR-4's is not given by its makers)."""
    found = SUBSTRATES.get(material) if material is not None else None
    return None if found is None or found[1] is None else found[1]


def parse_permittivity(raw) -> float:
    if isinstance(raw, bool) or not isinstance(raw, (int, float)) or not 1.0 <= raw <= 100.0:
        raise ValueError(f"expected a relative permittivity (εr) as a plain number from 1 to 100, like 3.55 (RO4003C's), "
                         f"got {raw!r}")  # builtin-ok: the profile makes it a bad-profile error
    return float(raw)


def parse_tc(raw) -> float:
    if isinstance(raw, bool) or not isinstance(raw, (int, float)) or not -1e-3 <= raw <= 1e-3:
        raise ValueError(f"expected a permittivity's temperature coefficient in 1/K as a plain number, like 40e-6 "
                         f"(+40 ppm/K), got {raw!r}")  # builtin-ok: as above
    return float(raw)
