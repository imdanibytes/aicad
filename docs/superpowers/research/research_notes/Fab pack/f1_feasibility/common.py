"""Shared helpers for the F1 feasibility prototypes: build the router once without checks, with load figures."""
import os
import pickle
import subprocess
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[6]
ROUTER = REPO / "examples/router/parts/router.py"


def load() -> str:
    """`uptime`'s load averages (1, 5, 15 min)."""
    return "load %.2f %.2f %.2f" % os.getloadavg()


_BUILT = {}


def router(checks: bool = False):
    """The router's BuildResult, built once per process without checks; prints its time and the load."""
    if checks in _BUILT:
        return _BUILT[checks]
    from aicad.project import build_file

    l0 = load()
    t = time.perf_counter()
    result = build_file(str(ROUTER), checks=checks)
    dt = time.perf_counter() - t
    print(f"[router build checks={checks}: {dt:.1f}s; before {l0}; after {load()}]", flush=True)
    assert result.built is not None, [str(d) for d in result.diagnostics[:3]]
    _BUILT[checks] = result
    return result


def timed(label, fn, *a, **k):
    l0 = load()
    t = time.perf_counter()
    out = fn(*a, **k)
    dt = time.perf_counter() - t
    print(f"[{label}: {dt:.3f}s; {l0}]", flush=True)
    return out, dt


def box(shape):
    """(xmin, ymin, zmin, xmax, ymax, zmax): OCP 8.0.1 cannot return Bnd_Box.Get() (Bnd_Box::Limits unregistered)."""
    from OCP.BRepBndLib import BRepBndLib
    from OCP.Bnd import Bnd_Box

    b = Bnd_Box()
    BRepBndLib.Add_s(shape, b)
    lo, hi = b.CornerMin(), b.CornerMax()
    return (lo.X(), lo.Y(), lo.Z(), hi.X(), hi.Y(), hi.Z())
