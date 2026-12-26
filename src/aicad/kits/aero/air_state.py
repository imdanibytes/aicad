"""The air things move through: `AirState`, and the standard atmosphere, `air_at`. SI units. Pure Python: never imports OCP or
`aicad.kernel`."""
import math
from dataclasses import dataclass


@dataclass(frozen=True)
class AirState:
    """`density` (kg/m³), `viscosity` (Pa·s) and `sound`, its speed (m/s)."""

    density: float
    viscosity: float
    sound: float


def air_at(altitude: float = 0.0, celsius: float | None = None) -> AirState:
    """The standard atmosphere at `altitude` (m), or as warm as `celsius` at that height's pressure."""
    standard = 288.15 - 0.0065 * altitude
    kelvin = standard if celsius is None else celsius + 273.15
    pressure = 101325 * (standard / 288.15) ** 5.2559
    return AirState(pressure / (287.05 * kelvin), 1.458e-6 * kelvin**1.5 / (kelvin + 110.4), math.sqrt(1.4 * 287.05 * kelvin))


__all__ = ["AirState", "air_at"]
