"""What a gas is like at a temperature and a pressure (`Gas.at`): dry air by Sutherland's law, and the pure gases a design may stand in,
from figures at low pressure between which it reads. SI units, kelvin.

The pure gases' figures are the reference equations of CoolProp 6 (Bell et al. 2014, Ind. Eng. Chem. Res. 53:2498) at vanishing pressure, where
viscosity, conductivity and heat capacity depend on temperature alone. They hold while the gas is close to an ideal one, which `Gas.at`
asks of its second virial coefficient (Pitzer and Curl) and refuses past `CROWDED`.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from bisect import bisect_right
from dataclasses import dataclass

from aicad.errors import AicadError

R = 8.314462618  # J/(mol·K)
CROWDED = 0.05  # how far a gas may be from an ideal one


class SurroundingsError(AicadError):
    """Surroundings nobody can stand in, or whose air no figures are known for."""

    code = "bad-surroundings"


@dataclass(frozen=True)
class AirState:
    """The gas things stand and move in, whatever gas it is: `density` (kg/m³), `viscosity` (Pa·s) and `sound`, its speed (m/s); and for heat
    `conductivity` (W/(m·K)), `heat_capacity` (J/(kg·K)), `kelvin` and `pressure` (Pa)."""

    density: float
    viscosity: float
    sound: float
    conductivity: float = 0.0
    heat_capacity: float = 0.0
    kelvin: float = 0.0
    pressure: float = 0.0

    @property
    def free_path(self) -> float:
        """How far a molecule flies between knocks, m: a gas behaves as one only round things far larger."""
        return self.viscosity / self.pressure * math.sqrt(math.pi * self.pressure / self.density / 2)


@dataclass(frozen=True)
class Gas:
    """`name`, as it is said; `constant`, its own gas constant (J/(kg·K)); its critical temperature and pressure (K, Pa); and its `rows`
    `(K, viscosity, conductivity, heat capacity)`, rising."""

    name: str
    constant: float
    critical: tuple
    rows: tuple

    def _figures(self, kelvin: float) -> tuple:
        low, high = self.rows[0][0], self.rows[-1][0]
        if not low <= kelvin <= high:
            raise SurroundingsError(f"{self.name}'s figures are known from {low - 273.15:.0f} to {high - 273.15:.0f}°C, not at {kelvin - 273.15:.0f}°C")
        k = min(max(bisect_right(self.rows, kelvin, key=lambda r: r[0]), 1), len(self.rows) - 1)
        a, b = self.rows[k - 1], self.rows[k]
        x = math.log(kelvin / a[0]) / math.log(b[0] / a[0])
        return tuple(p * (q / p) ** x for p, q in zip(a[1:], b[1:]))

    def at(self, kelvin: float, pressure: float) -> AirState:
        """It at `kelvin` and `pressure` (Pa), refused where its figures do not hold."""
        viscosity, conductivity, heat = self._figures(kelvin)
        warm, crowd = kelvin / self.critical[0], pressure / self.critical[1]
        if abs(0.083 - 0.422 / warm**1.6) * crowd / warm > CROWDED:
            raise SurroundingsError(f"{self.name} at {kelvin - 273.15:.0f}°C and {pressure / 1e5:.3g}bar is too close to a liquid for a gas's sums")
        return AirState(pressure / (self.constant * kelvin), viscosity, math.sqrt(self._stiffness(heat) * self.constant * kelvin),
                        conductivity, heat, kelvin, pressure)

    def _stiffness(self, heat: float) -> float:
        return heat / (heat - self.constant)


@dataclass(frozen=True)
class DryAir(Gas):
    """Air: Sutherland's law, the US Standard Atmosphere 1976's for its viscosity and White's (Viscous Fluid Flow, 3rd ed., table 1-3) for its
    conductivity."""

    def _figures(self, kelvin: float) -> tuple:
        super()._figures(kelvin)
        return (1.458e-6 * kelvin**1.5 / (kelvin + 110.4), 0.0241 * (kelvin / 273.15) ** 1.5 * (273.15 + 194) / (kelvin + 194), 1007.0)

    def _stiffness(self, heat: float) -> float:
        return 1.4


def _steady(heat: float, *rows) -> tuple:
    return tuple((*r, heat) for r in rows)


AIR = "air"
GASES = {g.name: g for g in (
    DryAir(AIR, 287.05, (132.5, 3.786e6), ((100, 1, 1, 1), (1000, 1, 1, 1))),
    Gas("argon", R / 0.039948, (150.687, 4.863e6), _steady(
        520.3, (90, 7.349e-6, 0.005705), (100, 8.189e-6, 0.006366), (150, 1.222e-5, 0.009542), (200, 1.597e-5, 0.01249),
        (250, 1.946e-5, 0.01524), (300, 2.272e-5, 0.0178), (400, 2.869e-5, 0.02249), (500, 3.407e-5, 0.02671), (600, 3.899e-5, 0.03056),
        (800, 4.782e-5, 0.03745), (1000, 5.568e-5, 0.04357))),
    Gas("carbon dioxide", R / 0.0440098, (304.128, 7.377e6), (
        (150, 7.729e-6, 0.006737, 687.2), (200, 1.014e-5, 0.009581, 735.4), (250, 1.258e-5, 0.01299, 791.6), (300, 1.499e-5, 0.01672, 845.8),
        (400, 1.962e-5, 0.02467, 939.2), (500, 2.391e-5, 0.03284, 1014), (600, 2.786e-5, 0.04093, 1075), (800, 3.493e-5, 0.05641, 1169),
        (1000, 4.118e-5, 0.07075, 1234))),
    Gas("helium", R / 0.004002602, (5.1953, 2.283e5), _steady(
        5193, (100, 9.765e-6, 0.07363), (150, 1.249e-5, 0.09686), (200, 1.513e-5, 0.1179), (250, 1.76e-5, 0.1375), (300, 1.993e-5, 0.1559),
        (400, 2.429e-5, 0.1903), (500, 2.836e-5, 0.2222), (600, 3.221e-5, 0.2523), (800, 3.943e-5, 0.3085), (1000, 4.616e-5, 0.3605))),
    Gas("hydrogen", R / 0.00201588, (33.144, 1.296e6), (
        (100, 4.115e-6, 0.06804, 11200), (150, 5.513e-6, 0.1009, 12590), (200, 6.746e-6, 0.1328, 13530), (250, 7.878e-6, 0.1613, 14050),
        (300, 8.938e-6, 0.1866, 14310), (400, 1.091e-5, 0.231, 14480), (500, 1.274e-5, 0.2709, 14510), (600, 1.447e-5, 0.3089, 14550),
        (800, 1.771e-5, 0.3838, 14710), (1000, 2.073e-5, 0.4603, 14990))),
    Gas("nitrogen", R / 0.02801348, (126.192, 3.396e6), (
        (90, 6.071e-6, 0.008248, 1039), (100, 6.734e-6, 0.009209, 1039), (150, 9.924e-6, 0.01392, 1039), (200, 1.282e-5, 0.01828, 1039),
        (250, 1.544e-5, 0.02227, 1039), (300, 1.783e-5, 0.02593, 1040), (400, 2.212e-5, 0.03263, 1044), (500, 2.593e-5, 0.03891, 1056),
        (600, 2.942e-5, 0.04509, 1075), (800, 3.574e-5, 0.05739, 1122), (1000, 4.147e-5, 0.06939, 1167))),
    Gas("oxygen", R / 0.0319988, (154.599, 5.046e6), (
        (90, 6.933e-6, 0.007963, 909.9), (100, 7.702e-6, 0.008943, 909.8), (150, 1.135e-5, 0.01369, 909.8), (200, 1.469e-5, 0.01817, 910.2),
        (250, 1.777e-5, 0.02241, 912.6), (300, 2.063e-5, 0.02644, 918.3), (400, 2.582e-5, 0.03399, 940.9), (500, 3.047e-5, 0.04102, 971.7),
        (600, 3.471e-5, 0.04764, 1003), (800, 4.232e-5, 0.06, 1054), (1000, 4.911e-5, 0.07153, 1090))),
)}

__all__ = ["AIR", "AirState", "GASES", "Gas", "SurroundingsError"]
