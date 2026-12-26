"""The virtual-work statics of a mechanism on the evaluated model (engine spec §2.5, E5; the arithmetic in
`aicad.kits.mech.statics`): every unit below the checking node weighed as `MassReader` weighs it (its bodies' volumes
times their parts' densities: a bought part's catalogue mass by its effective density), a member by its own mass
(`own_grams`: a spring's wire, midway between its ends), each moved at a pose by `Mech.moves` (its followers solved
there as `turns_ok`'s sweep solves them), each member re-solved there (`member_body.state_at`), and the stated loads
(`structure.Load`s on ports) read at their ports as moved. `Statics.at(q)` is the `Generalised` forces there; every
check that needs the load on a coordinate reads it here (`mech.balance_ok`, the any-coordinate `mech.drives_ok`)."""
from aicad.checks import RigidSweep
from aicad.core.part import port_origin
from aicad.core.units import Quantity
from aicad.kernel.loads import load_direction
from aicad.kernel.mass import mass_inertia
from aicad.kernel.measure import followed_moves, step_moves
from aicad.kernel.member_body import end_of, state_at
from aicad.kernel.units import rel, units
from aicad.mechanism import Mech
from aicad.mechanism.member import is_member
from aicad.core.vec import dot
from aicad.kits.mech.statics import (FOLLOWED_STEP, FOLLOWED_TOL, STEP, Generalised, inertia_unit, per_unit, rate, rotated_inertia, stencil,
                                     turn_rate)
from aicad.profile import gravity_here

IDENTITY = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))


def _rotation(trsf) -> tuple:
    if trsf is None:
        return IDENTITY
    return tuple(tuple(trsf.Value(i, j) for j in (1, 2, 3)) for i in (1, 2, 3))


def _moved(trsf, p) -> tuple:
    if trsf is None:
        return tuple(p)
    r = _rotation(trsf)
    t = (trsf.Value(1, 4), trsf.Value(2, 4), trsf.Value(3, 4))
    return tuple(dot(r[i], p) + t[i] for i in range(3))


class Statics:
    """`Statics(node, motions, *, label, source, loads=(), followers=())`: the mechanism of `motions` on `node`."""

    def __init__(self, node, motions, *, label: str, source, profile, loads=(), followers=()):
        self.node, self.mech, self.loads = node, Mech(node.part, motions), tuple(loads)
        self.stub = RigidSweep(name=label, source=source, followers=tuple(followers))
        self._units: dict = {}
        self.bodies, self.members = [], []
        for key, b in units(node).items():
            if b.part.kind == "tool":
                continue
            if is_member(b.part):
                self.members.append(b.part)
                continue
            grams, centre, inertia = mass_inertia([b], profile)
            if grams:
                self.bodies.append((key, grams, centre, inertia))
        self.place = node.placement

    @property
    def coordinates(self) -> tuple:
        return self.mech.coordinates

    def moves(self, q) -> dict:
        moves = step_moves(self.node, self.stub, self.mech.moves(q).moves)
        if not self.stub.followers:
            return moves
        return followed_moves(self.node, self.stub, moves, self._units, None, 0, tol=FOLLOWED_TOL)

    def _trsf(self, moves, part):
        """The transform at `moves` of the unit holding `part` (it, or the nearest owner a move is keyed by)."""
        while part is not None and part is not self.node.part:
            got = moves.get(rel(self.node, part))
            if got is not None:
                return got
            part = part.owner
        return None

    def _load_force(self, load, here) -> tuple:
        """A `Load`'s force (N, world) at the moves `here`: three in the checking assembly's axes (fixed as the
        mechanism moves), or one along the port's load direction (`kernel.loads.load_direction`) as moved."""
        if isinstance(load.force, Quantity):
            r = _rotation(self._trsf(here, port_origin(load.port).owner))
            d = load_direction(self.node, load.port)
            return tuple(load.force.value * dot(row, d) for row in r)
        return self._axes(tuple(f.value for f in load.force))

    def _axes(self, v) -> tuple:
        if self.place is None:
            return tuple(v)
        r = _rotation(self.place)
        return tuple(dot(r[i], v) for i in range(3))

    def at(self, q, label: str = "") -> Generalised:
        """The generalised forces and inertias at coordinates `q`."""
        q = tuple(q)
        here = self.moves(q)
        states = [state_at(self.node, m, here) for m in self.members]
        gravity, members, loads, inertia, springs = [], [], [], [], []
        for i, c in enumerate(self.coordinates):
            h, points = stencil(c, q[i], FOLLOWED_STEP if self.stub.followers else STEP)
            weights = [w for _, w in points]
            at = [self.moves((*q[:i], v, *q[i + 1:])) for v, _ in points]
            g = m = x = mass = 0.0
            for key, grams, centre, own in self.bodies:
                tr = [mv.get(key) for mv in at]
                v = rate([_moved(t, centre) for t in tr], weights, h)
                g -= grams * (gravity_here() / 1000.0) * v[2]
                w = turn_rate([_rotation(t) for t in tr], weights, h, _rotation(here.get(key)))
                spin = rotated_inertia(own, _rotation(here.get(key)))
                mass += grams * dot(v, v) + dot(w, [dot(row, w) for row in spin])
            arms = []
            for member, state in zip(self.members, states):
                ends = [[end_of(self.node, p, mv).point for mv in at] for p in member.ends]
                da, db = (rate(e, weights, h) for e in ends)
                m += dot(state.force_on_a, da) + dot(state.force_on_b, db)
                mid = tuple((a + b) / 2 for a, b in zip(da, db))
                grams = member.own_grams()
                g -= grams * (gravity_here() / 1000.0) * mid[2]
                mass += grams * dot(mid, mid)
                # its generalised force per newton of pull: -dL/dq (a pull draws its ends together)
                lengths = [(sum((b - a) ** 2 for a, b in zip(pa, pb)) ** 0.5,) * 3 for pa, pb in zip(*ends)]
                length_rate = rate(lengths, weights, h)[0]
                taut = abs(state.force) > 1e-9 and all(x.ok for x in state.limits if x.name in ("stretched", "shortest"))
                arms.append((rel(self.node, member), state.force, -length_rate * per_unit(c.unit), state.length, taut))
            for load in self.loads:
                port = load.port
                frames = [end_of(self.node, port, mv) for mv in at]
                f = self._load_force(load, here)
                x += dot(f, rate([e.point for e in frames], weights, h))
                if load.moment is not None:
                    owner = port_origin(port).owner
                    w = turn_rate([_rotation(self._trsf(mv, owner)) for mv in at], weights, h,
                                  _rotation(self._trsf(here, owner)))
                    x += dot(self._axes(tuple(t.value * 1000 for t in load.moment)), w)  # N·mm per unit of q (w: rad per unit)
            k = per_unit(c.unit)
            gravity.append(g * k)
            members.append(m * k)
            loads.append(x * k)
            inertia.append(mass * inertia_unit(c.unit))
            springs.append(tuple(arms))
        return Generalised(q, label or self.mech.label(q), tuple(gravity), tuple(members), tuple(loads),
                           tuple(inertia), tuple(springs))

