"""A `FlowCase` as the files OpenFOAM reads: its mesh (`poly_mesh`), its boundary and starting values, its schemes. Pure
Python and numpy; nothing here runs a program.

The mesh is written cell for cell, so a result reads straight back onto it: cells are only renumbered to keep
neighbours close (`Topology.order`), and each patch keeps its faces' order."""
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import reverse_cuthill_mckee

from aicad.analysis.facets import AnalysisError
from aicad.analysis.field_mesh import FieldMesh
from aicad.kits.flow.mesh_geometry import SIDES, corners
from aicad.kits.flow.case import FlowCase, FlatSide, Inlet, Mirror, Outlet, WallSide

KELVIN = 273.15
PRANDTL_T = 0.85  # how much better eddies carry momentum than heat, near a wall
ATMOSPHERE = 1e5  # Pa, under a pressure a program wants absolute: a fluid of constant density does not feel it
C_MU = 0.09  # the k-omega SST model's constant, in ω from k and a length


@dataclass(frozen=True, eq=False)
class Topology:
    """A mesh's faces as a finite-volume program wants them: `faces` (n, 4) (a triangle's last is −1), inner ones
    first, then each patch's in its own order from `starts[name]`; `owner` of each face and `neighbour` of each inner
    one; `order[i]` the mesh's cell that is the program's cell i, `rank` the other way round."""

    faces: np.ndarray
    owner: np.ndarray
    neighbour: np.ndarray
    starts: dict
    order: np.ndarray
    rank: np.ndarray


def _four(nodes) -> np.ndarray:
    """Faces as four columns, a triangle's last −1 (in a patch of quads it names its last corner twice)."""
    if nodes.shape[1] == 3:
        return np.column_stack([nodes, np.full(len(nodes), -1)])
    out = np.array(nodes)
    out[out[:, 3] == out[:, 2], 3] = -1
    return out


def _keys(faces) -> np.ndarray:
    """Each face as one sortable value, whatever node it starts at and way it turns."""
    s = np.sort(faces, axis=1)
    return np.ascontiguousarray(s).view([("", s.dtype)] * 4).ravel()


def topology(mesh: FieldMesh) -> Topology:
    """`mesh`'s faces, owners and neighbours; `bad-analysis` for a boundary face no patch has, or two do."""
    faces, cells, base = [], [], 0
    for kind, nodes in mesh.cells.items():
        for side in SIDES[kind]:
            faces.append(_four(nodes[:, side]))
            cells.append(np.arange(base, base + len(nodes)))
        base += len(nodes)
    faces, cells = np.concatenate(faces), np.concatenate(cells)
    keys = _keys(faces)
    by = np.argsort(keys, kind="stable")
    same = np.zeros(len(by), bool)
    same[1:] = keys[by][1:] == keys[by][:-1]
    second = by[same]
    first = by[np.flatnonzero(same) - 1]
    # cells renumbered so neighbours are close: a smaller matrix band, a faster solve
    n = mesh.size("cells")
    a, b = cells[first], cells[second]
    graph = coo_matrix((np.ones(2 * len(a), np.int8), (np.r_[a, b], np.r_[b, a])), shape=(n, n)).tocsr()
    order = np.asarray(reverse_cuthill_mckee(graph, symmetric_mode=True))
    rank = np.empty(n, np.int64)
    rank[order] = np.arange(n)
    a, b = rank[a], rank[b]
    inner = np.where((a < b)[:, None], faces[first], faces[second])  # each outward from its lower cell
    low, high = np.minimum(a, b), np.maximum(a, b)
    at = np.lexsort((high, low))
    alone = np.ones(len(by), bool)
    alone[same] = False
    alone[np.flatnonzero(same) - 1] = False
    outer = by[alone]  # sorted by key
    outer_keys = keys[outer]
    all_faces, owner, starts, count, used = [inner[at]], [low[at]], {}, len(at), 0
    for name, patch in mesh.patches.items():
        starts[name] = count
        mine = _four(corners(patch))
        k = _keys(mine)
        i = np.minimum(np.searchsorted(outer_keys, k), max(len(outer_keys) - 1, 0))
        if len(k) and not (outer_keys[i] == k).all():
            raise AnalysisError(f"patch {name!r} has {int((outer_keys[i] != k).sum())} faces that are not on the "
                                f"outside of the mesh")
        all_faces.append(faces[outer[i]])
        owner.append(rank[cells[outer[i]]])
        count += len(k)
        used += len(np.unique(i))
    if used != len(outer) or count - len(at) != len(outer):
        raise AnalysisError(f"each of the mesh's {len(outer)} outside faces belongs to one patch; its patches have "
                            f"{count - len(at)} ({used} different)")
    return Topology(np.concatenate(all_faces), np.concatenate(owner), high[at], starts, order, rank)


def head(kind: str, name: str) -> str:
    return f"FoamFile {{ version 2.0; format ascii; class {kind}; object {name}; }}\n"


def _list(values) -> str:
    v = np.asarray(values)
    if v.ndim == 1:
        body = "\n".join(map(repr, v.tolist()))
    else:
        body = "\n".join("(" + " ".join(map(repr, r)) + ")" for r in v.tolist())
    return f"{len(v)}\n(\n{body}\n)\n"


def poly_mesh(folder: Path, case: FlowCase, top: Topology) -> None:
    """`case.mesh` in `folder` (constant/polyMesh), in metres."""
    folder.mkdir(parents=True, exist_ok=True)
    mesh = case.mesh
    (folder / "points").write_text(head("vectorField", "points") + _list(mesh.points * 1e-3))
    tri = top.faces[:, 3] < 0
    rows = [f"3({a} {b} {c})" if t else f"4({a} {b} {c} {d})" for (a, b, c, d), t in zip(top.faces.tolist(), tri)]
    (folder / "faces").write_text(head("faceList", "faces") + f"{len(rows)}\n(\n" + "\n".join(rows) + "\n)\n")
    (folder / "owner").write_text(head("labelList", "owner") + _list(top.owner))
    (folder / "neighbour").write_text(head("labelList", "neighbour") + _list(top.neighbour))
    kinds = {FlatSide: "empty", WallSide: "wall", Mirror: "symmetry"}
    rows = [f"{name} {{ type {kinds.get(type(case.boundaries[name]), 'patch')}; nFaces {len(p)}; "
            f"startFace {top.starts[name]}; }}" for name, p in mesh.patches.items()]
    (folder / "boundary").write_text(head("polyBoundaryMesh", "boundary") + f"{len(rows)}\n(\n" + "\n".join(rows)
                                     + "\n)\n")


def _value(v, shift: float = 0.0) -> str:
    """A boundary or cell value: uniform, or one per face or cell."""
    a = np.asarray(v, float) + shift
    kind = "vector" if a.shape[-1:] == (3,) and (a.ndim == 2 or a.size == 3) else "scalar"
    if a.ndim == (1 if kind == "vector" else 0):
        return "uniform " + (f"({' '.join(map(repr, a.tolist()))})" if kind == "vector" else repr(float(a)))
    return f"nonuniform List<{kind}> {_list(a)}"


def _speed(b: Inlet) -> float:
    return float(np.sqrt((np.atleast_2d(b.velocity) ** 2).sum(axis=1).mean()))


def _eddies(b: Inlet) -> tuple:
    """`(k, ω)` of an inlet's turbulence, m²/s² and 1/s."""
    k = 1.5 * (b.intensity * _speed(b)) ** 2
    return k, np.sqrt(k) / (C_MU ** 0.25 * b.scale * 1e-3)


def carried(case: FlowCase) -> bool:
    """Whether the flow carries heat that does not change it: OpenFOAM's Boussinesq solvers do not settle on tetrahedra
    with a flow through them, so such a case goes to its solver of fluids with a density of their own, held constant."""
    return case.thermal and not case.buoyant


def pressure_out(case: FlowCase, pascals):
    """A gauge pressure (Pa) as the case's program counts it."""
    return np.asarray(pascals) + ATMOSPHERE if carried(case) else np.asarray(pascals) / case.fluid.density


def pressure_in(case: FlowCase, value):
    """The gauge pressure (Pa) of a program's `value`."""
    return value - ATMOSPHERE if carried(case) else value * case.fluid.density


def _boundary(field: str, b, case: FlowCase) -> str:
    """What `field` does at the boundary `b`, in OpenFOAM's words."""
    if isinstance(b, FlatSide):
        return "type empty;"
    if isinstance(b, Mirror):
        return "type symmetry;"
    wall, inlet = isinstance(b, WallSide), isinstance(b, Inlet)
    calculated = f"type calculated; value {_value(0.0)};"
    if field == "U":
        if inlet:
            return f"type fixedValue; value {_value(b.velocity)};"
        if wall:
            return "type noSlip;" if b.velocity is None else f"type fixedValue; value {_value(b.velocity)};"
        return f"type inletOutlet; inletValue {_value((0, 0, 0))}; value {_value((0, 0, 0))};"
    if field == "p":
        if isinstance(b, Outlet):
            return f"type fixedValue; value {_value(pressure_out(case, b.pressure))};"
        return calculated if case.buoyant else "type zeroGradient;"
    if field == "p_rgh":
        if isinstance(b, Outlet):
            return f"type fixedValue; value {_value(b.pressure / case.fluid.density)};"
        return f"type fixedFluxPressure; rho rhok; value {_value(0.0)};"
    if field == "T":
        t = b.temperature
        if t is not None:
            return f"type fixedValue; value {_value(t, KELVIN)};"
        if wall and b.flux is not None:
            if carried(case):
                return (f"type externalWallHeatFluxTemperature; mode flux; q {_value(b.flux)}; kappaMethod fluidThermo; "
                        f"value {_value(case.fluid.reference + KELVIN)};")
            return f"type fixedGradient; gradient {_value(np.asarray(b.flux) / case.fluid.conductivity)};"
        return "type zeroGradient;"
    if field == "k":
        if inlet:
            return f"type fixedValue; value {_value(_eddies(b)[0])};"
        return f"type fixedValue; value {_value(1e-12)};" if wall else "type zeroGradient;"
    if field == "omega":
        if inlet:
            return f"type fixedValue; value {_value(_eddies(b)[1])};"
        return f"type omegaWallFunction; value {_value(1.0)};" if wall else "type zeroGradient;"
    if field == "nut":
        return f"type nutUSpaldingWallFunction; value {_value(0.0)};" if wall else calculated
    kind = "compressible::alphatJayatilleke" if carried(case) else "alphatJayatilleke"
    return f"type {kind}WallFunction; Prt {PRANDTL_T}; value {_value(0.0)};" if wall and case.turbulent else calculated


DIMENSIONS = {"U": "0 1 -1 0 0 0 0", "p": "0 2 -2 0 0 0 0", "p_rgh": "0 2 -2 0 0 0 0", "T": "0 0 0 1 0 0 0",
              "k": "0 2 -2 0 0 0 0", "omega": "0 0 -1 0 0 0 0", "nut": "0 2 -1 0 0 0 0", "alphat": "0 2 -1 0 0 0 0"}


CARRIED = {"p": "1 -1 -2 0 0 0 0", "alphat": "1 -1 -1 0 0 0 0"}  # where the density is in the equations


def fields_of(case: FlowCase) -> tuple:
    return ("U", "p", *(("T",) if case.thermal else ()),
            *(("alphat",) if case.buoyant or case.thermal and case.turbulent else ()), *(("p_rgh",) if case.buoyant else ()),
            *(("k", "omega", "nut") if case.turbulent else ()))


def _starting(case: FlowCase) -> dict:
    """Each field's cell values to begin from: `case.start`'s, else its first inlet's."""
    inlets = [b for b in case.boundaries.values() if isinstance(b, Inlet)]
    warm = [t for b in case.boundaries.values() if (t := b.temperature) is not None]
    out = {"U": np.atleast_2d(inlets[0].velocity).mean(axis=0) if inlets else np.zeros(3), "p": pressure_out(case, 0.0), "p_rgh": 0.0,
           "T": (float(np.mean([np.mean(t) for t in warm])) if warm else case.fluid.reference) + KELVIN,
           "nut": 0.0, "alphat": 0.0}
    if case.turbulent:
        out["k"], out["omega"] = _eddies(inlets[0]) if inlets else (1e-4, 1.0)
    s = case.start
    if s is not None:
        out["U"] = s.velocity.values
        out["p"] = out["p_rgh"] = pressure_out(case, s.pressure.values)
        if s.temperature is not None:
            out["T"] = s.temperature.values + KELVIN
        out.update(s.extra)
    return out


def control(case: FlowCase, steps: int) -> str:
    """The program's own settings: a settled solve goes on from the last iteration written, up to `steps`."""
    app = solver_of(case)
    c = case.clock
    if c is None:
        run = f"endTime {steps}; deltaT 1; writeControl timeStep; writeInterval {steps};"
    else:
        run = (f"endTime {c.end!r}; deltaT {c.step / 10!r}; adjustTimeStep yes; maxCo {c.courant!r}; "
               f"maxDeltaT {c.step!r}; writeControl adjustableRunTime; writeInterval {c.every!r};")
    return (f"application {app}; startFrom latestTime; startTime 0; stopAt endTime; {run} purgeWrite 0; "
            f"writeFormat ascii; writePrecision 12; writeCompression off; timeFormat general; timePrecision 9; "
            f"runTimeModifiable false;\n")


def _schemes(case: FlowCase) -> str:
    """Second order in space (and in time): a first-order scheme's own smearing reads as viscosity. A slope is fitted to the
    cells round (least squares): summed over a cell's faces (Gauss) it is off by a share of itself on tetrahedra, however
    fine they are, and a body's pressure drag with it (a sphere's read 7% high). The velocity's own slope only corrects
    what is carried, and stays Gauss's: fitted, it is not bounded and the solve runs away. A settled flow is carried from upstream (`leans`), as an unsteady
    laminar one, whose steps are short, need not be: midway between cells, it rings where they are large and never settles."""
    ahead = "bounded " if case.clock is None else ""
    time = "steadyState" if case.clock is None else "backward"
    leans = case.turbulent or case.clock is None
    warm = "Gauss linearUpwind grad(h)" if leans else "Gauss linear"
    flow = "Gauss linearUpwind grad(U)" if leans else "Gauss linear"
    return (f"ddtSchemes {{ default {time}; }}\ngradSchemes {{ default leastSquares; grad(U) Gauss linear; }}\n"
            f"divSchemes {{ default none; div(phi,U) {ahead}{flow}; div(phi,T) {ahead}Gauss linear; "
            f"div(phi,k) {ahead}Gauss upwind; div(phi,omega) {ahead}Gauss upwind; "
            f"div((nuEff*dev2(T(grad(U))))) Gauss linear; div(phi,h) {ahead}{warm}; div(phi,K) {ahead}Gauss linear; "
            f"div(((rho*nuEff)*dev2(T(grad(U))))) Gauss linear; }}\n"
            f"laplacianSchemes {{ default Gauss linear corrected; }}\ninterpolationSchemes {{ default linear; }}\n"
            f"snGradSchemes {{ default corrected; }}\nwallDist {{ method meshWave; }}\n")


def _solution(case: FlowCase) -> str:
    p = "p_rgh" if case.buoyant else "p"
    tol = case.tolerance
    solvers = (f'solvers {{ "({p}|{p}Final)" {{ solver GAMG; smoother DICGaussSeidel; tolerance {tol / 100!r}; '
               f'relTol 0.05; }} "(U|T|h|k|omega|UFinal|TFinal|hFinal|kFinal|omegaFinal)" {{ solver PBiCGStab; '
               f'preconditioner DILU; tolerance {tol / 100!r}; relTol 0.05; }} }}\n')
    has_outlet = any(isinstance(b, Outlet) for b in case.boundaries.values())
    ref = "" if has_outlet else " pRefCell 0; pRefValue 0;"
    if case.clock is not None:
        return (solvers + f"PIMPLE {{ nOuterCorrectors 2; nCorrectors 2; nNonOrthogonalCorrectors 1;{ref} }}\n"
                "relaxationFactors { equations { \".*\" 1; } }\n")
    heat = f" {'T' if case.buoyant else 'h'} {tol!r};" if case.thermal else ""
    eddies = f" k {tol!r}; omega {tol!r};" if case.turbulent else ""
    relax = ("relaxationFactors { fields { p_rgh 0.7; } equations { U 0.3; T 0.7; \"(k|omega)\" 0.5; } }\n"
             if case.buoyant else
             "relaxationFactors { equations { U 0.9; \"(h|k|omega)\" 0.9; } }\n" if not case.turbulent else
             "relaxationFactors { equations { U 0.8; h 0.9; \"(k|omega)\" 0.7; } }\n")
    return (solvers + f"SIMPLE {{ consistent {'no' if case.buoyant else 'yes'}; nNonOrthogonalCorrectors 1;{ref} "
            f"residualControl {{ {p} {tol!r}; U {tol!r};{heat}{eddies} }} }}\n" + relax)


def solver_of(case: FlowCase) -> str:
    """The OpenFOAM program that solves `case`."""
    if carried(case):
        return "rhoSimpleFoam" if case.clock is None else "rhoPimpleFoam"
    return {(False, False): "simpleFoam", (False, True): "pimpleFoam", (True, False): "buoyantBoussinesqSimpleFoam",
            (True, True): "buoyantBoussinesqPimpleFoam"}[case.buoyant, case.clock is not None]


def write_case(folder: Path, case: FlowCase, top: Topology, *, steps: int = 3000, cores: int = 1) -> None:
    """Everything OpenFOAM reads for `case`, in `folder`."""
    poly_mesh(folder / "constant" / "polyMesh", case, top)
    f = case.fluid
    heat = (f"beta {f.expansion!r}; TRef {f.reference + KELVIN!r}; Pr {f.prandtl!r}; Prt {PRANDTL_T};\n" if case.buoyant
            else "")
    model = ("simulationType RAS; RAS { RASModel kOmegaSST; turbulence on; printCoeffs off; }\n" if case.turbulent
             else "simulationType laminar;\n")
    texts = {"constant/transportProperties": f"transportModel Newtonian; nu {f.kinematic!r};\n{heat}",
             "constant/turbulenceProperties": model, "system/controlDict": control(case, steps),
             "system/fvSchemes": _schemes(case), "system/fvSolution": _solution(case),
             "system/decomposeParDict": f"numberOfSubdomains {cores}; method hierarchical; coeffs {{ n ({cores} 1 1); order xyz; }}\n"}
    if carried(case):
        texts["constant/thermophysicalProperties"] = (
            "thermoType { type heRhoThermo; mixture pureMixture; transport const; thermo hConst; equationOfState rhoConst; "
            "specie specie; energy sensibleEnthalpy; }\n"
            f"mixture {{ specie {{ molWeight 28.96; }} equationOfState {{ rho {f.density!r}; }} "
            f"thermodynamics {{ Cp {f.heat_capacity!r}; Hf 0; }} transport {{ mu {f.viscosity!r}; Pr {f.prandtl!r}; }} }}\n")
    (folder / "system").mkdir(exist_ok=True)
    for name, text in texts.items():
        (folder / name).write_text(head("dictionary", name.split("/")[1]) + text)
    (folder / "constant" / "g").write_text(head("uniformDimensionedVectorField", "g") + "dimensions [0 1 -2 0 0 0 0]; "
                                           f"value ({' '.join(map(repr, map(float, case.gravity)))});\n")
    begin = _starting(case)
    (folder / "0").mkdir(exist_ok=True)
    for name in fields_of(case):
        start = begin[name]
        if isinstance(start, np.ndarray) and len(start) == case.mesh.size("cells") and start.shape != (3,):
            start = start[top.order]
        rows = "\n".join(f"{p} {{ {_boundary(name, b, case)} }}" for p, b in case.boundaries.items())
        (folder / "0" / name).write_text(
            head("volVectorField" if name == "U" else "volScalarField", name)
            + f"dimensions [{(CARRIED if carried(case) else {}).get(name, DIMENSIONS[name])}];\ninternalField {_value(start)};\nboundaryField\n{{\n{rows}\n}}\n")
