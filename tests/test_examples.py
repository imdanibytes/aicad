"""The public DSL surface and the shipped example."""
import runpy
from pathlib import Path

import pytest

import aicad
from aicad.kernel.faces import is_valid
from tests.kernel.invariants import assert_all_faces_tagged

EXAMPLES = Path(__file__).parent.parent / "examples"


def test_star_import_exposes_the_dsl():
    for name in ["Part", "Box", "Cylinder", "Holes", "Fillet", "Shell", "mate", "evaluate", "mm", "Length"]:
        assert name in aicad.__all__


def test_wall_bracket_example_builds(capsys):
    runpy.run_path(str(EXAMPLES / "wall_bracket.py"), run_name="__main__")
    out = capsys.readouterr().out
    assert "wall_bracket: volume" in out
    assert "wall_bracket.corner Fillet" in out
    assert "ports: wall_bracket.wall, wall_bracket.shelf" in out


def test_wall_bracket_is_valid_and_fully_tagged():
    module = runpy.run_path(str(EXAMPLES / "wall_bracket.py"))
    built = aicad.evaluate(module["WallBracket"]())
    assert is_valid(built.body.shape)
    assert_all_faces_tagged(built.body)
