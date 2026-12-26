"""One body, or several that meet, loaded and settled: `SolidModel` is what is loaded (a mesh, each tet's material, what
holds it, where its bodies meet), `SolidModel.settle` the movements and stresses under node forces and given strains, taken
in steps so a bolt tightened first keeps its clamp when the load comes. `SolidModel.modes` and `SolidModel.buckling` start
from a settled state. Arrays in, arrays out: nothing here knows of a design."""
from dataclasses import dataclass, field
from functools import cached_property, wraps

import numpy as np
from threadpoolctl import threadpool_limits

from aicad.analysis import elements as el
from aicad.kits.solid.factored import CutOrder
from aicad.kits.solid.solving import FAR, NotSolved, System, unheld

STEPS = 40  # Newton steps of one settling
ROUNDS = 12  # corrections of the joints' push
TRACE, TRACE_LEFT = 1e-3, 1e-7  # the share of a joint's springs an open point keeps, at the first step and at last
ROUGH = 1e-3  # a step of a joint's settling is solved to this: the next starts from where it truly is
BALANCED = 1e-5  # the share of the load left unbalanced
SAME = 1e-3  # two buckling loads this near each other are one: as near as one is solved
OVERLAP = 0.01  # the joints' overlap left, of the largest movement


def one_thread(solve):
    """`solve` with BLAS on one thread: its matrices are small, so more threads only get in each other's way, and the
    last digits stay the same on every run."""
    @wraps(solve)
    def alone(*args, **kwargs):
        with threadpool_limits(1, user_api="blas"):
            return solve(*args, **kwargs)
    return alone


@dataclass(eq=False)
class SolidState:
    """A settled model: `u` (n, 3) mm, `stress` (m, 4, 6) MPa at the Gauss points, the `given` strains (m, 4, 6) it
    holds, and the linear `solves` it took."""

    u: np.ndarray
    stress: np.ndarray
    given: np.ndarray
    solves: int = 0
    overlap: float = 0.0


@dataclass(eq=False)
class SolidModel:
    """`mesh`; each tet's `elastic` matrix (m, 6, 6) in MPa and `density` (m,) in tonne/mm³; the freedoms `held`
    (n, 3), bool; the `contacts` of its bodies (`joints.ContactPair`), which keep their push between settlings;
    `direct`: its matrices are factored whole where that fits in memory (`factored`), as thin walls need."""

    mesh: el.TetMesh
    elastic: np.ndarray
    density: np.ndarray
    held: np.ndarray
    contacts: list = field(default_factory=list)
    direct: bool = False

    @cached_property
    def k(self):
        return el.stiffness(self.mesh, self.elastic)

    @cached_property
    def near(self) -> np.ndarray:
        return el.rigid_modes(self.mesh.points)

    @cached_property
    def alone(self) -> System:
        """The system with no contacts in it: one for every load put on the model."""
        return self._system(self.k)

    def _system(self, k, held: np.ndarray | None = None, plan: CutOrder | None = None) -> System:
        plan = CutOrder(self.mesh.points, k.tobsr((3, 3)).sorted_indices()) if self.direct and plan is None else plan
        return System(k, (self.held if held is None else held).ravel(), self.near, self.mesh.corners, plan=plan)

    def stress_of(self, strain: np.ndarray) -> np.ndarray:
        return np.einsum("mij,mqj->mqi", self.elastic, strain, optimize=True)

    @one_thread
    def settle(self, force: np.ndarray, given: np.ndarray | None = None, start: SolidState | None = None) -> SolidState:
        """The model in balance under node forces `force` (n, 3) and the strains it is `given` (m, 4, 6), from
        `start`: the movements and stresses, its contacts' push updated."""
        given = np.zeros((len(self.mesh.tets), 4, 6)) if given is None else given
        asked = force + el.strain_forces(self.mesh, self.stress_of(given))
        u = np.zeros(3 * len(self.mesh.points)) if start is None else start.u.ravel().copy()
        free = ~self.held.ravel()
        solves, system, was, over = 0, None, None, 0.0
        for _ in range(ROUNDS if self.contacts else 1):
            for _ in range(STEPS):
                pushes = [m.forces(u) for m in self.contacts]
                left = (asked.ravel() + sum(pushes) - self.k @ u) * free
                size = max([np.linalg.norm(asked), *(np.linalg.norm(p) for p in pushes)])
                if np.linalg.norm(left) <= BALANCED * size and solves:
                    break
                now = [m.state(u) for m in self.contacts]
                trace = max(TRACE * 0.1 ** solves, TRACE_LEFT) if any(not m.bonded for m in self.contacts) else 0.0
                if not self.contacts:
                    system = self.alone
                elif was is None or trace > TRACE_LEFT or any((a != b).any() or (a == 1).any() for a, b in zip(now, was)):
                    system, was = self._system(self._joined(u, trace)), now
                u = u + self._as_far_as_helps(u, system.solve(left, ROUGH if self.contacts else None), asked, left, free)
                solves += 1
                if not self.contacts:
                    break
            else:
                raise NotSolved(f"the joints had not settled after {STEPS} steps: "
                                f"{np.linalg.norm(left) / size:.1e} of the load unbalanced")
            over = max((m.settle(u) for m in self.contacts), default=0.0)
            if over <= OVERLAP * float(np.abs(u).max()):
                break
        else:
            raise NotSolved(f"two bodies still overlap by {over:.2g}mm")
        moved = u.reshape(-1, 3)
        return SolidState(moved, self.stress_of(el.strains(self.mesh, moved) - given), given, solves, over)

    def _as_far_as_helps(self, u, step, asked, left, free):
        """`step`, halved while the whole of it leaves more unbalanced than there was."""
        if not self.contacts:
            return step
        was = np.linalg.norm(left)
        for _ in range(4):
            v = u + step
            if np.linalg.norm((asked.ravel() + sum(m.forces(v) for m in self.contacts) - self.k @ v) * free) < was:
                return step
            step = step / 2
        return step

    def _joined(self, u: np.ndarray, trace: float = 0.0):
        """The stiffness with every meeting as it stands at `u`, `trace` of its springs left where they are open."""
        return self.k + sum(m.tangent(u, trace) for m in self.contacts) if self.contacts else self.k

    @one_thread
    def modes(self, count: int, state: SolidState | None = None) -> tuple:
        """The `count` lowest natural frequencies (Hz) and shapes, the joints as they stand in `state`, whose stress
        stiffens it (or slackens it)."""
        u = np.zeros(self.held.size) if state is None else state.u.ravel()
        k = self._joined(u)
        if state is not None:
            k = k + el.stress_stiffness(self.mesh, state.stress)
        return self._system(k).modes(el.mass(self.mesh, self.density), count)

    @one_thread
    def buckling(self, state: SolidState, before: SolidState | None = None, count: int = 1) -> tuple:
        """How many times the load that took `before` (nothing, when None) to `state` the model carries before it
        buckles (linear buckling: small movements, no yielding), and the shapes."""
        k, kg = self._loading(state, before)
        return self._system(k).buckling(kg, count)

    def _loading(self, state, before) -> tuple:
        """The stiffness as the model stands in `before`, and what the load on to `state` takes off it."""
        k, load = self._joined(state.u.ravel()), state.stress
        if before is not None:
            load = load - before.stress
            k = k + el.stress_stiffness(self.mesh, before.stress)
        return k, el.stress_stiffness(self.mesh, load)

    @one_thread
    def first_to_buckle(self, state: SolidState, before: SolidState | None, ways: list) -> tuple:
        """The lowest of `buckling` with each of `ways`, freedoms (n, 3) held as it buckles: `(factor, shape (n, 3), its
        number)`. One solved tells the most the rest may be, and a factor made at that load shows whether they are under
        it."""
        k, kg = self._loading(state, before)
        best, plan = None, None
        for i, held in enumerate(ways):
            system = self._system(k, held, plan)
            plan = system.plan
            if best is not None and system.stands(kg, min(best[0], FAR) * (1 - SAME)):
                continue
            [factor], shapes = system.buckling(kg)
            if best is None or factor < best[0]:
                best = float(factor), shapes[:, 0].reshape(-1, 3), i
        return best

    def pushed_loose(self, force: np.ndarray) -> bool:
        """Whether `force` (n, 3) pushes the model a way that nothing holds it."""
        loose = unheld(self.near, self.held.ravel())
        return loose is not None and np.linalg.norm(loose.T @ force.ravel()) > BALANCED * np.linalg.norm(force)

    def balance(self, force: np.ndarray) -> tuple:
        """`(force, acceleration)`: `force` with the inertia of a body held by nothing taken off (inertia relief), so
        what is left is in balance, and the 6 accelerations along the rigid movements it takes."""
        m = el.mass(self.mesh, self.density)
        small = self.near.T @ (m @ self.near)
        a = np.linalg.solve(small, self.near.T @ force.ravel())
        return force - (m @ (self.near @ a)).reshape(-1, 3), a


def per_tet(mesh: el.TetMesh, each) -> np.ndarray:
    """A value of each body as one of each tet."""
    return np.asarray(each)[mesh.body]


def thermal_strain(expansion: np.ndarray, rise: np.ndarray) -> np.ndarray:
    """The strain (m, 4, 6) of tets of `expansion` (m,) 1/K at a temperature `rise` (m, 4) K."""
    out = np.zeros((*rise.shape, 6))
    out[..., :3] = (expansion[:, None] * rise)[..., None]
    return out


def at_gauss(mesh: el.TetMesh, values: np.ndarray) -> np.ndarray:
    """Node `values` (n,) read at the Gauss points, (m, 4)."""
    return np.einsum("qa,ma->mq", el.shape(el.TET4[0]), values[mesh.tets])


__all__ = ["SolidModel", "SolidState", "at_gauss", "per_tet", "thermal_strain"]
