"""Running CalculiX (`CALCULIX`, an outside program: `aicad.analysis.program`) on one part loaded past its elastic limit:
an `OverloadCase` written as CalculiX's input, its movements and plastic strains read back on the case's own mesh. The
solve follows the part as it moves (large movements, large strains), a pressure turning with the face it presses on.
What loads it is a force, or a face `Moved` by a distance: that one can be followed past the most the part carries.

The answer is held to one test CalculiX does not make itself: what holds the part must carry what was put on it, worked
out here from the loads and the part as it ends up, and what was moved must be where it was moved to. A load that went to a
wrong face, or none, does not pass for a strong part.

Pure Python and numpy: never imports OCP or `aicad.kernel`."""
import re
from dataclasses import dataclass, replace
from functools import cached_property
from pathlib import Path

import numpy as np

from aicad.analysis import elements as el
from aicad.analysis.program import Answer, Program, ProgramError, ProgramRun, Settled
from aicad.kits.solid.solid_loads import MovedFace, PressureLoad
from aicad.strength.frame import usable_cores

CALCULIX = Program(
    "CalculiX", "ccx", asks=("-v",), says=r"Version (\S+)", tried=("2.21",),
    install="Ubuntu: apt install calculix-ccx; macOS: brew install costerwi/homebrew-calculix/calculix-ccx",
    failed=r"\*ERROR.{0,400}",
    unsettled=r"increment size smaller than minimum|max\. # of increments reached|too many cutbacks",
    environment={"OMP_NUM_THREADS": str(min(4, usable_cores()))})
FACES = np.array(((0, 1, 2), (0, 3, 1), (1, 3, 2), (2, 3, 0)))  # a tet's faces 1 to 4, as CalculiX numbers them
INCREMENTS = 2000  # of the load, at most
PACE = 1e-3, 1e-7, 1e-2  # of a way followed: the first share of it, the least and the most at once
NEAR = 1 / 25  # of the way to twice where the force peaks: the most at once there, once that place is known
SHOWN = 4  # of the increments written, every which one the part's shape is looked at in
STIFF = 1e5  # times the part's own scale of stiffness: the spring that drags a face moved free
CARRIED = 1e-3  # the share of the load the holds may be out by: what is read back has 7 digits
REACHED = 1e-5  # the share of its way a moved face may be out by
WORKING, OFF, OVER = "under the load", "with the load taken off", "at the margin"


@dataclass(frozen=True, eq=False)
class OverloadCase:
    """One part `mesh` (`elements.TetMesh`, one body), the freedoms (n, 3) that are `fast` stopped (`bolted.fast`), under
    `loads` (`solid.solid_loads`) and `rise` K hotter than drawn. `modulus` (MPa), `poisson`, `expansion` (1/K); `curve` ((true stress MPa, plastic
    strain), ...), flat past its last point. Solved under the loads, with them taken off, then at `margin` times them."""

    mesh: el.TetMesh
    fast: np.ndarray
    loads: tuple
    modulus: float
    poisson: float
    curve: tuple
    margin: float = 1.0
    rise: float = 0.0
    expansion: float = 0.0

    @property
    def stages(self) -> tuple:
        """`(name, times the load, share of the rise)` of each step."""
        over = ((OVER, self.margin, 1.0),) if self.margin > 1 else ()
        return ((WORKING, 1.0, 1.0), (OFF, 0.0, 0.0), *over)

    @property
    def dead(self) -> np.ndarray:
        """The node forces (n, 3) of the loads that keep their direction."""
        none = np.zeros_like(self.mesh.points)
        return sum((load.forces(self.mesh, None) for load in self.loads if not isinstance(load, (PressureLoad, MovedFace))), none)

    @cached_property
    def moves(self) -> np.ndarray:
        """How far each node (n, 3) is moved by the gripped faces that are, not a number where none moves it."""
        out = np.full_like(self.mesh.points, np.nan)
        for load in (load for load in self.loads if isinstance(load, MovedFace) and not load.free):
            on = np.unique(self.mesh.tris[self.mesh.on(load.body, load.faces)])
            fast = self.fast[on] & (np.array(load.by) != 0)
            if fast.any() or not (np.isnan(out[on]) | (out[on] == load.by)).all():
                raise ProgramError(f"a face moved by ({', '.join(f'{x:g}' for x in load.by)})mm meets one that is held there, or "
                                   f"moved another way", code="bad-check-args")
            out[on] = load.by
        return out

    @cached_property
    def pushes(self) -> tuple:
        """`(far, pull)` of each face moved free: how far along its way (mm), and each node's share in that (n, 3)."""
        return tuple((float(np.linalg.norm(load.by)), load.pull(self.mesh)) for load in self.loads
                     if isinstance(load, MovedFace) and load.free and any(load.by))

    def pushed(self, moved: np.ndarray) -> np.ndarray:
        """The whole force (3,) of the loads on the part `moved` (n, 3) as it is, but for what goes straight into what stops
        or moves it: CalculiX counts that in the force it prints there."""
        now = replace(self.mesh, points=self.mesh.points + moved)
        on = self.dead + sum(load.forces(now, None) for load in self.loads if isinstance(load, PressureLoad))
        return (on * (~self.fast & np.isnan(self.moves))).sum(axis=0)


@dataclass(frozen=True, eq=False)
class LoadStage:
    """The part at the end of one step: `moved` (n, 3) mm and `strain` (m, 4), the plastic strain at each tet's four
    points, all it has yielded by until then."""

    moved: np.ndarray
    strain: np.ndarray


@dataclass(frozen=True, eq=False)
class Followed:
    """A part whose faces were moved, at every step of the way: `shares` (k,) of it gone, 0 first; the `force` (k, 3) N that
    moves them there; `shapes` ((share, how far each node has moved (n, 3)), ...) at some of them, the last among them."""

    shares: np.ndarray
    force: np.ndarray
    shapes: tuple


def _rows(numbers, form: str) -> list:
    return [form % (i, *row) for i, row in enumerate(numbers, 1)]


def _pressed(case: OverloadCase) -> list:
    """`(tet, face, MPa)`, numbered from 1, of each element face a pressure is on."""
    sides = np.sort(case.mesh.tets[:, FACES].reshape(-1, 3), axis=1)
    order = np.lexsort(sides.T[::-1])
    n = len(case.mesh.points)
    key = (sides[:, 0] * n + sides[:, 1]) * n + sides[:, 2]
    out = []
    for load in (load for load in case.loads if isinstance(load, PressureLoad)):
        tris = np.sort(case.mesh.tris[case.mesh.on(load.body, load.faces), :3], axis=1)
        at = order[np.searchsorted(key[order], (tris[:, 0] * n + tris[:, 1]) * n + tris[:, 2])]
        out += [(k // 4 + 1, k % 4 + 1, load.pressure) for k in at.tolist()]
    return out


def _stopped(case: OverloadCase) -> list:
    """The freedoms that are fast, in every step."""
    free = ["GONE, 2, 3", "PUSHED, 2, 3"] if case.pushes else []
    return [*(f"FAST{k + 1}, {k + 1}" for k in range(3) if case.fast[:, k].any()), *free]


def _named(name: str, nodes) -> list:
    return [f"*NSET, NSET={name}", *(f"{i + 1}," for i in np.flatnonzero(nodes).tolist())]


def _free(case: OverloadCase) -> list:
    """The faces moved free, each by two nodes of its own, after the part's: the x of the first is how far the face has gone
    along its way, and the second drags it there by a spring far stiffer than the part, whose pull CalculiX prints (what an
    *EQUATION carries it does not)."""
    if not case.pushes:
        return []
    first, many, mesh = len(case.mesh.points) + 1, len(case.pushes), case.mesh
    stiff = STIFF * case.modulus * float(np.linalg.norm(np.ptp(mesh.points, axis=0)))
    lines = [line for j, name in enumerate(("GONE", "PUSHED"))
             for line in (f"*NODE, NSET={name}", *(f"{first + j * many + i}, 0, 0, 0" for i in range(many)))]
    lines += ["*ELEMENT, TYPE=SPRING2, ELSET=DRAG", *(f"{len(mesh.tets) + 1 + i}, {first + i}, {first + many + i}" for i in range(many)),
              "*SPRING, ELSET=DRAG", "1, 1", f"{stiff:.6e}"]  # a number with no point in it is read as a freedom
    for i, (_, pull) in enumerate(case.pushes):
        terms = [(n + 1, k + 1, float(pull[n, k])) for n, k in np.argwhere(np.abs(pull) > 1e-12).tolist()]
        # the first term is the one CalculiX gives up: the largest that nothing stops
        loose = [t for t in terms if not case.fast[t[0] - 1, t[1] - 1] and np.isnan(case.moves[t[0] - 1, 0])]
        if not loose:
            raise ProgramError("a face moved free is held there", code="bad-check-args")
        lead = max(loose, key=lambda t: abs(t[2]))
        terms = [lead, *(t for t in terms if t is not lead), (first + i, 1, -1.0)]
        lines += ["*EQUATION", str(len(terms))]
        lines += [", ".join(f"{n}, {k}, {by:.12g}" for n, k, by in terms[j:j + 4]) for j in range(0, len(terms), 4)]
    return lines


def _model(case: OverloadCase) -> list:
    """`case`'s part as CalculiX's input: its mesh, its metal, and what of it is stopped."""
    moved = ~np.isnan(case.moves[:, 0])
    lines = ["*NODE, NSET=ALL", *_rows(case.mesh.points, "%d, %.12g, %.12g, %.12g"),
             "*ELEMENT, TYPE=C3D10, ELSET=PART", *_rows(case.mesh.tets + 1, "%d" + ", %d" * 10),
             *_named("GRIPPED", case.fast.any(axis=1) | moved),
             *(row for k in range(3) if case.fast[:, k].any() for row in _named(f"FAST{k + 1}", case.fast[:, k])),
             *_free(case), "*MATERIAL, NAME=METAL", "*ELASTIC", f"{case.modulus:.9g}, {case.poisson:.9g}",
             "*PLASTIC", *(f"{stress:.9g}, {strain:.9g}" for stress, strain in case.curve)]
    if case.rise:
        lines += ["*EXPANSION, ZERO=0", f"{case.expansion:.9g}"]
    lines += ["*SOLID SECTION, ELSET=PART, MATERIAL=METAL", "*BOUNDARY", *_stopped(case)]
    if case.rise:
        lines += ["*INITIAL CONDITIONS, TYPE=TEMPERATURE", "ALL, 0"]
    return lines


def _step(case: OverloadCase, times: float, hot: float, pace: str, wanted: list) -> list:
    """One step: `times` the loads on, `hot` of the rise, at `pace`, and what is `wanted` of it written."""
    dead, ways = times * case.dead, times * case.moves
    lines = [f"*STEP, NLGEOM, INC={INCREMENTS}", "*STATIC", pace]
    put = [f"{i + 1}, {k + 1}, {k + 1}, {ways[i, k]:.12g}" for i in np.flatnonzero(~np.isnan(ways[:, 0])).tolist() for k in range(3)]
    put += [f"{len(ways) + len(case.pushes) + 1 + i}, 1, 1, {times * far:.12g}" for i, (far, _) in enumerate(case.pushes)]
    if put:
        lines += (["*BOUNDARY", *put]
                  if times else ["*BOUNDARY, OP=NEW", *_stopped(case)])  # let go: what stays stopped is said again
    if case.dead.any():
        lines += ["*CLOAD", *(f"{i + 1}, {k + 1}, {dead[i, k]:.12g}" for i, k in np.argwhere(case.dead).tolist())]
    if pressed := _pressed(case):
        lines += ["*DLOAD", *(f"{tet}, P{face}, {times * p:.12g}" for tet, face, p in pressed)]
    if case.rise:
        lines += ["*TEMPERATURE", f"ALL, {hot * case.rise:.9g}"]
    return [*lines, *wanted, "*END STEP"]


def _forces(case: OverloadCase) -> list:
    """What asks for the force on every node that something has hold of or moves."""
    return [line for name in ("GRIPPED", *(["PUSHED"] if case.pushes else [])) for line in (f"*NODE PRINT, NSET={name}", "RF")]


def _at_every(which: int, wanted: list) -> list:
    """`wanted` written at every `which`th increment and a step's last: CalculiX keeps one such number for all a step writes."""
    return [f"{line}, FREQUENCY={which}" if line.startswith("*") else line for line in wanted]


def deck(case: OverloadCase) -> str:
    """`case` as CalculiX's input, each of its stages a step."""
    wanted = _at_every(INCREMENTS, ["*NODE PRINT, NSET=ALL", "U", *_forces(case), "*EL PRINT, ELSET=PART", "PEEQ"])
    steps = [_step(case, times, hot, "0.1, 1, 1e-6, 0.25", wanted) for _, times, hot in case.stages]
    return "\n".join(line for part in (_model(case), *steps) for line in part) + "\n"


def way_deck(case: OverloadCase, closely: float = 1.0) -> str:
    """The way to `case`'s loads as CalculiX's input, what grips and what moves the part written on the way, and its shape:
    one step, written at each increment, or two, the first to the share `closely` of the way in smaller ones, and of the
    second's every other one."""
    first, least, most = PACE
    legs = [(1.0, 1.0, most)] if closely >= 1 else [(closely, closely, NEAR * closely), (1.0, 1 - closely, most)]
    steps = [_step(case, to, to, f"{min(first, big):.6g}, {long:.12g}, {least:g}, {big:.6g}", _at_every(which, [*_forces(case), "*NODE FILE", "U"]))
             for which, (to, long, big) in enumerate(legs, 1)]
    return "\n".join(line for part in (_model(case), *steps) for line in part) + "\n"


def _tables(text: str, kind: str) -> list:
    """The numbers of each table of `kind` (how its heading begins) in what CalculiX printed, one a step."""
    text = re.sub(r"(\d)([+-]\d{3})\b", r"\1E\2", text)  # Fortran leaves the E out of an exponent of three digits
    blocks = re.findall(rf"^ {kind}[^\n]*\n\s*\n((?:[ \t]+-?\d[^\n]*\n)+)", text, re.M)
    return [np.array(b.split(), float).reshape(b.count("\n"), -1) for b in blocks]


def _pulls(printed: str, case: OverloadCase) -> tuple:
    """`(times (k,), what holds the part (k, 3), what moves it (k, 3), all they push with (k,))` in N, at each increment that
    CalculiX printed. A node that is stopped one way alone is held by that way's force: along the others it hands on what
    the part or a face moved free puts there."""
    gripped, pushed = (_tables(printed, rf"forces \(fx,fy,fz\) for set {name}") for name in ("GRIPPED", "PUSHED"))
    times = re.findall(r"^ forces \(fx,fy,fz\) for set GRIPPED and time\s+(\S+)", printed, re.M)
    if not len(times) == len(gripped) or case.pushes and len(pushed) != len(times):
        raise ProgramError("CalculiX left out forces it was asked for", code="program-unsettled")
    on = ~np.isnan(case.moves)
    held, moving, size = [], [], []
    for i, rows in enumerate(gripped):
        nodes, force = rows[:, 0].astype(int) - 1, rows[:, 1:]
        push = sum((row[1] * pull.sum(axis=0) for row, (_, pull) in zip(pushed[i], case.pushes)), np.zeros(3)) if case.pushes else 0.0
        by_hold = force * (case.fast & ~on)[nodes]
        held.append(by_hold.sum(axis=0))
        moving.append((force * on[nodes]).sum(axis=0) + push)
        size.append(np.abs(by_hold).sum() + np.abs(force * on[nodes]).sum() + np.abs(push).sum())
    return np.array(times, float), np.array(held), np.array(moving), np.array(size)


def _shapes(results: Path, n: int) -> list:
    """`(time, how far each of the part's `n` nodes has moved (n, 3))` of every `SHOWN`th shape, and the last, that CalculiX
    kept in its `results`, read a line at a time: they are long."""
    out, rows, time, seen = [], None, 0.0, 0
    with results.open() as lines:
        for line in lines:
            if rows is not None and line.startswith(" -1"):
                rows.append(line[13:49])
            elif line.startswith("  100CL"):
                time = float(line[12:24])
            elif line.startswith(" -4  DISP"):
                rows = []
            elif rows is not None and line.startswith(" -3"):
                seen += 1
                last, rows = (time, rows[:n]), None
                if seen % SHOWN == 0:
                    out.append(last)
        if seen % SHOWN:
            out.append(last)
    return [(time, np.array([[float(row[i:i + 12]) for i in (0, 12, 24)] for row in rows])) for time, rows in out]


def _reached(run: ProgramRun, case: OverloadCase) -> str:
    """How far CalculiX got, from its record of the increments it settled."""
    got = re.findall(r"^\s*(\d+)\s+\d+\s+\d+\s+\d+\s+\S+\s+(\S+)\s+\S+\s*$", (run.folder / "run.sta").read_text(), re.M)
    step, share = (int(got[-1][0]), float(got[-1][1])) if got else (1, 0.0)
    if share >= 1 and step < len(case.stages):
        step, share = step + 1, 0.0
    name, times, _ = case.stages[step - 1]
    if name == OVER:
        return f"at {share * times:.2f} times the load, short of {times:g}"
    return f"at {share:.0%} of the load" if name == WORKING else "as the load was taken off"


def _solve(run: ProgramRun, case: OverloadCase, text: str) -> str:
    """What CalculiX printed of the input `text`; where it stopped short, how far it had got is in the error."""
    (run.folder / "run.inp").write_text(text)
    try:
        run.do("ccx", "-i", "run")
    except ProgramError as err:
        if not (run.folder / "run.sta").exists():
            raise
        why = ": the part gives way there, or the solve cannot follow it further" if err.code == "program-unsettled" else ""
        raise ProgramError(f"{err}. It stopped {_reached(run, case)}{why}", code=err.code) from None
    return (run.folder / "run.dat").read_text()


def _astray(case: OverloadCase, moved: np.ndarray, times: float = 1.0) -> tuple:
    """Whether the faces moved are where they were moved to; none are: ()."""
    off = [abs(float((pull * moved).sum()) - times * far) / (times * far) for far, pull in case.pushes]
    if (on := ~np.isnan(case.moves)).any():
        asked = times * case.moves[on]
        off.append(float(np.abs(moved[on] - asked).max()) / max(float(np.abs(asked).max()), 1e-300))
    return (Settled("the share of their way the moved faces are out by:", max(off), REACHED),) if off else ()


def _unmet(case: OverloadCase, pull: np.ndarray, moved: np.ndarray, times: float = 1.0) -> float:
    """What is left (N) of `times` the loads on the part `moved` as it is, and the `pull` (3,) of all that holds or moves it."""
    return float(np.linalg.norm(pull + times * case.pushed(moved)))


CARRYING = "the share of the load its holds do not carry:"


def overloaded(case: OverloadCase, *, timeout: float = 7200.0) -> Answer:
    """`case` solved: an `Answer` whose value is name -> `LoadStage` for each of `case.stages`."""
    def work(run: ProgramRun) -> Answer:
        printed = _solve(run, case, deck(case))
        moved, strains = (_tables(printed, k) for k in ("displacements", "equivalent plastic strain"))
        stages, (_, held, moving, sizes) = case.stages, _pulls(printed, case)
        if not len(moved) == len(held) == len(strains) == len(stages):
            raise ProgramError(f"CalculiX printed {len(moved)} of {len(stages)} steps", code="program-unsettled")
        got, out = {}, 0.0
        for (name, times, _), u, strain, pull in zip(stages, moved, strains, held + moving):
            got[name] = LoadStage(u[:, 1:], strain[:, 2].reshape(-1, 4))
            out = max(out, _unmet(case, pull, u[:, 1:], times) / max(sizes.max(), 1e-300))
        astray = [sign for name, times, _ in stages if times for sign in _astray(case, got[name].moved, times)]
        return Answer(got, (Settled(CARRYING, out, CARRIED), *astray))
    return CALCULIX.ask(work, timeout=timeout)


def followed(case: OverloadCase, closely: float = 1.0, *, timeout: float = 7200.0) -> Answer:
    """The whole way of the faces `case` moves, its other loads coming on in step: an `Answer` whose value is the `Followed`. `closely`:
    the share of the way to look at in smaller steps."""
    def work(run: ProgramRun) -> Answer:
        printed = _solve(run, case, way_deck(case, closely))
        at, held, force, sizes = _pulls(printed, case)
        shapes = _shapes(run.folder / "run.frd", len(case.mesh.points))
        if not len(at) or not shapes or min(at[-1], shapes[-1][0]) < 1 - 1e-5:
            raise ProgramError("CalculiX printed no more than a part of the way", code="program-unsettled")
        out = _unmet(case, held[-1] + force[-1], shapes[-1][1]) / max(sizes.max(), 1e-300)
        way = Followed(np.append(0.0, at), np.vstack([np.zeros(3), force]), tuple(shapes))
        return Answer(way, (Settled(CARRYING, out, CARRIED), *_astray(case, shapes[-1][1])))
    return CALCULIX.ask(work, timeout=timeout)


__all__ = ["CALCULIX", "OFF", "OVER", "Followed", "LoadStage", "OverloadCase", "WORKING", "deck", "followed", "overloaded",
           "way_deck"]
