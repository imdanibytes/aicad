"""Dry air at one atmosphere (`air`): Sutherland's law for its viscosity and conductivity (White, Viscous Fluid Flow, 3rd
ed., tables 1-2 and 1-3), an ideal gas for its density. Pure Python."""
from aicad.kits.flow.case import Fluid

KELVIN = 273.15
GAS = 287.05  # J/(kg·K)
ATMOSPHERE = 101325.0  # Pa


def _sutherland(at_zero: float, s: float, t: float) -> float:
    return at_zero * (t / KELVIN) ** 1.5 * (KELVIN + s) / (t + s)


def air(temperature: float = 20.0) -> Fluid:
    """Air at `temperature` °C, constant there."""
    t = temperature + KELVIN
    return Fluid(density=ATMOSPHERE / (GAS * t), viscosity=_sutherland(1.716e-5, 111.0, t),
                 conductivity=_sutherland(0.0241, 194.0, t), heat_capacity=1007.0, expansion=1 / t,
                 reference=temperature, name=f"air at {temperature:g}°C")
