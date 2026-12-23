"""`aicad analyse` of a design whose checks() refuses: it says so and exits 1, never an empty table that reads as cold."""
import pytest

from aicad.cli import main

SRC = """from aicad import *
from aicad.core.graph import ModelError
from aicad.kits import thermal

class Board(Part):
    def build(self):
        self.body = Box(40*mm, 40*mm, 4*mm)

    def checks(self):
        yield thermal.source(self, 2*W)
        REFUSED
        yield thermal.network(ambient=25)
"""


@pytest.mark.parametrize("refused, said", [
    ("""raise ModelError("the kit does not know this material", code="kiln-unknown")""", "the kit does not know this material"),
    ("yield thermal.temps_ok(self, max_temp=80)", "unexpected keyword argument 'max_temp'"),  # the user's own Python
])
def test_a_refused_checks_is_a_failure_of_the_analysis(tmp_path, capsys, refused, said):
    (tmp_path / "project.toml").write_text("[project]\n", encoding="utf-8")
    (tmp_path / "parts").mkdir()
    (tmp_path / "parts" / "board.py").write_text(SRC.replace("REFUSED", refused), encoding="utf-8")
    code = main(["analyse", str(tmp_path / "parts" / "board.py"), "--root", str(tmp_path)])
    out = capsys.readouterr()
    assert code == 1 and said in out.out + out.err
