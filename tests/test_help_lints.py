"""M2d Task 3: `aicad help lints` prints the lint registry
(`aicad.lints.lints_text()`), and `aicad://reference/lints` serves the
same text byte for byte."""
import pytest

from aicad.cli import main
from aicad.lints import lints, lints_text, processes_of

# the twelve lints: M2d's first eight, load-unsupported (M2d Task 6, round 2 revisions), load-unstated (after the
# proof loop), internal-void (the final review) and the mech kit's load-path (D1 Task 7)
EIGHT = ("thin-wall", "potential-overhang", "exceeds-build-volume", "unused-port", "port-obstructed",
         "load-on-brace", "load-across-layers", "opening-too-small", "load-unsupported", "load-unstated",
         "internal-void", "load-path",
         # R2 Task 10: the CNC lints from features
         "cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-thread", "cnc-hole-entry",
         # R2 Task 11: from the B-rep, and the rail datum
         "cnc-inside-corner", "cnc-pocket-depth", "cnc-thin-wall", "cnc-undercut", "cnc-setups", "cnc-size", "cnc-stock",
         "cnc-acute-edge", "cnc-tall-wall", "turn-slender", "rail-datum",
         # a hole's wall to its body's edge, on every process; two parts sharing volume
         "hole-edge", "parts-overlap", "thread-engagement", "rests-on-edge",
         # the vise example: the casting lints
         "cast-draft", "cast-undercut", "cast-closed-pocket", "cast-thin-wall", "cast-inside-corner",
         # the forging lints
         "wire-path", "wire-corner", "wire-narrow", "wire-stock", "forge-draft", "forge-undercut", "forge-thin-wall", "forge-rib", "forge-inside-corner", "forge-outside-corner",
         # the tire example: the moulding lints
         "mould-draft", "mould-undercut", "mould-closed-pocket", "mould-thin-wall", "mould-inside-corner", "cast-hole-tilt", "cast-look",
         # mould tooling: core pins, sink, ribs
         "mould-core-pin", "mould-sink", "mould-rib",
         # the vise's gaps: the turning lints
         "turn-stock", "turn-size", "turn-off-axis", "tube-stock", "tube-bend", "wound-cut",
         # plan rev 2 item 10: the gear-cutting lints
         "gear-runout", "gear-keyway", "gear-teeth",
         # the PC case: the sheet lints
         "sheet-unfold", "sheet-size", "sheet-bend-radius", "sheet-flange-length", "sheet-hole-bend",
         "sheet-hole-edge", "sheet-bend-relief", "sheet-louvre", "sheet-blank",
         # sheet metal, round two: corners, hems, forms, the bend order and the brake's force
         "sheet-corner", "sheet-hem", "sheet-form", "sheet-bend-order", "sheet-brake-force",
         # the garden shed: the timber lints
         "timber-stock", "timber-length",
         # the table: the wood lints
         "wood-stock", "wood-blank", "wood-mixed", "wood-grain", "wood-cup",
         # the shed's sheet goods: the board lints
         "board-stock", "board-size",
         # plan rev 2 item 10: the profile-cutting lints
         "cut-profile", "cut-small-hole", "cut-thickness", "cut-stock",
         # plan rev 2 item 10: the sewn lints
         "sewn-stock", "sewn-width",
         # the resin kit's
         "sla-supports-inside", "sla-suction-cup", "sla-large-layer", "sla-first-layers", "sla-way-under", "sla-hard-to-wash",
         "sla-orientation",
         "sla-build-volume",
         # hardware spec §5: PEM clinch hardware in a sheet, a thread-forming screw's boss in a moulding
         "sheet-clinch", "mould-boss-sink")


def test_aicad_help_lints_prints_the_registry(capsys):
    assert main(["help", "lints"], supervise=False) == 0
    out = capsys.readouterr().out
    assert out.rstrip("\n") == lints_text()
    assert set(lints()) == set(EIGHT)
    for code in EIGHT:
        info = lints()[code]
        processes = ", ".join(processes_of(info)) if processes_of(info) else "every process"
        assert f"{code}  {info.level}  {processes}" in out
        assert f"measures: {info.measures}" in out and f"fix: {info.fix}" in out


def test_the_registry_text_lists_each_lint_in_three_lines():
    lines = lints_text().splitlines()
    heads = [i for i, line in enumerate(lines) if line.split("  ")[0] in lints()]
    assert len(heads) == len(lints())
    for i in heads:
        assert lines[i + 1].startswith("  measures: ") and lines[i + 2].startswith("  fix: ")


def test_the_mcp_resource_is_byte_equal():
    pytest.importorskip("mcp")
    import anyio

    from aicad.mcp_server import LINTS_URI, create_server

    assert LINTS_URI == "aicad://reference/lints"
    server = create_server()
    contents = anyio.run(server.read_resource, LINTS_URI)
    [content] = list(contents)
    assert content.content == lints_text()
    resources = {str(r.uri): r for r in anyio.run(server.list_resources)}
    assert resources[LINTS_URI].mime_type == "text/plain"


def test_port_obstructed_states_its_exemptions_and_what_measured_is():
    from aicad.lints import lints

    info = lints()["port-obstructed"]
    text = info.measures + " " + info.fix
    for words in ("each instance", "one band", "a third", "joined", "footprint", "island", "measured"):
        assert words in text, words
    assert "measured" in lints_text()
