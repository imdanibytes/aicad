"""Racks (G2a spec §3.3): a rack as a value. Pure Python.

The profile in the rack's own frame: the pitch line on +x at y = 0, teeth toward +y, a tooth space centred at
x = 0 and every transverse pitch π·m_t, teeth centred between; addendum h_a·m_n above the pitch line, dedendum
h_f·m_n below, flanks at the transverse pressure angle, each tooth thinned by the backlash at the pitch line. A
helical rack (for a helical pinion of the same hand) is the profile sheared width·tanβ along +x over its width."""
import math
from dataclasses import dataclass
from typing import ClassVar

from aicad.core.sketch import Sketch
from aicad.core.units import Quantity, deg, mm, require, value_text
from aicad.errors import caller_source
from aicad.kits.mech.spec import PRESSURE_ANGLES, GearError, GearSpec, _number, _user_source, check_of
from aicad.profile import active_profile, gear_backlash_for


@dataclass(frozen=True, init=False)
class RackSpec:
    """A rack's teeth (G2a spec §3.3): `module` the normal module, `pressure_angle`, `helix_angle` and `hand` (a
    helical rack meshes with a pinion of the same hand), `backlash` (None: the project's `[fits] gear_backlash`),
    `addendum` and `dedendum` (in modules). `RackSpec.of(pinion)` is the rack a GearSpec meshes with."""

    kind: ClassVar[str] = "rack"

    module: Quantity
    pressure_angle: Quantity
    helix_angle: Quantity
    hand: str
    given_backlash: Quantity | None
    addendum: float
    dedendum: float

    def __init__(self, module, pressure_angle=20 * deg, helix_angle=0 * deg, hand="right", backlash=None,
                 addendum=1.0, dedendum=1.25, *, given_backlash=None):
        source = _user_source()
        if backlash is None:
            backlash = given_backlash
        require(module, "length", "RackSpec module", source)
        if not (module.value > 0 and math.isfinite(module.value)):
            raise GearError(f"module must be more than 0mm, got {module}: give a module like 1.5*mm, or "
                            f"RackSpec.of(pinion)", source=source)
        require(pressure_angle, "angle", "RackSpec pressure_angle", source)
        low, high = PRESSURE_ANGLES
        if not low <= pressure_angle.value <= high:
            raise GearError(f"pressure_angle must be {low:g}deg to {high:g}deg, got {pressure_angle}", source=source)
        require(helix_angle, "angle", "RackSpec helix_angle", source)
        if not 0 <= helix_angle.value <= 45:
            raise GearError(f"helix_angle must be 0deg to 45deg, got {helix_angle}", source=source)
        if hand not in ("right", "left"):
            raise GearError(f'hand is "right" or "left", got {value_text(hand)}', source=source)
        if backlash is not None:
            require(backlash, "length", "RackSpec backlash", source)
            if not (backlash.value >= 0 and math.isfinite(backlash.value)):
                raise GearError(f"backlash must be 0mm or more, got {backlash}: leave it out for the project's "
                                f"[fits] gear_backlash", source=source)
        if not (_number(addendum) and _number(dedendum) and 0 < addendum < dedendum):
            raise GearError("addendum and dedendum are numbers of modules, 0 < addendum < dedendum (1.0 and 1.25 are "
                            "the standard)", source=source)
        for name, value in (("module", module), ("pressure_angle", pressure_angle), ("helix_angle", helix_angle),
                            ("hand", hand), ("given_backlash", backlash), ("addendum", float(addendum)),
                            ("dedendum", float(dedendum))):
            object.__setattr__(self, name, value)

    @classmethod
    def of(cls, spec: GearSpec) -> "RackSpec":
        """The rack `spec` (a pinion) meshes with: its module, angles, hand, backlash and tooth depths."""
        if not isinstance(spec, GearSpec) or spec.internal:
            raise GearError(f"RackSpec.of takes an external gear's GearSpec, got {value_text(spec)}",
                            source=caller_source())
        if spec.herringbone:
            raise GearError(f"{spec.label}: a herringbone rack is not supported yet: give the pinion "
                            f"herringbone=False (a helical rack meshes with a helical pinion)", source=caller_source())
        return cls(spec.module, spec.pressure_angle, spec.helix_angle, spec.hand, spec.given_backlash,
                   spec.addendum, spec.dedendum)

    @property
    def label(self) -> str:
        return f"rack m{self.module}" + (f" {self.helix_angle.value:g}deg {self.hand}" if self.helix_angle.value
                                         else "")

    @property
    def _cos(self) -> float:
        return math.cos(math.radians(self.helix_angle.value))

    @property
    def transverse_module(self) -> Quantity:
        return self.module / self._cos if self.helix_angle.value else self.module

    @property
    def transverse_pressure_angle(self) -> Quantity:
        if not self.helix_angle.value:
            return self.pressure_angle
        return math.degrees(math.atan(math.tan(math.radians(self.pressure_angle.value)) / self._cos)) * deg

    @property
    def transverse_pitch(self) -> Quantity:
        return math.pi * self.transverse_module

    @property
    def backlash(self) -> Quantity:
        return self.given_backlash if self.given_backlash is not None else gear_backlash_for()

    def half_width(self, y: float) -> float:
        """Half a tooth's width (mm, along x) at height y above the pitch line."""
        s = self.transverse_pitch.value / 2 - self.backlash.value
        return s / 2 - y * math.tan(math.radians(self.transverse_pressure_angle.value))

    def shear(self, width) -> float:
        """How far a helical rack's profile moves along +x over `width` (mm): width·tanβ, + for a right hand."""
        w = width.value if isinstance(width, Quantity) else float(width)
        shift = w * math.tan(math.radians(self.helix_angle.value))
        return shift if self.hand == "right" else -shift

    def outline(self, x0: float, x1: float, height: float) -> list[tuple[float, float]]:
        """The closed outline from x0 to x1 (mm), counterclockwise: the back face at y = h_a·m_n − height, the
        teeth whose roots lie within [x0, x1], tips at h_a·m_n, roots at −h_f·m_n."""
        m, p = self.module.value, self.transverse_pitch.value
        tip, root = self.addendum * m, -self.dedendum * m
        back = tip - height
        h_tip, h_root = self.half_width(tip), self.half_width(root)
        pts = [(x0, back), (x1, back), (x1, root)]
        k = math.floor((x1 - h_root) / p - 0.5 + 1e-9)
        while (k + 0.5) * p - h_root >= x0 - 1e-9:
            xc = (k + 0.5) * p
            pts += [(xc + h_root, root), (xc + h_tip, tip), (xc - h_tip, tip), (xc - h_root, root)]
            k -= 1
        pts.append((x0, root))
        out = [pts[0]]
        for q in pts[1:]:  # a root corner exactly at an end is one point
            if math.dist(q, out[-1]) > 1e-9:
                out.append(q)
        return out

    def sketch(self, x0, x1, height) -> Sketch:
        """`outline` as a `Sketch.path` (lengths in mm)."""
        (u0, v0), *rest = self.outline(*(v.value if isinstance(v, Quantity) else float(v) for v in (x0, x1, height)))
        path = Sketch.path(start=(u0 * mm, v0 * mm))
        for u, v in rest:
            path = path.line_to((u * mm, v * mm))
        return path.close()

    def cuts(self, length: float, segments: int) -> list[tuple[float, float]]:
        """`segments` pieces of [0, length], cut at the space centres nearest equal shares: each a whole number of
        pitches but the last, so the pieces' teeth stay in phase."""
        p = self.transverse_pitch.value
        bounds = [0.0] + [round(i * length / segments / p) * p for i in range(1, segments)] + [length]
        if any(b <= a for a, b in zip(bounds, bounds[1:])):
            raise GearError(f"{length:g}mm of rack does not split into {segments} pieces of at least one pitch "
                            f"({p:.3g}mm): fewer segments", source=caller_source())
        return list(zip(bounds, bounds[1:]))

    def checks(self, name: str | None = None):
        """On FDM: the tooth's top land at least the nozzle; the module at least 1mm (a note), as GearSpec's."""
        label = name or self.label
        profile = active_profile()
        if profile.process != "fdm":
            return
        land = 2 * self.half_width(self.addendum * self.module.value)
        yield check_of(f"{label}: top land", land >= profile.nozzle.value, measured=round(land, 4) * mm,
                       expected=f">= {profile.nozzle} (one extrusion width, typical)",
                       fix="a larger module, or less backlash")
        note = None if self.module.value >= 1 else (f"warning: module {self.module} is under 1mm, the FDM floor "
                                                    f"(Sovol)")
        yield check_of(f"{label}: module at least 1mm", True, measured=self.module, expected=">= 1mm", note=note)

    def to_plain(self) -> dict:
        out = {"module": self.module.to_plain(), "pressure_angle": self.pressure_angle.to_plain(),
               "backlash": self.backlash.to_plain(), "addendum": self.addendum, "dedendum": self.dedendum}
        if self.helix_angle.value:
            out.update(helix_angle=self.helix_angle.to_plain(), hand=self.hand)
        return out
