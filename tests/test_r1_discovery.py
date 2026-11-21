"""R1's discovery (spec §5): `aicad help screws` and `aicad help cutting`, their numbers the code's; the catalog finds
the new kinds by the words an agent uses; the skills and the README's guides point to them and to examples/router."""
import contextlib
import io
import re

from pathlib import Path

import pytest

import aicad
import aicad.parts
from aicad.kits import cnc, mech
from aicad import build, mm
from aicad.cli import main
from aicad.help_pages import TOPICS, api_text, topic_text
from aicad.kits.cnc import cutting_force
from aicad.kits.mech import drive_data as dd, screw_data as sd
from aicad.kits.cnc import cutting, tool_data as td

README = Path(__file__).parent.parent / "README.md"
GUIDE = Path(__file__).parent.parent / "docs" / "guide"  # the README's topics, a file each


def _cli(*argv) -> str:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        assert main(list(argv)) == 0
    return out.getvalue()


def test_the_topics_are_listed():
    names = [name for name, _, _ in TOPICS]
    assert "screws" in names and "cutting" in names
    # the mech kit's drives (screws, then belts) are both listed; a kit's topics follow the core's, from the kit's own
    # help file (kit help, 2026-11-17; the screws moved with their catalogue, open core O5; after the core's, O6)
    assert "belts" in names and names.index("belts") > names.index("screws") > names.index("project")


def test_help_screws_holds_the_codes_numbers():
    text = " ".join(line.strip() for line in topic_text("screws").splitlines())
    assert f"{sd.critical_speed(sd.SFU1204.root.value, 450, 'fixed-supported'):,.0f}rpm" in text  # 7,233rpm
    assert f"{sd.dn_speed(sd.SFU1204.pitch_d.value):,.0f}rpm" in text  # 4,082rpm
    assert f"up to {sd.SFU1204.play} of play" in text and "supply=48" in text and "counter=" in text
    for word in ("mech.BallScrewPair", "stall-thrust", "backdrives", "EndSupport(\"BK10\")", "kind=\"slit\"",
                 "Nema(23, model=\"23HS22-2804S\")", "flange holes take M4"):
        assert word in text, word


def test_help_screws_shows_the_mech_import():
    """Batch 10 (a batch 9 leftover): its snippet used mech. with no import (a kit is not in `from aicad import`)."""
    lines = topic_text("screws").splitlines()
    first = next(i for i, line in enumerate(lines) if "mech." in line)
    assert any(line.strip().startswith("from aicad.kits import mech") for line in lines[:first]), lines[:first + 1]


def _cutting() -> str:
    """`aicad help cutting` (the CNC kit's head and cut) and `aicad help machines` (the travel, the stance and the
    frame, generic since E7, engine spec §2.7), read together as R1's one page."""
    return " ".join(line.strip() for t in ("cutting", "machines") for line in topic_text(t).splitlines())


def test_help_cutting_holds_the_codes_numbers():
    text = _cutting()
    assert f"{td.stickout(td.C3D_201, td.ER11).value:g}mm for a #201 in an ER11" in text  # 45.5mm
    assert "10N finishing, 25 to 30N wood roughing with 1/4in tools, 50N aggressive" in text
    for word in ("cutting_force(", "allow=[(self.tool, self.bed, 2*mm)]", "mech.covers_ok(", "chains=",
                 "feet_ok(self)", "nose=45*mm", "measure yours", "out/machine/"):
        assert word in text, word


def test_help_screws_numbers_are_the_checks():
    """The stall thrust, the back-driving torque, the pull-out's reach, the couplers and the motors the page names."""
    text = " ".join(line.strip() for line in topic_text("screws").splitlines())
    eta1, eta2, _ = sd.efficiencies(4.0, sd.SFU1204.pitch_d.value, sd.MU_ROLLED.value)
    assert f"{sd.stall_thrust(2.26, 4.0, eta1) / 1000:.1f}kN, over its {sd.BK10.axial.value / 1000:.1f}kN" in text
    assert f"η2 {eta2:.2f} on a 1204; 3.5kg on it, about {sd.backdrive_torque(3.5 * 9.80665, 4.0, eta2) * 1000:.0f}mN·m" \
        in text
    assert f"to {dd.ROLL_OFF.value * 1200:.0f}rpm" in text and "45V's" in text
    for model, spec in dd.NEMA23_MODELS.items():
        assert model in text, model
        assert spec.torque.supplies() == (24.0, 45.0, 75.0)
    assert "at 24, 45 and 75V" in text
    slit = {c.od.value: c.torque for c in (mech.COUPLER_SLIT_25_6_35X8, mech.COUPLER_SLIT_20_6_35X8)}
    assert f"the 25mm class ({slit[25.0]}) unless od=20*mm ({slit[20.0]})" in text
    assert f"rated {mech.COUPLER_6_35X8.torque} (typical)" in text and mech.COUPLER_6_35X8.torque.typical
    assert f"{dd.NEMA23_MODELS['23HS22-2804S'].torque.holding}" in text  # its 1.26N·m, against the hobby coupler
    for name in ("SFU1204", "SFU1605", "SFU1610", "SFU2005", "BK10", "BF10", "FK10", "FF10"):
        assert name in text and hasattr(sd, name), name


def test_help_cutting_numbers_are_the_cuts():
    text = _cutting()
    cut = cutting_force("hardwood", cnc.EndMill("C3D_201"), fz=0.04 * mm, ap=3 * mm, ae=6.35 * mm)
    assert f"cut.ft ({cut.ft.value:.0f}N here)" in text
    ratios = ("0.5·(π/4)·F̄t", "(π/4)·F̄t", "0.3·F̄t")
    assert all(r in text for r in ratios) and cut.feed.value == pytest.approx(0.5 * cut.across.value)
    assert cut.axial.value == pytest.approx(0.3 * cut.ft.value)
    kcs = cutting.CUT_MATERIALS
    al = kcs['aluminium_6061']  # batch 7 (T12 minor): 350 is kc1.1, at a 1mm chip, not kc
    assert f"aluminium_6061 (kc1.1 {al.kc11:g}N/mm², at a 1mm chip, x hm^-{al.mc:g} at the cut's mean chip hm" in text
    assert f"±{al.band:.0%}), by unit power" in text
    assert f"({kcs['hardwood'].kc:.0f}N/mm², ±{kcs['hardwood'].band:.0%}" in text and f"mdf ({kcs['mdf'].kc:.0f})" in text
    assert f"hdpe ({kcs['hdpe'].kc:.0f}, assumed)" in text
    for name in kcs:
        assert name in text, name
    assert cutting.DESIGN_POINTS.where in text
    for name in ("VFD65_1500W", "VFD80_2200W", "MAKITA_RT0701C", "DEWALT_DWP611", "KRESS_800", "ROUTER_1_4", "ROUTER_8MM"):
        assert name in text and (name in td.SPINDLES or name in td.COLLETS), name
    for name, collet in (("DC52_500W", "ERM11"), ("VFD65_1500W", "ER11"), ("VFD80_2200W", "ER20")):
        assert td.SPINDLES[name].collet == collet and f"{collet} on a {name[:4]}" in text
    sorbo, newport = aicad.parts.SORBOTHANE_150_70, aicad.parts.NEWPORT_M_SA2_FT_70
    assert f"({sorbo.load_min.value / 1000:.2f} to {sorbo.load_max.value / 1000:.1f}kg each)" in text
    assert f"({newport.load_min.value / 1000:g} to {newport.load_max.value / 1000:g}kg, an M6 stud)" in text
    assert newport.screw.name == "M6" and f"{cnc.HBLFSN5.allowable.value:.0f}N allowable" in text


def test_help_screws_names_each_support_units_own_screw_from_its_spec():
    """Batch 7 (T12-I1): the page said all four units take an M6; the FK10 takes an M4, the FF10 an M3. Each unit's
    hole on the page is its spec's own, as the part draws it."""
    from aicad.parts.data import _maker_holes

    text = " ".join(line.strip() for line in topic_text("screws").splitlines())
    for name in ("BK10", "BF10", "FK10", "FF10"):
        spec = sd.END_SUPPORTS[name]
        made = _maker_holes(spec.screw, spec.hole_d, (spec.cbore_d, spec.cbore_h))
        assert re.search(rf"{name}( and \w+)? an {spec.screw.name} \({re.escape(str(made))}\)", text), (name, made)
        assert str(mech.EndSupport(name).record().holes.spec) == str(made)
    assert "FK10 an M4" in text and "FF10 an M3" in text


def test_help_says_what_batch_7_changed():
    """Batch 7 (the T11, T12 and B6 minors, the audit): a NEMA 23 of your own, the router collets' depth, the DC52's
    ERM11, kc1.1, the design points' source, the T-slot's Holes and slots, covers with Z, the stud, holding with no
    friction, the power cap below top speed, turns' two slides."""
    screws = " ".join(line.strip() for line in topic_text("screws").splitlines())
    cutting_ = _cutting()
    for words in ("drives needs a model, or torque= and inertia= from your datasheet", "only a brake is named",
                  "a larger screw and its unit"):
        assert words in screws, words
    for words in ('EndMill("C3D_201", collet="ERM11")', "unless insert= says how deep", "Sienci's stiffness rating",
                  "Holes end_a and end_b", "slot_x1", "tapped to the slot's floor", "by=[x, y, z]",
                  "A stud is no hole, so screw_fits and reach do not check it", "P·n/n_max", "for two slides as for three",
                  "two carriages on one rail"):
        assert words in cutting_, words
    assert "(the R1 research)" not in cutting_ and "end_a and end_b (tapped)" not in cutting_


_CALLS = re.compile(r"\b(?:BallScrew|BallNut|EndSupport|Coupler|Nema|Spindle|EndMill|DragChain|Foot|Extrusion|TNut|Bracket)"
                    r"\((?:\"[^\"]*\"|[^()\"])*\)")


def _page_names() -> dict:
    """The names a page's calls read: aicad's, aicad.parts' and the mech and cnc kits' (their parts, open core O5)."""
    from aicad.kits import cnc, mech

    return {**vars(aicad), **vars(aicad.parts), **{n: getattr(mech, n) for n in mech.__all__},
            **{n: getattr(cnc, n) for n in cnc.__all__}, "parts": aicad.parts, "mech": mech, "cnc": cnc}


@pytest.mark.parametrize("topic", ["screws", "cutting+machines"])
def test_each_part_the_pages_place_builds(topic):
    """Every constructor call the page writes in full (no ..., no self) is a part that builds."""
    text = "\n".join(topic_text(t) for t in topic.split("+"))
    calls = [c for c in _CALLS.findall(text) if "..." not in c and "self" not in c]
    assert len(calls) >= 4, calls
    names = _page_names()
    for call in dict.fromkeys(calls):
        result = build(eval(call, names))  # noqa: S307 (the page's own text, held to the code)
        assert result.ok, (call, [d.message for d in result.diagnostics if d.level == "error"])


def test_the_pages_cut_runs():
    text = topic_text("cutting")
    [line] = [line.strip() for line in text.splitlines() if line.strip().startswith("cut = cutting_force(")]
    names = _page_names()
    exec(line, names)  # noqa: S102 (the page's own line)
    assert names["cut"].ft.value == pytest.approx(31.28, abs=0.01) and "state the force you design to" in str(names["cut"])
    assert "from aicad.kits.cnc import EndMill, cutting_force" in text


@pytest.mark.parametrize("query, finds", [
    ("ball screw", "SFU1204"), ("bk10", "BK10"), ("spindle", "DC52_500W"), ("end mill", "C3D_201"),
    ("collet", "ER11"), ("extrusion", "HFS5-2020"), ("t-nut", "HNTT5-5"), ("bracket", "HBLFSN5"),
    ("drag chain", "IGUS_08_20_R38"), ("sorbothane", "SORBOTHANE_150_70"), ("coupling", "COUPLER_SLIT_25_6_35X8"),
    ("nema 23", "NEMA23 23HS22-2804S"),
])
def test_the_catalog_finds_the_new_parts(query, finds):
    assert finds in _cli("catalog", query)


def test_the_api_lists_the_new_names():
    text = api_text()
    assert "feet_ok" in text and "W" in text.split("units: ")[1].split("\n")[0]
    for name in ("BallScrew", "EndSupport", "Spindle", "EndMill", "Extrusion", "DragChain", "cutting_force"):
        assert name in text, name


def test_the_skills_and_the_readme_point_to_them():
    mech = _cli("skill", "building-a-cnc-machine")  # E7: the router's checklist, out of building-mechanisms
    for word in ("mech.BallScrewPair", "aicad help cutting", "aicad help screws", "examples/router", "supply=48",
                 "allow=[(cutter, spoilboard, 2*mm)]"):
        assert word in mech, word
    assert "examples/router" in _cli("skill", "machining-parts")
    readme = README.read_text(encoding="utf-8")
    assert "[Ball screws and a router](docs/guide/router.md)" in readme and "](examples/router/)" in readme
    router = (GUIDE / "router.md").read_text(encoding="utf-8")
    assert router.startswith("# Ball screws and a router\n") and "](../../examples/router/)" in router
    assert "`aicad help screws` and `aicad help cutting`" in router


# --- batch 8 (carry-overs 3, 20): the catalog's lines and words ---------------------------------------------------------


def _own(kind: str) -> list[str]:
    """The calls in a kind's "your own:" lines (each balanced from its part's name)."""
    from aicad.replies import own_lines

    out = []
    for line in own_lines(kind):
        match = re.search(r"(Extrusion|TNut|Bracket|Spindle|EndMill)\(", line)
        if match is None:
            continue
        start, depth = match.start(), 0
        for i in range(start, len(line)):
            depth += 1 if line[i] == "(" else -1 if line[i] == ")" else 0
            if depth == 0 and line[i] == ")":
                out.append(line[start:i + 1])
                break
    return out


@pytest.mark.parametrize("kind", ["extrusion", "t-nut", "bracket", "spindle", "collet", "end_mill"])
def test_every_r1_kind_has_a_your_own_line_that_builds(kind):
    """Carry-over 3: CUSTOM_BY_KIND had no "your own" line for these kinds."""
    import dataclasses

    calls = _own(kind)
    assert calls, kind
    names = {**{n: getattr(aicad, n) for n in dir(aicad) if not n.startswith("_")}, **_page_names(),
             "dataclasses": dataclasses}
    for call in calls:
        assert build(eval(call, names)).ok, call  # noqa: S307 (the catalog's own line)


def test_the_catalog_lines_name_a_t_nuts_screw_and_a_6_series_brackets_own_page():
    """Carry-over 3: the T-nut line printed no screw; HBLFSN6 and HBLSP6 cited the 5 series' page."""
    nut = next(line for line in _cli("catalog", "hntt5-5").splitlines() if line.startswith("t-nut HNTT5-5"))
    assert "screw=M5" in nut, nut
    for name in ("HBLFSN6", "HBLSP6"):
        line = next(x for x in _cli("catalog", name.lower()).splitlines() if x.startswith(f"bracket {name}"))
        assert "p2_585" in line and "p2_537" not in line and "2-585" in line, line


@pytest.mark.parametrize("query, finds, not_found", [
    ("er20", ["ER20"], ["ER11", "C3D_ER11_8", "ROUTER_1_4"]),  # was all seven collets
    ("collet nut", ["ERM11"], []),
    ("fixed support", ["BK10", "FK15"], ["BF10", "FF10"]),
    ("floating support", ["BF10", "FF12"], ["BK10"]),
    ("rubber mount", ["NEWPORT_M_SA2_FT_70"], []),
    ("vibration", ["SORBOTHANE_150_70", "NEWPORT_M_SA2_FT_70"], ["SJ5003"]),
    ("isolator", ["SORBOTHANE_150_70", "RS_PRO_1264314"], []),
    ("leveling", ["NEWPORT_M_SA2_FT_70"], []),
    ("levelling foot", ["RS_PRO_1264314"], []),
])
def test_the_catalog_finds_the_specs_own_words(query, finds, not_found):
    """Carry-over 20: the spec's words for the rated mounts, a collet nut and a fixed support found nothing, and
    "er20" found every collet."""
    from aicad.catalog_search import lookup

    names = [getattr(i, "name", None) for i in lookup(query)]
    for name in finds:
        assert name in names, (query, name, names)
    for name in not_found:
        assert name not in names, (query, name, names)


def test_covers_is_taught_with_z_in_by():
    """R1 final review, M12: the skill, the README and the kit's docstring taught covers(..., by=[x, y]), which never
    tests Z; each teaches every slide that moves the tip, Z included."""
    import aicad.kits.mech

    texts = {"skill": _cli("skill", "building-a-cnc-machine"), "router guide": (GUIDE / "router.md").read_text(
        encoding="utf-8"), "kits.mech": aicad.kits.mech.__doc__}
    for where, text in texts.items():
        assert "by=[x, y, z]" in text and "by=[x, y])" not in text, where
    for path in (README, *GUIDE.glob("*.md")):  # no other doc teaches the old form
        assert "by=[x, y])" not in path.read_text(encoding="utf-8"), path


def test_the_belts_pages_drives_paragraph_points_to_r1():
    """R1 final review, carry-over 17: `aicad help belts`' Sizing paragraph named drives' G2b arguments alone; it
    names supply=, force= and counter= and points to `aicad help screws` for a ball or lead screw."""
    text = " ".join(line.strip() for line in topic_text("belts").splitlines())
    sizing = text[text.index("Sizing: mech.drives_ok("):text.index("A worked axis")]
    for words in ("supply=48", "force=30*N", "counter=", "aicad help screws", "mech.BallScrewPair"):
        assert words in sizing, words


def test_help_cutting_says_the_areas_corners_are_read_where_the_parts_are_built():
    """R1 final review, M13: examples/router's area, two fixed corners on the moving table, fell off it when the table
    was built elsewhere (-o y_pos=-150mm); the page says where the corners are read and how to keep them on it."""
    text = _cutting()
    assert "its corners are read where the parts are built" in text
    assert "xyz(x=-150*mm, y=self.y_pos - 150*mm, z=...)" in text


def test_the_readme_lists_every_mcp_resource():
    """R1 final review, carry-over 19: the README's MCP paragraph omitted aicad://reference/screws, /cutting and
    others; it (now in docs/guide/claude-code.md) lists every resource and template the server registers (a template's {name} written <name>)."""
    pytest.importorskip("mcp")
    import anyio

    from aicad.mcp_server import create_server

    server = create_server()
    uris = {str(r.uri) for r in anyio.run(server.list_resources)}
    uris |= {t.uri_template.replace("{", "<").replace("}", ">") for t in anyio.run(server.list_resource_templates)}
    [para] = [line for line in (GUIDE / "claude-code.md").read_text(encoding="utf-8").splitlines()
              if line.startswith("The server has one tool per CLI command")]
    listed = set(re.findall(r"`(aicad://[^`]*)`", para))
    # every kit's topics as one entry, `aicad://reference/<topic>` (kit help, 2026-11-17: a new kit edits no doc)
    from aicad.kit_help import topics

    kit_uris = {f"aicad://reference/{t.name}" for t in topics()}
    assert "aicad://reference/<topic>" in listed and kit_uris <= uris
    uris, listed = uris - kit_uris, listed - {"aicad://reference/<topic>"}
    assert not uris - listed and not listed - uris, (sorted(uris - listed), sorted(listed - uris))
