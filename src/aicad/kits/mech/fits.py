"""Fits on turned diameters and the keyseat (hardware-fits spec §1).

A round diameter carries an ISO 286 class where the part declares it (`self.fit(self.seat_a, "k6")`, metadata only:
the model stays at nominal). `fits_ok(self)` in an assembly's checks() reads each declared fit against what sits on
it, found by the assembly's coaxial touches (the build-order graph's, `kernel.connections`), so no pair is typed:

- a shaft's class in a bore's: a declared hole class (`self.fit(self.hole, "H7")`), a machined `hole.bore`'s (H7), or
  a bought bearing's inner ring (ISO 492's normal class, `catalog.tolerances.BEARING_BORE`);
- a bearing's outer ring in a classed bore (ISO 492's `BEARING_OD` against the housing's H7);
- a bought lip seal (`aicad.parts.LipSeal`, hardware spec §5): its outside pressed into its classed bore (ISO 6194-1's
  allowance, an interference; DIN 3760 asks H8), and the journal it runs on declared within h11.

Each pair's limits (`pair`): the largest clearance and the largest interference, and its kind (clearance,
transition, interference). It passes when that is the kind the pair asks for: a bearing's rotating inner ring a
transition or interference (the makers' k5/k6/m6 for normal loads, JTEKT's table named beside it), its stationary
outer ring a clearance or transition, a hub on a keyed seat a transition, anything else a clearance unless the
shaft's `fit(needs=)` says. It is read as made, at 20°C, and in use where its parts have a temperature (a
`thermal.network`'s, else a `service_temp`): a hub that grows off its shaft when warm fails. A bearing on a diameter with
no declared fit is a finding ("no fit declared"), as is a declared fit whose bore has no class. Measured by `aicad.kits.mech.kernel.fits_measured`.

`keyseat(self, "key", d=25*mm, z0=2*mm, z1=18*mm)` mills DIN 6885-1's keyseat for `d` on +y of the part's own z
axis: the cut feature `<name>`, its floor frame `<name>_floor` (and `<name>_at`, on the diameter), the port
`<name>_seat` a `mech.Key`'s seat is jointed to, the `turn-off-axis` allowance a turned part needs for it, and on
the drawing its width's class (P9 tight, N9 normal) and its depth from the far side, `d - t1` (DIN 6885-1's
tolerance, 0/-0.1 to 0/-0.3).

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass

from aicad.cards._core import Source
from aicad.core import iso286_tables as tab
from aicad.checks import Declaration, Measured, declares
from aicad.core.graph import ModelError
from aicad.core.units import mm, require, value_text
from aicad.core.iso286 import Tolerance, ToleranceError, limits, num, signed
from aicad.errors import caller_source

KINDS = ("clearance", "transition", "interference")
ROTATING_INNER = ("transition", "interference")  # a rotating inner ring's seat (the bearing makers' tables)
STATIONARY_OUTER = ("clearance", "transition")  # a stationary outer ring's housing (JTEKT Table 9-4 (2): H7, JS6)
KEYED = ("transition",)  # a hub on a keyed seat: the key carries the torque, the fit centres the hub
DEFAULT = ("clearance",)  # a spacer, a sleeve, anything else that slides on
PINNED = ("transition", "interference")  # a dowel pin locates: its m6 in an H7 bore, or pressed in

DIN_6885_DEPTH = Source("DIN 6885-1:1968 parallel keys, form A", "the keyseat depth t1's tolerance: +0.1 for h up to 6, "
                        "+0.2 for h 7 to 18, +0.3 above (as BS 4235-1:1972, its metric twin, prints it)", "standard",
                        note="read 2026-10-28 from roymech.org's keyways table (the BS 4235-1 rows)")
KEY_WIDTH = Source("DIN 6885-1:1968 parallel keys, form A", "the keyseat width's class: shaft P9 with hub P9 (a tight "
                   "fit), shaft N9 with hub JS9 (normal), shaft H9 with hub D10 (sliding)", "standard",
                   note="read 2026-10-28 from GANTER's DIN 6885-1 sheet (live-katalog.ganternorm.com)")
KEYSEAT_FITS = {"tight": "P9", "normal": "N9"}


@dataclass(frozen=True)
class Pair:
    """A fit's limits, mm: `max_clearance` (the bore at its largest, the shaft at its smallest; negative: never
    clear) and `max_interference` (the bore at its smallest, the shaft at its largest; negative: never tight), and
    its `kind`."""

    max_clearance: float
    max_interference: float

    @property
    def kind(self) -> str:
        if self.max_interference <= 1e-12:
            return "clearance"
        if self.max_clearance <= 1e-12:
            return "interference"
        return "transition"

    def grown(self, bore: float) -> "Pair":
        """The fit once the bore has grown `bore` mm past the shaft (negative: the shaft past it)."""
        return Pair(round(self.max_clearance + bore, 6), round(self.max_interference - bore, 6))

    def text(self) -> str:
        """`a transition fit, 0.004mm clear to 0.020mm tight`."""
        if self.kind == "clearance":
            return f"a clearance fit, {num(-self.max_interference, 3)} to {num(self.max_clearance, 3)}mm clear"
        if self.kind == "interference":
            return (f"an interference fit, {num(-self.max_clearance, 3)} to {num(self.max_interference, 3)}mm "
                    f"tight")
        return f"a transition fit, {num(self.max_clearance, 3)}mm clear to {num(self.max_interference, 3)}mm tight"


def pair(hole: tuple[float, float], shaft: tuple[float, float]) -> Pair:
    """The fit of a bore whose deviations are `hole` (upper, lower, mm) on a shaft whose are `shaft` (one nominal
    size)."""
    return Pair(round(hole[0] - shaft[1], 6), round(shaft[0] - hole[1], 6))


def _ring(rows, d: float, what: str) -> tuple[float, float]:
    for lo, hi, lower in rows:
        if lo < d <= hi + 1e-9:
            return 0.0, lower / 1000
    raise ToleranceError(f"ISO 492's normal class here covers a {what} over {rows[0][0]:g} up to {rows[-1][1]:g}mm, "
                         f"got ⌀{num(d, 3)}", code="fit-not-in-table")


def bearing_bore(d) -> tuple[float, float]:
    """`(upper, lower)` mm: ISO 492 normal class, an inner ring's mean bore of nominal `d` (mm)."""
    return _ring(tab.BEARING_BORE, float(getattr(d, "value", d)), "bore")


def bearing_od(d) -> tuple[float, float]:
    """`(upper, lower)` mm: ISO 492 normal class, an outer ring's mean outside diameter of nominal `d` (mm)."""
    return _ring(tab.BEARING_OD, float(getattr(d, "value", d)), "outside diameter")


def seat_class(d, load: str = "normal") -> str | None:
    """The bearing makers' shaft class for a ball bearing's rotating inner ring of bore `d` (mm) under `load`
    (JTEKT Table 9-4 (1)), None past the table."""
    d = float(getattr(d, "value", d))
    return next((cls for hi, cls in tab.SEATS[load] if d <= hi + 1e-9), None)


def limits_text(cls, d: float) -> str:
    """`k6 (+0.012/+0.001)`; a `Tolerance` its deviations, `0/-0.007`."""
    upper, lower = limits(cls, d)
    if isinstance(cls, Tolerance):
        return str(cls)
    return f"{cls} ({signed(upper)}/{signed(lower)})"


def needs_text(kinds: tuple) -> str:
    return " or ".join(f"{k}" for k in kinds)


# --- the check ---------------------------------------------------------------------------------------------------

@dataclass(frozen=True, eq=False)
class FitsOk(Declaration):
    """`fits_ok(self)`'s declaration: every declared fit, and every bearing's rings, among the checking assembly's
    children read against their mates (`aicad.kits.mech.kernel.fits_measured`)."""

    measured_by = Measured("aicad.kits.mech.kernel.fits_measured:run_fits_ok")

    material_reads = ("expansion",)

    def default_name(self) -> str:
        return "fits_ok"

    def facet_reads(self) -> tuple:
        """The `temperature` of any part among its children: a fit is read in use as well as made."""
        return (("temperature", None), ("mean_temperature", None))


@declares
def fits_ok(self, *, name: str | None = None) -> FitsOk:
    """Each declared fit of this assembly's parts (`self.fit(feature, "k6")`) against the bore it sits in, and each
    bearing's rings against their seats, the pairs found by the children's coaxial touches: its largest clearance
    and interference, its kind, and whether that is the kind the pair asks for (the module docstring), as made and at
    the parts' temperatures. In
    `checks()`: `yield mech.fits_ok(self)`."""
    from aicad.checks import _CHECKING

    source = caller_source()
    if _CHECKING.get() is not self:
        raise ModelError("fits_ok(self) reads the checking assembly's own children: yield mech.fits_ok(self) in its "
                         "checks()", code="bad-check-args", source=source)
    return FitsOk(name=name, source=source)


# --- the keyseat -------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class KeySeat:
    """A keyseat `keyseat()` milled: its feature's `name`, the shaft's `d` (mm), `z0` to `z1` along the part's z,
    the DIN 6885-1 `key`, the width's class `width_fit` (P9 or N9), and the depth's tolerance `depth_tol` (mm, the
    `d - t1` dimension's lower deviation; its upper is 0)."""

    name: str
    d: float
    z0: float
    z1: float
    key: object
    width_fit: str
    depth_tol: float

    @property
    def depth(self) -> float:
        """`d - t1`: the keyseat's floor from the far side of the diameter, mm."""
        return round(self.d - self.key.t1.value, 6)

    def width_text(self) -> str:
        """`8 P9 (-0.015/-0.051)`."""
        b = self.key.b.value
        upper, lower = limits(self.width_fit, b)
        return f"{num(b, 3)} {self.width_fit} ({signed(upper)}/{signed(lower)})"

    def depth_text(self) -> str:
        """`21 0/-0.2`: `d - t1` with DIN 6885-1's tolerance."""
        return f"{num(self.depth, 3)} 0/{signed(self.depth_tol)}"


def depth_tolerance(h: float) -> float:
    """DIN 6885-1's tolerance on t1 for a key `h` high (mm), as the `d - t1` dimension's lower deviation."""
    return -0.1 if h <= 6 + 1e-9 else -0.2 if h <= 18 + 1e-9 else -0.3


def keyseat(part, name: str, *, d, z0, z1, fit: str = "tight"):
    """Inside a part's `build()`: DIN 6885-1's keyseat for a shaft of `d`, milled on +y of the part's own z axis
    from `z0` to `z1` (round ends, a slot `z1 - z0` long), `t1` deep. Sets `<name>` (the cut), `<name>_at` (its frame
    on the diameter), `<name>_floor` (the floor's frame, +y) and the port `<name>_seat` (a `mech.Key`'s `seat` is
    jointed there with `flip=True`), allows `turn-off-axis` on the cut (milled, a second setup) on a part whose process
    runs the turning lints (a turned or a gear part, or one not declared), and records it for the drawing: its width's class (`fit="tight"`: P9; `"normal"`: N9)
    and its depth `d - t1`. Returns the `KeySeat`."""
    from aicad.core.datums import Datum
    from aicad.core.features import Extrude
    from aicad.core.part import Part, _recording
    from aicad.core.sketch import Sketch
    from aicad.kits.mech.rating import parallel_key

    source = caller_source()
    if not isinstance(part, Part) or _recording.get() is not part:
        raise ModelError("mech.keyseat(self, \"key\", d=..., z0=..., z1=...) goes in the build() of the part it is "
                         "milled in", code="bad-feature-args", source=source)
    if not isinstance(name, str) or not name.isidentifier():
        raise ModelError(f"mech.keyseat name is a feature name like \"key\", got {value_text(name)}",
                         path=part.path, code="bad-feature-args", source=source)
    if fit not in KEYSEAT_FITS:
        raise ModelError(f"mech.keyseat fit is \"tight\" (P9) or \"normal\" (N9), got {value_text(fit)}",
                         path=part.path, code="bad-feature-args", source=source)
    d = require(d, "length", "mech.keyseat d", source)
    z0, z1 = (require(z, "length", f"mech.keyseat {w}", source) for z, w in ((z0, "z0"), (z1, "z1")))
    key = parallel_key(d)
    if not z1.value - z0.value > key.b.value:
        raise ModelError(f"mech.keyseat {name}: z0 {z0} to z1 {z1} is no longer than the key's width {key.b}: a "
                         f"keyseat's slot is longer than it is wide", path=part.path, code="bad-feature-args",
                         source=source)
    mid = (z0 + z1) / 2
    frame = Datum.frame(at=(0 * mm, d / 2, mid), normal="+y")
    setattr(part, f"{name}_at", frame)
    cut = Extrude(Sketch.slot(z1 - z0, key.b, along="v").on(frame), key.t1, cut=True)
    setattr(part, name, cut)
    floor = Datum.frame(at=(0 * mm, d / 2 - key.t1, mid), normal="+y")
    setattr(part, f"{name}_floor", floor)
    part.port(f"{name}_seat", floor)  # its key's `seat` jointed here: the key comes off with the shaft
    from aicad.process import processes

    process = getattr(part, "process", None)  # a turned part's, or a gear's (a turned blank): the turning lints run
    if process is None or "turn-off-axis" in getattr(processes().get(process), "lints", ()):
        part.allow("turn-off-axis", on=cut, reason="the keyseat is milled, a second setup")
    seat = KeySeat(name, d.value, z0.value, z1.value, key, KEYSEAT_FITS[fit], depth_tolerance(key.h.value))
    part.__dict__.setdefault("_keyseats", {})[name] = seat
    return seat


def declared(part, feature, *, shaft: bool):
    """The `DeclaredFit` `part` declares (`Part.fit`) on `feature` (a feature, or a feature's or an instance's path),
    a shaft's or a hole's, else None."""
    path = feature if isinstance(feature, str) else getattr(feature, "path", None)
    for made in part.declared_fits:
        if made.shaft != shaft:
            continue
        if made.target is feature or (path is not None and getattr(made.target, "path", None) == path):
            return made
    return None


def keyseats_of(part) -> list[KeySeat]:
    """The keyseats `keyseat()` milled in `part`'s last build, in order."""
    part.record()
    return list(part.__dict__.get("_keyseats", {}).values())
