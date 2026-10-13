"""Scratch harness (R2 feasibility, holds_solver): build examples/router without its checks, then run only the
declarations a probe gives on the root node, as `kernel.measure.run_checks` would (same context variables).

Read-only on the codebase: the Router class is loaded from the r2-feas worktree and subclassed here; nothing under
src/, tests/ or examples/ is written except the build cache the CLI itself keeps (examples/router/.aicad/cache,
gitignored) when CACHE is "project". Default: a scratch cache under $R2_CACHE (else none: a cold build)."""
import os
import sys
import time
from pathlib import Path

WT = Path("/Users/danibytes/workspace/aicad/.claude/worktrees/r2-feas")
ROUTER = WT / "examples" / "router"


def load_router():
    from aicad.project import load_part_class

    return load_part_class("parts/router.py", root=ROUTER)


def build(part, *, checks=False, cache_dir=None):
    """`aicad.build(part)` under the router project's profile and imports; returns (result, seconds)."""
    import aicad
    from aicad.cache import BuildCache
    from aicad.profile import find_profile
    from aicad.project import _project_imports

    cache = BuildCache(Path(cache_dir)) if cache_dir else None
    with _project_imports(ROUTER):
        profile = find_profile(ROUTER)
        t0 = time.perf_counter()
        res = aicad.build(part, profile, checks=checks, cache=cache)
        return res, time.perf_counter() - t0, profile


def run_root(built, profile, part):
    """Run the root node's own checks() only (the probe's declarations), under run_checks' context variables."""
    from aicad.checks import _MASS
    from aicad.kernel.connections import _GRAPHS
    from aicad.kernel.mass import MassReader
    from aicad.kernel.measure import _UNITS, _run_part, aicad_errors_only
    from aicad.kernel.units import _VIEWS
    from aicad.profile import using
    from aicad.project import _project_imports

    with _project_imports(ROUTER), using(profile):
        tokens = (_UNITS.set({}), _GRAPHS.set({}), _VIEWS.set({}), _MASS.set(MassReader(built, profile)))
        try:
            return _run_part(built, profile, aicad_errors_only)
        finally:
            _UNITS.reset(tokens[0])
            _GRAPHS.reset(tokens[1])
            _VIEWS.reset(tokens[2])
            _MASS.reset(tokens[3])
