"""What a gear mesh, its bearings and a planetary stage lose, from their load, speed and oil (#388). Pure Python.

`MeshLoss(mesh, torque=, speed=, width=, oil=, oil_temp=)` is a spur pair's (external, or a ring and its pinion) by
Anderson and Loewenthal's method (`NASA_TP_1622`): the teeth sliding on each other, the oil film they roll through, and
the gears' windage; in an ester oil the teeth slide by NASA's later friction for one (`ester_friction`).
`BearingLoss(kind, ...)` is a rolling bearing's friction (`SCHAEFFLER`). `PlanetaryLoss` adds up a stage with its ring held: every sun and
ring mesh and planet bearing at the speeds they have about the carrier.

Each has its `power` with the `least` and `most` it may be, for these methods are good to a factor, not to a percent: a
mesh's from the tests its method was compared with (`MESH_SPREAD`, `ESTER_WARMTH`), a bearing's from the maker's
factors for its kind. Oil that a gear dips into and churns is not counted: these are gears fed by a jet or a mist.

    loss = mech.MeshLoss(STAGE, torque=271 * N * m, speed=2000 * rpm, width=40 * mm, oil=OIL, oil_temp=66)
    mech.Rating(STAGE, ..., efficiency=loss.efficiency)"""
import math

from aicad.cards import Source
from aicad.core.units import Quantity, W, require, value_text
from aicad.errors import caller_source
from aicad.kits.mech.mesh import Mesh
from aicad.kits.mech.planet_stage import PlanetStage
from aicad.kits.mech.plain_bearing import oil_at
from aicad.kits.mech.spec import GearError

__all__ = ["BearingLoss", "MeshLoss", "PlanetaryLoss"]

NASA_TP_1622 = Source("NASA TP-1622, Anderson and Loewenthal, Spur-Gear-System Efficiency at Part and Full Load (1980)",
                      "sliding by Benedict and Kelley's friction, f = 0.0127 log10(29.66 w / (F mu Vs VT^2)), at most "
                      "0.1, in a mineral oil; rolling by Crook's force on Hamrock and Dowson's film, thinned by its "
                      "own heat (figure 3); each gear's windage in an air and oil mist", "standard",
                      url="https://ntrs.nasa.gov/api/citations/19800009206/downloads/19800009206.pdf",
                      note="read 2026-12-26; its worked example (table III) is a test here. The flanks' own radii "
                           "and speeds are read at every point; its table takes one of each for both sides of the "
                           "pitch point. Made for ground or finely hobbed steel teeth, about 0.4um rough. The heat "
                           "factor is read off the figure's curve")
MESH_SPREAD = Source("Fletcher and Bamborough's gear tests, as NASA TP-1622 figure 4 prints them",
                     "a 48 and an 80 tooth spur pair, 68 to 271N m at 1000 and 2000rpm, four ways of "
                     "feeding the oil: measured from 0.32 to 1.29 times what the method gives here", "standard",
                     url=NASA_TP_1622.url,
                     note="the 32 points read off figure 4, 2026-12-26: little oil thrown at the teeth leaving mesh "
                          "loses least, plenty into the mesh most. One pair of gears, both external: other sizes, "
                          "rings and finishes may fall outside")
SPREAD = (0.32, 1.29)  # MESH_SPREAD's
NASA_ESTER = Source("NASA TM-83716, Anderson, Loewenthal and Black, An Analytical Method to Predict Efficiency of "
                    "Aircraft Gearboxes (1984), equations 20 and 21",
                    "teeth sliding in an ester turbine oil (MIL-L-7808), from 41 friction curves on a disc machine; "
                    "past a slide to roll of 0.35 it falls as Benedict and Kelley's does", "standard",
                    url="https://ntrs.nasa.gov/api/citations/19840017538/downloads/19840017538.pdf",
                    note="read 2026-12-26: Benedict and Kelley tested mineral oils, and these slide several times "
                         "easier. Fitted from 0.69 to 1.03GPa, 11 to 46m/s and 23 to 71C, and carried past them here. "
                         "Its one temperature term, rising, is an average over those speeds: its level is read at the "
                         "middle of its tests, 47C, and the rest is ESTER_WARMTH's")
ESTER_WARMTH = Source("NASA CR-175029, Tevaarwerk, Constitutive Modelling of Lubricants in Concentrated Contacts "
                      "(1985)",
                      "two more ester turbine oils (NS-6774 and Royco 555) on polished discs, 1.0 to 1.9GPa, 10 to "
                      "30m/s, 31 to 82C: at 10m/s friction falls 0.66% a degree as the oil warms, at 30m/s it rises "
                      "0.2%. The least measured is 0.71 of the friction here at 10m/s, 0.37 at 30m/s", "standard",
                      url="https://ntrs.nasa.gov/api/citations/19860008278/downloads/19860008278.pdf",
                      note="48 points read off appendix I's curves at a slide to roll of 0.15, 2026-12-26, and a line "
                           "put through them; at 10m/s it falls in each of the 8 pairs. Its figures 5-6 and 5-7 have "
                           "both oils' gear friction fall 16 to 20% from 80 to 100C. Under 10m/s it is held")
GROUND_TEETH = Source("Britton, Elcoate, Alanou, Evans and Snidle, Effect of Surface Finish on Gear Tooth Friction, "
                      "ASME Journal of Tribology 122 (2000)",
                      "gears in a gas turbine oil: superfinishing ground teeth from about 0.4 to 0.05um Ra took "
                      "typically 30% off their friction", "standard", url="https://doi.org/10.1115/1.555367",
                      note="only its abstract read, 2026-12-26. NASA TM-83716's discs were polished to 0.05um, so its "
                           "friction is over 0.7 for ground teeth; superfinished gears lose that much less. Looked for after "
                           "polished discs read 18 to 38% under NASA's OH-58 gearbox (NTRS 19880005842), so that "
                           "gearbox is no independent support for it")
POLISHED = 0.7  # GROUND_TEETH's
ESTER_MIDDLE = 47.0  # C, the middle of NASA_ESTER's tests
SCHAEFFLER = Source("Schaeffler medias, Friction and increases in temperature",
                    "a rolling bearing's friction torque: f1 P dm from its load, and f0 (nu n)^(2/3) dm^3 1e-7 from "
                    "its oil (160 for (nu n)^(2/3) under nu n = 2000), N mm", "standard",
                    url="https://medias-at.schaeffler.com/en/friction-and-increases-in-temperature",
                    note="read 2026-12-26: f0 for a bath or circulating oil, over the series of each kind; seals and "
                         "axial load between rollers and lips are not in it")
# kind -> the least and the most over its series, each f0 and f1 = c (P / C0)^y as (f0, c, y)
_BEARINGS = {"deep groove ball": ((2.0, 0.0009, 0.5), (2.3, 0.0009, 0.5)),
             "cylindrical roller": ((2.0, 0.0003, 0.0), (3.0, 0.0004, 0.0)),
             "spherical roller": ((4.0, 0.0005, 0.33), (6.0, 0.0016, 0.5))}
# NASA TP-1622 figure 3: the film's share left by its own heating, against Q = 6.8e-5 mu VT^2
_HEATED = ((0.1, 1.0), (0.2, 0.975), (0.4, 0.925), (0.5, 0.90), (1.0, 0.83), (2.0, 0.72), (4.0, 0.60), (7.0, 0.50),
           (10.0, 0.44), (20.0, 0.35), (40.0, 0.26), (100.0, 0.16))
_STEPS = 400  # along the path of contact: twice as many move no figure in its fourth digit


def _heated(q: float) -> float:
    """The film's thermal reduction (`_HEATED`), interpolated on log Q and held at the curve's ends."""
    if q <= _HEATED[0][0]:
        return 1.0
    for (q0, f0), (q1, f1) in zip(_HEATED, _HEATED[1:]):
        if q <= q1:
            return f0 + (f1 - f0) * math.log(q / q0) / math.log(q1 / q0)
    return _HEATED[-1][1]


def mineral_friction(per_width: float, mu: float, vs: float, vt: float) -> float:
    """Benedict and Kelley's friction between teeth pressed by `per_width` (N/m), oil `mu` (cP), sliding `vs` and
    rolling `vt` (m/s) (`NASA_TP_1622`)."""
    return min(max(0.0127 * math.log10(29.66 * per_width / (mu * vs * vt * vt)), 0.0), 0.1)


def ester_friction(per_width: float, mu: float, vs: float, vt: float, req: float, temp: float) -> float:
    """The friction in an ester turbine oil at `temp` C between ground teeth of relative radius `req` (m); the rest as
    `mineral_friction`'s. `NASA_ESTER`'s level, its trend with temperature by `ESTER_WARMTH`, rougher by
    `GROUND_TEETH`."""
    pressure = 1.902e-4 * math.sqrt(per_width / req)  # Hertz's greatest, GPa, steel on steel
    slip, bend = 2 * vs / vt, 0.35
    s = min(slip, bend)
    friction = (0.00209 + 0.01696 * pressure - 3.553e-5 * vt + 8.739e-5 * ESTER_MIDDLE + 6.998e-4 * math.log(s)
                + 0.01734 * s - 0.0173 * s * s)
    roll = min(max(vt / 2, 10.0), 30.0)  # the speeds `ESTER_WARMTH` was measured at, held at its ends
    friction *= math.exp((-0.0066 + 0.0078 * math.log(roll / 10)) * (temp - ESTER_MIDDLE))
    if slip > bend:
        at_bend = mineral_friction(per_width, mu, bend * vt / 2, vt)
        friction *= mineral_friction(per_width, mu, vs, vt) / at_bend if at_bend else 0.0
    return max(friction, 0.001) / POLISHED


def ester_least(vt: float) -> float:
    """The least friction over `ester_friction`'s that ESTER_WARMTH's discs measured, at rolling `vt` (m/s)."""
    return 0.71 - 0.017 * (min(max(vt / 2, 10.0), 30.0) - 10)


def contact_loss(load: float, width: float, mu: float, va: float, vb: float, req: float,
                 ester_at: float | None = None) -> tuple[float, float]:
    """(sliding, rolling) W lost where two flanks touch: `load` (N) over `width` (m), oil `mu` (cP), the surfaces'
    speeds `va` and `vb` (m/s) along the flanks and their relative radius `req` (m), by `NASA_TP_1622`; in an ester at
    `ester_at` C, sliding by `ester_friction`."""
    vs, vt = abs(va - vb), va + vb
    if vt <= 0:
        return 0.0, 0.0
    friction = 0.0
    if vs > 0:
        friction = (mineral_friction(load / width, mu, vs, vt) if ester_at is None else
                    ester_friction(load / width, mu, vs, vt, req, ester_at))
    film = 2.051e-7 * (vt * mu) ** 0.67 * load ** -0.067 * req ** 0.464 * _heated(6.8e-5 * mu * vt * vt)
    return friction * load * vs, 9.0e7 * film * width * vt


def windage(width: float, r: float, rpm: float, mu: float) -> float:
    """W a gear of pitch radius `r` and face `width` (m) loses to the mist it turns in at `rpm` (`NASA_TP_1622`)."""
    return 2.82e-4 * (1 + 2.3 * width / r) * rpm ** 2.8 * r ** 4.6 * (0.028 * mu + 0.019) ** 0.2


def _over_zero(value, kind: str, what: str, source) -> Quantity:
    q = require(value, kind, what, source)
    if q.value <= 0:
        raise GearError(f"{what} is over 0, got {q}", source=source)
    return q


class _Loss:
    """A power lost, W: `power`, and the `least` and `most` it may be."""

    def _set(self, power: float, least: float, most: float) -> None:
        self.power, self.least, self.most = power * W, least * W, most * W

    def _carried(self, watts: float) -> None:
        """The `efficiency` and its `efficiency_range` (least, most) for the `watts` put in."""
        self.efficiency = 1 - self.power.value / watts
        self.efficiency_range = (1 - self.most.value / watts, 1 - self.least.value / watts)
        if self.most.value >= watts:
            raise GearError(f"{self!r} may lose {self.most.value:.3g}W, all of the {watts:.3g}W it is given: a duty "
                            f"this light has no efficiency to give", source=self._source)


class MeshLoss(_Loss):
    """What a spur pair `mesh` loses with `torque` on its a at `speed`, over a common face `width`, its teeth fed `oil`
    (a `mech.Oil`, or a name in `mech.OILS`) and running at `oil_temp` C (`NASA_TP_1622`: the oil leaving the mesh is
    the nearest guess). `sliding`, `rolling` and `windage` add up to `power`, and `efficiency` is what is left; the
    gears' bearings are not in it (`BearingLoss`). `least` to `most` is `MESH_SPREAD`'s in a mineral oil; an ester
    slides easier (`NASA_ESTER`), from the least of `ESTER_WARMTH`'s tests to as hard as a mineral oil. A
    helical or a rack pair is refused: the method is a spur pair's."""

    def __init__(self, mesh: Mesh, *, torque, speed, width, oil, oil_temp):
        self._source = source = caller_source()
        if not isinstance(mesh, Mesh):
            raise GearError(f"MeshLoss takes a mech.Mesh, got {value_text(mesh)}", source=source)
        if mesh.rack or mesh.a.helical:
            raise GearError(f"MeshLoss is a spur pair's; {mesh!r} is a {'rack' if mesh.rack else 'helical'} pair: give "
                            f"its efficiency by hand (Rating's 0.98 is typical)", source=source)
        self.mesh = mesh
        self.torque = _over_zero(torque, "torque", "MeshLoss torque", source)
        self.speed = _over_zero(speed, "angular speed", "MeshLoss speed", source)
        self.width = _over_zero(width, "length", "MeshLoss width", source)
        self.oil, self.oil_temp = oil_at(oil, oil_temp, "MeshLoss", source)
        mu = self.oil.viscosity(self.oil_temp) * 1000
        face, line = self.width.value / 1000, mesh._line() / 1000
        start, end = (x / 1000 for x in mesh._path())
        pitch = (end - start) / mesh.contact_ratio  # the base pitch: one tooth follows the last by it
        rpm_b = self.speed.value / mesh.ratio
        turn_a, turn_b = (rpm * 2 * math.pi / 60 for rpm in (self.speed.value, rpm_b))
        load = self.torque.value / (mesh.a.radii()[1] / 1000)
        ester = self.oil.base == "ester"
        sliding = rolling = as_mineral = smooth = 0.0
        step = (end - start) / _STEPS
        for i in range(_STEPS):
            along = start + (i + 0.5) * step
            to_b = along + line if mesh.internal else line - along
            sharing = 1 + int((along - start) / pitch) + int((end - along) / pitch)
            touch = (load / sharing, face, mu, turn_a * along, turn_b * to_b, along * to_b / line)
            slid, rolled = contact_loss(*touch)
            as_mineral += slid * step / pitch
            if ester:
                slid, _ = contact_loss(*touch, self.oil_temp)
                smooth += slid * step / pitch * ester_least(turn_a * along + turn_b * to_b)
            sliding += slid * step / pitch
            rolling += rolled * step / pitch
        wind = sum(windage(face, g.pitch_d.value / 2000, rpm, mu)
                   for g, rpm in ((mesh.a, self.speed.value), (mesh.b, rpm_b)))
        self.sliding, self.rolling, self.windage = sliding * W, rolling * W, wind * W
        rest, (least, most) = rolling + wind, SPREAD
        self._set(sliding + rest, (smooth if ester else least * sliding) + least * rest,
                  most * (as_mineral + rest))
        self._carried(self.torque.value * turn_a)

    def __repr__(self) -> str:
        return f"MeshLoss({self.mesh!r}, {self.torque}, {self.speed})"


class BearingLoss(_Loss):
    """What one rolling bearing loses, by `SCHAEFFLER`'s friction torque: its `kind` ("deep groove ball",
    "cylindrical roller" or "spherical roller"), its `pitch_d` (the middle of its bore and outside), the radial `load`
    on it and the `speed` of one ring about the other, in `oil` at `oil_temp` C. A ball or a spherical roller
    bearing's friction reads its load against its `static_rating` (C0). `least` and `most` are at the least and the
    most of the maker's factors over the kind's series, `power` their middle."""

    def __init__(self, kind: str, *, pitch_d, load, speed, oil, oil_temp, static_rating=None):
        self._source = source = caller_source()
        if kind not in _BEARINGS:
            raise GearError(f"BearingLoss kind is one of {', '.join(_BEARINGS)}, got {value_text(kind)}", source=source)
        self.kind = kind
        self.pitch_d = _over_zero(pitch_d, "length", "BearingLoss pitch_d", source)
        self.load = _over_zero(load, "force", "BearingLoss load", source)
        self.speed = _over_zero(speed, "angular speed", "BearingLoss speed", source)
        self.oil, self.oil_temp = oil_at(oil, oil_temp, "BearingLoss", source)
        factors, share = _BEARINGS[kind], 1.0
        if factors[0][2]:
            if static_rating is None:
                raise GearError(f"a {kind} bearing's friction reads its load against its static rating: give "
                                f"static_rating= (C0, a force, from its data sheet)", source=source)
            share = self.load.value / _over_zero(static_rating, "force", "BearingLoss static_rating",
                                                  source).value
        dm, rpm = self.pitch_d.value, self.speed.value
        flow = max(self.oil.kinematic(self.oil_temp) * rpm, 2000.0) ** (2 / 3)
        turn = rpm * 2 * math.pi / 60 / 1000  # W per N mm
        least, most = sorted((c * share ** y * self.load.value * dm + f0 * flow * dm ** 3 * 1e-7) * turn
                             for f0, c, y in factors)
        self._set((least + most) / 2, least, most)

    def __repr__(self) -> str:
        return f"BearingLoss({self.kind!r}, {self.load}, {self.speed})"


class PlanetaryLoss(_Loss):
    """What a planetary stage of spur gears loses, its ring held and its sun driven with `torque` at `speed`: `planets`
    of them sharing the load evenly, each meshing with the sun and the ring (`sun_planet` and `planet_ring`, a
    `mech.Planetary`'s or two Meshes of your own) over a common face `width`, on a planet bearing of `bearing_kind` and
    `bearing_d` (its pitch diameter; `bearing_rating` its C0, where `BearingLoss` asks it).

    The teeth and the bearings work at their speeds about the carrier, not about the housing: a sun turning n meshes
    at n (1 - 1/ratio). `sun_mesh`, `ring_mesh` and `bearing` are one planet's losses; `power`, `least` and `most` the
    stage's. The planets' own weight thrown outward, the carrier's bearings and its churning are not in it."""

    def __init__(self, sun_planet: Mesh, planet_ring: Mesh, *, planets: int, torque, speed, width, oil, oil_temp,
                 bearing_kind: str, bearing_d, bearing_rating=None):
        self._source = caller_source()
        stage = PlanetStage(sun_planet, planet_ring, planets=planets, torque=torque, speed=speed, what="PlanetaryLoss")
        self.sun_planet, self.planet_ring, self.planets, self.ratio = sun_planet, planet_ring, planets, stage.ratio
        self.torque, self.speed = torque, speed = stage.torque, stage.speed
        fed = {"oil": oil, "oil_temp": oil_temp}
        self.sun_mesh = MeshLoss(sun_planet, torque=stage.each_sun_torque, speed=stage.sun_speed, width=width, **fed)
        self.ring_mesh = MeshLoss(planet_ring, torque=stage.each_planet_torque, speed=stage.planet_speed, width=width,
                                  **fed)
        self.bearing = BearingLoss(bearing_kind, pitch_d=bearing_d, load=stage.pull, speed=stage.planet_speed,
                                   static_rating=bearing_rating, **fed)
        each = (self.sun_mesh, self.ring_mesh, self.bearing)
        self._set(*(planets * sum(getattr(part, what).value for part in each) for what in ("power", "least", "most")))
        self._carried(torque.value * speed.value * 2 * math.pi / 60)

    def __repr__(self) -> str:
        return (f"PlanetaryLoss({self.sun_planet.a.teeth}/{self.sun_planet.b.teeth}/{self.planet_ring.b.teeth}T, "
                f"{self.planets} planets, {self.torque}, {self.speed})")
