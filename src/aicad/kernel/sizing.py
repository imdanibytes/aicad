"""The engineering checks measured (G2b spec §3): `drives`, `sag` and `lifts` on the evaluated model, each moved mass
read (`kernel.mass`), each input recorded with its provenance (`Input`), each constant `aicad.parts.drive_data`'s
sourced one. Working units: N, mm, kg, s (torques in N·mm, printed in N·m)."""
import math
from dataclasses import dataclass

from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib

from aicad.checks import FAIL, PASS, Input
from aicad.core.units import Quantity, force_text, g, mm, number_text, record_text, rpm
from aicad.kernel.evaluate import Built, placed_direction, port_frame
from aicad.kernel.faces import extent_along
from aicad.kernel.mass import mass_and_centre, nodes
from aicad.kernel.units import frame_of, rel
from aicad.kits.mech.sizing import torque_text
from aicad.parts import drive_data as dd
from aicad.traits import has

G_MM = dd.G.value  # mm/s²


def _n(newtons: float) -> str:
    """A force in a message: three figures, kN from 1000N (`force_text`)."""
    return force_text(Quantity(newtons, "force"))


def _mm(length: float) -> str:
    """A length in a message: three figures, never dropping a whole digit (`record_text`)."""
    return record_text(Quantity(length, "length"))


def _times(capacity: float, demand: float, digits: int) -> str:
    """A margin, `x5.7`; with no demand, `nothing asked`."""
    return f"x{capacity / demand:.{digits}f}" if demand > 0 else "nothing asked"


# R1 batch 6: a drag chain's moving run, at the slide's speed, is all of it but the bend at the stroke's end, where the
# fixed end's run has rolled onto the moving one: counted whole, the conservative reading, as a belt's band is
CHAIN_WHOLE = " (a drag chain counted whole at the slide's speed: at the stroke's end nearly all of it moves)"


def _moving_mass(reader, parts) -> tuple[float, tuple | None]:
    nodes = [n for p in parts for n in reader.nodes(p)]
    return mass_and_centre(nodes, reader.profile)


def _bearings(moving, reader=None):
    """The linear bearings and rail carriages among `moving`; with `reader`, also any inside a moved sub-assembly
    (R1 batch 9, probe c: a Slide of a gantry holding its own carriages found none, and charged a printed bushing's
    μ 0.25: 90.6N of friction against 5.8N). A bearing on a rod or rail that moves with it (`_rides_along`) is
    another axis' carried along, not this slide's (R1 batch 9 review: an X axis' LM8UUs inside a Y gantry)."""
    if reader is not None:
        moving = list(dict.fromkeys(n.part for p in moving for top in reader.nodes(p) for n in nodes(top, tools=False)))
    guides = [p for p in moving if has(p, "rod", "rail")]
    balls = [p for p in moving if has(p, "bushing")]
    rails = [p for p in moving if has(p, "carriage")]
    if reader is not None and guides:
        balls = [p for p in balls if not _rides_along(reader, p, guides)]
        rails = [p for p in rails if not _rides_along(reader, p, guides)]
    return balls, rails


GUIDE_GRIP = 0.1  # mm: a bearing rides a rod or rail whose box its own box overlaps by more than this on every axis


def _rides_along(reader, bearing, guides) -> bool:
    """Whether `bearing` rides one of `guides` (moved with it): their placed boxes overlap by more than `GUIDE_GRIP`
    on every axis, as a bushing round its rod and a block round its rail do; parts that only touch (a rail bolted on
    a block's top) do not."""
    def box(part):
        b = Bnd_Box()
        for top in reader.nodes(part):
            for n in nodes(top, tools=False):
                if n.body is not None:
                    BRepBndLib.Add_s(n.body.shape, b)
        if b.IsVoid():
            return None
        lo, hi = b.CornerMin(), b.CornerMax()
        return (lo.X(), lo.Y(), lo.Z(), hi.X(), hi.Y(), hi.Z())

    mine = box(bearing)
    if mine is None:
        return False
    for g in guides:
        other = box(g)
        if other is not None and all(min(mine[k + 3], other[k + 3]) - max(mine[k], other[k]) > GUIDE_GRIP
                                     for k in range(3)):
            return True
    return False


def _friction(decl, m_kg: float, moving, normal: float, reader=None) -> tuple[float, list, str]:
    """The friction force (N) of the slide's bearings and its inputs: ball bushings THK's μ and 0.3N of seal drag
    each; rail carriages THK's μ; none: a printed bushing's 0.25 (a placeholder). `normal`: the share of the weight
    square to the slide (Oriental's μ·m·g·cosθ)."""
    if decl.friction is not None:
        return decl.friction.value, [Input("friction", decl.friction, "declared")], ""
    balls, rails = _bearings(moving, reader)
    weight = m_kg * G_MM / 1000 * normal
    if balls or rails:
        mu = dd.MU_BALL_BUSHING if balls else dd.MU_RAIL
        if balls:
            seals = len(balls) * dd.SEAL_DRAG.value
            inputs = [Input("μ", mu.value, "datasheet", str(mu.source)),
                      Input("seal drag", f"{len(balls)} x {dd.SEAL_DRAG}", "typical", str(dd.SEAL_DRAG.source))]
            return mu.value * weight + seals, inputs, "; seal drag extrapolated from THK LMF13's 0.294N"
        # R1: HIWIN's μ and each block's seal drag (typical, by its rail's size)
        drags = [dd.RAIL_SEAL.get(c.spec.rail, dd.RAIL_SEAL["MGN12"]) for c in rails]
        seals = sum(d.value for d in drags)
        unknown = sorted({c.spec.rail for c in rails if c.spec.rail not in dd.RAIL_SEAL})
        inputs = [Input("μ", mu.value, "datasheet", str(mu.source)),
                  Input("seal drag", f"{len(rails)} blocks, {_n(seals)}", "typical", str(dd.RAIL_SEAL_SOURCE))]
        caveat = "; the blocks' seal drag typical (a generic miniature guide's" + (
            f"; an MGN12's {dd.RAIL_SEAL['MGN12']} each for {', '.join(unknown)}, which aicad has no figure for)"
            if unknown else ")")
        return mu.value * weight + seals, inputs, caveat
    return dd.MU_PRINTED.value * weight, [Input("μ", dd.MU_PRINTED.value, "typical", str(dd.MU_PRINTED.source))], \
        "; no bearing among its parts: a printed bushing's μ 0.25 (a placeholder)"


@dataclass(frozen=True)
class _Drive:
    """What turns the motor's rotation into the slide's travel: `r` its mm per radian, `what` it is, its `inputs`,
    its efficiency `eta`, and the fixes in its own words: `less` (more torque at the motor), `slower` (fewer rpm),
    `short` (the torque is short)."""

    r: float
    what: str
    inputs: tuple
    eta: float
    less: str
    slower: str
    short: str


def _drive(decl) -> _Drive:
    """A belt's pulley (its pitch radius; Oriental's belt and rack η), or a lead screw (lead / 2π; the power screw's
    η from its lead angle and its nut's friction)."""
    from aicad.kits.mech.belt import Belt

    if isinstance(decl.link, Belt):
        r = decl.pulley.spec.pd.value / 2
        inputs = (Input("r", r * mm, "datasheet", "the GT2 profile: PD = teeth x 2mm / pi"),
                  Input("η", dd.ETA.value, "datasheet", f"{dd.ETA.source} (a belt or rack drive)"))
        return _Drive(r, f"{decl.pulley.spec.teeth}T pulley", inputs, dd.ETA.value,
                      "a smaller pulley (then check its teeth in mesh)", "a larger pulley",
                      "a longer motor, a smaller pulley or less acceleration")
    from aicad.kits.mech.slide import BallScrewPair
    from aicad.parts import screw_data as sd

    screw = decl.link.screw
    if isinstance(decl.link, BallScrewPair):  # R1: Hiwin's efficiency at the balls' circle, TBI's rolled μ
        eta, _, theta = sd.efficiencies(screw.lead.value, screw.pitch_d.value)
        inputs = (Input("lead", screw.lead, "datasheet", screw.name),
                  Input("η", eta, "derived", f"η1 = tanθ/tan(θ+β): θ {theta:.3g}deg at Dm {screw.pitch_d} "
                                             f"({sd.HIWIN_EFF})"),
                  Input("μ balls", sd.MU_ROLLED.value, "datasheet", str(sd.MU_ROLLED.source)))
        return _Drive(screw.lead.value / (2 * math.pi), f"{screw.name} ball screw", inputs, eta,
                      "a finer lead (more torque, less speed)", "",  # batch 7 (audit I5): `_coarser` names one
                      "a longer motor, a finer lead or less acceleration")
    thread = screw.thread
    d2 = thread.pitch_d.value
    eta, lam = dd.screw_efficiency(decl.link.lead.value, d2, thread.flank_angle.value, dd.MU_NUT.value)
    inputs = (Input("lead", decl.link.lead, "datasheet", screw.name),
              Input("η", eta, "derived", f"tan λ / tan(λ + φ'), tan φ' = μ / cos {thread.flank_angle}: λ {lam:.3g}deg "
                                         f"at d2 {d2:g}mm ({dd.POWER_SCREW})"),
              Input("μ nut", dd.MU_NUT.value, "typical", str(dd.MU_NUT.source)))
    return _Drive(decl.link.lead.value / (2 * math.pi), f"{screw.name} lead screw", inputs, eta,
                  "a finer lead (more torque, less speed)", "a coarser lead",
                  "a longer motor, a finer lead, less acceleration, or a ball screw (its η far higher)")


def _given(name: str, q, how: str) -> Input:
    """A motor's value as its own source labels it: the table's (a `Sourced`, MOONS) a datasheet's, the user's
    declared (G2b review I2: never the merged spec's source)."""
    from aicad.cards._core import Source

    source = getattr(q, "source", None)
    if isinstance(source, Source):  # R1: a typical value (a braked model's brake, a rotor not found) says so
        return Input(name, q, "typical" if source.kind == "typical" else "datasheet", str(source))
    return Input(name, q, "declared", f"Nema(..., {how}=)")


def _pullout(torque, speed_rpm: float, supply: float | None = None) -> tuple[float | None, Input | None, str]:
    """`(fraction, its input, its words)`: R1, a motor with curves by supply (a NEMA 23: Novanta's, or its twin's)
    at the highest supply it has a curve for at or under `supply`, past its last speed as 1/speed (Gecko); the motor's
    own MOONS curve (24V, when its holding torque is the table's), else MOONS' curve shape scaled by its holding
    torque, typical (`drive_data.PULLOUT_SHAPE`)."""
    from aicad.cards._core import Source

    if torque.curves:
        fraction, volts, past = torque.at_supply(speed_rpm, supply)
        if fraction is None:
            return None, None, ""
        whose = (f"{torque.twin}'s curve, its closest twin" if torque.twin else
                 "the lower of Novanta's two curves" if torque.source is dd.NEMA23_SHAPE_SOURCE else "Novanta's curve")
        words = (f"{whose} at {volts:g}V (for a {supply:g}V supply)" +
                 (f", past {_last_speed(torque, volts):g}rpm as 1/speed (Gecko)" if past else ""))
        useful = dd.useful_supply(torque.inductance)
        if useful is not None and volts > useful + 1e-9:  # batch 7 (audit I6): R1's stance, said where it is read
            words += (f"; its {volts:g}V curve credited as measured, past the about {useful:.0f}V Gecko's 32·√L "
                      f"gives its {torque.inductance:g}mH winding")
        # a twin's curve, or a declared motor's assumed shape, is typical; a model's own curve the datasheet's
        typical = torque.twin or getattr(torque.source, "kind", "typical") == "typical"
        return fraction, Input("pull-out", fraction, "typical" if typical else "datasheet", str(torque.source)), words
    if supply is not None and supply < 24.0 - 1e-9:  # R1: MOONS' curves are 24V
        return None, None, ""
    if torque.pullout is not None and isinstance(getattr(torque.holding, "source", None), Source):
        fraction = torque.pullout_at(speed_rpm)
        words = f"MOONS 2013, 24V, {torque.current:g}A"
        return fraction, (None if fraction is None else Input("pull-out", fraction, "datasheet",
                                                              str(torque.source))), words
    fraction = dd.pullout_shape_at(speed_rpm)
    return fraction, (None if fraction is None else Input("pull-out", fraction, "typical",
                                                          str(dd.PULLOUT_SHAPE_SOURCE))), \
        "MOONS 2013's curve shape, the lowest of its three, assumed for this motor: typical"


def _perp(p, q, v) -> float:
    """The distance from `p` to `q` square to the unit direction `v`."""
    d = tuple(a - b for a, b in zip(p, q))
    along = sum(a * b for a, b in zip(d, v))
    return math.sqrt(max(sum(a * a for a in d) - along * along, 0.0))


def _across(p, q, w) -> float:
    """How far `p` is from `q` along the unit direction `w`."""
    return abs(sum((a - b) * c for a, b, c in zip(p, q, w)))


def _racking(node: Built, decl, reader, parts, centre, pull: float) -> str:
    """Racking, info (G2b spec §3): a belt-driven slide on two rods or more. The drive's offset from the moved mass's
    centre across the rods' plane (the yaw arm), its radial load on the bushings (their spread along the slide)
    against an LM8UU's rating (THK 388E); or for plain bushings the drive's distance from the farthest rod over their
    length (at most the moved parts' along the slide, so h/L is at least the figure) against 1/(2μ) (the 2:1 rule);
    the rods' span against 1m for a driven-follower gantry (Linear Motion Tips)."""
    from aicad.kernel.belts import solve_belt
    from aicad.kits.mech.belt import Belt

    slide = decl.slide
    rods = [r for r in slide.rides if has(r, "rod")]
    if not isinstance(decl.link, Belt) or len(rods) < 2 or centre is None:
        return ""
    v = placed_direction(frame_of(node, slide), slide.vector)  # the rods' ports and the bodies are placed: world axes
    solved = solve_belt(node, decl.link)
    exits = [solved.plane.to3(e.point) for e in solved.ends]
    drive = tuple(sum(c) / len(exits) for c in zip(*exits))
    origins = [port_frame(node, r.bottom).origin for r in rods]
    span, a, b = max((_perp(a, b, v), a, b) for a in origins for b in origins)
    if span < 1e-9:  # the rods on one line: no plane across them
        return ""
    gap = tuple(y - x for x, y in zip(a, b))
    along = sum(c * d for c, d in zip(gap, v))
    w = tuple((c - along * d) / span for c, d in zip(gap, v))  # across the rods, in their plane
    balls, _ = _bearings(parts, reader)
    tail = (f", the rods {_mm(span)} apart, {'under' if span < dd.RACK_SPAN.value else 'over'} the 1m a "
            f"driven-follower gantry takes (Linear Motion Tips)")
    if balls:
        h = _across(drive, centre, w)
        spread = [sum(x * y for x, y in zip(port_frame(node, p.bottom).origin, v)) for p in balls]
        L = max(spread) - min(spread) or balls[0].spec.length.value
        radial = pull * h / L
        name = balls[0].spec.name
        rating = (f"against an LM8UU's {dd.LM8UU_DYNAMIC} (THK 388E: not for an eccentric load): "
                  f"{_times(dd.LM8UU_DYNAMIC.value, radial, 0)}" if name == "LM8UU" else
                  f"(no rating for an {name} in aicad.parts: its catalogue's dynamic load)")
        return (f"; racking: the belt {_mm(h)} across the rods from the moved mass's centre, "
                f"{torque_text(Quantity(pull * h / 1000, 'torque'))} of yaw, {_n(radial)} on bushings {_mm(L)} apart "
                f"{rating}{tail}")
    far = max(_across(drive, o, w) for o in origins)
    bodies = [n for p in parts if p is not decl.link for top in reader.nodes(p) for n in nodes(top, tools=False)
              if n.body is not None]
    if not bodies:
        return ""
    ends = [extent_along(n.body.shape, (0.0, 0.0, 0.0), v) for n in bodies]
    L = max(hi for _, hi in ends) - min(lo for lo, _ in ends)
    binds = 1 / (2 * dd.MU_PRINTED.value)
    return (f"; racking: the belt {_mm(far)} from the farthest rod over bushings at most {_mm(L)} long (the moved "
            f"parts' length along the slide), h/L at least {far / L:.2g}"
            f"{', at or over' if far / L >= binds else ', under'} the {binds:g} a plain bushing binds at (the 2:1 "
            f"rule, PBC, μ {dd.MU_PRINTED.value:g}: a placeholder){tail}")


def _last_speed(torque, volts: float | None = None) -> float:
    """The last speed (rpm) a motor's curve at `volts` is read to (its lowest supply's when None)."""
    points = next((pts for v, pts in torque.curves if volts is None or abs(v - volts) < 1e-9), torque.curves[0][1])
    return points[-1][0]


def _read_to(torque, supply: float | None) -> float:
    """The fastest (rpm) a motor's pull-out torque is read to at `supply` (batch 7): its curve's last speed carried as
    1/speed to `ROLL_OFF` times it, MOONS' curve's (or its shape's) last speed; no limit when none is read."""
    if torque is None:
        return math.inf
    if torque.curves:
        volts = torque.at_supply(0.0, supply)[1] if supply is not None else None
        return math.inf if volts is None else dd.ROLL_OFF.value * _last_speed(torque, volts)
    return (torque.pullout or dd.PULLOUT_SHAPE)[-1][0]


def _speed_text(v: float) -> str:
    """A speed the fix names, rounded down (it passes): `502mm/s or under (drives(..., speed=502*mm/s))`."""
    text = f"{math.floor(v)}" if v >= 10 else f"{math.floor(v * 100) / 100:g}"
    return f"{text}mm/s or under (drives(..., speed={text}*mm/s))"


def _slower(node: Built, decl, axis, torque) -> str:
    """Batch 7 (audit I5): how a motor past its pull-out curve is brought back to it: the speed its curve is read to,
    and a coarser lead that runs there (a catalogue ball screw within its own DN limit and critical speed), or the
    belt's own fix."""
    text = "slow it"
    top = _read_to(torque, decl.supply)
    if math.isfinite(top):
        text += f" to {_speed_text(top / 60 * 2 * math.pi * axis.drive.r)}"
    coarser = _others(node, decl, axis, coarser=True)
    if coarser:
        return f"{text}, or a coarser lead: {coarser}"
    return f"{text}, or {axis.drive.slower}" if axis.drive.slower else text


def _no_curve(torque, speed_rpm: float, decl, drive, slower: str = "") -> str:
    """Why no pull-out torque is read (R1): no supply given to a motor with curves by supply, a supply under its
    lowest curve, or a speed past its curve (`slower` its fix, batch 7)."""
    if torque.curves and decl.supply is None:
        return (f"{decl.motor.path}'s pull-out depends on its driver's supply: give it, drives(..., supply=48) (its "
                f"curves: {', '.join(f'{v:g}V' for v in torque.supplies())})")
    supplies = torque.supplies() or (24.0,)  # a declared motor's MOONS shape is the 24V one too
    if decl.supply is not None and decl.supply < supplies[0] - 1e-9:
        return (f"no pull-out curve at {decl.supply:g}V or under for {decl.motor.path} (its curves: "
                f"{', '.join(f'{v:g}V' for v in supplies)}): a supply of {supplies[0]:g}V or more")
    slower = slower or (f"slow it, or {drive.slower}" if drive.slower else "slow it")
    if not torque.curves:
        return (f"{speed_rpm:.0f}rpm ({decl.speed} on the {drive.what}) is past MOONS' pull-out curve (1800rpm, 24V): "
                f"{slower}")
    volts = torque.at_supply(speed_rpm, decl.supply)[1]
    last = _last_speed(torque, volts)
    return (f"{speed_rpm:.0f}rpm ({decl.speed} on the {drive.what}) is past {decl.motor.path}'s pull-out curve "
            f"(read to {last:g}rpm, carried as 1/speed to {dd.ROLL_OFF.value * last:g}rpm): {slower}")


def _supply_fix(torque, decl) -> str:
    """A NEMA 23's short torque at speed: a higher supply, when it has a higher curve (R1) within what its winding
    makes use of (Gecko's 32·√L, `drive_data.GECKO_SUPPLY`, when its inductance is known). Batch 7 (audit I6): a
    supply between its curves reads the lower one, so only a curve's own supply is named; a next curve past the rule
    is not offered (it is credited when given: `_pullout` says so), and why is said."""
    higher = [v for v in torque.supplies() if decl.supply is not None and v > decl.supply + 1e-9]
    if not higher:
        return ""
    useful = dd.useful_supply(torque.inductance)
    if useful is not None and higher[0] > useful + 1e-9:
        return (f"; not a higher supply: its next curve is {higher[0]:g}V, past the about {useful:.0f}V its "
                f"{torque.inductance:g}mH winding makes use of (Gecko's 32·√L)")
    return f", or a higher supply ({higher[0]:g}V: its pull-out holds to higher speeds)"


@dataclass
class _Axis:
    """What every drives rule reads of the axis (R1): the moved parts (`parts`, its drag chains among them) and their
    mass, the centre of the moved parts but its chains (`centre`, `carried` those parts: batch 7, a chain rests on
    its own run, not on the guides), the slide's world direction `v` and its rise `up`, its slope in words, the
    guides' friction (of the carried parts' weight), the weight along it (`rise`, its chains' whole; `rise_lo` with
    none of them: a chain's share of it changes over the stroke), the external force along it, the drive."""

    parts: list
    grams: float
    centre: tuple | None
    v: tuple
    up: float
    slope: str
    fric: float
    f_inputs: list
    caveat: str
    rise: float
    external: float
    x_inputs: list
    drive: _Drive
    carried: list
    rise_lo: float


def _axis(node: Built, decl, reader, axes: Built | None = None) -> _Axis:
    """The axis read at `node` (where its parts are measured); `axes` the node of the assembly that declared the
    check (a `Load`'s (x, y, z) is in its axes: batch 7, audit I2), `node` when None."""
    from aicad.kits.mech.belt import Belt

    slide = decl.slide
    carried = list(slide.moving)
    if isinstance(decl.link, Belt):
        carried.append(decl.link)  # the band, counted whole: clamped to the carriage, all of it moves at its speed
    chains = list(getattr(slide, "chains", ()))  # R1 batch 6: a drag chain whole, at the slide's speed (`CHAIN_WHOLE`)
    parts = carried + chains
    grams, _ = _moving_mass(reader, parts)
    bare, centre = _moving_mass(reader, carried)  # batch 7 (B6 re-review): a chain moves, but rests on its own run
    # gravity is the built root's -z: the axis' placement applied (A1: in the frame of the assembly holding the slide)
    v = placed_direction(frame_of(node, slide), slide.vector)
    up = v[2]
    up = 0.0 if abs(up) < 1e-9 else up  # level within rounding: no weight along it
    fric, f_inputs, caveat = _friction(decl, bare / 1000, carried, math.sqrt(max(1 - up * up, 0.0)), reader)
    rise = abs(up) * grams / 1000 * G_MM / 1000  # N: a slide that lifts carries its weight, its chains' at most
    rise_lo = abs(up) * bare / 1000 * G_MM / 1000  # and at least its own (a chain's share then ~0)
    tilt = math.degrees(math.asin(min(abs(up), 1.0)))
    slope = "vertical" if tilt > 90 - 1e-6 else f"{tilt:.3g}deg from level"
    external, x_inputs = _external(node, decl, v, axes)
    return _Axis(parts, grams, centre, v, up, slope, fric, f_inputs, caveat, rise, external, x_inputs, _drive(decl),
                 carried, rise_lo)


def _external(node: Built, decl, v, axes: Built | None = None) -> tuple[float, list]:
    """R1: the external force's component along the slide (N, its size: it may oppose either way) and its input; a
    plain force counts whole (the conservative reading); a `Load`'s (x, y, z) in the axes of `axes`, the assembly
    that declared the check (batch 7, audit I2: `v` is in the world's)."""
    if decl.force is None:
        return 0.0, []
    if isinstance(decl.force, Quantity):
        return abs(decl.force.value), [Input("force", decl.force, "declared", "drives(..., force=): all of it along "
                                                                             "the slide")]
    from aicad.kernel.loads import user_force

    # final review M5: resolved at the declaring assembly, which holds a sibling's part (a cutter's tip in router.x.z
    # for Y's drives declared at router level), not at the slide's sub-assembly
    f = user_force(axes or node, decl.force, "drives", axes).force
    along = abs(sum(float(a) * b for a, b in zip(f, v)))
    along = 0.0 if along < 1e-9 else along  # square to the slide within rounding: none along it
    return along, [Input("force", Quantity(along, "force"), "declared",
                         f"drives(..., force=Load({decl.force.port})): its component along the slide")]


def measure_drives(node: Built, decl, reader, axes: Built | None = None):
    """`drives` measured (G2b spec §3; R1 §3): by its `rule`, the torque (with a screw's accuracy), or a screw
    drive's speed, thrust or holding; `axes` the declaring assembly's node (a `Load`'s axes), `node` when None."""
    from aicad.kernel.measure import _result

    torque = decl.motor.spec.torque
    axis = _axis(node, decl, reader, axes)
    if decl.counter is not None and decl.counter.value > 0 and not axis.rise:  # batch 5 (B4 re-review minor 1)
        from aicad.checks import short_name

        return _result(node, decl, FAIL, f"drives counter: a counterbalance acts against the weight along the slide, "
                       f"and {short_name(decl.slide.part)}'s slide is level (no weight along it): leave counter= out "
                       f"(a force along it, a spring's or a cut's, is force=)", code="bad-check-args")
    if torque is None and not decl.rule:  # the speed and holding rules read no torque; the thrust names its own
        return _result(node, decl, FAIL, _no_torque(decl))
    if decl.rule == "speed":
        return _speed_rule(node, decl, axis)
    if decl.rule == "thrust":
        return _thrust_rule(node, decl, axis, torque)
    if decl.rule == "holding":
        return _holding_rule(node, decl, axis)
    return _torque_rule(node, decl, axis, torque, reader)


def _no_torque(decl) -> str:
    """A motor with no torque data in aicad.parts, and how to give it."""
    # batch 7 (audit m11): the example its size's (a NEMA 23's 1.26N·m, as nema() names; a NEMA 17 at 40mm's)
    example = {23: "torque=1.26*N*m, inertia=300*g*cm**2", 17: "torque=0.45*N*m, inertia=57*g*cm**2"}.get(
        decl.motor.spec.size, "torque=<its holding torque>*N*m, inertia=<its rotor inertia>*g*cm**2")
    return (f"{decl.motor.path} ({decl.motor.spec.name} {decl.motor.spec.length}) has no torque data in aicad.parts "
            f"(NEMA 17 at 34, 40 and 48mm; NEMA 23 by model, Nema(23, model=\"23HS22-2804S\")): give its datasheet's, "
            f"Nema(..., {example})")


def _torque_rule(node: Built, decl, axis: _Axis, torque, reader):
    from aicad.kernel.measure import _result
    from aicad.kits.mech.belt import Belt
    from aicad.kits.mech.slide import BallScrewPair

    parts, grams, centre, drive = axis.parts, axis.grams, axis.centre, axis.drive
    m_kg = grams / 1000
    r, eta = drive.r, drive.eta
    a = decl.accel.value  # mm/s²
    v = decl.speed.value  # mm/s
    sf = decl.safety if decl.safety is not None else dd.SAFETY.value
    fric, rise, external = axis.fric, axis.rise, axis.external
    counter, c_hi = _counters(decl)
    # batch 4 (T8-I1): the weight less the counterbalance either way: an over-balance the motor pushes down (batch 7:
    # at the stroke's end where it is most off, a drag chain's share of the weight changing over it)
    load = fric + max(_off(axis, counter), _off(axis, c_hi)) + external
    t_load = load * r / eta  # N·mm
    alpha = a / r  # rad/s²
    rotor = torque.rotor.to(g * (10 * mm) ** 2) * 100  # g·mm²
    screw_j, s_inputs = _screw_inertia(decl, reader)  # g·mm² (R1: a screw part's own)
    t_spin = (rotor + screw_j) / 1e9 * 1e3 * alpha  # N·mm: J [kg·m²] · α → N·m → N·mm
    t_acc = m_kg * a / 1000 * r / eta + t_spin
    need = (t_load + t_acc) * sf
    speed_rpm = v / (2 * math.pi * r) * 60
    holding = torque.holding.value * 1000  # N·mm
    fraction, out_input, curve = _pullout(torque, speed_rpm, decl.supply)
    # W3 fix batch 15 (Decision 36): the driver's set current under the winding's scales the torque (`_set_current`)
    winding = getattr(torque, "current", None)
    scale = 1.0 if decl.current is None or not winding else min(1.0, decl.current.value / winding)
    currents = [] if scale >= 1.0 else [
        Input("set current", decl.current, "declared", decl.current_by),
        Input("current scale", scale, "typical", f"{decl.current.value:g}A of the {winding:g}A winding: "
                                                 f"{dd.CURRENT_TORQUE}: "
                                                 f"({dd.CURRENT_TORQUE.note})")]
    lifted = [Input("weight", Quantity(rise, "force"), "derived", f"m·g along the slide ({axis.slope}): drives adds "
                                                                  f"it")] if rise else []
    countered = [Input("counter", decl.counter, "declared", "drives(..., counter=): a counterbalance's lift")] \
        if decl.counter is not None else []
    inputs = [Input("m", grams * g, "measured", ", ".join(p.path for p in parts)
                    + (CHAIN_WHOLE if getattr(decl.slide, "chains", ()) else "")),
              Input("a", decl.accel, "declared"), Input("v", decl.speed, "declared"), *drive.inputs,
              Input("S_f", sf, *(("declared",) if decl.safety is not None else ("datasheet", str(dd.SAFETY.source)))),
              *axis.f_inputs, *lifted, *countered, *axis.x_inputs, *s_inputs,
              _given("holding", torque.holding, "torque"), _given("rotor", torque.rotor, "inertia"),
              Input("speed", speed_rpm * rpm, "derived", f"v / (2π·r) on the {drive.what}"),
              *([Input("supply", decl.supply, "declared", "drives(..., supply=)")] if decl.supply is not None else []),
              *([out_input] if out_input is not None else []), *currents]
    if fraction is None:
        return _result(node, decl, FAIL, _no_curve(torque, speed_rpm, decl, drive, _slower(node, decl, axis, torque)),
                       inputs=inputs)
    avail = holding * fraction * scale
    ratio = (m_kg * 1000 * r * r + screw_j) / rotor  # R1: the load's inertia at the motor, its screw's too
    limit = (dd.INERTIA_CLOSED if decl.closed_loop else dd.INERTIA_OPEN).value
    at = "" if scale >= 1.0 else (
        f" at the {decl.current.value:g}A its driver sets ({scale:.3g} of the "
        f"{torque_text(Quantity(holding * fraction / 1000, 'torque'))} at its {winding:g}A winding: torque in "
        f"proportion to the phase current under the rating, {dd.CURRENT_TORQUE.title}, assumed)")
    head = (f"{torque_text(Quantity(need / 1000, 'torque'))} needed (x{sf:g}) at {speed_rpm:.0f}rpm, "
            f"{torque_text(Quantity(avail / 1000, 'torque'))} available{at}: {_times(avail, need, 1)}")
    unchecked = ("belt dynamics" if isinstance(decl.link, Belt) else
                 "the screw's preload drag and its supports' friction (unpublished)" if screw_j else
                 "the screw's own inertia (about 10 to 15% of the acceleration torque at NEMA 17 scale)")
    # router probe: the weight along a vertical slide is drives' own; friction= given it as well counted it twice
    forces = (f"friction {_n(fric)} and weight {_weight_text(axis)}, the slide {axis.slope}: drives adds the weight "
              f"along it itself, so friction= is the guides' drag alone" if rise else "friction")
    if _balance(axis, counter, c_hi) == "rises":  # batch 5: over the weight past the guides' friction, as holding says
        forces += (f", against a {_counter_text(counter, c_hi)} counterbalance: {_n(c_hi - axis.rise_lo)} over the "
                   f"weight, which the motor pushes down")
    elif c_hi > 0:
        forces += f", less a {_counter_text(counter, c_hi)} counterbalance"
    if external:
        forces += f", and {_n(external)} of external force along it"
    tail = (f"; T_L = F·r/η with F {_n(load)} ({forces}) and η {eta:.2g} (the "
            f"{drive.what}), T_a = m·a·r/η + "
            f"J_rotor·α{' + J_screw·α' if screw_j else ''} (Oriental F-3 to F-5; its F-4 takes no η on the load's "
            f"inertia: dividing by it is conservative); pull-out {fraction:.2f} of holding at {speed_rpm:.0f}rpm "
            f"({curve}){axis.caveat}; unchecked: mid-band resonance and {unchecked}")
    if isinstance(decl.link, BallScrewPair):  # R1: reported, not checked
        sp = decl.link.screw
        tail += (f"; accuracy: up to {sp.play} of play in a rolled nut ({sp.play.source.title}) and ±{sp.lead_error} "
                 f"of lead error per 300mm (C7): firmware compensation removes the play, not the lead error")
    inertia = f"; inertia ratio {ratio:.1f} (limit {limit:g}, Oriental)"
    if need > avail:
        short = _short(node, decl, axis, torque, (load + m_kg * a / 1000, t_spin, rotor, screw_j, sf))
        return _result(node, decl, FAIL, f"{head}: short; {short}{_supply_fix(torque, decl)}{inertia}{tail}",
                       Quantity(need / 1000, "torque"), Quantity(avail / 1000, "torque"), inputs=inputs)
    warns = None
    driver = "" if decl.closed_loop else ", or a closed-loop driver (limit 30)"
    if ratio > limit:
        inertia += (f": over it (large ratios overshoot and undershoot): a longer motor (more rotor), "
                    f"{drive.less}{driver}")
        warns = "inertia-ratio"
    elif ratio > dd.INERTIA_CLOSE.value * limit:
        inertia += (f": close (within 10%: the masses are measured, the rotor's inertia is the catalogue's): a longer "
                    f"motor, {drive.less}{driver}")
        warns = "inertia-ratio"
    belt = ""
    if isinstance(decl.link, Belt):
        from aicad.kernel.belts import solve_belt

        solved = solve_belt(node, decl.link)
        i = next(k for k, w in enumerate(decl.link.wraps) if w.part is decl.pulley)
        teeth = solved.teeth(i)
        rated = decl.link.spec.rated_for(decl.pulley.spec.teeth).value * dd.teeth_factor(teeth)
        pull = m_kg * a / 1000 + load
        stall = holding / r
        belt = (f"; belt pull {_n(pull)} against Gates' rated {_n(rated)} (Table 6, x{dd.teeth_factor(teeth):g} at "
                f"{teeth} teeth): {_times(rated, pull, 0)}; a stalled motor pulls {_n(stall)} (SDP/SI's "
                f"{_n(decl.link.spec.sdp_working.value)} is a conservative note)")
        if pull > rated:
            return _result(node, decl, FAIL, f"{head}{inertia}{belt}: the belt's pull is over its rating: a wider belt "
                           f"or less acceleration{tail}", inputs=inputs)
    rack = _racking(node, decl, reader, axis.carried, centre, m_kg * a / 1000 + load)  # batch 7: no chain in it
    return _result(node, decl, PASS, f"{head}{inertia}{belt}{rack}{tail}", Quantity(need / 1000, "torque"),
                   Quantity(avail / 1000, "torque"), warns=warns, inputs=inputs)


def _short(node: Built, decl, axis: _Axis, torque, terms) -> str:
    """Final review M6: a screw's short torque, its fix in the lead that cures it. `terms`: the force on the nut (N:
    the load and m·a), the rotor's and screw's J·α (N·mm), the rotor's and the screw's J (g·mm²), S_f. The torque is
    F·l/(2πη) + J·α·2π/l: a coarser lead lowers it while J·α is the larger term (its derivative in l), so it is named
    then (for a ball screw, the catalogue's first coarser screw that passes, read as this rule reads the axis), a finer
    lead only when F·l/(2πη) is."""
    from aicad.kits.mech.belt import Belt
    from aicad.kits.mech.slide import BallScrewPair

    drive = axis.drive
    force, t_spin, rotor, screw_j, sf = terms
    if isinstance(decl.link, Belt):
        return drive.short
    if t_spin > force * drive.r / drive.eta:
        why = "(J·α is most of the torque: a coarser lead turns the rotor slower)"
    elif _finer_helps(decl, torque, terms):
        return drive.short
    else:  # batch 8 (review minor): F·l/(2πη) the larger, but past the curve's corner a finer lead loses more
        rpm_ = decl.speed.value * 60 / (2 * math.pi * drive.r)
        why = (f"(past the pull-out curve's corner at {rpm_:.0f}rpm: a finer lead turns the motor faster, where it "
               f"loses more torque than the lead saves)")
    if not isinstance(decl.link, BallScrewPair):
        return f"a longer motor, a coarser lead {why} or less acceleration"
    pair, a = decl.link, decl.accel.value

    def fits(spec) -> str | None:  # the torque rule on `spec`: its lead, η, and its shaft's J (TBI's mass per metre)
        from aicad.parts import screw_data as sd

        r = spec.lead.value / (2 * math.pi)
        eta = sd.efficiencies(spec.lead.value, spec.pitch_d.value)[0]
        j = screw_j * spec.shaft_mass.value / pair.screw.shaft_mass.value * (spec.d.value / pair.screw.d.value) ** 2
        rpm_ = decl.speed.value / (2 * math.pi * r) * 60
        fraction = _pullout(torque, rpm_, decl.supply)[0]
        need = (force * r / eta + (rotor + j) / 1e6 * a / r) * sf
        avail = None if fraction is None else torque.holding.value * 1000 * fraction
        if avail is None or avail < need:
            return None
        return (f"{torque_text(Quantity(need / 1000, 'torque'))} needed at {rpm_:.0f}rpm, "
                f"{torque_text(Quantity(avail / 1000, 'torque'))} available: {_times(avail, need, 1)}")

    coarser = _others(node, decl, axis, coarser=True, fits=fits)
    return f"a longer motor, less acceleration or a coarser lead {why}" + (f": {coarser}" if coarser else "")


def _finer_helps(decl, torque, terms) -> bool:
    """Batch 8 (final review minor, after M6): whether a lead 10% finer raises the torque margin (available over
    needed) of a screw axis whose F·l/(2πη) outweighs J·α. Below the pull-out curve's corner it does (the needed
    torque falls with the lead); past it, the finer lead's higher speed reads less torque than the lead saves (on the
    1/speed tail always). `terms` as `_short`'s; η from the lead, as `_drive` reads it."""
    from aicad.kits.mech.slide import BallScrewPair
    from aicad.parts import screw_data as sd

    force, _, rotor, screw_j, sf = terms
    pair, a = decl.link, decl.accel.value

    def margin(lead: float) -> float:
        if isinstance(pair, BallScrewPair):
            eta = sd.efficiencies(lead, pair.screw.pitch_d.value)[0]
        else:
            thread = pair.screw.thread
            eta = dd.screw_efficiency(lead, thread.pitch_d.value, thread.flank_angle.value, dd.MU_NUT.value)[0]
        r = lead / (2 * math.pi)
        fraction = _pullout(torque, decl.speed.value / (2 * math.pi * r) * 60, decl.supply)[0]
        if fraction is None or eta <= 0:
            return 0.0
        return torque.holding.value * 1000 * fraction / ((force * r / eta + (rotor + screw_j) / 1e6 * a / r) * sf)

    lead = pair.lead.value
    return margin(lead * 0.9) > margin(lead)


def _screw_inertia(decl, reader) -> tuple[float, list]:
    """R1: a screw part's own inertia about its axis (g·mm²), m·d²/8 from its measured mass and its outside, and its
    input; 0 with no screw part (a belt, a screw given as a spec)."""
    from aicad.kits.mech.slide import LeadScrewPair

    if not isinstance(decl.link, LeadScrewPair) or decl.link.screw_part is None:
        return 0.0, []
    part = decl.link.screw_part
    grams = reader(part)
    d = decl.link.screw.d.value
    j = grams * d * d / 8
    return j, [Input("J_screw", Quantity(j / 100, "inertia"), "derived", f"{part.path}: m·d²/8, its "
                                                                         f"{record_text(Quantity(grams, 'mass'))}")]


def _along(node: Built, port, v) -> float:
    """Where `port` is along the unit direction `v` (mm, world)."""
    return sum(a * b for a, b in zip(port_frame(node, port).origin, v))


_LINE_TOL = math.cos(math.radians(1.0))  # a screw within 1deg of its slide runs along it


def _line_text(d) -> str:
    """A line's direction in words: "x", "y", "z" along an axis (either way), else its components."""
    for name, k in (("x", 0), ("y", 1), ("z", 2)):
        if abs(d[k]) > 1 - 1e-6:
            return name
    return "(" + ", ".join(f"{c:.2g}" for c in d) + ")"


def _turn_to(part, label: str | None) -> str:
    """The placement that turns a support unit's bore (a flange unit's own +z, a block unit's +y) along the slide's
    `label` ("+x", ...) in its assembly's axes, as a call; "" when none is simple to say."""
    spec = getattr(part, "spec", None)
    call = getattr(spec, "part", None) or f"{type(part).__name__}(...)"
    if label is None:
        return ""
    if getattr(spec, "shape", "") == "flange":
        return f", {call}.at(..., axis=\"{label}\")"
    turns = {"+x": "-90", "-x": "90", "+y": "0", "-y": "180"}
    return f", {call}.at(..., turn={turns[label]}*deg)" if label in turns else ""


def _line(node: Built, decl, axis: _Axis) -> tuple[tuple, str | None]:
    """Batch 7 (audit I7): the screw's line `(u, fault)`: its direction (unit, the slide's sense), read from the screw
    part's bottom and tip ports and its supports' bores (each `axis` port's n), every one of which runs along the slide
    (within 1deg), else `fault`, the refusal naming the unit to turn (span and reach are measured along `u`)."""
    from aicad.kits.mech.slide import AXES

    pair, v = decl.link, axis.v
    lines = []
    if pair.screw_part is not None:
        screw = pair.screw_part
        a = port_frame(node, screw.ports["bottom"]).origin
        b = port_frame(node, screw.ports[_tip_port(screw)]).origin
        d = tuple(y - x for x, y in zip(a, b))
        size = math.sqrt(sum(c * c for c in d))
        if size > 1e-9:
            lines.append((screw, tuple(c / size for c in d)))
    lines += [(p, tuple(port_frame(node, p.ports["axis"]).n)) for p in pair.supports]
    label = next((k for k, w in AXES.items() if w == tuple(decl.slide.vector)), None)
    for part, d in lines:
        if abs(sum(x * y for x, y in zip(d, v))) >= _LINE_TOL:
            continue
        unit = next((p for p, w in lines if p in pair.supports and abs(sum(x * y for x, y in zip(w, v))) < _LINE_TOL),
                    None)
        what = (f"{part.path} runs along {_line_text(d)}, its slide along {_line_text(v)}" if part is not unit else
                f"{part.path}'s bore runs along {_line_text(d)}, its slide along {_line_text(v)}")
        if unit is None:
            return v, f"{what}: place the screw along the slide (its supports' bores are)"
        own = "+z" if getattr(unit.spec, "shape", "") == "flange" else "+y"
        held = f": {unit.path} ({_an(unit.spec.name)}, its bore along its own {own}) holds it" if part is not unit \
            else f" ({_an(unit.spec.name)}, its bore along its own {own})"
        return v, f"{what}{held}: place it with its bore along the slide{_turn_to(unit, label)}"
    u = lines[0][1] if lines else v
    sign = 1.0 if sum(x * y for x, y in zip(u, v)) >= 0 else -1.0
    return tuple(sign * c for c in u), None


def _an(name: str) -> str:
    from aicad.kits.mech.slide import _an as article

    return article(name)


def _span(node: Built, decl, axis: _Axis, u=None):
    """R1: a screw drive's supports read: `(fixity, span, fixed support or None, root)`, the span between the two
    supports' bearings (or a single support to the screw's far end, None with no screw part to read it from), along
    the screw (`u`, batch 7; the slide's direction when None); None when the pair names no supports. Batch 7 (audit
    I4): a ball screw with no fixed unit is held by nothing along it ("free"), whatever floats it; a lead screw's
    supported ends (pillow blocks with collars) stay supported-supported."""
    from aicad.kits.mech.slide import BallScrewPair, support_kind
    from aicad.parts import screw_data as sd

    pair = decl.link
    supports = pair.supports
    if not supports:
        return None
    v = axis.v if u is None else u
    at = {id(p): _along(node, p.ports["axis"], v) for p in supports}
    kinds = [support_kind(p) for p in supports]
    fixity = sd.fixity(tuple(kinds))
    if isinstance(pair, BallScrewPair) and "fixed" not in kinds:
        fixity = "free"
    fixed = next((p for p, k in zip(supports, kinds) if k == "fixed"), None)
    root = pair.screw.root.value if isinstance(pair, BallScrewPair) else pair.screw.thread.minor_d.value
    if len(supports) == 2:
        span = abs(at[id(supports[0])] - at[id(supports[1])])
    elif pair.screw_part is None:
        span = None
    else:
        screw = pair.screw_part
        ends = [_along(node, screw.ports[name], v) for name in ("bottom", _tip_port(screw))]
        span = max(abs(e - at[id(supports[0])]) for e in ends)
    return fixity, span, fixed, root


def _tip_port(part) -> str:
    return "motor_tip" if "motor_tip" in part.ports else "top"


def _others(node: Built, decl, axis: _Axis, *, coarser: bool, read=None, fits=None) -> str:
    """Batch 7 (audit I5): the first catalogue ball screw that runs this axis' speed, coarser in lead (`coarser`) or
    larger at its root: within its own DN limit, its critical speed over this span and fixity, and the speed its
    motor's pull-out is read to; in words, with its units; "" for none (or a lead screw). `fits` (final review M6):
    the torque rule on a spec, its figures in words, None when short there."""
    from aicad.kits.mech.slide import BallScrewPair
    from aicad.parts import screw_data as sd

    pair = decl.link
    if not isinstance(pair, BallScrewPair):
        return ""
    if read is None:
        u, fault = _line(node, decl, axis)
        read = None if fault else _span(node, decl, axis, u)
    top = _read_to(decl.motor.spec.torque, decl.supply)
    for spec in sd.BALL_SCREWS.values():
        if spec.name == pair.screw.name or not (spec.lead.value > pair.lead.value + 1e-9 if coarser else
                                                 spec.root.value > pair.screw.root.value + 1e-9):
            continue
        n = decl.speed.value * 60 / spec.lead.value
        dn = sd.dn_speed(spec.pitch_d.value)
        crit = (sd.critical_speed(spec.root.value, read[1], read[0]) if read is not None and read[1]
                and read[0] != "free" else None)
        if n > dn or n > top or (crit is not None and n > crit):
            continue
        torque = "" if fits is None else fits(spec)
        if torque is None:
            continue
        return (f"{_an(spec.name)} ({n:.0f}rpm at {decl.speed}, under its DN limit {dn:.0f}rpm"
                f"{' and its critical speed' if crit is not None else ''}{'; ' + torque if torque else ''}; its units "
                f"{_an(spec.fixed)} and {_an(spec.floating)})")
    return ""


def _critical_fixes(pair, fixity: str, root: float, span: float, n: float) -> str:
    """Batch 7 (audit I5): what brings a screw's critical speed over `n` (rpm), from the axis: the span that does
    (THK eq. 7 solved for L), a floating end on a fixed-free screw, a fixed unit at each end for a lead screw not
    already so (a ball screw has one fixed end: its journals), as words joined by commas."""
    from aicad.kits.mech.slide import BallScrewPair
    from aicad.parts import screw_data as sd

    longest = math.floor(math.sqrt(sd.SPEED_FACTOR[fixity].value * root * 1e7 / n))
    fixes = [f"its free end within {longest}mm of its support" if fixity == "fixed-free" else
             f"supports under {longest}mm apart"]
    ball = isinstance(pair, BallScrewPair)
    if fixity == "fixed-free":
        unit = pair.screw.floating if ball else None
        fixes.append(f"a floating unit at its far end (EndSupport(\"{unit}\"): fixed-supported)" if unit else
                     f"a screw machined for a floating unit at its far end (BallScrew(\"{pair.screw.name}\", ..., "
                     f"floating=\"BF10\"))" if ball else "a support at its far end")
    if not ball and fixity != "fixed-fixed":
        fixes.append("a fixed unit at each end (fixed-fixed)")
    return ", ".join(fixes)


def _speed_rule(node: Built, decl, axis: _Axis):
    """R1: the screw's speed against its critical speed (THK eq. 7 with the supports' end fixity, over the span
    between them) and, rolled ball screws, the DN limit (TBI C16); each fails, naming it and (batch 7, audit I5) the
    fixes the axis takes: the speed that passes, the span, a catalogue screw that runs it."""
    from aicad.checks import short_name
    from aicad.kernel.measure import _result
    from aicad.kits.mech.slide import BallScrewPair
    from aicad.parts import screw_data as sd

    pair = decl.link
    lead = pair.lead.value
    n = decl.speed.value * 60 / lead
    ball = isinstance(pair, BallScrewPair)
    inputs = [Input("speed", n * rpm, "derived", f"v·60/lead: {decl.speed} on a {lead:g}mm lead")]
    u, fault = _line(node, decl, axis)
    if fault:  # batch 7 (audit I7): a screw square to its slide divided by a zero span
        return _result(node, decl, FAIL, fault, code="bad-check-args", inputs=inputs)
    read = _span(node, decl, axis, u)
    if read is None:
        if ball:
            return _result(node, decl, FAIL, f"{pair.screw.name}'s supports are not given, so its critical speed and "
                           f"buckling cannot be read: mech.BallScrewPair(self.screw, self.nut, supports=(self.bk, "
                           f"self.bf), coupler=self.coupler)", inputs=inputs)
        return _result(node, decl, PASS, f"{n:.0f}rpm; its critical speed unchecked: no supports given "
                       f"(mech.LeadScrewPair(..., supports=(...)) reads it)", inputs=inputs)
    fixity, span, _, root = read
    if fixity == "free":
        held = ", ".join(f"{p.path} {_kind(p)}" for p in pair.supports)
        if not ball:  # T8 M2: a lead screw's motor bearings usually hold its other end, as with no supports given
            return _result(node, decl, PASS, f"{n:.0f}rpm; its critical speed unchecked: {held} alone, no fixed end "
                           f"(a lead screw's motor bearings usually hold its other end: aicad does not read them); a "
                           f"fixed unit with it reads it (a BK or FK EndSupport, a child part self.bk): "
                           f"supports=(self.bk, self.{short_name(pair.supports[-1])})",
                           inputs=inputs)
        fixed = pair.screw.fixed or "BK10"
        both = "and give both" if len(pair.supports) == 1 else "in place of one"
        return _result(node, decl, FAIL, f"{pair.screw.name} has no fixed end: {held}, so nothing holds it along its "
                       f"axis and THK gives no critical speed or buckling for it: hold one end in a fixed unit, a "
                       f"child part (self.bk = EndSupport(\"{fixed}\"), the {pair.screw.name}'s fixed end), {both}: "
                       f"supports=(self.bk, self.{short_name(pair.supports[-1])})", inputs=inputs)
    if span is None:
        return _result(node, decl, FAIL, f"{pair.screw.name} on one support: give the screw's part, "
                       f"mech.{type(pair).__name__}(self.screw, ...), so its free end is read", inputs=inputs)
    if span < 1e-6:
        return _result(node, decl, FAIL, f"{pair.screw.name}'s supports {', '.join(p.path for p in pair.supports)} "
                       f"sit at one place along it: one at each end of the screw", code="bad-check-args",
                       inputs=inputs)
    crit = sd.critical_speed(root, span, fixity)
    inputs += [Input("root", root * mm, *(("datasheet" if pair.screw.root.source.kind != "typical" else "typical",
                                           str(pair.screw.root.source)) if ball else
                                          ("derived", f"{pair.screw.name}'s minor diameter, from its thread's form"))),
               Input("span", span * mm, "measured", "between its supports' bearings along the screw" if
                     len(pair.supports) == 2 else "from its support to its far end"),
               Input("fixity", fixity, "measured", ", ".join(f"{p.path} {_kind(p)}" for p in pair.supports)),
               Input("critical", crit * rpm, "derived", str(sd.THK_SPEED))]
    larger = _others(node, decl, axis, coarser=False, read=read) if ball and n > crit else ""
    # batch 7 review: each limit's fix is worked out only for the limit exceeded (n > 0 there: a standing speed passes)
    limits = [(crit, f"its critical speed {crit:.0f}rpm (THK eq. 7, x0.8 included, {fixity} over {_mm(span)})",
               lambda: _critical_fixes(pair, fixity, root, span, n) +
               (f", or a larger screw: {larger}" if larger else "" if ball else ", or a larger screw"))]
    if ball:
        dn = sd.dn_speed(pair.screw.pitch_d.value)
        inputs.append(Input("DN", dn * rpm, "derived", f"{sd.DN_ROLLED.value:g} / Dm {pair.screw.pitch_d} "
                                                      f"({sd.DN_ROLLED.source})"))
        coarser = _others(node, decl, axis, coarser=True, read=read) if n > dn else ""
        limits.append((dn, f"the DN limit {dn:.0f}rpm (TBI C16, rolled: Dm·n ≤ {sd.DN_ROLLED.value:,.0f})",
                       lambda: f"a coarser lead: {coarser}" if coarser else ""))
    slender = span / pair.screw.d.value
    note = (f"; L/d {slender:.0f}, over TBI's {sd.SLENDER.value:g}: consult the maker" if slender > sd.SLENDER.value
            else "")
    over = [(lim, words, fix) for lim, words, fix in limits if n > lim]
    lowest = min(lim for lim, _, _ in limits)
    if over:
        lim, words, fix = min(over, key=lambda o: o[0])
        fix = fix()
        slow = f"slow it to {_speed_text(lowest * lead / 60)}"
        return _result(node, decl, FAIL, f"{n:.0f}rpm ({decl.speed} on a {lead:g}mm lead) is past {words}: {slow}"
                       f"{', or ' + fix if fix else ''}{note}", n * rpm, lim * rpm, inputs=inputs)
    return _result(node, decl, PASS, f"{n:.0f}rpm: " + ", ".join(w for _, w, _ in limits) +
                   f": {_times(lowest, n, 1)}{note}", n * rpm, lowest * rpm, inputs=inputs)


def _kind(part) -> str:
    from aicad.kits.mech.slide import support_kind

    return support_kind(part)


def _nut_reach(node: Built, decl, axis: _Axis, from_at: float, u=None) -> float:
    """The farthest the nut gets from `from_at` (a support's place along the screw, `u`; the slide's direction when
    None) over the slide's range: the moving part carrying the pair's nut (else the slide's part), at both ends of the
    range."""
    from aicad.kernel.measure import _unit_of

    slide = decl.slide
    v = axis.v if u is None else u
    spec = decl.link.nut
    nut = next((p for p in slide.moving if spec is not None and getattr(p, "spec", None) is spec), slide.part)
    here = sum(a * c for a, c in zip(_unit_of(node, nut, decl).to_world((0.0, 0.0, 0.0)), v))
    along = sum(a * b for a, b in zip(axis.v, v))  # the slide's travel along the screw (1, or -1 if opposed)
    return max(abs(here + (p - slide.at) * along - from_at) for p in (slide.lo, slide.hi))


def _stronger_coupler(spec, held: float) -> str:
    """A catalogue coupler for the same two shafts rated over `held` (N·m), its call (one of its own kind first, the
    lowest rated); else a current limit alone."""
    from aicad.parts.data import COUPLERS

    found = sorted((c for c in COUPLERS if c.torque is not None and c.torque.value > held and
                    abs(c.d1.value - spec.d1.value) < 1e-9 and abs(c.d2.value - spec.d2.value) < 1e-9),
                   key=lambda c: (c.style != spec.style, c.torque.value))  # T8 M5: its own kind first
    return (f"a coupler rated over it ({found[0].part}: {torque_text(found[0].torque)}) or a driver current limit"
            if found else "a driver current limit under the coupler's rating, or a coupler of your own rated over it")


def _stall_fix(pair, held: float) -> str:
    """Batch 7 (audit I3): what keeps a stalled motor's thrust off its fixed unit: a driver current limit, a smaller
    motor, or (a ball screw) the first larger catalogue screw whose own fixed unit takes the thrust through its lead
    (a unit fits only the screw machined for it); a lead screw's fixed unit is not matched to a journal."""
    from aicad.kits.mech.slide import BallScrewPair
    from aicad.parts import screw_data as sd

    fix = "a driver current limit (allow(\"stall-thrust\", reason=...)), a smaller motor"
    if not isinstance(pair, BallScrewPair):
        return f"{fix}, or a fixed unit rated over it"
    for spec in sd.BALL_SCREWS.values():
        unit = sd.END_SUPPORTS.get(spec.fixed)
        if spec.d.value <= pair.screw.d.value + 1e-9 or unit is None or unit.axial is None:
            continue
        thrust = sd.stall_thrust(held, spec.lead.value, sd.efficiencies(spec.lead.value, spec.pitch_d.value)[0])
        if thrust <= unit.axial.value:
            return (f"{fix}, or a larger screw and its unit: {_an(spec.name)} on {_an(spec.fixed)} ({_n(thrust)} at "
                    f"stall against its {_n(unit.axial.value)})")
    return fix


def _thrust_rule(node: Built, decl, axis: _Axis, torque):
    """R1: the peak thrust against buckling (THK eq. 5, from the fixed support to the farthest nut position) and the
    root's yield (eq. 6): over either fails; the thrust a stalled motor pushes (2π·T·η1/l) against the fixed support's
    permissible axial load, and its holding torque against the coupler's rating: over either warns `stall-thrust`."""
    from aicad.kernel.measure import _result
    from aicad.kits.mech.slide import BallScrewPair
    from aicad.parts import screw_data as sd

    pair = decl.link
    lead = pair.lead.value
    m_kg = axis.grams / 1000
    counter, c_hi = _counters(decl)
    peak = m_kg * decl.accel.value / 1000 + axis.fric + max(_off(axis, counter), _off(axis, c_hi)) + axis.external
    inputs = [Input("peak", Quantity(peak, "force"), "derived", "m·a + friction + weight along it" +
                    (" less the counterbalance (either way)" if counter else "") + " + external force")]
    u, fault = _line(node, decl, axis)
    if fault:  # batch 7 (audit I7): buckling read along the slide, not the screw
        return _result(node, decl, FAIL, fault, code="bad-check-args", inputs=inputs)
    read = _span(node, decl, axis, u)
    words = []
    if read is None or read[1] is None or read[0] == "free":
        buckle_text = ("buckling unchecked: no supports given" if read is None else
                       "buckling unchecked: no fixed end (the speed rule names it)" if read[0] == "free" else
                       "buckling unchecked: the screw's free end not read (the speed rule names it)")
    else:
        fixity, _, fixed, root = read
        # from the fixed support (THK); with none (two supported ends), the farther support's: conservative
        length, anchor = max((_nut_reach(node, decl, axis, _along(node, p.ports["axis"], u), u), i)
                             for i, p in enumerate(pair.supports) if fixed is None or p is fixed)
        anchor = pair.supports[anchor]
        p_buckle = sd.buckling(root, length, fixity)
        p_yield = sd.screw_yield(root)
        cap = min(p_buckle, p_yield)
        inputs += [Input("buckling length", length * mm, "measured", f"{anchor.path} to the farthest nut position"),
                   Input("buckling", Quantity(p_buckle, "force"), "derived", str(sd.THK_BUCKLING)),
                   Input("yield", Quantity(p_yield, "force"), "derived", "THK eq. 6: 116·dr²")]
        buckle_text = (f"peak thrust {_n(peak)} against buckling {_n(p_buckle)} ({fixity}, {_mm(length)} from "
                       f"{anchor.path} to the farthest nut position: THK eq. 5, x0.5 included) and the root's "
                       f"yield {_n(p_yield)}: {_times(cap, peak, 0)}")
        if peak > cap:  # batch 7 review: past the root's yield no stroke helps (eq. 6 has no length)
            what = ("the root yields (THK eq. 6: no stroke holds it)" if peak > p_yield else "the screw buckles")
            return _result(node, decl, FAIL, f"{buckle_text}: {what}: "
                           f"{_buckling_fixes(pair, fixity, root, peak, anchor.path, length)}",
                           Quantity(peak, "force"), Quantity(cap, "force"), inputs=inputs)
    if torque is None:  # T8 M1: buckling read, then the crash case cannot be: it fails, as the torque does
        return _result(node, decl, FAIL, f"{buckle_text}; the stall thrust (2π·T·η1/l) cannot be read without a "
                       f"holding torque: {_no_torque(decl)}", Quantity(peak, "force"), inputs=inputs)
    eta1 = sd.efficiencies(lead, pair.screw.pitch_d.value)[0] if isinstance(pair, BallScrewPair) else axis.drive.eta
    held = torque.holding.value
    stall = sd.stall_thrust(held, lead, eta1)
    inputs.append(Input("stall thrust", Quantity(stall, "force"), "derived",
                        f"2π·T·η1/l: a stalled {decl.motor.path}'s {torque.holding} through the {lead:g}mm lead"))
    fixed = read[2] if read is not None else None
    axial = getattr(fixed.spec, "axial", None) if fixed is not None else None
    if axial is not None:
        rated = axial.value
        crash = (f"a stalled motor's {torque_text(torque.holding)} pushes {_n(stall)} into {fixed.path}, "
                 f"{fixed.spec.name} rated {_n(rated)} axial ({axial.source.title})")
        if stall > rated:
            words.append(crash + f": a crash at stall overloads it: {_stall_fix(pair, held)}")
        else:
            crash += f": {_times(rated, stall, 1)}"
    elif not pair.supports:
        crash = f"a stalled motor pushes {_n(stall)}; its support's axial rating unchecked: no supports given"
    else:
        crash = (f"a stalled motor pushes {_n(stall)}; no fixed support with an axial rating takes it (a BF, an FF or "
                 f"a pillow block is a supported end: a BK or FK unit is rated axially)")
    coupler = pair.coupler
    if coupler is not None and coupler.spec.torque is not None:
        c_rated = coupler.spec.torque.value
        c_text = (f"its {torque_text(torque.holding)} against {coupler.path}'s rated {torque_text(coupler.spec.torque)}"
                  f" ({coupler.spec.torque.source.title})")
        if held > c_rated:
            words.append(c_text + f": the coupler slips or breaks first: {_stronger_coupler(coupler.spec, held)}")
        else:
            c_text += f": {_times(c_rated, held, 1)}"
    else:
        c_text = "the coupler's rating unchecked (coupler= not given, or it has no rating)"
    if words:
        return _result(node, decl, PASS, f"{buckle_text}; " + "; ".join(words), Quantity(stall, "force"),
                       warns="stall-thrust", inputs=inputs)
    return _result(node, decl, PASS, f"{buckle_text}; {crash}; {c_text}", Quantity(peak, "force"), inputs=inputs)


def _buckling_fixes(pair, fixity: str, root: float, peak: float, anchor: str, length: float) -> str:
    """Batch 7 (audit I5): what keeps a screw from buckling under `peak` (N): the nut's reach from `anchor` (the
    support buckling is read from) that does (THK eq. 5 solved for L), a fixed unit at each end for a lead screw not
    already so (a ball screw has one fixed end: its journals), a larger screw (a ball screw: the first catalogue one
    whose yield and buckling over this `length` clear it). Batch 7 review: past the root's yield (eq. 6) a shorter
    stroke or another fixity holds nothing: a larger screw alone."""
    from aicad.kits.mech.slide import BallScrewPair
    from aicad.parts import screw_data as sd

    ball = isinstance(pair, BallScrewPair)
    larger = "a larger screw"
    if ball:
        for spec in sd.BALL_SCREWS.values():
            dr = spec.root.value
            yields, buckles = sd.screw_yield(dr), sd.buckling(dr, length, fixity)
            if dr > root + 1e-9 and min(yields, buckles) >= peak:
                larger += (f": {_an(spec.name)} (yield {_n(yields)}, buckling {_n(buckles)} over {_mm(length)}; its "
                           f"units {_an(spec.fixed)} and {_an(spec.floating)})")
                break
        else:
            larger = ("a screw larger than the catalogue's (BallScrew(spec=BallScrewSpec(...)) with its maker's "
                      "root), or a lower peak (drives(..., accel=) or force=)")
    if peak > sd.screw_yield(root):
        return larger
    longest = math.floor(math.sqrt(sd.BUCKLING_FACTOR[fixity].value * root ** 4 * 1e4 / peak))
    fixes = [f"a shorter stroke (the nut within {longest}mm of {anchor})"]
    if not ball and fixity != "fixed-fixed":
        fixes.append("a fixed unit at each end (fixed-fixed)")
    fixes.append(larger)
    return ", ".join(fixes[:-1]) + f" or {fixes[-1]}"


def _off(axis: _Axis, counter: float) -> float:
    """Batch 7 (B6 re-review): the most the weight along the slide and a counterbalance's lift (`counter`) differ by
    over the stroke, a drag chain's share of the weight changing from none (`rise_lo`) to all of it (`rise`)."""
    return max(abs(axis.rise - counter), abs(axis.rise_lo - counter))


def _weight_text(axis: _Axis) -> str:
    """The weight along the slide in words: one figure, or (a drag chain's share changing) its range."""
    lo, hi = _n(axis.rise_lo), _n(axis.rise)
    return hi if lo == hi else f"{lo} to {hi}"


def _counters(decl) -> tuple[float, float]:
    """`(least, most)` lift of `drives(counter=)` along the slide (N; 0 without one): one lift twice, or a gas
    spring's two ends over the stroke (fab gaps 2026-11-07)."""
    lo = decl.counter.value if decl.counter is not None else 0.0
    hi = getattr(decl, "counter_hi", None)
    return lo, (hi.value if hi is not None else lo)


def _counter_text(lo: float, hi: float) -> str:
    return _n(lo) if _n(lo) == _n(hi) else f"{_n(lo)} to {_n(hi)}"


def _balance(axis: _Axis, counter: float, counter_hi: float | None = None) -> str:
    """R1 batch 5 (the controller's band, overriding batch 4's equality to three figures): how the weight along an
    off-level slide and a counterbalance's lift (`counter`, N; 0 without one) leave it unpowered: "held" when they
    differ by no more than the guides' friction (drives' own: μ·m·g·cosθ and the seals' drag, or friction=), else
    "falls" (under the weight) or "rises" (over it). No credit for the nut's drag or the motor's detent. Batch 7: over
    the stroke, its drag chains' share of the weight changing (`rise_lo` to `rise`): held only when held at both ends,
    else the end it is most off at."""
    hi = counter if counter_hi is None else counter_hi  # a gas spring: its least lift against the weight, its most
    under, over = axis.rise - counter, hi - axis.rise_lo
    if under <= axis.fric and over <= axis.fric:
        return "held"
    return "falls" if under > axis.fric and under >= over else "rises"


def _inward(lo: float, hi: float) -> tuple[str, str] | None:
    """A counterbalance band's ends as a message prints them (`_n`'s three figures), rounded inward (final review
    carry-over 5: 12.48N printed 12.5N, and a counterbalance at the printed figure fell): a counterbalance at either
    is in the band. None when no three-figure value lies in it."""
    def end(newtons: float, up: bool) -> float:
        if newtons <= 0:
            return 0.0
        q = 10.0 ** (math.floor(math.log10(newtons)) - 2)
        return (math.ceil if up else math.floor)(round(newtons / q, 9)) * q

    a, b = end(lo, True), end(hi, False)
    return (_n(a), _n(b)) if a <= b + 1e-12 else None


def _holding_rule(node: Built, decl, axis: _Axis):
    """R1: an axis off level held when unpowered: by a self-locking lead screw (its lead angle under its friction
    angle), the guides' friction (batch 5: the weight along it less any counterbalance, `counter=`, either way, within
    the friction drives reads for the guides, `_balance`), or a brake of at least twice the torque the net force
    back-drives the screw with (the research's rule; no credit for the nut's drag or the motor's detent); else it
    warns `backdrives`: it falls, or (batch 4, T8-I1) a counterbalance over the weight lifts it. Each names the
    imbalance, the band of counterbalances the guides' friction holds, and the fix. Batch 7 (B6 re-review): a drag
    chain's share of the weight changes over the stroke: the band holds at both ends, the counterbalance named is its
    middle, and the message says the range."""
    from aicad.checks import short_name
    from aicad.kernel.measure import _result
    from aicad.kits.mech.slide import BallScrewPair
    from aicad.parts import screw_data as sd

    pair = decl.link
    name = short_name(decl.slide.part)
    if not axis.rise:
        return _result(node, decl, PASS, f"{name}'s slide is level: its weight does not back-drive the screw")
    counter, c_hi = _counters(decl)
    c_text = _counter_text(counter, c_hi)
    weight, light, fric = axis.rise, axis.rise_lo, axis.fric
    ranged = _n(light) != _n(weight)
    lo, hi = max(weight - fric, 0.0), light + fric
    w_text = _weight_text(axis)
    inputs = [Input("weight", Quantity(weight, "force"), "derived", f"m·g along the slide ({axis.slope})" +
                    (f", its drag chains whole; {_n(light)} with none of them" if ranged else "")),
              *axis.f_inputs, Input("guides", Quantity(fric, "force"), "derived", "the guides' friction, drives' own "
                                    "(μ·m·g·cosθ and the seals' drag, or friction=)")]
    if decl.counter is not None:
        inputs.append(Input("counter", decl.counter, "declared", "drives(..., counter=)" + (
            ": its least over the stroke" if c_hi != counter else "")))
    if c_hi != counter:
        inputs.append(Input("counter most", Quantity(c_hi, "force"), "declared", "drives(..., counter=(least, "
                                                                               "most)): its most over the stroke"))
    lead = pair.lead.value
    if isinstance(pair, BallScrewPair):
        _, eta2, theta = sd.efficiencies(lead, pair.screw.pitch_d.value)
        how = f"η2 {eta2:.2f} (Hiwin M5, θ {theta:.3g}deg, μ {sd.MU_ROLLED.value:g})"
    else:
        thread = pair.screw.thread
        lam = math.atan(lead / (math.pi * thread.pitch_d.value))
        phi = math.atan(dd.MU_NUT.value / math.cos(math.radians(thread.flank_angle.value)))
        if lam <= phi:
            return _result(node, decl, PASS, f"held when unpowered: {pair.screw.name} self-locks, its lead angle "
                           f"{math.degrees(lam):.2g}deg under its friction angle {math.degrees(phi):.2g}deg (μ "
                           f"{dd.MU_NUT.value:g}, {dd.MU_NUT.source.title}; Shigley)", inputs=inputs)
        eta2 = math.tan(lam - phi) / math.tan(lam)
        how = f"η2 {eta2:.2f} (its lead angle {math.degrees(lam):.2g}deg over its friction angle)"
    stroke = " over the stroke, as its drag chain's share changes" if ranged else ""
    state = _balance(axis, counter, c_hi)
    ends = _inward(lo, hi)
    if state == "held":
        band = (f"only one within {_n(fric)} of it holds it" if ends is None or ends[0] == ends[1] else
                f"one from {ends[0]} to {ends[1]} holds it{stroke}")
        held = (f"the counterbalance's {c_text} is within the guides' {_n(fric)} friction of {name}'s "
                f"{w_text} weight along the slide ({band})" if counter else
                f"the guides' {_n(fric)} friction holds {name}'s {w_text} weight along the slide")
        return _result(node, decl, PASS, f"held when unpowered: {held}{axis.caveat}", inputs=inputs)
    rises = state == "rises"  # T8-I1: an over-balance lifts it, back-driving the screw the other way
    net = c_hi - light if rises else weight - counter
    t_bd = sd.backdrive_torque(net, lead, eta2)
    inputs.append(Input("back-drive", Quantity(t_bd, "torque"), "derived", f"F·l·η2/(2π) ({sd.HIWIN_EFF.title} "
                                                                          f"M20)"))
    along = (f"{_n(net)} up along it: the counterbalance's {_n(c_hi)} over its {w_text} weight" if rises else
             f"{_n(net)} along it")
    brake = decl.motor.spec.brake
    if brake is not None:
        inputs.append(_given("brake", brake, "brake"))
        if brake.value >= 2 * t_bd:
            return _result(node, decl, PASS, f"held when unpowered by {decl.motor.path}'s brake: "
                           f"{torque_text(brake)} against twice the {torque_text(Quantity(t_bd, 'torque'))} that "
                           f"back-drives the screw ({along}, {how})", Quantity(t_bd, "torque"), inputs=inputs)
    short = (f"; its brake's {torque_text(brake)} is under twice that" if brake is not None else "")
    # batch 6 (B5-I2): a counterbalance is named only when the band is no finer than the weight's third figure, as
    # the message prints it (half a unit in it), and then to figures that land in the band; else none can be set to
    # hold it (with no friction, the band is the weight alone), and the fix is a brake or the guides' real drag.
    # Batch 7: the band holds over the stroke (from the heaviest's low to the lightest's high), named at its middle
    mid = (lo + hi) / 2 if ranged else weight
    named = (hi >= lo and mid > 0 and (hi - lo) / 2 >= 5 * 10 ** (math.floor(math.log10(mid)) - 3)) if ranged else \
        fric >= 5 * 10 ** (math.floor(math.log10(weight)) - 3)
    counter_at = next((t for t in (number_text(float(f"{mid:.{d}g}")) for d in range(3, 16))
                       if (lo <= float(t) <= hi if ranged else abs(float(t) - weight) <= fric)), None) \
        if named else None
    balance = ((f"a counterbalance of {counter_at}N, the middle of the {w_text} weight along the slide{stroke} "
                f"(drives(..., counter={counter_at}*N))" if ranged else
                f"a counterbalance of its {_n(weight)} weight along the slide (drives(..., counter={counter_at}*N))")
               if counter_at is not None else "")
    if balance and ends is not None:
        band = (f"; the guides' {_n(fric)} friction holds it with a counterbalance from {ends[0]} to {ends[1]}"
                f"{axis.caveat}")
    elif ranged and hi < lo:
        band = (f"; no counterbalance holds it over the whole stroke: its {w_text} weight along the slide changes by "
                f"{_n(weight - light)} as its drag chain's share does, more than twice the guides' {_n(fric)} "
                f"friction: a brake, or give friction= the guides' drag, if they have more{axis.caveat}")
    elif fric > 0:
        band = (f"; the guides' {_n(fric)} friction holds it only with a counterbalance within {_n(fric)} of its "
                f"weight, finer than its {w_text} weight's three figures: give friction= the guides' drag, if they "
                f"have more{axis.caveat}")
    else:
        why = "a printed bushing's μ·m·g·cosθ on a vertical slide" if decl.friction is None else \
            f"friction={_n(fric)}, as given"
        band = (f"; its guides give no friction along it ({why}), so no counterbalance holds it short of its exact "
                f"weight: give friction= the guides' drag, if they have some")
    if rises:
        fix = "a brake of at least twice that (Nema(..., brake=), or a braked model)"
        spread = (f" (its {c_text} over the stroke: a gas spring's F1 to F2; its spread of {_n(c_hi - counter)} "
                  f"against the guides' {_n(2 * fric)} band)" if c_hi != counter else "")
        return _result(node, decl, PASS, f"{name} rises when unpowered: the counterbalance's {_n(c_hi)}{spread} is "
                       f"{_n(net)} over its {w_text} weight along the slide, more than the guides' {_n(fric)} "
                       f"friction holds, and {torque_text(Quantity(t_bd, 'torque'))} back-drives the screw upward "
                       f"({how}; no credit for the nut's drag or the motor's detent){short}; "
                       f"{f'{balance}, or {fix}' if balance else fix}{band}", Quantity(t_bd, "torque"),
                       warns="backdrives", inputs=inputs)
    under = (f"the counterbalance's {_n(counter)}{' (its least over the stroke, ' + c_text + ')' if c_hi != counter else ''} "
             f"leaves {_n(net)} of its {w_text} weight along the slide"
             if counter else f"its {w_text} weight along the slide")
    return _result(node, decl, PASS, f"{name} falls when unpowered: {torque_text(Quantity(t_bd, 'torque'))} "
                   f"back-drives the screw ({along}, {how}; no credit for the nut's drag or the motor's detent): "
                   f"{under}, more than the guides' {_n(fric)} friction holds{short}; add a brake (Nema(..., brake=), "
                   f"or a braked model){f' or {balance}' if balance else ''}{band}", Quantity(t_bd, "torque"),
                   warns="backdrives", inputs=inputs)


def _supports(node: Built, rod) -> tuple[float, int] | None:
    """`(free length, bores)`: the free length of `rod` between the inner ends of the two outermost direct
    children's bores it passes through (its diameter's `hole.bore`, coaxial within 0.2mm and 0.25deg) and how many it
    passes through, or None with fewer than two."""
    from aicad.core.features import Holes
    from aicad.kernel.hole_checks import _world, hole_axes

    bottom, top = port_frame(node, rod.bottom), port_frame(node, rod.top)
    o = bottom.origin
    axis = tuple(t - b for t, b in zip(top.origin, o))
    length = math.sqrt(sum(c * c for c in axis))
    axis = tuple(c / length for c in axis)
    found = []
    for child in node.children.values():
        if child.part is rod or child.local_body is None:
            continue
        for holes in child.part.features:
            spec = holes.spec if isinstance(holes, Holes) else None  # a Thread's spec is a ThreadSpec, no bore
            if spec is None or spec.purpose != "bore" or abs(spec.bore_d.value - rod.spec.d.value) > 0.5:
                continue
            for a in hole_axes(child, holes):
                mouth, into, _ = _world(child, a)
                cos = abs(sum(x * y for x, y in zip(into, axis)))
                d = tuple(p - q for p, q in zip(mouth, o))
                along = sum(x * y for x, y in zip(d, axis))
                off = math.sqrt(max(sum(x * x for x in d) - along * along, 0.0))
                if cos < math.cos(math.radians(0.25)) or off > 0.2:
                    continue
                depth = spec.depth.value if spec.depth is not None else child_depth(
                    child, a, into, spec.bore_d.value / 2 + 0.5)
                end = along + depth * sum(x * y for x, y in zip(into, axis))
                found.append((min(along, end), max(along, end)))
    if len(found) < 2:
        return None
    found.sort()
    return found[-1][0] - found[0][1], len(found)


def _tilt(across: float) -> str:
    """How much of the weight bears across a rod off level (gravity is the built root's -z)."""
    if across > 0.999:
        return ""
    if across < 1e-6:
        return ("; it stands vertical: its weight and load act along it, nothing across (an offset load's moment "
                "still bends it: unchecked)")
    return f"; tilted: {across:.2g} of the weight acts across it"


def child_depth(child: Built, a, into, radius: float) -> float:
    """How deep a through bore runs: the body's extent along its axis, read by a ray beside the bore (`radius` out
    from its axis: one down the axis passes through the hole and meets nothing)."""
    from aicad.kernel.hole_checks import Rays

    start = child.to_world(a.at(-1e-3, radius))
    params = Rays(child.shape).params(start, into)
    return max(params) - 1e-3 if params else 0.0


def measure_sag(node: Built, decl, reader):
    from aicad.kernel.measure import _result, _unit_of
    from aicad.kits.mech.slide import Slide

    rod = decl.rod
    d = rod.spec.d.value
    if isinstance(decl.load, Quantity):
        grams, what = decl.load.to(g), Input("load", decl.load, "declared")
    else:
        parts = decl.load.moving if isinstance(decl.load, Slide) else decl.load
        grams = _moving_mass(reader, parts)[0]
        what = Input("load", grams * g, "measured", ", ".join(p.path for p in parts))
    share = decl.share
    if share is not None:
        shared = Input("share", share, "declared")
    elif isinstance(decl.load, Slide):
        share = max(1, len([p for p in decl.load.rides if has(p, "rod")]))
        shared = Input("share", share, "measured", "the slide's rods")
    else:
        share, shared = 1, Input("share", 1, "typical", "one rod carries it all (conservative): share= for more")
    if decl.span is not None:
        L, how = decl.span.value, Input("span", decl.span, "declared")
    else:
        # the rod's supports are its own assembly's children (A1: a rail unit's blocks, when the load's slide is
        # the parent's and the check is measured there)
        found = _supports(node if rod.owner is node.part else _unit_of(node, rod.owner, decl), rod)
        if found is None:
            L, how = rod.length.value, Input("span", rod.length, "measured", f"{rod.path}'s length: no two bores "
                                                                            f"found holding it (conservative)")
        else:
            L, how = found[0], Input("span", found[0] * mm, "measured", f"between {rod.path}'s two supports' inner "
                                                                      f"ends")
    E = dd.E_STEEL.value  # N/mm²
    I = math.pi * d ** 4 / 64
    # gravity (-z) across the rod: a vertical rod does not sag
    bottom, top = port_frame(node, rod.bottom).origin, port_frame(node, rod.top).origin
    axis = tuple(t - b for t, b in zip(top, bottom))
    across = math.sqrt(max(1 - (axis[2] / math.sqrt(sum(c * c for c in axis))) ** 2, 0.0))
    F = grams / 1000 * G_MM / 1000 / share * across  # N
    own = reader(rod)  # g
    q = own / rod.length.value / 1000 * G_MM / 1000 * across  # N/mm: its own weight, from its material
    simple = F * L ** 3 / (48 * E * I) + 5 * q * L ** 4 / (384 * E * I)
    fixed = F * L ** 3 / (192 * E * I) + q * L ** 4 / (384 * E * I)
    limit = (decl.limit or dd.SAG_LIMIT).value
    inputs = (what, how, shared, Input("d", rod.spec.d, "datasheet", rod.spec.name),
              Input("rod", own * g, "measured", f"{rod.path}: its own weight"),
              Input("E", dd.E_STEEL, "typical", str(dd.E_STEEL.source)),
              Input("limit", limit * mm, "declared" if decl.limit else "typical", str(dd.SAG_LIMIT.source)))
    text = (f"{simple:.3g}mm at mid-span simply supported (F·L³/48EI + 5qL⁴/384EI), {fixed:.3g}mm with fixed ends "
            f"(/192, /384: printed clamps sit between; Engineering ToolBox), {_n(F)} on each of {share} over "
            f"{_mm(L)}, Ø{d:g} steel{_tilt(across)}")
    if simple > limit + 1e-12:
        return _result(node, decl, PASS, f"{text}: over the {limit:g}mm limit (a judgement: no published limit; a "
                       f"gravity-held pen takes 0.1 to 0.2mm): a thicker rod, a shorter span, or limit= for your "
                       f"design, or allow('rod-sag', reason=...)", simple * mm, limit * mm, warns="rod-sag",
                       inputs=inputs)
    return _result(node, decl, PASS, f"{text}: within {limit:g}mm (a judgement: no published limit)", simple * mm,
                   limit * mm, inputs=inputs)


def measure_lifts(node: Built, decl, reader):
    from aicad.kernel.measure import _result

    servo = decl.servo.spec
    if isinstance(decl.load, Quantity):
        grams, what = decl.load.to(g), Input("load", decl.load, "declared")
    else:
        parts = decl.load.moving if hasattr(decl.load, "moving") else decl.load
        grams = _moving_mass(reader, parts)[0]
        what = Input("load", grams * g, "measured", ", ".join(p.path for p in parts))
    arm = decl.arm
    if arm is None:
        horn = getattr(getattr(decl.load, "rides_on", None), "spec", None)
        if horn is None or not hasattr(horn, "arm"):
            return _result(node, decl, FAIL, "lifts needs the arm the load bears on: arm=12*mm, or a Follower riding "
                           "on a ServoHorn")
        arm = horn.arm
    preload = decl.preload.value if decl.preload is not None else 0.0
    F = grams / 1000 * G_MM / 1000 + preload
    need = F * arm.value  # N·mm
    cap = servo.stall.value * 1000 * dd.SERVO_FRACTION.value
    inputs = (what, Input("arm", arm, "declared" if decl.arm is not None else "typical",
                          "" if decl.arm is not None else str(dd.HORN_ASSUMED)),
              Input("stall", servo.stall, "datasheet", str(servo.stall.source)),
              Input("usable", dd.SERVO_FRACTION.value, "typical", str(dd.SERVO_FRACTION.source)),
              *([Input("preload", decl.preload, "declared")] if decl.preload is not None else []))
    text = (f"{torque_text(Quantity(need / 1000, 'torque'))} to lift {_n(F)} on a {arm.value:g}mm arm, "
            f"{torque_text(Quantity(cap / 1000, 'torque'))} usable (half {servo.name}'s {servo.stall} stall, "
            f"unverified): {_times(cap, need, 0)}" if need > 0 else "nothing to lift")
    if need > cap:
        return _result(node, decl, FAIL, f"{text}: short: a shorter arm, a lighter load, or a stronger servo",
                       Quantity(need / 1000, "torque"), Quantity(cap / 1000, "torque"), inputs=inputs)
    if decl.preload is not None:
        return _result(node, decl, PASS, f"{text}; the servo holds a {decl.preload} preload pressing the pen down: "
                       f"let gravity lower it (Evil Mad Scientist: 'rubber bands can dramatically reduce the "
                       f"lifetime of the pen lift motor'), or allow('servo-preload', reason=...)",
                       Quantity(need / 1000, "torque"), Quantity(cap / 1000, "torque"), warns="servo-preload",
                       inputs=inputs)
    from aicad.kits.mech.swing import Follower

    if isinstance(decl.load, Follower) and decl.load.swing is not None:
        from aicad.checks import RigidSweep
        from aicad.kernel.measure import FOLLOW_TOL, _followed, _motion_trsf, follower_up

        f, swing = decl.load, decl.load.swing
        rest = {rel(node, m): _motion_trsf(node, swing.rotate(swing.lo)) for m in swing.moving}
        probe = RigidSweep(steps=(), pairs=(), followers=(f,), source=decl.source)
        heights: dict = {}
        _followed(node, probe, rest, {}, heights, 0)
        if heights[f.part.path][0] > follower_up(node, f)[1] + FOLLOW_TOL:
            return _result(node, decl, PASS, f"{text}; at {swing.label(swing.lo)} {f.part.path} rests on "
                           f"{swing.part.path}, not on its stop: the servo holds the pen's weight all the time, as "
                           f"a preload would (Evil Mad Scientist: 'rubber bands can dramatically reduce the lifetime "
                           f"of the pen lift motor'): let it fall clear at the low end (Swing range=), or "
                           f"allow('servo-preload', reason=...)", Quantity(need / 1000, "torque"),
                           Quantity(cap / 1000, "torque"), warns="servo-preload", inputs=inputs)
    return _result(node, decl, PASS, text, Quantity(need / 1000, "torque"), Quantity(cap / 1000, "torque"),
                   inputs=inputs)


def _engineering(node, decl, call, kind: str):
    """`drives`', `sag`'s and `lifts`' measurer (`aicad.checks.Measured`, G2b): the parts each names, exported (A1),
    then measured where the mechanism lives (`kernel.measure._home`) and reported at the checking part."""
    from aicad.kernel.mass import run_reader
    from aicad.kernel.measure import _child, _exported, _home, _reported
    from aicad.kits.mech.belt import Belt
    from aicad.kits.mech.slide import Exported, LeadScrewPair, Slide
    from aicad.structure.holds import Load

    named = getattr(decl, {"drives": "motor", "sag": "rod", "lifts": "servo"}[kind])
    # the motion it measures: drives' slide; sag's load slide, lifts' follower, when the load is one
    motion = decl.slide if kind == "drives" else decl.load if isinstance(decl.load, Exported) else None
    _exported(node, decl.load, decl)  # A1: as given (a drives' Train), exported like a part
    if kind == "drives" and isinstance(decl.load, Slide) and isinstance(decl.link, Belt):
        _child(node, decl.link, decl)  # A1 final fixes: the via= belt is named (a Train's comes with it)
    named_parts = decl.link.parts if kind == "drives" and isinstance(decl.link, LeadScrewPair) else ()
    # batch 7 (audit I11): a Train a sub-assembly exports vouches for its pairs' parts (`Train.pair_parts`), as for a
    # belt link's band; a Slide's via= pair, or a Train of this assembly's own, names each
    vouched = ({id(p) for p in (*decl.load.ported_parts(), *getattr(decl.load, "pair_parts", tuple)())}
               if isinstance(decl.load, Exported) and not isinstance(decl.load, Slide)
               and decl.load.part.owner is not node.part else set())
    for p in named_parts:  # batch 4: a screw pair's screw, nut, supports and coupler, each named, exported (A1)
        if id(p) not in vouched:
            _child(node, p, decl)
    if kind == "drives" and isinstance(decl.force, Load):  # batch 7 (audit I10): its port, as holds'
        _child(node, decl.force.port.owner, decl)
    if kind != "drives" and isinstance(decl.load, tuple):
        for p in decl.load:  # A1 final fixes: a load of parts is named, each exported
            _child(node, p, decl)
    # a train's belt and pulley, a screw pair's parts: read there too
    links = () if kind != "drives" else (decl.link, decl.pulley, *named_parts)
    home = _home(node, named, decl, motion, links)
    reader = run_reader(node, call.profile)
    if kind == "drives":  # batch 7 (audit I2): a Load's (x, y, z) is in the declaring assembly's axes
        return _reported(node, measure_drives(home, decl, reader, node))
    return _reported(node, (measure_sag if kind == "sag" else measure_lifts)(home, decl, reader))


def run_drives(node, decl, call):
    return _engineering(node, decl, call, "drives")


def run_sag(node, decl, call):
    return _engineering(node, decl, call, "sag")


def run_lifts(node, decl, call):
    return _engineering(node, decl, call, "lifts")
