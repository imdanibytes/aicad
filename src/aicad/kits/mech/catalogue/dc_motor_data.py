"""DC motors (E5, engine spec §2.5): brushless (BLDC) and brushed motors with a torque line, for `mech.drives_ok` on
any coordinate, and the `DcMotor` part (`aicad.kits.mech.catalogue.dc_motors`) that places one. Pure Python.

A row's drive figures: its supply `volts`, rated (continuous) torque and speed, rated current, peak torque (what its
driver lets it give for a few seconds), torque constant `kt` (N·m/A; its no-load speed V/kt rad/s, `no_load`), rotor
inertia and mass. Its torque at a speed n (`continuous(n)`, `peak(n)`): flat up to the rated speed (the driver holds
the current), then falling on the line to the no-load speed (the back EMF eats the supply). A brushed motor without a
speed controller is the same line from its stall torque: give `peak` its stall torque and `rated_speed` 0."""
import math
from dataclasses import dataclass, field
from typing import ClassVar

from aicad.cards._core import Source
from aicad.catalog import M3, Bolt
from aicad.core.units import A, N, V, Quantity, cm, g, m, mm, rpm
from aicad.parts.data import _BoughtIn, sourced

BLF42 = Source("the 42BLF series 24V brushless DC motors (StepperOnline and Wantai listings)",
               "42 x 42mm, 4 x M3 x 4.5 deep on a 31mm square, Ø22 x 2 pilot, Ø5 x 24mm shaft with a 0.5mm flat; "
               "24V, 4000rpm rated; 42BLF01: 0.0625N·m, 1.79A, 26W, 0.19N·m peak, 47mm, 0.30kg, 24g·cm²; 42BLF02: "
               "0.125N·m, 3.47A, 52W, 0.38N·m peak, 67mm, 0.45kg, 48g·cm²; 42BLF03: 0.185N·m, 5.3A, 77W, 0.56N·m "
               "peak, 87mm, 0.65kg, 72g·cm²; kt 0.035N·m/A", "typical",
               note="recalled from the makers' listings, not read this session: the cloud proxy refuses "
                    "omc-stepperonline.com and the other makers' hosts (2026-11-15); the face is NEMA 17's (the "
                    "probe's blower drew it so), the figures the series' common table: check your motor's")


@dataclass(frozen=True, repr=False)
class DcMotorSpec(_BoughtIn):
    """A DC motor: `commutation` ("bldc" or "brushed"), its face (`flange` square, four `screw`s on a `bolts` square
    `tapped` deep, the `pilot` boss `pilot_h` proud), its `shaft` (`shaft_length` from the boss, a D-flat `flat`
    across over its last `flat_length`) and body `length`; its drive figures (the module docstring) and `mass`."""

    kind: ClassVar[str] = "dc_motor"
    aliases: ClassVar[tuple[str, ...]] = ("bldc", "brushless", "brushless motor", "bldc motor", "dc motor",
                                          "brushed motor")

    name: str
    commutation: str
    length: Quantity
    flange: Quantity
    bolts: Quantity
    tapped: Quantity
    pilot: Quantity
    pilot_h: Quantity
    shaft: Quantity
    shaft_length: Quantity
    flat_length: Quantity
    flat: Quantity
    volts: Quantity
    rated_torque: Quantity
    rated_speed: Quantity
    rated_current: Quantity
    peak_torque: Quantity
    kt: float  # N·m/A (= V·s/rad)
    inertia: Quantity  # rotor, g·cm²
    mass: Quantity
    screw: Bolt | None = None
    source: str = field(default="", compare=False)

    @property
    def part(self) -> str:
        return f'DcMotor("{self.name}")'

    @property
    def no_load(self) -> float:
        """Its no-load speed at its rated supply, rpm: V / kt rad/s."""
        return self.no_load_at()

    def no_load_at(self, volts: float | None = None) -> float:
        """Its no-load speed at a supply of `volts` (None: its rated), rpm: V / kt rad/s."""
        return (self.volts.value if volts is None else volts) / self.kt * 60 / (2 * math.pi)

    def _fall(self, speed_rpm: float, volts: float | None = None) -> float:
        """The fraction of its flat torque left at `speed_rpm` on a supply of `volts`: 1 to its rated speed (scaled
        by the supply over its rated volts), then falling on a line to 0 at its no-load speed there."""
        scale = 1.0 if volts is None else volts / self.volts.value
        top, n0 = self.rated_speed.value * scale, self.no_load_at(volts)
        if speed_rpm <= top:
            return 1.0
        return max(0.0, (n0 - speed_rpm) / (n0 - top)) if n0 > top else 0.0

    def continuous(self, speed_rpm: float, volts: float | None = None) -> float:
        """N·m it gives without end at `speed_rpm` (on a supply of `volts`, None its rated)."""
        return self.rated_torque.value * self._fall(speed_rpm, volts)

    def peak(self, speed_rpm: float, volts: float | None = None) -> float:
        """N·m it gives for a few seconds (accelerating) at `speed_rpm` (on a supply of `volts`)."""
        return self.peak_torque.value * self._fall(speed_rpm, volts)

    def extra(self) -> dict:
        return {"no_load": f"{self.no_load:.0f}rpm at {self.volts.value:g}V (V / kt)"}


def _blf(name: str, length: float, torque: float, current: float, peak: float, inertia: float, grams: float):
    s = BLF42
    return DcMotorSpec(name, "bldc", sourced(length * mm, s), sourced(42 * mm, s), sourced(31 * mm, s),
                       sourced(4.5 * mm, s), sourced(22 * mm, s), sourced(2 * mm, s), sourced(5 * mm, s),
                       sourced(24 * mm, s), sourced(15 * mm, s), sourced(4.5 * mm, s),
                       sourced(24 * V, s), sourced(torque * N * m, s), sourced(4000 * rpm, s),
                       sourced(current * A, s), sourced(peak * N * m, s), 0.035,
                       sourced(inertia * g * cm ** 2, s), sourced(grams * g, s), screw=M3, source=str(s))


BLF42_01 = _blf("42BLF01", 47, 0.0625, 1.79, 0.19, 24, 300)
BLF42_02 = _blf("42BLF02", 67, 0.125, 3.47, 0.38, 48, 450)
BLF42_03 = _blf("42BLF03", 87, 0.185, 5.3, 0.56, 72, 650)
DC_MOTORS = {s.name: s for s in (BLF42_01, BLF42_02, BLF42_03)}
ITEMS = list(DC_MOTORS.values())

__all__ = ["BLF42", "BLF42_01", "BLF42_02", "BLF42_03", "DC_MOTORS", "DcMotorSpec", "ITEMS"]
