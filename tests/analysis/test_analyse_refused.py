"""`aicad analyse` of a design whose checks() refuses: it says so and exits 1, never an empty table that reads as cold."""
from aicad.cli import main

SRC = """from aicad import *
from aicad.kits import thermal

class Board(Part):
    def build(self):
        self.body = Box(40*mm, 40*mm, 4*mm)

    def checks(self):
        yield thermal.source(self, 2*W)
        raise ModelError("the next line's kit does not know this material", code="kiln-unknown")
        yield thermal.network(ambient=25)
"""


def test_a_refused_checks_is_a_failure_of_the_analysis(tmp_path, capsys):
    (tmp_path / "project.toml").write_text("[project]\n", encoding="utf-8")
    (tmp_path / "parts").mkdir()
    (tmp_path / "parts" / "board.py").write_text(
        SRC.replace("from aicad import *", "from aicad import *\nfrom aicad.core.graph import ModelError"),
        encoding="utf-8")
    code = main(["analyse", str(tmp_path / "parts" / "board.py"), "--root", str(tmp_path)])
    out = capsys.readouterr()
    assert code == 1 and "the next line's kit does not know this material" in out.out + out.err
