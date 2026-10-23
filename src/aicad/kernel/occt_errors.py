"""OCCT-064: every exception class OCP exports, as one tuple for `except`. On Linux x86_64 (OCP 8.0.1) each derives
straight from Exception, so `except Standard_Failure` misses Standard_ConstructionError, Standard_DomainError,
Standard_RangeError and StdFail_NotDone; on macOS they arrive as Standard_Failure. Built once, at import, from the
modules that define them (`_MODULES`; tests/test_f1_occt_errors.py fails naming any module this list misses). Kernel."""
import importlib
import inspect

from OCP.Standard import Standard_Failure

_MODULES = ("Standard", "StdFail", "gp", "Geom", "Geom2d", "Geom2dGcc", "GccAna", "GccEnt", "GProp", "LProp",
            "math", "TopoDS", "BRepExtrema", "Expr", "ExprIntrp", "Interface", "Transfer", "OSD", "PCDM", "Plugin",
            "Storage", "Units", "Quantity", "Aspect", "Graphic3d", "Prs3d", "V3d")


def occt_error_classes(modules=_MODULES) -> tuple:
    """Every BaseException subclass `modules` (OCP's, by name) define: Standard_Failure first, then by module and
    name, each once."""
    found = {Standard_Failure}
    for name in modules:
        mod = importlib.import_module(f"OCP.{name}")
        found |= {v for v in vars(mod).values()
                  if inspect.isclass(v) and issubclass(v, BaseException) and v.__module__.startswith("OCP")}
    rest = sorted(found - {Standard_Failure}, key=lambda c: (c.__module__, c.__qualname__))
    return (Standard_Failure, *rest)


OCCT_ERRORS = occt_error_classes()
