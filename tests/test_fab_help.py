"""F1 discovery (spec §6, §10.5): aicad help fab and its MCP resource cover the pack; --find leads to it; every pack
refusal names its fix; the skills name buy and the pack, not a docstring BOM; the API page lists the fab names."""
import anyio

from aicad.cli import main
from aicad.help.fab import FAB_EXAMPLE, fab_text
from aicad.help.pages import api_text


def test_help_fab_covers_the_pack():
    text = fab_text()
    for words in ("bom.csv", "parts/", "holes/", "cuts.tsv", "build-order.md", "GAPS.md", "shop frame",
                  "rule C", "2·d into tapped aluminium", "buy(", "step_note(", "build_order(", "at=", "order=",
                  "How to read a hole table", "ISO 2768-m", "comes with", "length to suit", "ClipSpec(base="):
        assert words in text, words
    assert main(["help", "fab"]) == 0


def test_the_help_pages_example_builds_and_orders():
    """The example is code a model can paste: its three declarations are real names with the arguments shown."""
    from aicad import Assembly, Box, Part, build, mm

    class Bed(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)

    class Base(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 5 * mm).at(0 * mm, 0 * mm, -5 * mm)

    source = FAB_EXAMPLE.replace("class Router(Assembly):", "class Router(Assembly):\n    def build(self):\n"
                                 "        self.base, self.bed = Base(), Bed()\n").replace(
        ", at=self.y.travel.to(150 * mm)", "")
    scope = {"Assembly": Assembly, "Base": Base, "Bed": Bed, "mm": mm}
    from aicad import build_order, buy, step_note
    scope.update(build_order=build_order, buy=buy, step_note=step_note)
    exec(source, scope)  # noqa: S102 (the page's own example)
    result = build(scope["Router"](), level="heavy")
    assert result.ok, [c.message for c in result.checks if not c.passed]


def test_the_mcp_serves_it():
    from aicad.mcp_server import FAB_URI, INSTRUCTIONS, create_server
    [served] = list(anyio.run(create_server().read_resource, FAB_URI))
    assert served.content == fab_text() and FAB_URI in INSTRUCTIONS


def test_find_leads_to_it(capsys):
    for words in (["bom"], ["build", "order"], ["hole", "table"], ["cut", "list"]):
        assert main(["help", "--find", *words]) == 0
        out = capsys.readouterr().out
        top = "\n".join(out.splitlines()[:6])  # the best hits come first
        assert "help fab:" in top or "docs/guide/fab.md:" in top, (words, out[:400])  # a hit reads `help fab:13  ...`


def test_the_api_page_lists_the_fab_names():
    text = api_text()
    for name in ("buy(", "step_note(", "build_order("):
        assert name in text, name


def test_the_skills_name_buy_and_the_pack():
    from aicad import skills
    for name in ("designing-an-object", "machining-parts"):
        body = skills.skill_text(name)
        assert "buy(" in body and "--format fab" in body, name
        assert "bill of materials in the docstring" not in body, name
    assert "docstring's bill of materials" not in skills.resource_text("designing-an-object", "decisions.md")


def test_the_readme_and_the_guide_link_the_pack():
    from pathlib import Path
    root = Path(__file__).parents[1]
    assert "](docs/guide/fab.md)" in (root / "README.md").read_text(encoding="utf-8")
    guide = " ".join((root / "docs" / "guide" / "fab.md").read_text(encoding="utf-8").split())
    for words in ("rule C", "How to read a hole table", "GAPS.md", "`build_order(self, *, order=None, at=None, base=None)`"):
        assert words in guide, words
