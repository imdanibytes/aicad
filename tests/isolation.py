"""The suite's isolation guard: a test module (its tests, its fixtures, its import) must leave the process as it
found it, or a later module in the same worker sees a different interpreter than it does when run alone, and passes
alone but fails in the full parallel run.

What a module may not leave behind, checked when its last test has torn down and after it is imported:

- a module imported from an example project, a test fixture project or a temp dir, other than through aicad's
  project loader (`project._ProjectFinder`, whose modules carry `__aicad_sha256__` and are purged by the next build):
  `import parts.enclosed` with the example on `sys.path` left the repository's `parts` package in `sys.modules`, and
  a later build of a copy of the router then loaded the repository's `parts/router.py` in place of the copy's;
- a top-level import of a test file (`from test_stands import Lever`): a second copy of a module the suite already
  imported as `tests.mech.test_stands`;
- a new `sys.path` entry, a changed working directory or a changed environment variable.

A leak fails the module's last test (or its collection), names what leaked and is undone, so the modules after it
run as they would alone. Use `tests.helpers.example_lib(root)` to import an example's modules, `monkeypatch` for
`sys.path`, the working directory and the environment."""
import os
import sys
import sysconfig
import tempfile
from pathlib import Path

import pytest

import aicad

REPO = Path(__file__).resolve().parents[1]
_PROJECT_DIRS = tuple(os.path.join(os.path.realpath(p), "") for p in (REPO / "examples", REPO / "tests" / "fixtures"))
_REPO = os.path.join(os.path.realpath(REPO), "")
# a temp dir holds the projects tests copy there; the checkout under test may be in one too (GitHub #71: a base
# checkout copied to /tmp), and its own files are judged as the checkout's, never as a temp project's
_TEMP = os.path.join(os.path.realpath(tempfile.gettempdir()), "")
_TESTS = os.path.join(str(REPO / "tests"), "")
_AICAD = os.path.join(os.path.dirname(os.path.realpath(aicad.__file__)), "")
# set by pytest, xdist or a library on its first import (OpenMP, fontconfig for the renderer), never by a test
_ENV_IGNORED = {"PYTEST_CURRENT_TEST", "KMP_DUPLICATE_LIB_OK", "KMP_INIT_AT_FORK", "FONTCONFIG_FILE",
                "FONTCONFIG_PATH"}
# installed packages that put their own folder on sys.path when first imported (lib3mf)
_SITE = tuple(os.path.join(os.path.realpath(p), "") for p in {sysconfig.get_paths()[k] for k in ("purelib", "platlib")})


def _file(module) -> str | None:
    f = getattr(module, "__file__", None)
    if not f:
        path = list(getattr(module, "__path__", None) or [])
        f = path[0] if path else None
    return os.path.realpath(f) if f else None


def _stray(name: str, module) -> bool:
    """A module imported from a project or a test file other than through aicad's loader or as `tests.*`."""
    # aicad_catalog_*: an installed catalog package, named by its files' tree hash (`library.installs`), so a later
    # load of other files never meets it
    if module is None or hasattr(module, "__aicad_sha256__") or name.startswith(("aicad_project_", "aicad_catalog_")):
        return False
    f = _file(module)
    if f is None or f.startswith(_AICAD):
        return False
    if f.startswith(_PROJECT_DIRS) or (f.startswith(_TEMP) and not f.startswith(_REPO)):
        # tests/fixtures/ too, before the test files' rule below
        from aicad import project

        return name not in project._loaded
    if f.startswith(_TESTS):
        return not (name == "tests" or name.startswith("tests."))
    return False


class _Snapshot:
    def __init__(self):
        self.modules = set(sys.modules)
        self.path = list(sys.path)
        self.cwd = os.getcwd()
        self.env = dict(os.environ)

    def leaks(self) -> list[str]:
        """What changed since the snapshot, each undone."""
        out = []
        stray = sorted(n for n in set(sys.modules) - self.modules if _stray(n, sys.modules.get(n)))
        if stray:
            out.append(f"modules imported from a project or test file outside aicad's loader: {', '.join(stray)}")
            for name in stray:
                sys.modules.pop(name, None)
        added = [p for p in sys.path if p not in self.path and not os.path.join(os.path.realpath(p), "").startswith(_SITE)]
        if added:
            out.append(f"sys.path entries added: {', '.join(map(str, added))}")
            sys.path[:] = [p for p in sys.path if p not in added]
        if os.getcwd() != self.cwd:
            out.append(f"working directory changed to {os.getcwd()}")
            os.chdir(self.cwd)
        env = sorted(k for k in set(os.environ) | set(self.env)
                     if k not in _ENV_IGNORED and os.environ.get(k) != self.env.get(k))
        if env:
            out.append(f"environment variables changed: {', '.join(env)}")
            for k in env:
                if k in self.env:
                    os.environ[k] = self.env[k]
                else:
                    os.environ.pop(k, None)
        return out


def _module_of(item):
    return getattr(item, "module", None)


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_setup(item):
    if getattr(item.session, "_isolation_module", None) is not _module_of(item):
        item.session._isolation_module = _module_of(item)
        item.session._isolation_snapshot = _Snapshot()
    yield


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    if call.when != "teardown":
        return
    nextitem = getattr(item, "_isolation_next", None)
    if nextitem is not None and _module_of(nextitem) is _module_of(item):
        return
    snapshot = getattr(item.session, "_isolation_snapshot", None)
    item.session._isolation_module = None
    leaks = snapshot.leaks() if snapshot is not None else []
    if leaks:
        report = outcome.get_result()
        report.outcome = "failed"
        report.longrepr = (f"{item.fspath.basename} (its tests, fixtures or teardown) left the process changed, so a "
                           f"later test module in this worker would run differently than alone (tests/isolation.py):"
                           + "".join(f"\n  - {line}" for line in leaks))


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_protocol(item, nextitem):
    item._isolation_next = nextitem
    yield


@pytest.hookimpl(hookwrapper=True)
def pytest_make_collect_report(collector):
    if not isinstance(collector, pytest.Module):
        yield
        return
    snapshot = _Snapshot()
    outcome = yield
    leaks = snapshot.leaks()
    if leaks:
        report = outcome.get_result()
        report.outcome = "failed"
        report.longrepr = (f"importing {collector.fspath.basename} left the process changed, so every test module "
                           f"collected after it in this worker runs differently than alone (tests/isolation.py):"
                           + "".join(f"\n  - {line}" for line in leaks))
