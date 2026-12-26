"""The gas a design stands in (`aicad.core.surroundings`) as a fluid of constant properties: `air`, dry air at one atmosphere, and `flowing`,
whatever is said to be there. Pure Python."""
from aicad.core.surroundings import AirState, Surroundings
from aicad.kits.flow.case import Fluid


def flowing(gas: AirState, name: str) -> Fluid:
    """`gas`, constant as it is there; it swells as an ideal gas does."""
    celsius = round(gas.kelvin - 273.15, 9)
    return Fluid(density=gas.density, viscosity=gas.viscosity, conductivity=gas.conductivity, heat_capacity=gas.heat_capacity,
                 expansion=1 / gas.kelvin, reference=celsius, name=f"{name} at {celsius:g}°C")


def air(temperature: float = 20.0) -> Fluid:
    """Air at `temperature` °C and one atmosphere."""
    return flowing(Surroundings().air(temperature), "air")
