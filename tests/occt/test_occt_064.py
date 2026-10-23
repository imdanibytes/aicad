"""OCCT-064: on Linux x86_64 (OCP 8.0.1) OCCT's exception classes all derive straight from Python's Exception, so
`except Standard_Failure` misses Standard_ConstructionError, Standard_DomainError, Standard_RangeError, StdFail_NotDone.

What: `gp_Dir(0, 0, 0)` raises Standard_ConstructionError; `issubclass(..., Standard_Failure)`.
Expected: every OCCT exception a subclass of Standard_Failure, as in OCCT's C++ and on macOS's OCP.
Actual (Linux x86_64): each class's MRO is (itself, Exception, BaseException, object).
Pure OCP, no aicad import."""
import platform
from importlib.metadata import PackageNotFoundError, version

import pytest
from OCP.gp import gp_Dir
from OCP.Standard import Standard_ConstructionError, Standard_DomainError, Standard_Failure, Standard_RangeError
from OCP.StdFail import StdFail_NotDone

ENTRY = "OCCT-064"
GUARD = "aicad.kernel.occt_errors.OCCT_ERRORS at every except site; tests/test_f1_occt_errors.py"


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


@pytest.mark.skipif(platform.system() != "Linux", reason="the flat hierarchy is Linux's (macOS: Standard_Failure)")
def test_occt_errors_are_not_standard_failures_on_linux():
    with pytest.raises(Exception) as err:
        gp_Dir(0.0, 0.0, 0.0)
    flat = [c for c in (Standard_ConstructionError, Standard_DomainError, Standard_RangeError, StdFail_NotDone)
            if not issubclass(c, Standard_Failure)]
    assert type(err.value) is Standard_ConstructionError and not isinstance(err.value, Standard_Failure) and flat, (
        f"{ENTRY} appears fixed on {occt_version()}: remove the guard ({GUARD}) and update the entry")
