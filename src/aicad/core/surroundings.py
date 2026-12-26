"""What a design stands or flies in: the gas round it, how warm and how thick it is, and how hard it is pulled down.

    Surroundings(altitude=3000 * m)                    # Earth's standard air 3km up
    Surroundings(temperature=-20 * degC)               # sea level's pressure, colder
    Surroundings(gas="helium")
    Surroundings(planet="mars")                        # its ground: thin carbon dioxide, -31°C, 0.38 of Earth's gravity
    Surroundings(pressure=0 * kPa)                     # no air at all

Whatever is left out is Earth's at sea level: dry air, 15°C, 101.325kPa, 9.80665m/s². Said for one sim (`Sim(surroundings=)`) or a settled
phase of it, for one run (`-o surroundings.altitude=3km`) or for a project (`[surroundings]` in project.toml), the narrower over the wider
(`Surroundings.over`). What is made in a factory is made on Earth, whatever is said here.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from collections.abc import Callable
from dataclasses import dataclass, fields, replace

from aicad.core.gases import AIR, GASES, AirState, Gas, SurroundingsError
from aicad.core.units import Quantity, is_number, value_text
from aicad.errors import caller_source

STANDARD_GRAVITY = 9.80665  # m/s²
ZERO = 273.15  # K at 0°C
THIN = 0.01  # of a thing's width: past it a molecule's free path is felt (the Knudsen number where slip begins)
# what a check or an analysis feels of them (`Declaration.surrounded_by`), so that a sim that changes it asks it again
AIRY, HEAVY = "the air round it", "gravity"


# --- the planets ----------------------------------------------------------------------------------------------------

# the US Standard Atmosphere 1976: each layer's foot (m, geopotential), its temperature there (K) and how that changes (K/m)
_LAYERS = ((0, 288.15, -0.0065), (11000, 216.65, 0.0), (20000, 216.65, 0.001), (32000, 228.65, 0.0028), (47000, 270.65, 0.0),
           (51000, 270.65, -0.0028), (71000, 214.65, -0.002))
_HYDROSTATIC = STANDARD_GRAVITY / 287.05  # K/m


def _standard(height: float) -> tuple:
    """`(K, Pa)` in the US Standard Atmosphere."""
    pressure = 101325.0
    for k, (foot, kelvin, slope) in enumerate(_LAYERS):
        top = _LAYERS[k + 1][0] if k + 1 < len(_LAYERS) else math.inf
        rise = min(height, top) - foot
        there = kelvin + slope * rise
        pressure *= (there / kelvin) ** (-_HYDROSTATIC / slope) if slope else math.exp(-_HYDROSTATIC * rise / kelvin)
        if height <= top:
            return there, pressure


def _kerbin(height: float) -> tuple:
    """Kerbin's: Earth's standard one squeezed to 0.8 of its height, on a planet of 600km."""
    return _standard(7963.75 * height / (6371 + 1.25 * height / 1000))


def _mars(height: float) -> tuple:
    """NASA Glenn's model, from Mars Global Surveyor's readings of April 1996."""
    celsius, ground = (-31 - 0.000998 * height, 699.0) if height < 7000 else (-23.4 - 0.00222 * height, 669.0)
    return celsius + ZERO, ground * math.exp(-0.00009 * height)


@dataclass(frozen=True)
class Planet:
    """`name`, `gravity` (m/s²), its `gas`, and its air by height, `(K, Pa)` of metres from `low` to `high`. The Moon has none."""

    name: str
    gravity: float
    gas: Gas | None
    air: Callable | None
    low: float = 0.0
    high: float = 0.0


def _ground(kelvin: float, pressure: float) -> Callable:
    return lambda height: (kelvin, pressure)


_CARBON_DIOXIDE = GASES["carbon dioxide"]
EARTH = "earth"
# Mars: gravity from NSSDC's fact sheet, the gas constant from NASA Glenn's model. Venus: NSSDC's fact sheet. The Moon: NSSDC's. Titan: Huygens'
# readings on the ground (Fulchignoni et al. 2005, Nature 438:785). Kerbin: Kerbal Space Program's.
PLANETS = {p.name: p for p in (
    Planet(EARTH, STANDARD_GRAVITY, GASES[AIR], _standard, -500.0, 84000.0),
    Planet("mars", 3.73, replace(_CARBON_DIOXIDE, name="Mars's air", constant=192.1), _mars, -8000.0, 40000.0),
    Planet("venus", 8.87, replace(_CARBON_DIOXIDE, name="Venus's air", constant=8314.46 / 43.45), _ground(737.0, 9.2e6)),
    Planet("titan", 1.352, replace(GASES["nitrogen"], name="Titan's air"), _ground(93.65, 146700.0)),
    Planet("moon", 1.62, None, None),
    Planet("kerbin", 9.81, GASES[AIR], _kerbin, 0.0, 68000.0),
)}


# --- what is said ---------------------------------------------------------------------------------------------------

def _named(known: dict, what: str) -> Callable:
    def read(value):
        key = " ".join(value.lower().replace("_", " ").replace("-", " ").split()) if isinstance(value, str) else None
        if key not in known:
            raise SurroundingsError(f"{what} is one of {', '.join(known)}, got {value_text(value)}")
        return key
    return read


def _measure(what: str, like: str, dim: str, scale: float, least: float, bare: bool = False) -> Callable:
    """A reader of a quantity of `dim`, in SI by `scale` (`bare`: or a plain number of its unit)."""
    def read(value):
        got = value.value * scale if isinstance(value, Quantity) and value.dim == dim else float(value) if bare and is_number(value) else None
        if got is None or not least <= got < math.inf:
            raise SurroundingsError(f"{what} is like {like}, got {value_text(value)}")
        return got
    return read


def _celsius(value) -> float:
    if not is_number(value) or value <= -ZERO:
        raise SurroundingsError(f"temperature is a number of °C over {-ZERO:g}, like -20 * degC, got {value_text(value)}")
    return float(value)


_READ = {"planet": _named(PLANETS, "planet"), "altitude": _measure("altitude", "3000 * m", "length", 1e-3, -math.inf), "temperature": _celsius,
         "gas": _named(GASES, "gas"), "pressure": _measure("pressure", "60 * kPa (0 for none)", "stress", 1e6, 0.0),
         "gravity": _measure("gravity", "3.7 (m/s²)", "acceleration", 1e-3, 0.0, bare=True)}


@dataclass(frozen=True, init=False)
class Surroundings:
    """What is said of the surroundings (the module docstring), None where nothing is: `planet`, `altitude` (m), `temperature` (°C), `gas`,
    `pressure` (Pa) and `gravity` (m/s²). Each changes only itself: a `temperature` keeps the height's pressure, a `gas` both."""

    planet: str | None = None
    altitude: float | None = None
    temperature: float | None = None
    gas: str | None = None
    pressure: float | None = None
    gravity: float | None = None

    def __init__(self, planet=None, *, altitude=None, temperature=None, gas=None, pressure=None, gravity=None):
        said = {"planet": planet, "altitude": altitude, "temperature": temperature, "gas": gas, "pressure": pressure, "gravity": gravity}
        try:
            for name, value in said.items():
                object.__setattr__(self, name, None if value is None else _READ[name](value))
        except SurroundingsError as err:
            raise SurroundingsError(f"Surroundings: {err}", source=caller_source()) from None

    def __bool__(self) -> bool:
        """Whether it says anything."""
        return any(getattr(self, f.name) is not None for f in fields(self))

    def over(self, wider: "Surroundings") -> "Surroundings":
        """It where it says something, `wider` elsewhere. Another planet leaves nothing of the wider one's, and another height none of its
        temperature and pressure."""
        if self.planet is not None:
            return self
        lost = ("temperature", "pressure") if self.altitude is not None else ()
        out = object.__new__(Surroundings)
        for f in fields(self):
            own = getattr(self, f.name)
            object.__setattr__(out, f.name, own if own is not None or f.name in lost else getattr(wider, f.name))
        return out

    @property
    def changes(self) -> frozenset:
        """What of `AIRY` and `HEAVY` it says something of."""
        air = any(getattr(self, name) is not None for name in ("planet", "altitude", "temperature", "gas", "pressure"))
        return frozenset({AIRY} if air else ()) | ({HEAVY} if self.planet is not None or self.gravity is not None else set())

    # --- what it comes to

    @property
    def where(self) -> Planet:
        return PLANETS[self.planet or EARTH]

    @property
    def pull(self) -> float:
        """Gravity, m/s². It is not weakened by height: 10km up takes 0.3% off Earth's."""
        return self.where.gravity if self.gravity is None else self.gravity

    def _standing(self) -> tuple:
        """`(K, Pa)`, either None where the planet has none of its own and none is said."""
        planet, height = self.where, self.altitude or 0.0
        kelvin = None if self.temperature is None else self.temperature + ZERO
        if planet.air is None:
            return kelvin, self.pressure or 0.0
        if kelvin is not None and self.pressure is not None:
            return kelvin, self.pressure
        if not planet.low <= height <= planet.high:
            known = f"from {planet.low:g} to {planet.high:g}m" if planet.high else "at its ground"
            raise SurroundingsError(f"the air of {planet.name} is known {known}, not at {height:g}m: say its temperature= and pressure=")
        own = planet.air(height)
        return own[0] if kelvin is None else kelvin, own[1] if self.pressure is None else self.pressure

    @property
    def empty(self) -> bool:
        """Whether there is no air at all."""
        return self._standing()[1] == 0

    @property
    def celsius(self) -> float | None:
        """How warm it is, °C; None where nothing says (the Moon's ground goes from -170 to 120)."""
        kelvin = self._standing()[0]
        return None if kelvin is None else kelvin - ZERO

    def air(self, celsius: float | None = None) -> AirState | None:
        """The air, or as it is next to something of `celsius`; None where there is none. Refused where its figures do not hold."""
        kelvin, pressure = self._standing()
        if pressure == 0:
            return None
        gas = GASES[self.gas] if self.gas is not None else self.where.gas
        if gas is None:
            raise SurroundingsError(f"{self.where.name} has no air of its own: say which gas= stands at that pressure")
        kelvin = celsius + ZERO if celsius is not None else kelvin
        if kelvin is None:
            raise SurroundingsError(f"nothing says how warm it is on {self.where.name}: say its temperature=")
        return gas.at(kelvin, pressure)

    def air_past(self, across: float, celsius: float | None = None) -> AirState:
        """The air (of `celsius`, where that is said), to something `across` metres wide that needs some: refused where there is none, or it is too thin to flow."""
        air = self.air(celsius)
        if air is None:
            raise SurroundingsError("there is no air here to push on anything")
        if air.free_path > THIN * across:
            raise SurroundingsError(f"the air is too thin to flow round something {1000 * across:.3g}mm wide: its molecules fly "
                                    f"{1000 * air.free_path:.2g}mm between knocks, and these sums hold to a hundredth of that width")
        return air

    def said(self) -> str:
        """What is said, in words: "mars, 2000m up, -60°C"."""
        words = (("planet", "{}"), ("altitude", "{:g}m up"), ("temperature", "{:g}°C"), ("gas", "in {}"), ("pressure", "at {:g}Pa"),
                 ("gravity", "gravity {:g}m/s²"))
        return ", ".join(form.format(value) for name, form in words if (value := getattr(self, name)) is not None)


FACTORY = Surroundings()  # where things are made
__all__ = ["AIRY", "AirState", "FACTORY", "HEAVY", "PLANETS", "STANDARD_GRAVITY", "Surroundings", "SurroundingsError", "THIN"]
