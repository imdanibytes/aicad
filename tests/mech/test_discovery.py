"""Finding the gears (G1 Task 7, spec §3): the gears-available hint, routing
to working-to-a-standard, and aicad help gears equal over the CLI and MCP."""
import pytest

from aicad import build_file, skills
from aicad.cli import main
from aicad.kits import mech


@pytest.fixture(autouse=True)
def package_skills(monkeypatch):
    monkeypatch.setattr(skills, "SKILL_DIRS", [skills.PACKAGE_DIR])
    monkeypatch.setattr(skills, "REGISTERED", [])
    monkeypatch.setenv(skills.ENV, str(skills.PACKAGE_DIR))
    monkeypatch.setenv(skills.ENV_ONLY, "1")


def _project(tmp_path, code):
    (tmp_path / "project.toml").write_text('[project]\nprocess = "fdm"\n')
    (tmp_path / "parts").mkdir()
    (tmp_path / "parts" / "p.py").write_text(code)
    return build_file("parts/p.py", root=tmp_path)


def test_a_file_naming_a_gearbox_without_mech_gets_the_hint(tmp_path):
    result = _project(tmp_path, '"""A holder for a planetary gearbox."""\nfrom aicad import Box, Part, mm\n\n\n'
                                "class Holder(Part):\n    def build(self):\n"
                                "        self.body = Box(10 * mm, 10 * mm, 10 * mm)\n")
    [hint] = [d for d in result.diagnostics if d.code == "gears-available"]
    assert hint.level == "info" and hint.source.endswith("p.py:1")
    assert "names planetary gearbox" not in hint.message and "names planetary" in hint.message
    assert "aicad help gears" in hint.message
    assert "working-to-a-standard" in [s["name"] for s in result.skills]


def test_a_file_using_mech_gets_no_hint_and_is_routed_by_its_kit(tmp_path):
    result = _project(tmp_path, '"""One spur gear."""\nfrom aicad import Extrude, Part, mm\nfrom aicad.kits import mech\n\n\n'
                                "class Gear(Part):\n    def build(self):\n"
                                "        self.teeth = Extrude(mech.gear_sketch(mech.GearSpec(20, 1.5 * mm)), 5 * mm)\n")
    assert result.ok, str(result)
    assert not [d for d in result.diagnostics if d.code == "gears-available"]
    [standard] = [s for s in result.skills if s["name"] == "working-to-a-standard"]
    assert "kit mech" in standard["why"]


def test_help_gears_is_the_text_the_mcp_resource_serves(capsys):
    assert main(["help", "gears"], supervise=False) == 0
    assert capsys.readouterr().out.rstrip("\n") == mech.gears_text()
    pytest.importorskip("mcp")
    import anyio

    from aicad.mcp_server import GEARS_URI, create_server

    assert GEARS_URI == "aicad://reference/gears"
    server = create_server()
    [content] = list(anyio.run(server.read_resource, GEARS_URI))
    assert content.content == mech.gears_text()


def test_help_gears_covers_the_layers_conventions_checks_and_fixes():
    text = mech.gears_text()
    for words in ("Planetary.options", "GearSpec", "gear_sketch", "ring_sketch", "Mesh", "pose_b", "SpurGear",
                  "RingGear", "a tooth on +u", "a tooth space on +u", "gear_backlash", "meshes", "turns",
                  "gear-mesh-gap", "gear-interference", "bad-gear", ".at(", "crank"):
        assert words in text, words
