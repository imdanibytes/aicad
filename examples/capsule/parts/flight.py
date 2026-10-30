"""The capsule's flight figures by hand: what aicad has no kit for yet (the capsule, 2026-10-30), each a first sizing
from the textbooks, not an analysis a flight would be cleared on. Pure Python: the capsule's checks call these with
figures read from the model (its mass, centre of mass, the shield's area and radius, the tanks' and packs' volumes).

- `entry`: a lifting entry from low Earth orbit, flown at a fixed vertical lift share (no bank steering), through an
  exponential atmosphere; the stagnation point's convective heating by Sutton and Graves; peak heating, heat load and
  peak deceleration.
- `ablator_needed`: the heat shield's thickness from that heat load: the char's recession at an effective heat of
  ablation, plus the depth the soak reaches by the time the shield is dropped (a semi-infinite slab's 2 sqrt(a t)).
- `descent`: a cluster of parachutes' steady descent at sea level.
- `delta_v`: Tsiolkovsky's rocket equation.
- `plate`: a flat round plate's peak stress under a pressure (Roark, simply supported or clamped).

Every constant below is typical (from memory, unread here): the sources are named so a later pass can read them."""
import math

G0 = 9.80665  # m/s²
EARTH_R = 6371e3  # m
MU = 3.986004e14  # m³/s², Earth's
RHO0, SCALE_H = 1.225, 7200.0  # kg/m³ at sea level; m, an exponential atmosphere's scale height (typical)
SUTTON_GRAVES = 1.7415e-4  # kg^0.5/m: Earth air (Sutton and Graves 1971; q = k sqrt(rho / Rn) v³, W/m²)


def entry(mass, area, nose_radius, *, cd=1.3, lift=0.15, v0=7600.0, gamma0=-1.6, h0=122e3, stop=250.0, dt=0.05):
    """A lifting entry: `mass` (kg), the shield's frontal `area` (m²) and `nose_radius` (m, the spherical cap's), a
    hypersonic drag coefficient `cd` (a blunt capsule about 1.3, typical), a vertical lift-to-drag share `lift` (a
    capsule trimmed to L/D 0.25 to 0.3 flies part of it up, part banked away: 0.15 assumed), from `h0` at `v0` and
    flight path angle `gamma0` (deg, below the horizon), until `stop` (m/s, about where the drogues go out).
    Returns a dict: peak heating (W/m²), heat load (J/m²), peak deceleration (g), the time from entry interface to
    `stop` (s) and the height there (m)."""
    beta = mass / (cd * area)  # kg/m², the ballistic coefficient
    v, gamma, h, t = v0, math.radians(gamma0), h0, 0.0
    q_peak = load = g_peak = 0.0

    def rates(v, gamma, h):
        rho = RHO0 * math.exp(-h / SCALE_H)
        r = EARTH_R + h
        g = MU / r / r
        drag = 0.5 * rho * v * v / beta  # m/s²
        dv = -drag - g * math.sin(gamma)
        dgamma = (lift * drag - (g - v * v / r) * math.cos(gamma)) / v
        dh = v * math.sin(gamma)
        return dv, dgamma, dh, drag, rho

    while v > stop and h > 0.0 and t < 3000.0:
        k1 = rates(v, gamma, h)
        k2 = rates(v + dt / 2 * k1[0], gamma + dt / 2 * k1[1], h + dt / 2 * k1[2])
        k3 = rates(v + dt / 2 * k2[0], gamma + dt / 2 * k2[1], h + dt / 2 * k2[2])
        k4 = rates(v + dt * k3[0], gamma + dt * k3[1], h + dt * k3[2])
        _, _, _, drag, rho = k1
        q = SUTTON_GRAVES * math.sqrt(rho / nose_radius) * v ** 3
        q_peak, g_peak = max(q_peak, q), max(g_peak, drag / G0)
        load += q * dt
        v += dt / 6 * (k1[0] + 2 * k2[0] + 2 * k3[0] + k4[0])
        gamma += dt / 6 * (k1[1] + 2 * k2[1] + 2 * k3[1] + k4[1])
        h += dt / 6 * (k1[2] + 2 * k2[2] + 2 * k3[2] + k4[2])
        t += dt
    return {"q_peak": q_peak, "load": load, "g_peak": g_peak, "time": t, "height": h, "beta": beta}


# an Avcoat-class ablator (an epoxy novolac in a phenolic honeycomb), typical: density 0.51g/cm³; an effective heat of
# ablation of about 30MJ/kg at LEO's heating; its char's diffusivity about 3e-7 m²/s
ABLATOR_RHO, ABLATOR_H, ABLATOR_DIFFUSIVITY = 510.0, 30e6, 3e-7


def ablator_needed(load, soak, *, margin=1.5):
    """The ablator's thickness (mm) for a heat `load` (J/m²): what recedes, `load / (rho H_eff)`, plus the depth the
    heat soaks into in `soak` seconds (2 sqrt(a t): the bondline stays near its start temperature beyond it), times
    `margin` (a thermal protection system's usual 1.5 on its sized thickness, typical). Returns (needed, receded)."""
    receded = load / (ABLATOR_RHO * ABLATOR_H) * 1000.0
    soaked = 2.0 * math.sqrt(ABLATOR_DIFFUSIVITY * soak) * 1000.0
    return margin * (receded + soaked), receded


def descent(mass, diameter, n, *, cd=0.8, cluster=0.93, rho=RHO0):
    """A cluster of `n` canopies of nominal `diameter` (m), drag coefficient `cd` on the nominal area (a ringsail
    about 0.8) and a cluster's loss `cluster` (each canopy of three draws about 93% of one alone, typical), holding
    `mass` (kg): the steady descent (m/s)."""
    area = n * math.pi * diameter ** 2 / 4.0 * cd * cluster
    return math.sqrt(2.0 * mass * G0 / (rho * area))


def delta_v(isp, wet, dry):
    """Tsiolkovsky: m/s from `isp` (s) and the masses before and after the burn."""
    return isp * G0 * math.log(wet / dry)


def plate(pressure, radius, thickness, *, edge="simple", nu=0.3):
    """A flat round plate's peak stress (MPa) under a uniform `pressure` (MPa), `radius` and `thickness` (mm) (Roark,
    table 11.2 cases 10a and 10b): simply supported, at its centre 3(3 + nu)/8 p a²/t²; clamped, at its edge
    3/4 p a²/t²."""
    k = 3.0 * (3.0 + nu) / 8.0 if edge == "simple" else 0.75
    return k * pressure * radius ** 2 / thickness ** 2


def helium_needed(volume, pressure, *, temperature=293.0, factor=1.3):
    """The helium (kg) that holds `volume` (m³) of propellant tanks at `pressure` (Pa) once empty, times `factor`
    for the gas's cooling as it expands (between isothermal and adiabatic blowdown, 1.3 typical)."""
    return factor * pressure * volume / (2077.1 * temperature)


def helium_held(volume, full, empty, *, temperature=293.0, z_full=1.13):
    """The helium (kg) a bottle of `volume` (m³) gives up from `full` to `empty` (Pa), helium's compressibility
    `z_full` at the full pressure (about 1.13 at 310 bar and 20C, typical)."""
    return volume * (full / z_full - empty) / (2077.1 * temperature)
