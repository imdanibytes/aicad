"""A kit's ready-made part names the user's line (G1 Task 7, fix round 1):
while a Part class of the aicad package records (`mech.SpurGear`,
`wood.ButtHinge`, `electronics.Plug`), what it makes takes its source from
the line that constructed it, so an error, a lint and the tree point at the
user's file, not at aicad's caller. Its ports are its kit's interface, so
`unused-port` skips them; a user's own part still gets it."""
from pathlib import Path

from aicad import Assembly, Box, Part, build, build_file, mm
from aicad.kits import mech, wood


def _line(marker: str) -> str:
    """`this file:LINE` of the line holding `marker`."""
    lines = Path(__file__).read_text(encoding="utf-8").splitlines()
    return f"{__file__}:{next(i for i, text in enumerate(lines, 1) if marker in text and 'marker' not in text)}"


def _sources(node: dict) -> set:
    return {f["source"] for f in node["features"]} | {p.get("source") for p in node.get("ports", ())}


def test_a_spur_gears_error_names_the_line_that_made_it():
    class Bad(Assembly):
        def build(self):
            self.gear = mech.SpurGear(mech.GearSpec(12, 1 * mm), -1 * mm)  # the bad gear

    result = build(Bad())
    assert not result.ok
    [error] = [d for d in result.diagnostics if d.level == "error"]
    assert error.source == _line("# the bad gear"), error


def test_a_spur_gears_features_ports_and_lints_name_the_line_that_made_it(tmp_path):
    (tmp_path / "project.toml").write_text('[project]\nprocess = "fdm"\n\n[fdm]\nmin_wall = "5mm"\n')
    (tmp_path / "parts").mkdir()
    (tmp_path / "parts" / "g.py").write_text(
        '"""Two gears on a plate."""\nfrom aicad import Assembly, mm\nfrom aicad.kits import mech\n\n\n'
        "class Pair(Assembly):\n    def build(self):\n"
        "        self.gear = mech.SpurGear(mech.GearSpec(12, 1 * mm), 3 * mm)\n")
    result = build_file("parts/g.py", root=tmp_path)
    made = f"{tmp_path / 'parts' / 'g.py'}:8"
    [gear] = result.tree["children"]
    assert _sources(gear) == {made}
    walls = [d for d in result.diagnostics if d.code == "thin-wall"]
    assert walls and {d.source for d in walls} == {made}, [d.source for d in walls]


def test_a_butt_hinges_error_and_features_name_the_line_that_made_it():
    class Hinged(Assembly):
        def build(self):
            self.hinge = wood.ButtHinge()  # the good hinge

    result = build(Hinged())
    assert result.ok, str(result)
    assert _sources(result.tree["children"][0]) == {_line("# the good hinge")}

    class Bad(Assembly):
        def build(self):
            self.hinge = wood.ButtHinge(knuckle=-4 * mm)  # the bad hinge

    result = build(Bad())
    [error] = [d for d in result.diagnostics if d.level == "error"]
    assert error.source == _line("# the bad hinge"), error


class Block(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)
        self.port("top", self.body.top)


def test_unused_port_skips_a_kit_parts_ports_but_not_the_users():
    class Both(Assembly):
        def build(self):
            self.gear = mech.SpurGear(mech.GearSpec(12, 1 * mm), 3 * mm)
            self.block = Block().at(20 * mm, 0 * mm)

    result = build(Both())
    assert result.ok, str(result)
    assert [d.path for d in result.diagnostics if d.code == "unused-port"] == ["both.block.top"]
