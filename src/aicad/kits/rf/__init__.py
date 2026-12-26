"""The rf kit, `from aicad.kits import rf` (analysis layer spec §4 rows P6 and §4.1): antennas as parts, their
patterns and resonance as analyses, registered as the `rf` analysis kit (`KIT`).

    from aicad.kits import rf

    class Tracker(rf.PatchArray):                     # a planar array of microstrip patches on a ground plane
        freq = 10 * rf.GHz
        elements = (24, 24)                            # along x, along y; spaced λ/2 at freq unless spacing= says
        substrate = "ro4003c"                          # [materials.ro4003c] in project.toml (its density)
        taper = rf.taylor(-30, nbar=4)                 # the feed's amplitudes, both axes (or a pair)

    class Radar(Assembly):
        def checks(self):
            yield rf.pattern(self.tracker, steer=(20 * deg, 0 * deg))    # its far field, steered by phase
            yield rf.beam_ok(self.tracker, beamwidth=6 * deg, gain=30, sidelobes=-25)
            yield rf.patch(self.tracker)                                  # the patches' resonance, warmed
            yield rf.detune_ok(self.tracker, within=50 * rf.MHz)

- `PatchArray`: an assembly of a substrate board (top at z = 0, its ground plane under it) and nx x ny patches on
  it, each a part with a `feed` port; the array's own frame is the pattern's (boresight +z, θ from it, φ from +x),
  and `mount` is the board's underside. Each patch is sized for `freq` by the transmission-line model (`rf.patch`'s
  maths, `aicad.kits.rf.patch`) at its substrate's εr, unless `patch = (L, W)` says.
- `pattern(antenna, steer=, deform=)`: element pattern x array factor at `freq` (and the ends of `band`), written
  as facets of the antenna: `pattern` (dBi over θ 0..90° x φ 0..355°), `directivity`, `loss` (its `feed`'s, dB),
  `gain` (the one less the other, dBi),
  `beamwidth` (half-power, along x and along y), `sidelobe` (the highest lobe outside the main one, dB under it) and
  `pointing` (θ, φ). `deform=True` also reads each element's `shift[port]` (a growth analysis of the same checks()
  writes it, by facet name) as where the element really is.
- `beam_ok(antenna, beamwidth=, coverage=, gain=, sidelobes=, pointing=)`: the pattern's figures against limits over
  their band: pass, fail (`rf-beam`), or a pass that warns `rf-beam-band`.
- `patch(antenna, t_ref=20, strain=False)`: `f_res` of the antenna's patches at the substrate's `temperature` (its
  TCεr), and under the board's `strain` (by facet name) when `strain=True`.
- `detune_ok(antenna, within=)`: |f_res − freq| under `within`: pass, fail (`rf-detuned`), or warn
  `rf-detune-band`.

Array factor only: no mutual coupling, no scan blindness, no full-wave field (spec §4.1). Pure Python but for
`aicad.kits.rf.kernel`."""
from dataclasses import dataclass
from typing import ClassVar

from aicad.analysis.facets import Facet, Reader
from aicad.materials import Property
from aicad.analysis.kits import Code, KitView, Solver, Table
from aicad.kit import Kit, register
from aicad.checks import Declaration, Measured, moved
from aicad.core.datums import Datum
from aicad.core.declaration import check_part, short_name
from aicad.core.features import Box
from aicad.core.graph import ModelError
from aicad.core.part import Assembly, Part
from aicad.core.units import Hz, Length, Quantity, deg, mm, value_text
from aicad.errors import caller_source
from aicad.kits.rf.array import GRID_PHI, GRID_THETA, Taper, TaperRange, wavelength
from aicad.kits.rf.feed import ROUTES, PrintedFeed, StatedLoss, loss_tangent_of, parse_loss_tangent
from aicad.kits.rf.patch import (
    design,
    parse_permittivity,
    parse_tc,
    permittivity_of,
)
from aicad.kits.rf.rf_solve import solve_patch, solve_pattern

GHz = 1e9 * Hz
MHz = 1e6 * Hz

uniform = Taper("uniform")


def taylor(sll: float = -30, *, nbar: int = 4) -> Taper:
    """A Taylor taper (one-parameter n̄): sidelobes about `sll` dB under the peak, the first `nbar` − 1 held there."""
    try:
        return Taper("taylor", float(sll), nbar)
    except (TypeError, ValueError) as e:
        raise ModelError(f"rf.taylor(sll, nbar=): {e}", code="bad-check-args", source=caller_source()) from None


def chebyshev(sll: float = -30) -> Taper:
    """A Dolph-Chebyshev taper: every sidelobe at `sll` dB under the peak (the narrowest beam for that level)."""
    try:
        return Taper("chebyshev", float(sll))
    except (TypeError, ValueError) as e:
        raise ModelError(f"rf.chebyshev(sll): {e}", code="bad-check-args", source=caller_source()) from None


def between(one: Taper, other: Taper, *, likely: Taper) -> TaperRange:
    """A taper not known exactly: `taper = rf.between(rf.uniform, rf.taylor(-30), likely=rf.taylor(-25))`. All three are
    solved, and every figure of the beam is banded over them."""
    if not all(isinstance(t, Taper) for t in (one, other, likely)):
        raise ModelError("rf.between(one, other, likely=) takes three tapers: rf.uniform, rf.taylor(...) or "
                         "rf.chebyshev(...)", code="bad-check-args", source=caller_source())
    return TaperRange(likely, (one, other))


def feed_loss(least: float, most: float | None = None) -> StatedLoss:
    """An antenna's losses as known or measured, in dB: `feed = rf.feed_loss(0.5, 1.5)`, or one figure. All between its
    connector and the air: lines, splitters, mismatch, the patches' own."""
    line = caller_source()
    lo = _db(least, "rf.feed_loss(least)", line, 0, 60)
    hi = lo if most is None else _db(most, "rf.feed_loss(most)", line, 0, 60)
    if lo is None or hi < lo:
        raise ModelError(f"rf.feed_loss(least, most) is a loss in dB from the least to the most, got "
                         f"{value_text(least)}, {value_text(most)}", code="bad-check-args", source=line)
    return StatedLoss(lo, hi)


def printed_feed(along_x: str, along_y: str, *, board: str, thickness, impedance: float = 50,
                 roughness=None, beyond: StatedLoss | None = None) -> PrintedFeed:
    """An antenna's printed feed lines, their loss worked out: `feed = rf.printed_feed("series", "tree", board="ro4003c",
    thickness=0.508 * mm)`. The lines run from the array's middle along y, then along x. "series": one line past each
    element in turn; "tree": the same length to every element; "apart": a connector each, no line. `board`: the lines'
    laminate (its `permittivity` and `loss_tangent`); `impedance` in Ω; `roughness`: its foil's RMS roughness (None: the laminate's standard foil).
    The loss is the lines' alone, by the shortest way; `beyond=rf.feed_loss(0, 2)` states what comes on top: splitters,
    mismatch, the patches' own."""
    line = caller_source()
    if along_x not in ROUTES or along_y not in ROUTES:
        raise ModelError(f"rf.printed_feed(along_x, along_y): each is 'series', 'tree' or 'apart', got "
                         f"{value_text(along_x)}, {value_text(along_y)}", code="bad-check-args", source=line)
    if isinstance(impedance, bool) or not isinstance(impedance, (int, float)) or not 10 <= impedance <= 200:
        raise ModelError(f"rf.printed_feed(impedance=) is in Ω, a plain number from 10 to 200, got "
                         f"{value_text(impedance)}", code="bad-check-args", source=line)
    if beyond is not None and not isinstance(beyond, StatedLoss):
        raise ModelError(f"rf.printed_feed(beyond=) is a rf.feed_loss(...), got {value_text(beyond)}",
                         code="bad-check-args", source=line)
    rough = roughness if roughness is None else 1e3 * _quantity(roughness, "length", "rf.printed_feed(roughness=)",
                                                                "2.8 * um")
    return PrintedFeed((along_x, along_y), board,
                       _quantity(thickness, "length", "rf.printed_feed(thickness=)", "0.508 * mm"), float(impedance), rough,
                       beyond)


# --- the parts ------------------------------------------------------------------------------------------------------


class Substrate(Part):
    """An array's board: `width` x `depth` x `thickness`, its top at z = 0 (the patches' side), its ground plane
    under it. Its material is the array's `substrate` (a subclass per material, `substrate_class`)."""

    process = "none"
    material = "fr4"
    width: Length = 100 * mm
    depth: Length = 100 * mm
    thickness: Length = 0.813 * mm

    def build(self):
        self.body = Box(self.width, self.depth, self.thickness).at(0 * mm, 0 * mm, -self.thickness)
        self.mount_at = Datum.frame(at=(0 * mm, 0 * mm, -self.thickness), normal="-z")
        self.port("mount", self.mount_at)


_SUBSTRATES: dict = {}


def substrate_class(material: str) -> type:
    """The `Substrate` of `material` (one class per name, kept in this module so a build worker finds it)."""
    found = _SUBSTRATES.get(material)
    if found is None:
        name = "Substrate_" + "".join(c if c.isalnum() else "_" for c in material)
        found = type(name, (Substrate,), {"material": material, "__module__": __name__, "__qualname__": name})
        _SUBSTRATES[material] = found
        globals()[name] = found
    return found


class PatchPad(Part):
    """One radiating patch: `length` (along x, its resonant length) x `width`, copper 35µm, centred on its `feed`
    port (a frame at its centre, n up: where the element's phase is taken)."""

    process = "none"
    material = "copper"
    length: Length = 7 * mm
    width: Length = 9 * mm
    copper: Length = 0.035 * mm

    def build(self):
        self.body = Box(self.length, self.width, self.copper)
        self.feed_at = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        self.port("feed", self.feed_at)


def _quantity(value, dim: str, what: str, example: str) -> float:
    if not isinstance(value, Quantity) or value.dim != dim or not value.value > 0:
        raise ModelError(f"{what} takes a {dim} over 0, like {example}, got {value_text(value)}", code="bad-part",
                         source=None)
    return float(value.value)


class PatchArray(Assembly):
    """A planar array of microstrip patches (the module docstring). Class attributes:

    - `freq`: its design frequency (`10 * rf.GHz`); `band`: `(f_lo, f_hi)` it works over, or None;
    - `elements`: `(nx, ny)`; `spacing`: a length or `(dx, dy)`, None for λ/2 at `freq`;
    - `substrate`: its board's material (εr from `[materials.<name>] permittivity`, else the kit's table);
      `thickness`: the board's; `margin`: the board past the outer patches' centres, a length or `(along x, along y)`
      (None: one spacing);
    - `taper`: `rf.uniform`, `rf.taylor(...)`, `rf.chebyshev(...)` , `rf.between(...)` or a pair
      (along x, along y);
    - `feed`: its losses, `rf.printed_feed(...)` or `rf.feed_loss(...)`; None: not known, and its gain is then only its
      directivity;
    - `phase_bits`: its phase shifters' resolution (None: exact); `patch`: `(L, W)` lengths, None for designed;
    - `element`: "patch" (the cavity model, sized as drawn), "aperture" (an ideal cell, √cos θ) or "isotropic"."""

    antenna: ClassVar[bool] = True
    freq = 10e9 * Hz
    band = None
    elements = (4, 4)
    spacing = None
    substrate = "fr4"  # a built-in material; a project names its own (RO4003C, with its density)
    thickness: Length = 0.813 * mm
    margin = None
    taper = uniform
    feed = None
    phase_bits = None
    patch = None
    element = "patch"

    # the design, read by the kit's kernel (`aicad.kits.rf.kernel.rf_reader.arrays`) and by build()

    def frequency(self) -> float:
        return _quantity(self.freq, "frequency", f"{type(self).__name__}.freq", "10 * rf.GHz")

    def counts(self) -> tuple:
        e = self.elements
        if not (isinstance(e, tuple) and len(e) == 2 and all(isinstance(n, int) and not isinstance(n, bool)
                                                            and 1 <= n <= 128 for n in e)):
            raise ModelError(f"{type(self).__name__}.elements is (nx, ny), whole numbers from 1 to 128, got "
                             f"{value_text(e)}", code="bad-part", source=None)
        return e

    def pitch(self) -> tuple:
        """(dx, dy) in mm."""
        if self.spacing is None:
            half = wavelength(self.frequency()) / 2
            return half, half
        return self._lengths("spacing")

    def _lengths(self, name: str) -> tuple:
        """The attribute `name`, a length or (along x, along y), as a pair in mm."""
        s = getattr(self, name)
        pair = s if isinstance(s, tuple) else (s, s)
        if len(pair) != 2:
            raise ModelError(f"{type(self).__name__}.{name} is a length or (along x, along y), got {value_text(s)}",
                             code="bad-part", source=None)
        return tuple(_quantity(x, "length", f"{type(self).__name__}.{name}", "15 * mm") for x in pair)

    def feed_design(self) -> PrintedFeed | StatedLoss | None:
        if self.feed is not None and not isinstance(self.feed, (PrintedFeed, StatedLoss)):
            raise ModelError(f"{type(self).__name__}.feed is rf.printed_feed(...), rf.feed_loss(...) or None, got "
                             f"{value_text(self.feed)}", code="bad-part", source=None)
        return self.feed

    def tapers(self) -> tuple:
        t = self.taper
        pair = t if isinstance(t, tuple) else (t, t)
        if len(pair) != 2 or not all(isinstance(x, (Taper, TaperRange)) for x in pair):
            raise ModelError(f"{type(self).__name__}.taper is rf.uniform, rf.taylor(...), rf.chebyshev(...), rf.between(...) "
                             f"or a pair of them (along x, along y), got {value_text(t)}", code="bad-part", source=None)
        return pair

    def frequencies(self) -> tuple:
        """`(f_lo, f, f_hi)` in Hz (f alone at each end with no band)."""
        f = self.frequency()
        if self.band is None:
            return f, f, f
        b = self.band
        if not (isinstance(b, tuple) and len(b) == 2):
            raise ModelError(f"{type(self).__name__}.band is (f_lo, f_hi), got {value_text(b)}", code="bad-part",
                             source=None)
        lo, hi = (_quantity(x, "frequency", f"{type(self).__name__}.band", "9.5 * rf.GHz") for x in b)
        if not lo <= f <= hi:
            raise ModelError(f"{type(self).__name__}.band ({lo / 1e9:g} to {hi / 1e9:g} GHz) holds freq "
                             f"({f / 1e9:g} GHz)", code="bad-part", source=None)
        return lo, f, hi

    def permittivity(self) -> float:
        """The εr the patches are sized at: the kit's table for its substrate (a project's value is read by
        rf.patch, which then says how far the drawn patch is detuned)."""
        found = permittivity_of(self.substrate)
        if found is None:
            raise ModelError(f"{type(self).__name__}: the rf kit has no εr for {self.substrate!r} to size its patches "
                             f"by: give patch = (L, W), or use one of ro4003c, ro4350b, rt5880, fr4",
                             code="bad-part", source=None)
        return found[0]

    def patch_size(self) -> tuple:
        """(L, W) in mm, as drawn."""
        if self.patch is not None:
            p = self.patch
            if not (isinstance(p, tuple) and len(p) == 2):
                raise ModelError(f"{type(self).__name__}.patch is (L, W), got {value_text(p)}", code="bad-part",
                                 source=None)
            return tuple(_quantity(x, "length", f"{type(self).__name__}.patch", "7.5 * mm") for x in p)
        return design(self.frequency(), self.permittivity(), float(self.thickness.value))

    def build(self):
        nx, ny = self.counts()
        dx, dy = self.pitch()
        length, width = self.patch_size()
        if length >= dx or width >= dy:
            raise ModelError(f"{type(self).__name__}: its patches ({length:.2f} x {width:.2f} mm) overlap at its spacing "
                             f"({dx:.2f} x {dy:.2f} mm): space them wider or give a smaller patch", code="bad-part",
                             source=None)
        mx, my = (dx, dy) if self.margin is None else self._lengths("margin")
        self.board = substrate_class(self.substrate)(width=((nx - 1) * dx + 2 * mx) * mm,
                                                     depth=((ny - 1) * dy + 2 * my) * mm, thickness=self.thickness)
        self.patches = [PatchPad(length=length * mm, width=width * mm).at(
            ((i - (nx - 1) / 2) * dx) * mm, ((j - (ny - 1) / 2) * dy) * mm, 0 * mm)
            for j in range(ny) for i in range(nx)]
        self.port("mount", self.board.mount)


# --- the declarations -----------------------------------------------------------------------------------------------


def _antenna(value, what: str, line) -> PatchArray:
    target = check_part(value, what, line)
    if not isinstance(target, PatchArray):
        raise ModelError(f"{what}: expected an antenna (an rf.PatchArray), got {value_text(value)}",
                         code="bad-check-args", source=line)
    return target


def _angle(value, what: str, line, lo: float, hi: float) -> float:
    if not isinstance(value, Quantity) or value.dim != "angle" or not lo <= value.value <= hi:
        raise ModelError(f"{what} takes an angle from {lo:g} to {hi:g}deg, like 20 * deg, got {value_text(value)}",
                         code="bad-check-args", source=line)
    return float(value.value)


@dataclass(frozen=True, eq=False)
class PatternAnalysis(Declaration):
    """`rf.pattern(antenna, steer=, deform=)`'s declaration: the antenna's far field. Heavy alone (run by `aicad
    analyse`, `--level heavy` or `--only rf`), unkept by the check cache as `thermal.network` is (its solve is kept by the
    facet store)."""

    measured_by = Measured("aicad.kits.rf.kernel.rf_reader:measure_pattern")

    antenna: object = None
    steer: tuple = (0.0, 0.0)
    deform: bool = False
    levels = ("heavy",)
    analysis = True
    keyed = False

    def default_name(self) -> str:
        at = "" if self.steer == (0.0, 0.0) else f", {self.steer[0]:g}°/{self.steer[1]:g}°"
        moved = ", moved" if self.deform else ""
        return f"rf.pattern({short_name(self.antenna)}{at}{moved})"


def pattern(antenna, *, steer=None, deform: bool = False, name: str | None = None,
            runs_at: str | None = None) -> PatternAnalysis:
    """`antenna`'s far field in `checks()`: `yield rf.pattern(self.tracker, steer=(20 * deg, 0 * deg))`. `steer`:
    (θ₀, φ₀) its phase shifters point it at (θ₀ from boresight, 0 to 80deg; φ₀ from its x). `deform=True`: each
    element's `shift[port]` (a growth analysis of the same checks()) is where it really is. Heavy alone: `aicad analyse
    FILE` or `aicad build --level heavy` runs it."""
    line = caller_source()
    target = _antenna(antenna, "rf.pattern", line)
    if steer is None:
        steer = (0 * deg, 0 * deg)
    if not (isinstance(steer, tuple) and len(steer) == 2):
        raise ModelError(f"rf.pattern(steer=) is (θ, φ), like (20 * deg, 0 * deg), got {value_text(steer)}",
                         code="bad-check-args", source=line)
    st = (_angle(steer[0], "rf.pattern(steer=)'s θ", line, 0, 80),
          _angle(steer[1], "rf.pattern(steer=)'s φ", line, -360, 360) % 360.0)
    if not isinstance(deform, bool):
        raise ModelError(f"rf.pattern(deform=) is True or False, got {value_text(deform)}", code="bad-check-args",
                         source=line)
    return moved(PatternAnalysis(antenna=target, steer=st, deform=deform, name=name, source=line,
                                 function="rf.pattern"), runs_at)


@dataclass(frozen=True, eq=False)
class BeamOk(Declaration):
    """`rf.beam_ok(...)`: the pattern's figures against limits. An analysis, unkept by the check cache."""

    measured_by = Measured("aicad.kits.rf.kernel.rf_reader:measure_beam")

    antenna: object = None
    beamwidth: tuple | None = None
    coverage: tuple | None = None
    gain: float | None = None
    sidelobes: float | None = None
    pointing: float | None = None
    pattern: str | None = None
    levels = ("heavy",)
    analysis = True
    keyed = False

    def default_name(self) -> str:
        return f"rf.beam_ok({short_name(self.antenna)})"

    def depends_on(self, declared: list) -> list:
        return [d for d in declared if isinstance(d, PatternAnalysis) and d.antenna is self.antenna
                and (self.pattern is None or d.label == self.pattern)]


def _pair(value, what: str, line) -> tuple | None:
    if value is None:
        return None
    pair = value if isinstance(value, tuple) else (value, value)
    if len(pair) != 2:
        raise ModelError(f"{what} is an angle or (along x, along y), got {value_text(value)}", code="bad-check-args",
                         source=line)
    return tuple(_angle(x, what, line, 0, 180) for x in pair)


def _db(value, what: str, line, lo: float, hi: float) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not lo <= value <= hi:
        raise ModelError(f"{what} is in dB, a plain number from {lo:g} to {hi:g}, got {value_text(value)}",
                         code="bad-check-args", source=line)
    return float(value)


def beam_ok(antenna, *, beamwidth=None, coverage=None, gain=None, sidelobes=None, pointing=None,
            pattern: str | None = None, name: str | None = None, runs_at: str | None = None) -> BeamOk:
    """`antenna`'s beam, read from this checks()' `rf.pattern` of it (`pattern=`: the one of that name): each
    half-power width at most `beamwidth` (a narrow beam: an angle, or (along x, along y)) and at least `coverage` (a
    wide one), its gain, losses and all, at least `gain` dBi, every sidelobe at most `sidelobes` dB under the peak (a
    grating lobe among them), its peak within `pointing` of where it is steered. Over the band: pass when every end meets
    them, fail (`rf-beam`) when one is missed at every end, else a pass that warns `rf-beam-band`. A gain met by an
    antenna whose `feed` isn't stated warns `rf-loss-unknown`: its losses are still to come off."""
    line = caller_source()
    target = _antenna(antenna, "rf.beam_ok", line)
    bw, cov = _pair(beamwidth, "rf.beam_ok(beamwidth=)", line), _pair(coverage, "rf.beam_ok(coverage=)", line)
    g = _db(gain, "rf.beam_ok(gain=)", line, -30, 80)
    sl = _db(sidelobes, "rf.beam_ok(sidelobes=)", line, -120, 0)
    pt = None if pointing is None else _angle(pointing, "rf.beam_ok(pointing=)", line, 0, 90)
    if all(x is None for x in (bw, cov, g, sl, pt)):
        raise ModelError("rf.beam_ok(...) needs a limit: beamwidth=, coverage=, gain=, sidelobes= or pointing=",
                         code="bad-check-args", source=line)
    return moved(BeamOk(antenna=target, beamwidth=bw, coverage=cov, gain=g, sidelobes=sl, pointing=pt,
                        pattern=pattern, name=name, source=line, function="rf.beam_ok"), runs_at)


@dataclass(frozen=True, eq=False)
class PatchAnalysis(Declaration):
    """`rf.patch(antenna, t_ref=, strain=)`'s declaration: the patches' resonance at the board's temperature."""

    measured_by = Measured("aicad.kits.rf.kernel.rf_reader:measure_patch")

    antenna: object = None
    t_ref: float = 20.0
    strain: bool = False
    levels = ("heavy",)
    analysis = True
    keyed = False

    def default_name(self) -> str:
        return f"rf.patch({short_name(self.antenna)})"


def patch(antenna, *, t_ref=20, strain: bool = False, name: str | None = None,
          runs_at: str | None = None) -> PatchAnalysis:
    """`antenna`'s patches' resonance `f_res`, in `checks()`: `yield rf.patch(self.tracker)`. The board's
    `temperature` (a `thermal.network` of the same checks(), else its service temperature) moves its εr by its
    TCεr from `t_ref` °C; `strain=True` also reads the board's `strain` (a growth analysis of the same checks()):
    every length x (1 + ε), so f₀/(1 + ε). Heavy alone."""
    line = caller_source()
    target = _antenna(antenna, "rf.patch", line)
    if isinstance(t_ref, bool) or not isinstance(t_ref, (int, float)) or not -50 <= t_ref <= 300:
        raise ModelError(f"rf.patch(t_ref=) is a temperature in °C, a plain number from -50 to 300, got "
                         f"{value_text(t_ref)}", code="bad-check-args", source=line)
    if not isinstance(strain, bool):
        raise ModelError(f"rf.patch(strain=) is True or False, got {value_text(strain)}", code="bad-check-args",
                         source=line)
    return moved(PatchAnalysis(antenna=target, t_ref=float(t_ref), strain=strain, name=name, source=line,
                               function="rf.patch"), runs_at)


@dataclass(frozen=True, eq=False)
class DetuneOk(Declaration):
    """`rf.detune_ok(antenna, within=)`: f_res within `within` Hz of the antenna's `freq`."""

    measured_by = Measured("aicad.kits.rf.kernel.rf_reader:measure_detune")

    antenna: object = None
    within: float = 0.0
    patch: str | None = None
    levels = ("heavy",)
    analysis = True
    keyed = False

    def default_name(self) -> str:
        return f"rf.detune_ok({short_name(self.antenna)})"

    def depends_on(self, declared: list) -> list:
        return [d for d in declared if isinstance(d, PatchAnalysis) and d.antenna is self.antenna
                and (self.patch is None or d.label == self.patch)]


def detune_ok(antenna, *, within, patch: str | None = None, name: str | None = None,
              runs_at: str | None = None) -> DetuneOk:
    """`antenna`'s patches resonate within `within` (a frequency, `50 * rf.MHz`) of its `freq`, read from this
    checks()' `rf.patch` of it: pass when its whole band is inside, fail (`rf-detuned`) when all of it is outside,
    else a pass that warns `rf-detune-band`."""
    line = caller_source()
    target = _antenna(antenna, "rf.detune_ok", line)
    if not isinstance(within, Quantity) or within.dim != "frequency" or not within.value > 0:
        raise ModelError(f"rf.detune_ok(within=) is a frequency over 0, like 50 * rf.MHz, got {value_text(within)}",
                         code="bad-check-args", source=line)
    return moved(DetuneOk(antenna=target, within=float(within.value), patch=patch, name=name, source=line,
                          function="rf.detune_ok"), runs_at)


# --- the plugins (pure: they read the kernel's views) ---------------------------------------------------------------


@dataclass(frozen=True)
class RfPattern:
    """`rf.pattern`'s solve: the antenna `antenna` (its path) steered to `steer`, its elements moved by `shift` when
    `reads` has it. Writes the antenna's `pattern`, `directivity`, `loss`, `gain`, `beamwidth`, `sidelobe` and
    `pointing`, each banded over the band's ends (and the shifts' bands)."""

    scope: str
    antenna: str
    steer: tuple
    reads: tuple = ()
    source: str | None = None
    name: ClassVar[str] = "rf.pattern"
    version: ClassVar[int] = 2
    carries_bands: ClassVar[bool] = True
    writes: ClassVar[tuple] = ("pattern", "directivity", "loss", "gain", "beamwidth", "sidelobe", "pointing")
    views: ClassVar[tuple] = ("rf_arrays",)

    def solve(self, view) -> dict:
        return solve_pattern(self, view)


@dataclass(frozen=True)
class RfPatch:
    """`rf.patch`'s solve: the antenna's `f_res` at its board's `temperature` (and `strain` when read)."""

    scope: str
    antenna: str
    t_ref: float
    reads: tuple = ("temperature",)
    source: str | None = None
    name: ClassVar[str] = "rf.patch"
    version: ClassVar[int] = 1
    carries_bands: ClassVar[bool] = True
    writes: ClassVar[tuple] = ("f_res",)
    views: ClassVar[tuple] = ("rf_arrays",)

    def solve(self, view) -> dict:
        return solve_patch(self, view)


def _pattern_cell(value, band) -> str:
    peak = max(max(row) for row in value)
    return f"peak {peak:.2f} dBi ({len(GRID_THETA)} x {len(GRID_PHI)} cells)"


def _pair_cell(value, band) -> str:
    text = f"{value[0]:.3f}, {value[1]:.3f}"
    if band is None or band[0] == band[1]:
        return text
    return f"{text} ({band[0][0]:.3f}..{band[1][0]:.3f}, {band[0][1]:.3f}..{band[1][1]:.3f})"


def _ghz_cell(value, band) -> str:
    text = f"{value:.4f}"
    return text if band is None or band[0] == band[1] else f"{text} ({band[0]:.4f} to {band[1]:.4f})"


def _db_cell(value, band) -> str:
    text = f"{value:.2f}"
    return text if band is None or band[0] == band[1] else f"{text} ({band[0]:.2f} to {band[1]:.2f})"


_KERNEL = "aicad.kits.rf.kernel.rf_reader"

KIT = register(Kit(
    name="rf", module=__name__,
    summary="antennas: a planar patch array's far field (element x array factor, steering, tapers) and its patches' "
            "resonance warmed and strained",
    entities={"antenna": f"{_KERNEL}:antennas"},
    facets=(Facet("pattern", ("antenna",), "dBi", shape=("array", (len(GRID_THETA), len(GRID_PHI))),
                  means="an antenna's directive gain over θ 0..90° x φ 0..355° (its own frame)"),
            Facet("directivity", ("antenna",), "dBi", means="an antenna's directivity at its peak, before any loss"),
            Facet("loss", ("antenna",), "dB", means="an antenna's loss in its feed (0 when its feed isn't stated)"),
            Facet("gain", ("antenna",), "dBi", means="an antenna's gain at its peak: its directivity less its loss"),
            Facet("beamwidth", ("antenna",), "deg", shape=("array", (2,)),
                  means="an antenna's half-power widths along its x and along its y"),
            Facet("sidelobe", ("antenna",), "dB", means="an antenna's highest lobe outside its main one, under it"),
            Facet("pointing", ("antenna",), "deg", shape=("array", (2,)), means="where an antenna's peak is: θ, φ"),
            Facet("f_res", ("antenna",), "GHz", means="an antenna's patches' resonant frequency")),
    plugins=(RfPattern, RfPatch),
    views=(KitView("rf_arrays", f"{_KERNEL}:arrays"),),
    solvers=(Solver(PatternAnalysis, f"{_KERNEL}:pattern_plugin",
                    writes=("pattern", "directivity", "loss", "gain", "beamwidth", "sidelobe", "pointing"),
                    reads=("temperature", "shift"),
                    plugins=("rf.pattern",),
                    tables=("directivity", "loss", "gain", "beamwidth", "sidelobe", "pointing", "pattern"), kind="antenna",
                    json_key="rf_patterns",
                    absent="no rf.pattern in any checks(): yield rf.pattern(self.antenna) (aicad help rf)"),
             Solver(PatchAnalysis, f"{_KERNEL}:patch_plugin", writes=("f_res",), reads=("temperature", "strain"), plugins=("rf.patch",),
                    tables=("f_res",), kind="antenna", json_key="rf_patches",
                    absent="no rf.patch in any checks(): yield rf.patch(self.antenna) (aicad help rf)")),
    readers=(Reader("rf.beam_ok", ("gain[antenna]", "beamwidth[antenna]", "sidelobe[antenna]", "pointing[antenna]"),
                    "the beam's figures against limits across the band rf.pattern solved"),
             Reader("rf.detune_ok", ("f_res[antenna]",), "the patches' resonance against the antenna's freq")),
    codes=(Code("rf-beam", "rf.beam_ok: a figure misses its limit at every end of the band"),
           Code("rf-beam-band", "rf.beam_ok: a figure meets its limit at some ends of the band and not others"),
           Code("rf-loss-unknown", "rf.beam_ok: a gain met by an antenna whose feed's losses aren't stated"),
           Code("rf-grating-lobe", "rf.pattern: a grating lobe in visible space (spacing over λ/(1 + |sin θ₀|))"),
           Code("rf-detuned", "rf.detune_ok: the patches' resonance outside its limit across its band"),
           Code("rf-detune-band", "rf.detune_ok: the resonance's band straddles the limit")),
    properties=(Property("permittivity", "", "its relative permittivity εr (a substrate's design Dk): rf.patch and "
                         "the patch's size", "rf", parse=parse_permittivity,
                         default="aicad.kits.rf.patch:permittivity_of", example="3.55"),
                Property("permittivity_tc", "1/K", "its permittivity's temperature coefficient (TCDk): rf.patch's "
                         "drift with temperature", "rf", parse=parse_tc,
                         default="aicad.kits.rf.patch:permittivity_tc_of",
                         example="40e-6"),
                Property("loss_tangent", "", "its loss tangent (Df) near the antenna's frequency: rf.printed_feed's loss",
                         "rf", parse=parse_loss_tangent, default="aicad.kits.rf.feed:loss_tangent_of",
                         example="0.0027")),
    tables=(Table("pattern", hide_zero=False, cell=_pattern_cell), Table("gain", hide_zero=False, cell=_db_cell),
            Table("directivity", hide_zero=False, cell=_db_cell), Table("loss", hide_zero=False, cell=_db_cell),
            Table("beamwidth", hide_zero=False, cell=_pair_cell), Table("sidelobe", hide_zero=False, cell=_db_cell),
            Table("pointing", hide_zero=False, cell=_pair_cell), Table("f_res", hide_zero=False, cell=_ghz_cell)),
    asking="An antenna's beam is yielded from checks(): yield rf.pattern(self.antenna, steer=(θ, φ)) with "
           "rf.beam_ok(self.antenna, beamwidth=, gain=, sidelobes=) to hold it to limits, and rf.patch(self.antenna) "
           "with rf.detune_ok(within=) for its resonance warmed (aicad help rf).",
))

__all__ = [
    "KIT",
    "GHz",
    "MHz",
    "PatchArray",
    "PatchPad",
    "Substrate",
    "beam_ok",
    "between",
    "chebyshev",
    "detune_ok",
    "feed_loss",
    "patch",
    "pattern",
    "printed_feed",
    "taylor",
    "uniform",
]
