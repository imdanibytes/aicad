"""W1's discovery (spec §8, §10.4): `aicad help cables` and its MCP resource, its numbers the code's and its worked
axis built clean; the catalogue finds cables, terminals and connectors by an agent's words; the skill, the README's
guides and the cutting page point to it."""
import contextlib
import io
from pathlib import Path

import pytest

from aicad import build
from aicad.cli import main
from aicad.help_pages import TOPICS, topic_text
from aicad.parts import cable_rules as cr
from aicad.parts.help import CABLE_EXAMPLE, cables_text

REPO = Path(__file__).parent.parent
GUIDE = REPO / "docs" / "guide"


def _cli(*argv) -> str:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        assert main(list(argv)) == 0
    return out.getvalue()


def _flat(text: str) -> str:
    return " ".join(text.split())


def test_help_cables_is_a_topic_after_cutting():
    names = [name for name, _, _ in TOPICS]
    assert names.index("cables") == names.index("cutting") + 1
    assert _cli("help", "cables").rstrip("\n") == cables_text() == topic_text("cables")


def test_the_pages_numbers_are_the_codes():
    """The cut's worked run (550 x 1.05 + 500 + 21 = 1098.5, cut 1100mm +51/-0), A-620's bands, the clamp's 30·d,
    the fill's 60%, the slot's clearance and the slack's 5%, each read from `cable_rules`."""
    text = _flat(cables_text())
    cut, exact = cr.cut(550, 0.05, 500, 0, 21, 0)
    assert (cut, exact) == (1100, 1098.5) and f"= {exact:g}, cut {cut:g}mm +{cr.band(cut):g}/-0" in text
    assert "+25 to 305mm, +51 to 1524mm, +102 to 3048mm, all -0" in text
    assert f"within {cr.CLAMP_MAX.value:g}·d of the bracket" in text and f"over {100 * cr.FILL_MAX.value:g}%" in text
    assert "d + max(0.1·d, 1mm)" in text and "slack=0.05" in text and "5%, on free spans only" in text
    for words in ("Cable(\"CF10_4X05C\"", "Cable(\"LEAD_23HS22\"", "yield from cables_ok(self, by=[x, y, z])",
                  "clamps=(fixed, moving)", "self.allow(\"chain-separator\"", "--format cables", "--no-checks",
                  "pipx install wireviz", "A worked axis"):
        assert words in text, words


def test_the_mcp_serves_the_page():
    pytest.importorskip("mcp")
    import anyio

    from aicad.mcp_server import CABLES_URI, INSTRUCTIONS, create_server

    [served] = list(anyio.run(create_server().read_resource, CABLES_URI))
    assert served.content == cables_text() and CABLES_URI in INSTRUCTIONS


def test_the_pages_worked_axis_builds_clean():
    """The page's example is a module's source: its Axis builds with turns and every cables_ok rule passing (two
    cables, twelve rules each since W1 fix batch 3's seated and clear; one chain, six), and no warning."""
    scope: dict = {}
    exec(compile(CABLE_EXAMPLE, "<cables help>", "exec"), scope)
    result = build(scope["Axis"]())
    names = [c.name for c in result.checks]
    assert sum(n.startswith("cables_ok(") for n in names) == 30 and any(n.startswith("turns") for n in names), names
    assert all(c.passed and c.warns is None for c in result.checks), \
        [(c.name, c.message) for c in result.checks if not c.passed or c.warns]
    assert not [d for d in result.diagnostics if d.level in ("error", "warning")]


@pytest.mark.parametrize("query, words", [
    ("cable", ("CF10_4X05C", "CF9_3X014", "LEAD_23HS22")),
    ("terminal", ("JST_XH", "FERRULE_05", "GX16")),
    ("connector", ("JST_XH", "USB_C")),  # a connector query lists both kinds (spec §8)
])
def test_the_catalogue_finds_them(query, words):
    text = _cli("catalog", query)
    for word in words:
        assert word in text, (query, word)


def test_the_skill_has_a_cables_item():
    """Decision 31: building-mechanisms keeps 12 items: bearing-retention folds into guide-rods, cables joins."""
    text = _cli("skill", "building-mechanisms")
    assert "[ ] cables: Each motor's and the spindle's cable is a Cable (aicad help cables)" in text
    assert "a junction on the carriage before the chain" in text and "yield from cables_ok(self, by=[...])" in text
    assert "[ ] bearing-retention" not in text and "Each LM8UU is held in a press pocket with a shoulder" in text


def test_the_guides_point_to_it():
    readme = (REPO / "README.md").read_text(encoding="utf-8")
    assert "[Cable runs](docs/guide/cables.md)" in readme
    cables = (GUIDE / "cables.md").read_text(encoding="utf-8")
    assert cables.startswith("# Cable runs\n") and "`uv run aicad help cables`" in cables
    assert "](../../examples/router/)" in cables and "--format cables" in cables
    assert "[Cable runs](cables.md)" in (GUIDE / "router.md").read_text(encoding="utf-8")
    assert "aicad help cables" in _flat(topic_text("cutting"))
