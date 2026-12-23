"""R134a at saturation, from CoolProp 8.1.0 (its equation of state is Tillner-Roth and Baehr's, 1994), between -40 and 80 °C."""
from bisect import bisect_right
from math import exp, log

# °C, bar, kJ/kg liquid, kJ/kg vapour, kg/m³ vapour (enthalpies from 200 kJ/kg for liquid at 0 °C)
ROWS = (
    (-40, 0.5121, 148.14, 374.00, 2.769),
    (-30, 0.8438, 160.79, 380.32, 4.426),
    (-20, 1.3273, 173.64, 386.55, 6.784),
    (-10, 2.0060, 186.70, 392.66, 10.041),
    (0, 2.9280, 200.00, 398.60, 14.428),
    (10, 4.1461, 213.58, 404.32, 20.226),
    (20, 5.7171, 227.47, 409.75, 27.780),
    (30, 7.7020, 241.72, 414.82, 37.535),
    (40, 10.1659, 256.41, 419.43, 50.085),
    (50, 13.1791, 271.62, 423.44, 66.272),
    (60, 16.8178, 287.50, 426.63, 87.379),
    (70, 21.1683, 304.28, 428.65, 115.572),
    (80, 26.3320, 322.39, 428.81, 155.078),
)
COLDEST, HOTTEST = ROWS[0][0], ROWS[-1][0]
_K = 1.07  # what makes `lifted` agree with CoolProp's constant-entropy work within 3% (-30 to -10 °C up to 35 to 60 °C)


def _between(t: float) -> tuple:
    """The rows on either side of `t` °C (the first or the last, beyond them)."""
    i = min(max(bisect_right(ROWS, t, key=lambda row: row[0]), 1), len(ROWS) - 1)
    return ROWS[i - 1], ROWS[i]


def _line(t: float, column: int) -> float:
    a, b = _between(t)
    return a[column] + (b[column] - a[column]) * (t - a[0]) / (b[0] - a[0])


def _log(t: float, column: int) -> float:
    """On a straight line of the logarithm against 1/T, as a vapour's pressure nearly is."""
    a, b = _between(t)
    ia, ib = 1 / (a[0] + 273.15), 1 / (b[0] + 273.15)
    return exp(log(a[column]) + log(b[column] / a[column]) * (1 / (t + 273.15) - ia) / (ib - ia))


def pressure(t: float) -> float:
    """bar at °C."""
    return _log(t, 1)


def density(t: float) -> float:
    """The vapour's, kg/m³."""
    return _log(t, 4)


def liquid(t: float) -> float:
    """The liquid's enthalpy, J/kg."""
    return _line(t, 2) * 1e3


def vapour(t: float) -> float:
    """The vapour's enthalpy, J/kg."""
    return _line(t, 3) * 1e3


def lifted(cold: float, warm: float) -> float:
    """The least work to press vapour saturated at `cold` °C to the pressure of `warm` °C, J/kg."""
    up = (pressure(warm) / pressure(cold)) ** ((_K - 1) / _K) - 1
    return _K / (_K - 1) * pressure(cold) * 1e5 / density(cold) * max(up, 0.0)
