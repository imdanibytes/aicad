"""D1's discovery (Task 8, spec §5, §9.3): help addressing, api and materials in the CLI and MCP alike;
--no-skills drops the cards block too; card-available skips a bought-in part's class body."""
import contextlib
import io
import json

import pytest

from aicad.cli import main
from aicad.help.pages import addressing_text, api_text, materials_text


def _cli(*argv) -> tuple[int, str]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = main([str(a) for a in argv])
    return code, out.getvalue()


@pytest.mark.parametrize("topic, text", [("addressing", addressing_text), ("api", api_text),
                                         ("materials", materials_text)])
def test_aicad_help_prints_the_page(topic, text):
    code, out = _cli("help", topic)
    assert code == 0 and out == text() + "\n"


def test_the_mcp_serves_the_same_pages():
    pytest.importorskip("mcp")
    import anyio

    from aicad.mcp_server import ADDRESSING_URI, API_URI, INSTRUCTIONS, MATERIALS_URI, create_server

    server = create_server()
    for uri, text in ((ADDRESSING_URI, addressing_text), (API_URI, api_text), (MATERIALS_URI, materials_text)):
        [served] = list(anyio.run(server.read_resource, uri))
        assert served.content == text()
    assert ADDRESSING_URI in INSTRUCTIONS


def test_help_api_lists_names_by_area():
    text = api_text()
    assert "checks (aicad.checks, aicad.access):" in text and "reach" in text.split("checks (")[1].splitlines()[0]
    assert any(line.startswith("aicad.kits.wiring: ") and "Cable" in line for line in text.splitlines())
    # the motion catalogue is the mech kit's (open core O5), listed beside its mechanisms
    assert any(line.startswith("aicad.kits.mech: ") and "Slide" in line and "Nema" in line and "LM8UU" in line
               for line in text.splitlines())


def test_help_materials_lists_densities():
    lines = materials_text().splitlines()
    assert "  brass  8.5g/cm³" in lines and "  fr4  1.85g/cm³" in lines and "  petg  1.27g/cm³" in lines


def test_help_materials_lists_the_fibreboards_and_says_the_woods_have_no_strength_data():
    """Router probe: `mdf` was not a material. The woods and boards are rated by nothing in holds: the page says so."""
    lines = materials_text().splitlines()
    assert "  mdf  0.75g/cm³" in lines and "  hdf  0.86g/cm³" in lines and "  hardboard  0.95g/cm³" in lines
    [line] = [x for x in lines if "no strength data" in x]
    assert "plywood, mdf" in line and "Support" in line


PLATE = '''"""A plate for a NEMA 17 stepper (the card's face)."""
from aicad import M3, Box, Holes, Part, clearance, mm
from aicad.cards import nema_motor

SPEC = nema_motor.face(17)


class Plate(Part):
    def build(self):
        self.plate = Box(60 * mm, 60 * mm, 5 * mm)
        self.pilot = Holes(SPEC.pilot_hole()).through(self.plate.top)
        self.holes = Holes(clearance(M3), at=SPEC.pattern()).through(self.plate.top)
        self.follows(SPEC, pilot=self.pilot, holes=self.holes)
'''

BOUGHT = '''"""A bracket."""
from aicad import Box, Part, mm


class Motor(Part):
    """A NEMA 17 stepper, bought in: its body only."""

    process = "none"
    material = "steel"

    def build(self):
        self.body = Box(42.3 * mm, 42.3 * mm, 40 * mm)
'''


@pytest.fixture
def project(tmp_path):
    (tmp_path / "project.toml").write_text('[project]\nprocess = "fdm"\nmaterial = "petg"\n')
    (tmp_path / "parts").mkdir()
    (tmp_path / "parts" / "plate.py").write_text(PLATE)
    (tmp_path / "parts" / "motor.py").write_text(BOUGHT)
    return tmp_path


def test_no_skills_drops_the_cards_block_too(project):
    _, out = _cli("build", "parts/plate.py", "--root", project)
    assert any(line.startswith("cards: nema_motor") for line in out.splitlines()), out
    _, out = _cli("build", "parts/plate.py", "--root", project, "--no-skills")
    assert "cards:" not in out and "[ ]" not in out, out


def test_the_mcp_build_with_skills_false_drops_the_cards_block_too(project):
    pytest.importorskip("mcp")
    import anyio

    from aicad.client import WorkerClient
    from aicad.mcp_server import AicadTools

    client = WorkerClient(timeout=120)
    try:
        tools = AicadTools(client)
        full = anyio.run(lambda: tools.build(file="parts/plate.py", root=str(project))).content[0].text
        assert any(line.startswith("cards: nema_motor") for line in full.splitlines()), full
        result = anyio.run(lambda: tools.build(file="parts/plate.py", root=str(project), skills=False))
        text = result.content[0].text
        assert "cards:" not in text and "[ ]" not in text, text
        assert [c["name"] for c in result.structured_content["cards"]] == ["nema_motor"]
    finally:
        client.close()


def test_card_available_skips_a_bought_in_parts_class(project):
    _, out = _cli("build", "parts/motor.py", "--root", project, "--json")
    assert "card-available" not in [d["code"] for d in json.loads(out)["diagnostics"]]
    (project / "parts" / "motor.py").write_text(BOUGHT.replace('"""A bracket."""', '"""A bracket for a NEMA 17."""'))
    _, out = _cli("build", "parts/motor.py", "--root", project, "--json")
    assert "card-available" in [d["code"] for d in json.loads(out)["diagnostics"]]
