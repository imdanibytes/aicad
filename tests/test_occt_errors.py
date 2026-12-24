"""F1 Task 1 (OCCT-064): OCCT_ERRORS holds every exception class OCP exports, and each site that turned a kernel
failure into aicad's own error still does when OCP raises a class that is not a Standard_Failure (Linux)."""
import ast
import importlib
import inspect
import pkgutil
from pathlib import Path
from types import SimpleNamespace

import OCP
import pytest
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.gp import gp_Dir

from aicad.kernel.occt_errors import OCCT_ERRORS

SRC = Path(__file__).parent.parent / "src" / "aicad"


def _real_error() -> BaseException:
    """A real OCP exception from a real call: gp_Dir of a null vector (Standard_ConstructionError)."""
    try:
        gp_Dir(0.0, 0.0, 0.0)
    except BaseException as err:  # noqa: BLE001 - the one we want, whatever its base
        return err
    raise AssertionError("gp_Dir(0, 0, 0) raised nothing")


def _raiser(*a, **k):
    raise _real_error()


def test_the_tuple_covers_every_exception_class_ocp_exports():
    missing = []
    for m in pkgutil.iter_modules(OCP.__path__):
        try:
            mod = importlib.import_module(f"OCP.{m.name}")
        except Exception:  # builtin-ok: an OCP module that does not load here exports nothing to catch
            continue
        for name, v in vars(mod).items():
            if inspect.isclass(v) and issubclass(v, BaseException) and v.__module__.startswith("OCP") \
                    and v not in OCCT_ERRORS:
                missing.append(f"OCP.{m.name}.{name}")
    assert not missing, f"add their modules to aicad.kernel.occt_errors._MODULES: {sorted(set(missing))}"


def test_it_catches_a_real_construction_error():
    err = _real_error()
    assert isinstance(err, OCCT_ERRORS)
    try:
        raise err
    except OCCT_ERRORS:
        pass


def test_standard_failure_is_first():
    from OCP.Standard import Standard_Failure
    assert OCCT_ERRORS[0] is Standard_Failure and len(set(OCCT_ERRORS)) == len(OCCT_ERRORS)


def test_no_site_catches_standard_failure_alone():
    """Every except clause under src/aicad naming Standard_Failure names OCCT_ERRORS instead."""
    found = []
    for path in SRC.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.ExceptHandler) and node.type is not None \
                    and "Standard_Failure" in ast.unparse(node.type):
                found.append(f"{path.relative_to(SRC)}:{node.lineno}")
    assert not found, f"use aicad.kernel.occt_errors.OCCT_ERRORS: {found}"


def test_cards_measuring_turns_it_into_not_measurable():  # cards.py
    from aicad.kernel import cards
    with pytest.raises(cards.CardError) as err:
        with cards._measuring("a test"):
            raise _real_error()
    assert "the kernel failed to measure a test" in str(err.value)


def test_export_write_format_turns_it_into_export_failed(monkeypatch):  # export.py
    from aicad.kernel import export
    monkeypatch.setattr(export, "step_of", _raiser)
    with pytest.raises(export.ExportFailed) as err:
        export._write_format("step", [], None, "box")
    assert "box: the kernel failed to write step" in str(err.value)


def test_same_body_reads_it_as_not_the_same(monkeypatch):  # export.py
    from aicad.kernel import export
    shape = BRepPrimAPI_MakeBox(10.0, 10.0, 10.0).Shape()
    node = SimpleNamespace(key=None, local_body=SimpleNamespace(shape=shape))
    assert export._same_body(node, node) is True
    monkeypatch.setattr(export, "nd_cut", _raiser)  # M6c: the two-way (non-destructive) cut replaced the Common
    assert export._same_body(node, node) is False


def test_measure_expr_turns_it_into_not_measurable(monkeypatch):  # measure_expr.py
    from aicad.kernel import measure_expr
    from aicad.measure_parse import PathExpr
    ev = object.__new__(measure_expr._Evaluator)
    monkeypatch.setattr(ev, "_removed", _raiser, raising=False)
    node = PathExpr.__new__(PathExpr)
    object.__setattr__(node, "column", 0)
    with pytest.raises(measure_expr.NotMeasurable) as err:
        ev.expr(node)
    assert "the kernel failed to measure this" in str(err.value)


def test_band_shape_turns_it_into_bad_belt(monkeypatch):  # belts.py
    from aicad.kits.mech.kernel import belts
    from aicad.kits.mech.belt import BeltError
    plane = SimpleNamespace(to3=lambda p, z=0.0: (p[0], p[1], z))
    solved = SimpleNamespace(plane=plane, belt=SimpleNamespace(path="b", source=None), path=None, thickness=1.0,
                             pitch_height=0.5, width=6.0, tooth_side=1)
    monkeypatch.setattr(belts, "_spine", lambda path: [((0.0, 0.0), None, (10.0, 0.0), (1.0, 0.0))])
    monkeypatch.setattr(belts, "BRepOffsetAPI_MakePipeShell", _raiser)
    with pytest.raises(BeltError) as err:
        belts.band_shape(solved)
    assert "OpenCascade could not sweep" in str(err.value)


def test_cable_shape_turns_it_into_cable_error(monkeypatch):  # cables.py
    from aicad.kits.wiring.kernel import solve as cables
    from aicad.kits.wiring.cables import CableError
    cable = SimpleNamespace(path="c", source=None, spec=SimpleNamespace(od=SimpleNamespace(value=2.0)))
    solved = SimpleNamespace(cable=cable, free=[])
    piece = SimpleNamespace(length=10.0)
    monkeypatch.setattr(cables, "drawn", lambda s, free_only=False, skip=(): [("span0", piece)])
    monkeypatch.setattr(cables, "_pipe", _raiser)
    with pytest.raises(CableError) as err:
        cables.cable_shape(solved)
    assert "OpenCascade could not sweep" in str(err.value)
