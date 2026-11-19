"""W5's discovery (plan Task 9): `aicad help wiring` and its MCP resource, `--find` leading to it, the guide's
"Wiring to the pin" with its example built (the page's own, the same text) and its declared fragment landing the same
nets, the skills' lines, `Pin` and `wiring_ok` in `aicad help api`, and W5's codes in the main spec §4.2. The page's
figures are read from the code; the quotes below are about substance (rule names, codes), not exact prose."""
import contextlib
import io
import re
from pathlib import Path

import pytest

from aicad import build
from aicad.checks import PASS
from aicad.cli import main
from aicad.guides import code_blocks
from aicad.help_find import find
from aicad.help_pages import TOPICS, api_text, help_index_text, topic_text
from aicad.electrics import wiring_help as wh
from aicad.electrics.landing import landings
from aicad.electrics.nets import Nets, nets, node_label
from aicad.electrics.wiring_ok import RULES, measure

REPO = Path(__file__).parent.parent
GUIDE = REPO / "docs" / "guide" / "electrics.md"
SPEC = REPO / "docs" / "superpowers" / "specs" / "2026-09-26-aicad-design.md"
SKILLS = REPO / "src" / "aicad" / "skills"
SECTION = "## 7. Wiring to the pin"


def _cli(*argv) -> str:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        assert main(list(argv)) == 0
    return out.getvalue()


def _flat(text: str) -> str:
    return " ".join(text.split())


# --- the page --------------------------------------------------------------------------------------------------------


def test_help_wiring_is_a_topic_after_electrics_and_prints_each_section():
    names = [name for name, _, _ in TOPICS]
    assert names.index("wiring") == names.index("electrics") + 1
    text = _cli("help", "wiring").rstrip("\n")
    assert text == wh.wiring_text() == topic_text("wiring")
    lines = text.splitlines()
    for heading in wh.HEADINGS:
        assert heading in lines, heading  # a line of its own, not indented (--find ranks it)
    assert [lines.index(h) for h in wh.HEADINGS] == sorted(lines.index(h) for h in wh.HEADINGS)
    assert all(len(line) <= 120 for line in lines), [line for line in lines if len(line) > 120]
    assert all(line == line.rstrip() for line in lines)
    assert "wiring" in help_index_text() and "docs/guide/electrics.md" in text and "aicad help electrics" in text


def test_the_page_says_each_rule_code_and_output():
    text = _flat(wh.wiring_text())
    for rule in RULES:
        assert f"{rule}, per" in text or f"{rule}, once" in text, rule
    for words in ("bad-pin", "bad-wiring", "winding-reversed", "bad-check-args", "open_ok=True", "isolated=True",
                  "common=False", "wiring={core:", "spare=", "Terminal housing", "twin ferrule", "wiring.md",
                  "harness.yml", "--wiring", "fluidnc-axes.yaml", "NO_PIN", "commissioning", "rated=\"all\""):
        assert words in text, words


def test_the_pages_numbers_are_the_codes():
    from aicad.electrics.wiring_ok import LED_DROP

    level = wh.opto()
    assert (level.low.value, level.volts.value, level.typical.value) == (4.0, 5.0, 0.010)
    text = _flat(wh.wiring_text())
    assert "4 to 5V, 7 to 16mA, typical 10mA" in text
    estimate = 10 * (3.3 - LED_DROP) / (5 - LED_DROP)
    assert f"(3.3V: {estimate:.2f}mA)" in text and f"(V - {LED_DROP:g}V)" in text


def test_the_pages_33v_estimate_is_what_levels_says():
    """The page's 3.3V figure is the one `levels` prints for the DM556T (the router-seeded test's 5.53mA)."""
    assert f"{wh.estimate(3.3):.2f}" == "5.53"


@pytest.mark.parametrize("words", [["wiring"], ["pinout"], ["terminal table"], ["wiring diagram"], ["twin ferrule"]])
def test_find_leads_to_the_page(words):
    hits = find(words, limit=None)["hits"]
    assert "help wiring" in [h["source"] for h in hits], words


@pytest.mark.parametrize("words", [["pinout"], ["terminal", "table"], ["wiring"]])
def test_find_names_the_page_first(words, capsys):
    assert main(["help", "--find", *words]) == 0
    hits = [m for m in (re.match(r"^(.+?):(\d+)  ", line) for line in capsys.readouterr().out.splitlines()[2:]) if m]
    assert hits and hits[0].group(1) == "help wiring", [h.group(1) for h in hits[:4]]


def test_the_mcp_serves_the_page():
    pytest.importorskip("mcp")
    import anyio

    from aicad.mcp_server import INSTRUCTIONS, WIRING_URI, create_server

    assert WIRING_URI == "aicad://reference/wiring"
    [served] = list(anyio.run(create_server().read_resource, WIRING_URI))
    assert served.content == wh.wiring_text() and WIRING_URI in INSTRUCTIONS
    assert WIRING_URI in (REPO / "docs" / "guide" / "claude-code.md").read_text(encoding="utf-8")


def test_help_api_lists_pin_and_wiring_ok():
    text = api_text()
    assert re.search(r"\bPin\b", text) and "wiring_ok" in text


# --- the guide ---------------------------------------------------------------------------------------------------------


def _section() -> str:
    text = GUIDE.read_text(encoding="utf-8")
    assert SECTION in text
    return text.split(SECTION, 1)[1]


def _section_blocks() -> list:
    return [b for b in code_blocks(_section(), path=GUIDE) if b.lang == "python"]


def test_the_guides_section_has_the_pages_example_and_its_declared_fragment():
    built, fragment = _section_blocks()
    assert built.info == "" and built.code == wh.EXAMPLE
    assert fragment.info == "fragment" and fragment.code.strip() == wh.DECLARED
    text = _flat(_section())
    for rule in RULES:
        assert f"**`{rule}`**" in text, rule
    assert "aicad help wiring" in text and "bad-pin" in text and "bad-wiring" in text and "winding-reversed" in text


def _machine(source: str, patch=None):
    if patch is not None:
        assert patch[0] in source
        source = source.replace(*patch)
    scope: dict = {}
    exec(compile(source, "<wiring guide>", "exec"), scope)
    return scope["WiredBay"]


@pytest.fixture(scope="module")
def bay():
    result = build(_machine(wh.EXAMPLE)())
    assert result.ok, [(c.name, c.message) for c in result.checks if not c.passed]
    return result


def test_the_example_builds_with_every_check_passing(bay):
    checks = {c.name: c for c in bay.checks}
    assert all(c.passed for c in bay.checks), [(c.name, c.message) for c in bay.checks if not c.passed]
    assert not [d for d in bay.diagnostics if d.level == "error"]
    assert "step: 3 cores landed at both ends (matched), 0 spares" in checks["wiring_ok(landed, step)"].message
    assert "driver.control.ENA+" in checks["wiring_ok(landed, step)"].message
    assert "limit: 2 cores landed at both ends (matched), 1 spare" in checks["wiring_ok(landed, limit)"].message
    assert "5V, its rated volts" in checks["wiring_ok(levels, board.x_step.S)"].message
    fw = checks["wiring_ok(firmware, wired_bay)"].message
    assert "I2SO.1" in fw and "I2SO.2" in fw and "gpio.36" in fw
    rated = checks["wiring_ok(rated, wired_bay)"].message
    assert rated.startswith("1 pin or level not read") and "driver.control.PUL-" in rated


def test_the_guides_bay_gets_its_wiring_md_and_bom_wiring_rows_from_the_fab_pack(tmp_path):
    """Fix batch 4 (I6, I5): the guide points the bay at the fab pack, which writes wiring.md wherever a cable lands a
    pin, its terminals said not read with no cables_ok, and buys the step cable's bridge's link wire in the BOM."""
    from aicad.electrics.wiring_tables import NO_TERMINALS
    from aicad.kernel.export import export

    result = build(_machine(wh.EXAMPLE)(), deferred=True)
    got = export(result, "fab", out_dir=tmp_path)
    assert "error" not in got, got
    text = (tmp_path / "fab" / "wiring.md").read_text(encoding="utf-8")
    assert f"; terminals {NO_TERMINALS}" in text and "| 3 | - | board.x_step G | driver.control PUL-, DIR- (bridged) " \
        "|   |   | matched |" in text
    bom = (tmp_path / "fab" / "bom.md").read_text(encoding="utf-8")
    assert "## Wiring: link wires and twin ferrules (wiring.md)" in bom
    assert "| link wire 0.14mm², 30mm | 1 | each | driver.control PUL- to DIR- |" in bom
    guide = _flat(_section())
    assert "--format fab" in guide and "aicad drawing parts/bay.py --wiring" in guide and "not read" in guide


def _failures(machine) -> dict:
    found = nets(machine)
    from aicad.parts import wiring_ok

    out = {}
    for d in wiring_ok(machine):
        status, message, _, _ = measure(d, found)
        if status != PASS:
            out[d.label] = message
    return out


STEP = 'self.step = Cable("CF9_3X014", ends=(self.board.x_step, self.driver.control))'


def _recorded(patch=None):
    m = _machine(wh.EXAMPLE, patch)()
    m.record()
    return m


def test_the_declared_fragment_lands_the_same_nets_and_passes():
    plain = nets(_recorded())
    declared = _recorded((STEP, wh.DECLARED))
    assert Nets(landings(declared)).landings.of(declared.step).how == "declared"
    shape = sorted(sorted(node_label(k) for k in n.nodes) for n in plain)
    assert sorted(sorted(node_label(k) for k in n.nodes) for n in nets(declared)) == shape
    assert _failures(declared) == {}


def test_swapping_its_first_two_cores_fails_step_onto_dir():
    swapped = wh.DECLARED.replace('1: ("S", "PUL+"), 2: ("D", "DIR+")', '1: ("S", "DIR+"), 2: ("D", "PUL+")')
    got = _failures(_recorded((STEP, swapped)))
    assert "swap cores 1 and 2 of step" in got["wiring_ok(polarity, board.x_step.S)"], got
    assert "step onto dir" in _flat(_section())


# --- the skills, the README and the codes ----------------------------------------------------------------------------


def test_the_skills_say_wiring_ok_where_they_cover_cables_and_electrics():
    mechanisms = _flat((SKILLS / "building-mechanisms" / "SKILL.md").read_text(encoding="utf-8"))
    assert "yield from wiring_ok(self)" in mechanisms and "aicad help wiring" in mechanisms
    assert '"pinout"' in mechanisms
    housing = _flat((SKILLS / "housing-electronics" / "SKILL.md").read_text(encoding="utf-8"))
    assert "`wiring_ok(self)` (aicad help wiring)" in housing
    sounds = (SKILLS / "building-mechanisms" / "resources" / "sounds-like.md").read_text(encoding="utf-8")
    assert "wiring_ok" in sounds and "a terminal table" in sounds
    assert "`wiring_ok`" in (REPO / "README.md").read_text(encoding="utf-8")


def test_every_w5_code_is_in_the_diagnostics_and_the_spec():
    from aicad.diagnostics import allowable, STOPPING

    spec = SPEC.read_text(encoding="utf-8")
    assert {"bad-pin", "bad-wiring"} <= STOPPING and "winding-reversed" in allowable()
    for code in ("bad-pin", "bad-wiring", "winding-reversed"):
        assert re.search(rf"^- `{code}` \((error|warning).*W5", spec, re.M), code
    line = next(x for x in spec.splitlines() if x.startswith("- `bad-check-args`"))
    assert "*W5:* a `wiring_ok`" in line
