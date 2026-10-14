"""W2's discovery (spec §11, §13.4): `aicad help clips` and its MCP resource, its numbers the code's and its worked run
built clean, its proposal what span prints; the catalogue finds clips and ties by an agent's words; `aicad help
cables`, the skill and the guides point to it."""
import contextlib
import io
from pathlib import Path

import pytest

from aicad import build
from aicad.cli import main
from aicad.help_pages import TOPICS, topic_text
from aicad.parts import cable_rules as cr
from aicad.parts import clip_rules as clr
from aicad.parts.help import CLIP_EXAMPLE, PROPOSAL, cables_text, clips_text

REPO = Path(__file__).parent.parent
GUIDE = REPO / "docs" / "guide"


def _cli(*argv) -> str:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        assert main(list(argv)) == 0
    return out.getvalue()


def _flat(text: str) -> str:
    return " ".join(text.split())


def _run(source: str = CLIP_EXAMPLE):
    scope: dict = {}
    exec(compile(source, "<clips help>", "exec"), scope)
    return scope["Run"]()


def test_help_clips_is_a_topic_after_cables():
    names = [name for name, _, _ in TOPICS]
    assert names.index("clips") == names.index("cables") + 1
    assert _cli("help", "clips").rstrip("\n") == clips_text() == topic_text("clips")
    assert all(len(line) <= 120 for line in clips_text().splitlines())


def test_the_pages_numbers_are_the_codes():
    """The research's numbers, each read from the code: Glenair's 16.9 and 16.0mm, R49.5 and R53, the 3M area rule's
    63 and 138g, the tie slots' 2.9 x 1.5 and 5 x 1.7mm, IET's rows and FAA's 610mm, NASA's 25mm, the sag."""
    text = _flat(clips_text())
    for words in ("9 + 7 + 7mm make 16.9mm, 9 + 7mm 16.0mm", "R53 for the 9mm cable at 5·d in the 16mm bundle",
                  "R49.5 for a 9mm cable at 5·d", "63g on a 19mm base, 138g on 28mm", "57cm² per kg",
                  "2.9 x 1.5mm for HT_T18R, 5 x 1.7mm for HT_T50R", "9mm 250/400", "capped at FAA's 610mm",
                  "under 12.7mm 25mm", "5% of 300mm sags 41mm against FAA's 12.7mm", "over 95% warns clip-fit",
                  "a 6.5mm hole (6.5, its window's middle) and a 10.9mm pocket counterbored up from the back face, "
                  "8.5mm deep, leaving a 3.5mm web", "a 6.6mm hole (6.4, its window's middle, + 0.2mm [fits] hole)",
                  "3mm or under"):
        assert words in text, words
    assert f"{clr.bundle_d([9, 7, 7]):.1f}" == "16.9" and cr.free_radius(5, 9) == 49.5


def test_the_page_names_every_family_and_row():
    from aicad.parts.clip_data import CLIPS, FAMILIES

    text = _flat(clips_text())
    for family in FAMILIES:
        assert f"{family} " in text or f"{family}:" in text, family
    for name in CLIPS:
        assert name in text, name


def test_the_page_offers_the_cheapest_missing_measurement():
    text = _flat(clips_text())
    assert "Print a 6.4mm hole over a 3mm web, and a tie slot, each way up" in text
    assert "pull a fir tree (HT_157_04130) and a T50R out of each" in text


def test_the_mcp_serves_the_page():
    pytest.importorskip("mcp")
    import anyio

    from aicad.mcp_server import CLIPS_URI, INSTRUCTIONS, create_server

    [served] = list(anyio.run(create_server().read_resource, CLIPS_URI))
    assert served.content == clips_text() and CLIPS_URI in INSTRUCTIONS


def test_the_pages_worked_run_builds_clean():
    """Two cables sharing one screwed HT_MB4A: every cables_ok rule passes (fourteen each, five on the clip), no
    warning; each span is within IET's 250mm."""
    result = build(_run())
    names = [c.name for c in result.checks]
    assert sum(n.startswith("cables_ok(") for n in names) == 33, names
    assert all(c.passed and c.warns is None for c in result.checks), \
        [(c.name, c.message) for c in result.checks if not c.passed or c.warns]
    assert not [d for d in result.diagnostics if d.level in ("error", "warning")]
    spans = {c.name: c.message for c in result.checks if c.name.endswith(": span")}
    assert all("211.1mm of 250mm" in m for m in spans.values()), spans


def test_the_pages_proposal_is_what_span_prints():
    """The run with one cable (its motor cable and clip left out, its ports at 4.7 + 9/2) fails span with the page's
    lines, word for word; and with its two cables at the bundle's height it gets none, as the page says."""
    lines = [line for line in CLIP_EXAMPLE.splitlines() if "self.mid = Clip" not in line
             and "self.motor = Cable" not in line]
    one = "\n".join(lines).replace(", via=[self.mid]", "").replace("AXIS = 4.7 + 16.0 / 2", "AXIS = 4.7 + 9.0 / 2")
    span = {c.name: c for c in build(_run(one)).checks}["cables_ok(spindle): span"]
    assert not span.passed and span.message.startswith(" ".join(line.strip() for line in PROPOSAL)), span.message
    both = "\n".join(line for line in CLIP_EXAMPLE.splitlines() if "self.mid = Clip" not in line)
    span = {c.name: c for c in build(_run(both.replace("via=[self.mid]", "via=[]"))).checks}["cables_ok(spindle): span"]
    assert not span.passed and "no face under it within its clip's axis height" in span.message, span.message
    assert "no face under it within its clip's axis height" in _flat(clips_text())


@pytest.mark.parametrize("query, words", [
    ("clip", ("HT_MB4A", "HT_157_04130", "RICHCO_N6", "TIE_SLOT")),
    ("tie mount", ("HT_MB3A", "HT_MB4A")),
    ("tie", ("HT_T50R", "HT_T18R")),
    ("fir tree", ("HT_157_04130",)),
])
def test_the_catalogue_finds_them(query, words):
    text = _cli("catalog", query)
    for word in words:
        assert word in text, (query, word)


def test_every_catalogue_line_names_its_source():
    """A row with no dimensions of its own (TIE_SLOT: sized from its tie) still says where its sizes come from."""
    text = _cli("catalog", "clip", "TIE_SLOT")
    assert "source aicad's own printed tie slot" in text, text


def test_help_cables_points_to_it():
    text = _flat(cables_text())
    assert "catalogue Clips, aicad help clips" in text and "k_fixed·d + d/2 on its centre line" in text
    assert "for aicad knows no clip there to lift it: the cable lies on the face" in text
    assert "span= the most a still span may run between supports" in text


def test_the_skill_and_the_guides_point_to_it():
    skill = _flat(_cli("skill", "building-mechanisms"))
    assert "every cable held by catalogue clips" in skill and "aicad help clips" in skill
    assert "span's proposals pasted" in skill and "sharing a clip" in skill
    assert len(_cli("skill", "building-mechanisms").splitlines()) <= 130
    cables = (GUIDE / "cables.md").read_text(encoding="utf-8")
    assert "\n## Clips\n" in cables and "`uv run aicad help clips`" in cables
    assert "self.left.z_top" not in cables  # W1's bare clips, gone from the router
    assert "aicad://reference/clips" in (GUIDE / "claude-code.md").read_text(encoding="utf-8")
