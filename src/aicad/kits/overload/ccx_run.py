"""Running CalculiX (`CALCULIX`, an outside program: `aicad.analysis.program`) on one part loaded past its elastic limit:
an `OverloadCase` written as CalculiX's input, its movements and plastic strains read back on the case's own mesh. The
solve follows the part as it moves (large movements, large strains), a pressure turning with the face it presses on.

The answer is held to one test CalculiX does not make itself: what holds the part must carry what was put on it, worked
out here from the loads and the part as it ends up. A load that went to a wrong face, or none, does not pass for a strong part.

Pure Python and numpy: never imports OCP or `aicad.kernel`."""
import re
from dataclasses import dataclass, replace

import numpy as np

from aicad.analysis import elements as el
from aicad.analysis.program import Answer, Program, ProgramError, ProgramRun, Settled
from aicad.kits.solid.solid_loads import PressureLoad
from aicad.structure.frame import usable_cores

CALCULIX = Program(
    "CalculiX", "ccx", asks=("-v",), says=r"Version (\S+)", tried=("2.21",),
    install="Ubuntu: apt install calculix-ccx; macOS: brew install costerwi/homebrew-calculix/calculix-ccx",
    failed=r"\*ERROR.{0,400}",
    unsettled=r"increment size smaller than minimum|max\. # of increments reached|too many cutbacks",
    environment={"OMP_NUM_THREADS": str(min(4, usable_cores()))})
FACES = np.array(((0, 1, 2), (0, 3, 1), (1, 3, 2), (2, 3, 0)))  # a tet's faces 1 to 4, as CalculiX numbers them
INCREMENTS = 400  # of the load, at most
CARRIED = 1e-3  # the share of the load the holds may be out by: what is read back has 7 digits
WORKING, OFF, OVER = "under the load", "with the load taken off", "at the margin"


@dataclass(frozen=True, eq=False)
class OverloadCase:
    """One part `mesh` (`elements.TetMesh`, one body), the nodes `held` (numbers) fast, under `loads` (`solid.solid_loads`)
    and `rise` K hotter than drawn. `modulus` (MPa), `poisson`, `expansion` (1/K); `curve` ((true stress MPa, plastic
    strain), ...), flat past its last point. Solved under the loads, with them taken off, then at `margin` times them."""

    mesh: el.TetMesh
    held: np.ndarray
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
        return sum((load.forces(self.mesh, None) for load in self.loads if not isinstance(load, PressureLoad)), none)

    def pushed(self, moved: np.ndarray) -> np.ndarray:
        """The whole force (3,) of the loads on the part `moved` (n, 3) as it is."""
        now = replace(self.mesh, points=self.mesh.points + moved)
        turned = sum((load.forces(now, None).sum(axis=0) for load in self.loads if isinstance(load, PressureLoad)),
                     np.zeros(3))
        return self.dead.sum(axis=0) + turned


@dataclass(frozen=True, eq=False)
class LoadStage:
    """The part at the end of one step: `moved` (n, 3) mm and `strain` (m, 4), the plastic strain at each tet's four
    points, all it has yielded by until then."""

    moved: np.ndarray
    strain: np.ndarray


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


def deck(case: OverloadCase) -> str:
    """`case` as CalculiX's input."""
    dead, pressed = case.dead, _pressed(case)
    lines = ["*NODE, NSET=ALL", *_rows(case.mesh.points, "%d, %.12g, %.12g, %.12g"),
             "*ELEMENT, TYPE=C3D10, ELSET=PART", *_rows(case.mesh.tets + 1, "%d" + ", %d" * 10),
             "*NSET, NSET=HELD", *(f"{i + 1}," for i in case.held.tolist()),
             "*MATERIAL, NAME=METAL", "*ELASTIC", f"{case.modulus:.9g}, {case.poisson:.9g}",
             "*PLASTIC", *(f"{stress:.9g}, {strain:.9g}" for stress, strain in case.curve)]
    if case.rise:
        lines += ["*EXPANSION, ZERO=0", f"{case.expansion:.9g}"]
    lines += ["*SOLID SECTION, ELSET=PART, MATERIAL=METAL", "*BOUNDARY", "HELD, 1, 3"]
    if case.rise:
        lines += ["*INITIAL CONDITIONS, TYPE=TEMPERATURE", "ALL, 0"]
    for _, times, hot in case.stages:
        lines += [f"*STEP, NLGEOM, INC={INCREMENTS}", "*STATIC", "0.1, 1, 1e-6, 0.25"]
        if dead.any():
            lines += ["*CLOAD", *(f"{i + 1}, {k + 1}, {times * dead[i, k]:.12g}" for i, k in np.argwhere(dead).tolist())]
        if pressed:
            lines += ["*DLOAD", *(f"{tet}, P{face}, {times * p:.12g}" for tet, face, p in pressed)]
        if case.rise:
            lines += ["*TEMPERATURE", f"ALL, {hot * case.rise:.9g}"]
        lines += [f"*NODE PRINT, NSET=ALL, FREQUENCY={INCREMENTS}", "U", f"*NODE PRINT, NSET=HELD, FREQUENCY={INCREMENTS}",
                  "RF", f"*EL PRINT, ELSET=PART, FREQUENCY={INCREMENTS}", "PEEQ", "*END STEP"]
    return "\n".join(lines) + "\n"


def _tables(text: str, kind: str) -> list:
    """The numbers of each table of `kind` (how its heading begins) in what CalculiX printed, one a step."""
    text = re.sub(r"(\d)([+-]\d{3})\b", r"\1E\2", text)  # Fortran leaves the E out of an exponent of three digits
    blocks = re.findall(rf"^ {kind}[^\n]*\n\s*\n((?:[ \t]+-?\d[^\n]*\n)+)", text, re.M)
    return [np.array(b.split(), float).reshape(b.count("\n"), -1) for b in blocks]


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


def overloaded(case: OverloadCase, *, timeout: float = 7200.0) -> Answer:
    """`case` solved: an `Answer` whose value is name -> `LoadStage` for each of `case.stages`."""
    def work(run: ProgramRun) -> Answer:
        (run.folder / "run.inp").write_text(deck(case))
        try:
            run.do("ccx", "-i", "run")
        except ProgramError as err:
            if err.code != "program-unsettled" or not (run.folder / "run.sta").exists():
                raise
            raise ProgramError(f"{err}. It stopped {_reached(run, case)}: the part gives way there, or the solve cannot "
                               f"follow it further", code=err.code) from None
        printed = (run.folder / "run.dat").read_text()
        moved, pulls, strains = (_tables(printed, k) for k in ("displacements", "forces", "equivalent plastic strain"))
        stages = case.stages
        if not len(moved) == len(pulls) == len(strains) == len(stages):
            raise ProgramError(f"CalculiX printed {len(moved)} of {len(stages)} steps", code="program-unsettled")
        got, out = {}, 0.0  # `out`: a `pull` is what the holds push back with
        size = max(float(np.abs(p[:, 1:]).sum()) for p in pulls)
        for (name, times, _), u, pull, strain in zip(stages, moved, pulls, strains):
            got[name] = LoadStage(u[:, 1:], strain[:, 2].reshape(-1, 4))
            left = pull[:, 1:].sum(axis=0) + times * case.pushed(u[:, 1:])
            out = max(out, float(np.linalg.norm(left)) / max(size, 1e-300))
        return Answer(got, (Settled("the share of the load its holds do not carry:", out, CARRIED),))
    return CALCULIX.ask(work, timeout=timeout)


__all__ = ["CALCULIX", "OFF", "OVER", "OverloadCase", "LoadStage", "WORKING", "deck", "overloaded"]
