"""Running OpenFOAM on a `FlowCase`: a separate program, found on this machine (`program`), run in a folder of its own that is
deleted after, its result read back as a `FlowResult` on the case's own mesh.

- **It never half-answers.** A settled solve that has not met `FlowCase.tolerance`, a program that stops with an error or runs
  past its time, or a result that is not finite is refused with a code and what the program said.
- **The answer names its maker**: the program and its version are in the `FlowResult` and belong in any key it is kept under
  (`version`).
- **Wall loads are read as the solver has them**: a wall face's pressure is its own boundary value, and its shear and heat
  come from the first cell's values across the distance to it, the same differences the solver balanced.

Pure Python and numpy: never imports OCP or `aicad.kernel`."""
import dataclasses
import os
import re
import shutil
import subprocess
import tempfile
from functools import lru_cache
from pathlib import Path

import numpy as np

from aicad.analysis.facets import AnalysisError
from aicad.analysis.field_mesh import Field
from aicad.analysis.mesh_geometry import cell_shapes, face_centres, face_vectors, total
from aicad.kits.flow.case import FlowCase, FlatSide, FlowResult, WallSide
from aicad.kits.flow.foam_write import (
    KELVIN,
    Topology,
    carried,
    control,
    fields_of,
    head,
    pressure_in,
    solver_of,
    topology,
    write_case,
)

SETTLED = re.compile(r"solution converged in (\d+) iterations")
RESIDUAL = re.compile(r"Solving for (\w+), Initial residual = ([-+.\deE]+|nan)")
ROUND, LOOKS = 50, 12  # a `steady` case is looked at every ROUND iterations, and taken on the mean of LOOKS
INSTALLED = "/usr/share/openfoam"  # where Ubuntu's package keeps the settings that a sourced installation names itself
ENVIRONMENT = {"OMP_NUM_THREADS": "1", "OMPI_ALLOW_RUN_AS_ROOT": "1", "OMPI_ALLOW_RUN_AS_ROOT_CONFIRM": "1"}


class FlowError(AnalysisError):
    """A flow solve that gave no answer: no program (`no-flow-solver`), not settled (`flow-unsettled`), or stopped
    (`flow-failed`)."""

    code = "flow-failed"


def _environment() -> dict:
    return {"WM_PROJECT_DIR": INSTALLED, **os.environ, **ENVIRONMENT}


def program(name: str) -> str:
    found = shutil.which(name)
    if found is None:
        raise FlowError(f"{name} is not on this machine: a detailed flow solve runs OpenFOAM, a separate program "
                        f"(Ubuntu: apt install openfoam)", code="no-flow-solver")
    return found


@lru_cache(maxsize=1)
def version() -> str:
    """The program's name and version, as it says them."""
    said = subprocess.run([program("simpleFoam"), "-help"], capture_output=True, text=True, timeout=60,
                          env=_environment()).stdout
    line = re.search(r"Using: (.*)", said) or re.search(r"Build: (.*)", said)
    return line.group(1).strip() if line else "OpenFOAM (version not said)"


def _run(folder: Path, command: list, timeout: float) -> str:
    try:
        done = subprocess.run(command, cwd=folder, capture_output=True, text=True, timeout=timeout,
                              env=_environment())
    except subprocess.TimeoutExpired:
        raise FlowError(f"{command[0]} ran past {timeout:g}s and was stopped", code="flow-unsettled") from None
    text = done.stdout + done.stderr
    if done.returncode != 0:
        fatal = re.search(r"FOAM FATAL.*?(?=\n\n\n|\Z)", text, re.S)
        raise FlowError(f"{Path(command[0]).name} stopped (exit {done.returncode}): "
                        f"{(fatal.group(0) if fatal else text[-600:]).strip()}")
    return text


def _array(text: str) -> np.ndarray:
    """A value as OpenFOAM writes it (what follows `uniform` or `nonuniform List<...>`)."""
    vector = "(" in text[text.find("(") + 1:]
    if text.startswith("uniform"):
        a = np.array(text.split(None, 1)[1].strip(" ()").split(), float)
        return a if len(a) > 1 else a[0]
    body = text[text.index("(") + 1:text.rindex(")")]
    a = np.array(body.replace("(", " ").replace(")", " ").split(), float)
    return a.reshape(-1, 3) if vector else a


def _read(path: Path, patches) -> tuple:
    """`(cell values, {patch: face values})` of a result file, a patch without values left out."""
    text = path.read_text()
    inner, _, outer = text.partition("boundaryField")
    inside = _array(inner[re.search(r"internalField\s+", inner).end():inner.rindex(";")].strip())
    at = {}
    for name in patches:
        found = re.search(rf"^\s*{re.escape(name)}\s*\{{", outer, re.M)
        block = outer[found.end():outer.index("}", found.end())]
        value = re.search(r"\bvalue\s+((?:non)?uniform[^;]*);", block)
        if value:
            at[name] = _array(value.group(1).strip())
    return inside, at


def _spread(value, n: int) -> np.ndarray:
    """A uniform value given to each of `n` cells or faces."""
    a = np.asarray(value, float)
    if a.shape == (3,) and n != 3 or a.ndim == 0 or (a.shape == (3,) and n == 3):
        return np.broadcast_to(a, (n, *a.shape)).copy() if a.ndim else np.full(n, float(a))
    return a


def _flow(folder: Path, case: FlowCase, top: Topology, iterations: int, residual: float, time: float | None) -> FlowResult:
    mesh, fluid = case.mesh, case.fluid
    got = {name: _read(folder / name, mesh.patches) for name in (*fields_of(case), "phi")}
    cell = {name: _spread(v[0], mesh.size("cells"))[top.rank] for name, v in got.items() if name != "phi"}
    if not all(np.isfinite(v).all() for v in cell.values()):
        raise FlowError(f"{solver_of(case)}'s result is not finite: it diverged", code="flow-unsettled")
    centres = cell_shapes(mesh)[1]
    pressure = "p_rgh" if case.buoyant else "p"
    traction, flux, surface, through = {}, {}, {}, {}
    for name, b in case.boundaries.items():
        n = len(mesh.patches[name])
        if isinstance(b, FlatSide) or not n:
            continue
        s = face_vectors(mesh, name)
        area = np.linalg.norm(s, axis=1)
        normal = s / area[:, None]
        own = top.order[top.owner[top.starts[name]:top.starts[name] + n]]
        gap = np.einsum("ij,ij->i", face_centres(mesh, name) - centres[own], normal) * 1e-3
        through[name] = Field(mesh, _spread(got["phi"][1].get(name, 0.0), n) / (fluid.density if carried(case) else 1.0), "m³/s", name)
        t_wall = None
        if case.thermal:
            t_wall = _spread(got["T"][1].get(name, 0.0), n)
            if name not in got["T"][1]:  # a given gradient is all the file says
                t_wall = cell["T"][own] + (0.0 if b.flux is None else b.flux) * gap / fluid.conductivity
            surface[name] = Field(mesh, t_wall - KELVIN, "°C", name)
        if not isinstance(b, WallSide):
            continue
        nu_t = _spread(got["nut"][1].get(name, 0.0), n) if case.turbulent else 0.0
        u_wall = _spread(got["U"][1].get(name, np.zeros(3)), n)
        slip = cell["U"][own] - u_wall
        slip -= np.einsum("ij,ij->i", slip, normal)[:, None] * normal
        p = pressure_in(case, _spread(got[pressure][1][name], n) if name in got[pressure][1] else cell[pressure][own])
        drag = np.broadcast_to(fluid.kinematic + nu_t, n)[:, None] * slip / gap[:, None]
        traction[name] = Field(mesh, (p[:, None] * normal + fluid.density * drag) * 1e-6, "N/mm²", name)
        if case.thermal:
            a_t = _spread(got["alphat"][1].get(name, 0.0) if "alphat" in got else 0.0, n) * (1.0 if carried(case) else fluid.density)
            k = fluid.conductivity + a_t * fluid.heat_capacity
            given = k * (t_wall - cell["T"][own]) / gap if b.flux is None else np.broadcast_to(b.flux, n)
            flux[name] = Field(mesh, given, "W/m²", name)
    return FlowResult(velocity=Field(mesh, cell["U"], "m/s", "cells"),
                pressure=Field(mesh, pressure_in(case, cell[pressure]), "Pa", "cells"),
                temperature=Field(mesh, cell["T"] - KELVIN, "°C", "cells") if case.thermal else None,
                traction=traction, flux=flux, surface_temperature=surface, through=through,
                extra={n: cell[n] for n in ("k", "omega", "nut", "alphat") if n in cell},
                solver=f"{solver_of(case)}, {version()}", iterations=iterations, residual=residual, time=time)


def solve(case: FlowCase, *, cores: int = 1, steps: int = 3000, timeout: float = 3600.0, each=None):
    """`case` solved: its settled `FlowResult`, or, with a `clock`, its `FlowResult` at each kept time in a tuple (`each(flow)`'s
    value of each in its place, where `each` is given: a long run's fields need not all be held). `steps` is the most
    iterations a settled solve may take, `cores` how many processes share it."""
    top = topology(case.mesh)
    with tempfile.TemporaryDirectory(prefix="aicad-flow-") as made:
        folder = Path(made)
        write_case(folder, case, top, steps=steps, cores=cores)
        if cores > 1:
            _run(folder, [program("decomposePar")], timeout)
        if case.clock is None:
            return _settled(folder, case, top, steps, cores, timeout)
        log = _solver(folder, case, cores, timeout)
        times = sorted((float(d.name), d) for d in folder.iterdir()
                       if re.fullmatch(r"[\d.]+(e-?\d+)?", d.name) and d.name != "0")
        out = []
        for t, d in times:
            flow = _flow(d, case, top, len(times), _worst(log), t)
            out.append(flow if each is None else each(flow))
        return tuple(out)


def _solver(folder: Path, case: FlowCase, cores: int, timeout: float) -> str:
    """The case's program run on `folder`, its results put together: what it said."""
    app = program(solver_of(case))
    if cores == 1:
        return _run(folder, [app], timeout)
    # unbound: each run would otherwise pin itself to the first cores, two flows at once to the same ones
    log = _run(folder, [program("mpirun"), "--oversubscribe", "--bind-to", "none", "-np", str(cores), app, "-parallel"],
               timeout)
    _run(folder, [program("reconstructPar"), *(["-latestTime"] if case.clock is None else [])], timeout)
    return log


def _worst(log: str) -> float:
    """The largest residual of the last step."""
    last = {}
    for name, value in RESIDUAL.findall(log[log.rfind("\nTime = "):]):
        last.setdefault(name, float(value))
    return max(last.values(), default=0.0)


def _agreed(looks: list) -> tuple:
    """The last of `looks` with what it does to each wall their mean, and how far the mean of their first half is from
    that of their second: in the net force on a wall or the net heat from it, as a share of all that wall's force or
    heat counted without its direction."""
    worst, means = 0.0, {}
    for kind in ("traction", "flux"):
        means[kind] = {}
        for name, field in getattr(looks[0], kind).items():
            values = np.array([getattr(f, kind)[name].values for f in looks])
            mean = means[kind][name] = dataclasses.replace(field, values=values.mean(axis=0))
            size = np.abs(mean.values) if mean.values.ndim == 1 else np.linalg.norm(mean.values, axis=1)
            half = len(looks) // 2
            drift = dataclasses.replace(field, values=values[:half].mean(axis=0) - values[half:].mean(axis=0))
            whole = max(total(dataclasses.replace(field, values=size)), 1e-300)
            worst = max(worst, float(np.abs(total(drift)).max()) / whole)
    return dataclasses.replace(looks[-1], **means), worst


def _settled(folder: Path, case: FlowCase, top: Topology, steps: int, cores: int, timeout: float) -> FlowResult:
    """The settled flow: by the program's own residuals, or, for a `steady` case, once nothing it does to a wall moves."""
    each = steps if case.steady is None else ROUND
    looks, moved = [], np.inf
    for end in range(each, steps + 1, each):
        (folder / "system" / "controlDict").write_text(head("dictionary", "controlDict") + control(case, end))
        log = _solver(folder, case, cores, timeout)
        at = max((d for d in folder.iterdir() if d.name.isdigit()), key=lambda d: int(d.name))
        flow = _flow(at, case, top, int(at.name), _worst(log), None)
        if SETTLED.search(log):
            return flow
        looks = [*looks, flow][-LOOKS:]
        if len(looks) == LOOKS:
            mean, moved = _agreed(looks)
            if moved <= case.steady:
                return dataclasses.replace(mean, trembles=moved)
    raise FlowError(f"{solver_of(case)} had not settled after {steps} iterations: its largest residual is "
                    f"{flow.residual:.2g} (asked for {case.tolerance:g})"
                    + ("" if case.steady is None else f", what it does to its walls still moves by {moved:.2g} of itself")
                    + "; a flow that never settles sheds eddies: solve it with a clock", code="flow-unsettled")
