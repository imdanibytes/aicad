"""What a circuit does over all its parts may be (`solve_over`): each value that is not known exactly (`ValueRange`: a resistor's 1%,
a battery's volts, how warm it is) tried at both of its ends, then all of them together at the ends that raise and that lower
each figure. A figure that turns between a value's ends has that value's quarters tried too. Every trial is a run of its own, held to its
own signs that it settled; what is said of the answer is the worst of them.

Pure Python and numpy: never imports OCP or `aicad.kernel`."""
from collections.abc import Callable
from dataclasses import dataclass, replace

import numpy as np

from aicad.analysis.program import Answer, ProgramRun
from aicad.kits.circuit.spice_run import NGSPICE, CircuitCase, CircuitRun, Solving, figures, left_out, scales, stored_in, worst_of

FELT = 1e-6  # the share of a figure's size under which a value does not move it
TIMEOUT = 900.0  # s, for all the trials of one circuit


@dataclass(frozen=True)
class ValueRange:
    """A value from `low` to `high`: `field` of element `of` (`CircuitElement.put`), or how warm the circuit is (`of` None)."""

    of: int | None
    low: float
    high: float
    field: str = "value"

    def put(self, case: CircuitCase, share: float) -> CircuitCase:
        """`case` with it at `share` of the way from its low end to its high."""
        value = self.low + share * (self.high - self.low)
        if self.of is None:
            return replace(case, celsius=value)
        elements = list(case.elements)
        elements[self.of] = elements[self.of].put(self.field, value)
        return replace(case, elements=tuple(elements))


@dataclass(frozen=True, eq=False)
class CircuitSpread:
    """`nominal`, the circuit with every value as it is said to be; `figures` of it, and the `low`est and the `high`est of each
    over the `trials`. `left_out`: what its models hold that ngspice does not know."""

    nominal: CircuitRun
    figures: np.ndarray
    low: np.ndarray
    high: np.ndarray
    trials: int
    left_out: str = ""


def _tried(ranges: tuple, case: CircuitCase, solving: Solving, read: Callable, nominal: CircuitRun, scale: np.ndarray) -> tuple:
    """`(the figures of every trial, their signs)`."""
    begun = None if solving.over is not None else stored_in(nominal)
    rows, signs, here = [], [], read(nominal)

    def go(cases: list) -> np.ndarray:
        got = solving.each(cases, 1 + len(rows), begun)
        signs.extend(s for _, s, _ in got)
        found = [read(r) for r, _, _ in got]
        rows.extend(found)
        return np.array(found)

    ends = go([r.put(case, share) for r in ranges for share in (0, 1)]).reshape(len(ranges), 2, -1)
    moves = ends - here
    felt = np.abs(moves) > FELT * scale
    turns = [k for k in range(len(ranges)) if (felt[k].all(axis=0) & (moves[k, 0] * moves[k, 1] > 0)).any()]
    if turns:
        go([ranges[k].put(case, share) for k in turns for share in (0.25, 0.75)])
    if len(ranges) > 1:
        up = np.where(felt.any(axis=1), (moves[:, 1] > moves[:, 0]).astype(int), -1)  # the end that raises each figure
        ways = {}
        for figure in up.T:
            for way in (figure, np.where(figure < 0, -1, 1 - figure)):
                if (way >= 0).sum() > 1:
                    ways[tuple(way.tolist())] = None
        corners = []
        for way in ways:
            corner = case
            for r, end in zip(ranges, way):
                corner = corner if end < 0 else r.put(corner, end)
            corners.append(corner)
        if corners:
            go(corners)
    return rows, signs


def solve_over(case: CircuitCase, ranges: tuple = (), over: float | None = None, read: Callable = figures,
               scale: Callable = scales) -> Answer:
    """`case`, the state it goes on in or its first `over` s, with its `ranges`: an `Answer` whose value is a `CircuitSpread`.
    `read(CircuitRun)` gives the figures (`spice_run.figures`), `scale(CircuitRun)` how large each is counted as."""

    def work(run: ProgramRun) -> Answer:
        solving = Solving(run, over, read, scale)
        nominal, signs, said = solving.each([case])[0]
        here = read(nominal)
        rows, more = _tried(ranges, case, solving, read, nominal, scale(nominal)) if ranges else ([], [])
        every = np.array([here, *rows])
        return Answer(CircuitSpread(nominal, here, every.min(axis=0), every.max(axis=0), len(every), left_out(said)),
                      worst_of([signs, *more]))
    return NGSPICE.ask(work, timeout=TIMEOUT)


__all__ = ["CircuitSpread", "ValueRange", "solve_over"]
