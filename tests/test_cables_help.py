"""W1's discovery (spec §8, §10.4): `aicad help cables` and its MCP resource, its numbers the code's and its worked
axis built clean; the catalogue finds cables, terminals and connectors by an agent's words; the skill, the README's
guides and the machines page point to it."""
import contextlib
import io
from pathlib import Path

import pytest

from aicad import build
from aicad.cli import main
from aicad.help.pages import TOPICS, topic_text
from aicad.kits.wiring import rules as cr
from aicad.kits.wiring.cables_help import CABLE_EXAMPLE, cables_text

REPO = Path(__file__).parent.parent
GUIDE = REPO / "docs" / "guide"


def _cli(*argv) -> str:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        assert main(list(argv)) == 0
    return out.getvalue()


def _flat(text: str) -> str:
    return " ".join(text.split())


def test_help_cables_is_a_topic():
    """A core topic; the CNC kit's `cutting` it once followed is among the kits' topics now (kit help, 2026-11-17)."""
    names = [name for name, _, _ in TOPICS]
    assert "cables" in names and names.index("analyses") < names.index("cables") < names.index("clips")
    assert _cli("help", "cables").rstrip("\n") == cables_text() == topic_text("cables")


def test_the_pages_numbers_are_the_codes():
    """The cut's worked run (550 x 1.05 + 500 + 21 = 1098.5, cut 1100mm +51/-0), A-620's bands, the clamp's 30·d,
    the fill's 60%, the slot's clearance and the slack's 5%, each read from `cable_rules`."""
    text = _flat(cables_text())
    cut, exact = cr.cut(550, 0.05, 500, 0, 21, 0)
    assert (cut, exact) == (1100, 1098.5) and f"= {exact:g}, cut {cut:g}mm +{cr.band(cut):g}/-0" in text
    # W1 fix batch 3 (Task 11 review, minor 3): the whole table, as the cut list gives it
    assert "+25 to 305mm, +51 to 1524mm, +102 to 3048mm, +152 to 7620mm, +5% beyond, all -0" in text
    assert f"within {cr.CLAMP_MAX.value:g}·d of the bracket" in text and f"over {100 * cr.FILL_MAX.value:g}%" in text
    # W2 Task 9: slack on a cable's terminal and moving spans only (W2 spec §6: a still span between supports is taut)
    assert "d + max(0.1·d, 1mm)" in text and "slack=0.05" in text and "5%, on its terminal and moving spans" in text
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
    cables, twelve rules each since W1 fix batch 3's seated and clear, fourteen since W2's span and lead_in, fifteen
    since the sheaths' apart, sixteen since the crossings' crossing; one chain, six), and no warning."""
    scope: dict = {}
    exec(compile(CABLE_EXAMPLE, "<cables help>", "exec"), scope)
    result = build(scope["Axis"]())
    names = [c.name for c in result.checks]
    assert sum(n.startswith("cables_ok(") for n in names) == 38 and any(n.startswith("turns") for n in names), names
    assert all(c.passed and c.warns is None for c in result.checks), \
        [(c.name, c.message) for c in result.checks if not c.passed or c.warns]
    assert not [d for d in result.diagnostics if d.level in ("error", "warning")]


# --- W1 fix batch 3 (Task 11 review, minor 6): the page's claims, each probed on its worked axis -----------------


def _axis(old: str = "", new: str = ""):
    """The page's worked axis, `old` in its source replaced by `new` (a variant the page's words describe)."""
    source = CABLE_EXAMPLE
    if old:
        assert old in source, old
        source = source.replace(old, new)
    scope: dict = {}
    exec(compile(source, "<cables help>", "exec"), scope)
    return scope["Axis"]()


def _refusal(old: str, new: str) -> str:
    result = build(_axis(old, new))
    [error] = [d for d in result.diagnostics if d.level == "error"]
    return error.message


CHAIN_CABLE = 'Cable("CF10_4X05C", ends=(self.carriage.join, self.base.terminal), via=[self.chain])'


def test_the_page_says_what_seated_and_clear_ask():
    text = _flat(cables_text())
    # W2 Task 9: the d/2 seat is a bare clip's (a catalogue clip gives the cable its own height, W2 spec §4)
    for words in ("seated (every stop on its part, above)", "a bare clip's port is the cable's centre, d/2 off the face",
                  f"up to {cr.SEAT_CLIP.value:g}mm more, aicad's own", "within its allowance of the part it sits on",
                  "the board, jointed to the tray, counts as their part", "clear (each free span, as built, no more "
                  f"than {cr.CONTACT.value:g}mm", "a cable lying on a face passes, one through the frame fails",
                  "n points out of the terminal, toward the cable", "a servo's own lead port takes none",
                  "a port with no hardware= takes 10mm (typical)", "or for a length= cable the length= to give",
                  "in build(): self.allow(", "or at a cable joined to it through a junction"):
        assert words in text, words


def test_a_chains_bracket_as_an_end_is_refused_as_the_page_says():
    """Decision 39: "Ride it with via=[chain], and end the cable beside the bracket (a junction on the carriage
    ...)"."""
    message = _refusal(CHAIN_CABLE, 'Cable("CF10_4X05C", ends=(self.chain.moving, self.base.terminal), '
                                    'via=[self.chain])')
    text = _flat(cables_text())
    assert "via=[chain]" in message and "a junction on the carriage" in message, message
    assert "Ride it with via=[chain]" in text and "a junction on the carriage" in text


def test_a_stock_lead_through_a_chain_is_refused_as_the_page_says():
    # W3: the page's lead now states its driver's 1.5A (current=), so the stock lead is under its assumed gauge's rating
    message = _refusal('Cable("LEAD_17HS19", ends=(self.motor.lead, self.carriage.join), current=1.5 * A)',
                       'Cable("LEAD_17HS19", ends=(self.motor.lead, self.base.terminal), via=[self.chain])')
    assert "is not chain-rated" in message and "two Cables" in message, message
    assert "a stock lead is not chain-rated (a lead through a chain is bad-cable)" in _flat(cables_text())


@pytest.mark.parametrize("old, new, words", [
    ("cables_ok(self, by=[self.slide])", "cables_ok(self, by=[])", "which by= does not list"),
    ("cables_ok(self, by=[self.slide])", "cables_ok(self, by=[mech.Slide(self.carriage, along=\"+x\", "
     "range=(-150 * mm, 150 * mm), at=self.pos, chains=[self.chain], carried=[self.motor])])",
     "which no build() keeps (made in checks()"),
])
def test_the_by_refusals_are_the_pages(old, new, words):
    """"one left out is refused, naming it, and each is kept by a build() ...: one made in checks() is refused"."""
    result = build(_axis(old, new))
    messages = [c.message for c in result.checks if not c.passed and c.code == "bad-check-args"]
    assert any(words in m for m in messages), messages
    text = _flat(cables_text())
    assert "one left out is refused, naming it" in text and "one made in checks() is refused" in text


def test_a_stock_lead_that_cant_turn_warns_and_has_no_length_as_the_page_says(tmp_path):
    """"a stock lead's 10·d is aicad's choice, so its turn only warns, cable-turn ... length fails on it, and reaches
    for a stock lead"; and a failing cables_ok writes no cut list (export-blocked). The junction turned to face the
    motor: the lead can't come round into it at R40 within the 100mm between them."""
    from aicad.kernel.export import export

    result = build(_axis('Datum.frame(at=(-150 * mm, 0 * mm, 160 * mm), normal="+x")',
                         'Datum.frame(at=(-150 * mm, 0 * mm, 160 * mm), normal="-x")'))
    rules = {c.name: c for c in result.checks}
    turn, reaches = rules["cables_ok(motor_lead): turn"], rules["cables_ok(motor_lead): reaches"]
    assert turn.passed and turn.warns == "cable-turn", turn.message
    assert not reaches.passed and not rules["cables_ok(motor_lead): length"].passed, reaches.message
    out = export(result, "cables", out_dir=tmp_path)
    assert out["error"]["code"] == "export-blocked", out
    text = _flat(cables_text())
    assert "its turn only warns, cable-turn" in text and "length fails on it, and reaches for a stock lead" in text
    assert "a failing cables_ok writes nothing (export-blocked)" in text


def test_the_separator_floor_is_the_pages():
    """Decision 41: "a bound under 1mm, aicad's own floor, is a slot overflow and fails" (the chain rules' rig)."""
    from aicad import mm
    from aicad.kits.wiring import CableSpec
    from tests.mech.test_chain_rules import _rules

    thin = CableSpec("THIN", od=8.8 * mm, cores=4, k_moving=5, k_fixed=5, source="a test")
    width = _rules(chain_name="IGUS_08_30_R48", cables=(thin,) * 3)[0]["chain:width"]
    assert not width.passed and f"under {cr.SEPARATOR_FLOOR.value:g}mm, the thinnest aicad takes one to be " \
        "(aicad's own floor" in width.message, width.message
    assert f"a bound under {cr.SEPARATOR_FLOOR.value:g}mm, aicad's own floor, is a slot overflow and fails" in \
        _flat(cables_text())


def test_a_chain_is_measured_as_its_closed_envelope_as_the_page_says():
    """Decision 40: "A chain is drawn as an open channel but swept and measured as R1's closed envelope": a bar
    dipping into the channel's open side overlaps it (the sweep fixes' rig)."""
    from tests.mech.test_sweep_fixes import Dipped

    turns, overlap = build(Dipped()).checks
    assert not overlap.passed and "overlap by" in overlap.message, overlap.message
    assert "A chain is drawn as an open channel but swept and measured as R1's closed envelope" in \
        _flat(cables_text())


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
    assert "[ ] cables: Each motor's cable is a Cable (aicad help cables)" in text  # E7: a spindle is the CNC kit's
    assert "a junction on the carriage before the chain" in text and "yield from cables_ok(self, by=[...])" in text
    assert "[ ] bearing-retention" not in text and "Each LM8UU is held in a press pocket with a shoulder" in text


def test_the_guides_point_to_it():
    readme = (REPO / "README.md").read_text(encoding="utf-8")
    assert "[Cable runs](docs/guide/cables.md)" in readme
    cables = (GUIDE / "cables.md").read_text(encoding="utf-8")
    assert cables.startswith("# Cable runs\n") and "`uv run aicad help cables`" in cables
    assert "](../../examples/router/)" in cables and "--format cables" in cables
    assert "[Cable runs](cables.md)" in (GUIDE / "router.md").read_text(encoding="utf-8")
    assert "aicad help cables" in _flat(topic_text("machines"))  # E7: the frame's pointer, on the generic page
