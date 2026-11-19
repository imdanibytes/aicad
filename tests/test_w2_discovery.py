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
from aicad.cables import rules as cr
from aicad.cables import clip_rules as clr
from aicad.parts.help import CLIP_EXAMPLE, PROPOSAL, PROPOSAL_SHARED, cables_text, clips_text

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
    from aicad.cables.clip_catalogue import CLIPS, FAMILIES

    text = _flat(clips_text())
    for family in FAMILIES:
        assert f"{family} " in text or f"{family}:" in text, family
    for name in CLIPS:
        assert name in text, name


def test_the_page_answers_a_newcomer_choosing_and_declaring_a_clip():
    """Fix batch F (T9 m2, m5; fix D: the pocket's overhang, the Clip line): how to choose a row (host and fixing, then
    the bundle, then the catalogue), that a refusal at the Clip line cannot check the mount, the back pocket's
    overhang warning with its fixes and the allow that works, and when a clip registers its mount."""
    text = _flat(clips_text())
    for words in ("Choosing a row: by the host and its fixing, then the bundle, then the catalogue.",
                  "1. The host's process and how the clip is fixed.", "2. The bundle.",
                  "3. Declare the smallest row that fits and build",
                  "so a refusal there cannot check the row's mount (its wall, its engagement, its footprint on the face)",
                  "A back pocket roofs 10.3 to 12.5mm across", "the 10mm a printed bridge spans",
                  "a printed host thicker than the panel warns potential-overhang on it",
                  f"a fir tree in a wall over {clr.blind_walls()['HT_157_04130']:g}mm (HT_157_04130: it takes a blind hole, "
                  "no pocket), a TIE_SLOT, or the host printed with that face up",  # fix F2 I1: the threshold, from the code
                  'allow("potential-overhang", on=self.mid_mount, reason="10.9mm bridge"); on=self.mid, the clip, does not '
                  "silence it", "a clip with a mount (a push, screw_base, p_clip or tie_slot row, or any row with "
                  "fix=\"screw\" or fix=\"both\") registers it as mid_mount",  # fix F2 minor 3
                  "screw_base (a tie mount screwed through its hole, no tape)"):
        assert words in text, words


def test_the_blind_hole_threshold_the_pages_and_the_lint_quote_is_the_mount_plans():
    """Fix batch F2 (F re-review I1): a fir tree takes a blind hole only in a wall over its panel's maximum plus the
    15mm behind it (18.5mm for HT_157_04130, 19mm for HT_156_00235); up to it every push row, fir trees too, gets the
    back pocket. `clip_rules.blind_walls` is that wall, read from the rows; the plan agrees either side of it, and the
    page quotes it."""
    from aicad.cables.clip_catalogue import BEHIND_LENGTH, CLIPS

    walls = clr.blind_walls()
    assert walls == {"HT_157_04130": 3.5 + BEHIND_LENGTH, "HT_156_00235": 4.0 + BEHIND_LENGTH} == {
        n: CLIPS[n].panel[1].value + CLIPS[n].behind[1].value for n in clr.FIR_TREES}
    for name, wall in walls.items():
        spec = CLIPS[name]
        at = clr.mount_plan(spec, None, None, "fdm", wall, allowance=0.2)
        over = clr.mount_plan(spec, None, None, "fdm", wall + 0.1, allowance=0.2)
        assert at.refused is None and "pocket" in at.words and "blind" not in at.words, at.words
        assert over.refused is None and "blind" in over.words, over.words
    for name, spec in CLIPS.items():
        if spec.family != "push":
            continue
        for wall in (spec.panel[1].value + 0.1, 12.0, clr.blind_from(spec)):  # from just over the panel to the limit
            plan = clr.mount_plan(spec, None, None, "fdm", wall, allowance=0.2)
            assert plan.refused is None and "pocket" in plan.words, (name, wall, plan.refused or plan.words)
        if name not in walls:  # a snap-in row is refused in a deeper wall
            assert clr.mount_plan(spec, None, None, "fdm", clr.blind_from(spec) + 0.1, allowance=0.2,
                                  suggest=False).refused
    text = _flat(clips_text())
    assert "over 18.5mm for HT_157_04130, over 19mm for HT_156_00235" in text
    assert f"plus the {BEHIND_LENGTH:g}mm behind it" in text and "every push row, fir trees too, gets the pocket" in text
    assert "a printed host thicker than the panel warns potential-overhang on it until a fir tree's blind hole takes over" \
        in text


def test_the_fdm_skills_bridges_line_and_its_guide_quote_say_the_blind_hole_wall():
    """Fix batch F2 (I1): the designing-for-fdm bridges item and its quote in the materials guide (a pair, pinned by
    test_skills) name the wall a fir tree needs for a blind hole, the code's."""
    wall = f"{min(clr.blind_walls().values()):g}mm"
    line = (f"in a host thicker than its panel, up to {wall}, roofs 10.3 to 12.5mm: use a fir tree in a wall over {wall} "
            "(it takes a blind hole) or a TIE_SLOT, aicad help clips")
    for path in (REPO / "src" / "aicad" / "skills" / "designing-for-fdm" / "SKILL.md", GUIDE / "materials.md"):
        assert line in " ".join(path.read_text(encoding="utf-8").split()), path


def test_the_page_says_each_reason_a_proposal_gives_none_and_a_stand_off_recipe_that_works():
    """Fix batch F2 (F re-review minor 1): every "No clip offered" reason in `span_checks` is on the page with what to
    do (each fragment is also in the code, so a reworded reason fails here), and the stand-off recipe builds: with no
    face under the span there is no offer; with a block placed under it (top face a clip's axis height below the cable's
    axis) the span offers an HT_MB4A on the block's +z face."""
    page = _flat(clips_text())
    code = " ".join((REPO / "src" / "aicad" / "cables" / "kernel" / "span_measured.py").read_text(encoding="utf-8").split())
    for fragment in ("no straight near", "no face under it within its clip's axis height and",
                     "is an edge (a slot's lip, or a corner)", "whose clip", "via can't name",
                     "under it as a Clip line puts it", "no row mounts on", "no row's axis reaches the cable on",
                     "would run into", "can't turn at R", "still over", "its spans pass into", "its spans would pass into",
                     "share a clip by hand", "or declare a clip by hand where one clears it"):
        assert fragment in code, fragment
        assert fragment in page, fragment
    assert "A stand-off is a small block of your own: a Part placed under the span with .at()" in page
    assert "an HT_MB4A's height H plus the cable's radius: 9.2mm for a 9mm cable" in page
    scope: dict = {}
    source = CLIP_EXAMPLE.replace("AXIS = 4.7 + 16.0 / 2", "AXIS = 40.0").replace(
        "Box(10 * mm, 40 * mm, 30 * mm)", "Box(10 * mm, 40 * mm, 60 * mm)")
    lines = [line for line in source.splitlines() if "self.mid = Clip" not in line and "self.motor = Cable" not in line
             and "j1_frame" not in line]
    one = "\n".join(lines).replace(", via=[self.mid]", "").replace("for i, y in enumerate((-6, 6))", "for i, y in enumerate((0,))")
    span = {c.name: c for c in build(_run(one)).checks}["cables_ok(spindle): span"]
    assert not span.passed and "no face under it within its clip's axis height and 2mm" in span.message, span.message
    pad = (one.replace("class Run(Assembly):", "class Pad(Part):\n    process = \"cnc\"\n    material = \"aluminium_6061\"\n\n"
                       "    def build(self):\n        self.body = Box(30 * mm, 30 * mm, (40.0 - 4.7 - 9.0 / 2) * mm)"
                       ".at(0 * mm, 0 * mm, 0 * mm)\n\n\nclass Run(Assembly):")
           .replace("        self.base = Base()\n", "        self.base = Base()\n        self.pad = Pad().at(0 * mm, 0 * mm, 0 * mm)\n"))
    span = {c.name: c for c in build(_run(pad)).checks}["cables_ok(spindle): span"]
    assert not span.passed and span.message.startswith("fix: add a clip on pad's +z face: self.spindle_c1 = Clip("
                                                       "\"HT_MB4A\", on=self.pad, face=\"+z\""), span.message


def test_the_page_chooses_a_row_for_sheet_and_wood_as_the_code_mounts_them():
    """Fix batch F2 (F re-review minor 2): a sheet (3mm or under) takes a push mount through a hole, a screw base with a
    clearance hole and a nut, an edge clip; wood is a cnc part, whose adhesive bases warn clip-adhesive for want of a
    source for the surface (so a proposal never offers one) while its screwed and pushed rows mount as in metal."""
    from aicad.cables.clip_catalogue import CLIPS

    text = _flat(clips_text())
    assert f"A sheet ({clr.SHEET_MAX.value:g}mm or under, sheet metal or thin plywood): a push mount whose panel window " \
           "holds its thickness" in text
    assert "Wood is a machined (cnc) part: the same rows, but no source tests 3M's adhesive on wood" in text
    sheet = clr.mount_plan(CLIPS["HT_MB4A"], "screw", clr.default_tie(CLIPS["HT_MB4A"]), "cnc", 3.0)
    assert "clearance hole" in sheet.words and "nut behind" in sheet.words
    assert clr.mount_plan(CLIPS["HT_157_04130"], None, None, "cnc", 3.0).refused is None
    for wall in (3.0, 12.0):
        case = clr.ClipCase("cnc", wall, None, 0.0, True, 6.0, material="plywood", temp=25.0)
        assert ("surface", {}) in clr.adhesive_faults(CLIPS["HT_MB3A"], "adhesive", case)
        assert clr.passes(CLIPS["HT_MB4A"], case, "screw") and clr.passes(CLIPS["HT_157_04130"], case, None)
        assert not clr.passes(CLIPS["HT_MB3A"], case, "adhesive")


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
    """Two cables sharing one screwed HT_MB4A: every cables_ok rule passes (sixteen each, six on the clip, two on its
    sheath), no warning; each span is within IET's 250mm."""
    result = build(_run())
    names = [c.name for c in result.checks]
    assert sum(n.startswith("cables_ok(") for n in names) == 40, names  # W2 fix E2: the clip's clear (was 33); the
    # sheaths: each cable's apart, the clip's sheath's clear and members; crossings: each cable's crossing
    assert all(c.passed and c.warns is None for c in result.checks), \
        [(c.name, c.message) for c in result.checks if not c.passed or c.warns]
    assert not [d for d in result.diagnostics if d.level in ("error", "warning")]
    spans = {c.name: c.message for c in result.checks if c.name.endswith(": span")}
    assert all("211mm of 250mm" in m for m in spans.values()), spans  # 211.1mm on the axis; at its lane (sheaths)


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
    assert "No clip offered" in clips_text() and "fails span with a message that begins" in _flat(clips_text())


def test_the_pages_shared_proposal_is_what_span_prints_in_every_members_line():
    """Fix batch E, fix batch F: the worked run with its clip made two (mid at x 150mm, end at x -150mm, both cables
    through both) has a span they share, 300mm over IET's 250mm: it gets ONE clip for their bundle, the page's lines word
    for word, in both cables' span lines; pasted as printed (the clip once, each via edit) it passes."""
    two = CLIP_EXAMPLE.replace(
        'self.mid = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=0 * mm, y=0 * mm), along="x", fix="screw")',
        'self.mid = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=150 * mm, y=0 * mm), along="x", fix="screw")\n'
        '        self.end = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=-150 * mm, y=0 * mm), along="x", fix="screw")'
    ).replace("via=[self.mid]", "via=[self.mid, self.end]")
    checks = {c.name: c for c in build(_run(two)).checks}
    printed = " ".join(line.strip() for line in PROPOSAL_SHARED)
    for cable in ("spindle", "motor"):
        span = checks[f"cables_ok({cable}): span"]
        assert not span.passed and span.message.startswith(printed), span.message
    fixed = two.replace("        self.spindle", """        self.end_mid_c1 = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=0*mm, y=0*mm), along="x", fix="screw")
        self.spindle""", 1).replace("via=[self.mid, self.end]", "via=[self.mid, self.end_mid_c1, self.end]")
    result = build(_run(fixed))
    assert all(c.passed for c in result.checks), [(c.name, c.message) for c in result.checks if not c.passed]


def test_the_page_says_what_a_clips_clear_reads_and_what_a_proposal_clears():
    """W2 fix E2: the clip rule clear and the proposals read against their neighbours, the numbers read from the code."""
    text = _flat(clips_text())
    assert "clear: the clip's body clear of every part but its host, every other clip and every cable it doesn't " \
        f"hold (a cable within its radius less {cr.CONTACT.value:g}mm" in text
    assert "pasting any of the printed fixes, or all of them, never makes two collide" in text
    assert f"tried along its span (every {clr.STEP.value:g}mm, up to a quarter of the spacing), then withheld" in text


def test_the_page_and_the_guide_say_a_proposal_is_clear_as_built_and_turns_sweeps_what_moves():
    """W2 fix E3 (E2's re-review minor 2): a proposal is read against its neighbours as built; a part another motion
    moves is turns' to sweep, so the page and the guide say so (they said "never makes two collide"), with the fix; and
    the page says how clear's printed move is sought (minor 1)."""
    text = _flat(clips_text())
    assert "never makes two collide as built; a part another motion moves is turns' to sweep, and a pasted clip in " \
        "its travel fails turns there: move the clip out of it" in text
    assert "the least move that clears them, as the at= to paste: along the run first (the cable stays straight), " \
        "then across its face, never one that leaves its cables' spans unable to turn or over their limit, " \
        f"{clr.MOVE_MARGIN.value:g}mm past the boundary where that still clears." in text  # E2's re-review minor 1
    guide = " ".join((GUIDE / "cables.md").read_text(encoding="utf-8").split())
    assert "never collide as built; a part another motion moves is `turns`' to sweep, and a pasted clip in its " \
        "travel fails `turns`: move the clip out of it" in guide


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
    # fix batch F (fix C re-review m1): the cut list's free mm column holds the taut spans too, its taut mm the part of it
    assert "L_taut the still spans between supports (the cut list's free mm column holds both, its taut mm the second)" \
        in text
    # fix batch F (T9 m6): the headline example holds the cable with a catalogue clip, declared one line above
    assert 'self.clip = Clip("HT_MB4A", on=self.frame, face="+z"' in text and "via=[self.chain, self.clip])" in text


def test_the_skill_and_the_guides_point_to_it():
    skill = _flat(_cli("skill", "building-mechanisms"))
    assert "every cable held by catalogue clips" in skill and "aicad help clips" in skill
    assert "span's proposals pasted" in skill and "sharing a clip" in skill
    assert len(_cli("skill", "building-mechanisms").splitlines()) <= 130
    cables = (GUIDE / "cables.md").read_text(encoding="utf-8")
    assert "\n## Clips\n" in cables and "`uv run aicad help clips`" in cables
    assert "self.left.z_top" not in cables  # W1's bare clips, gone from the router
    assert "aicad://reference/clips" in (GUIDE / "claude-code.md").read_text(encoding="utf-8")


def test_the_router_numbers_in_the_skill_and_the_guides_are_the_examples():
    """The router's 52.5kg on its feet, its seventeen catalogue clips and its 647 checks (R2: 318, the 12 carriage
    screws' build states and the two tip_ok; 332 and 49.5kg with nine clips before W3 Task 11 switched it on: the
    bay, the switches, their cables and lanes, electrics_ok; 641 before W3 fix batch 14 slotted the switches' plates;
    sheaths: 713 and eighteen, the sheath and apart rules and Y's cable's clip on the supply's panel; crossings: 733,
    the crossing rule on each of its 20 cables; 731, the cable bridge's two screw checks gone with it; W4: 999 checks,
    1001 with the controller's, 54.7kg and twenty-seven clips, the mains side; sheet metal round two: 1004 and 55.3kg,
    the bay's cover, its posts and fan, Z's sheet bracket on clinch nuts; W5 to the pin: 1113; fab gaps 2026-11-07:
    1170, the fan's feed and the neutral),
    said in the building-a-cnc-machine
    skill (E7: building-mechanisms' before), the examples guide and the router guide (fix T9 m9: a router change would stale them silently). The source
    of each is the router's own test and docstring."""
    tests = (REPO / "tests" / "test_router.py").read_text(encoding="utf-8")
    docstring = (REPO / "examples" / "router" / "parts" / "router.py").read_text(encoding="utf-8")
    assert 'startswith("55.3kg on 6 feet")' in tests and "What it passes (1170 checks;" in docstring
    assert "held by twenty-seven catalogue clips" in " ".join(docstring.split())
    pages = {"skill": _flat(_cli("skill", "building-a-cnc-machine")),
             "examples": _flat((GUIDE / "examples.md").read_text(encoding="utf-8")),
             "router": _flat((GUIDE / "router.md").read_text(encoding="utf-8"))}
    for name, text in pages.items():
        for words in ("55.3kg", "1170 checks", "twenty-seven catalogue clips"):
            assert words in text, (name, words)
