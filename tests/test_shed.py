"""The timber-framed garden shed (`examples/shed`): it builds with every check passing and no warning; every member is
C16 at an EN 336 size inside the longest length sold; the middle rafter and joist pass their span checks; and the fab
pack's `timber.md`: a cut list row per member, every length bought holding its pieces, and a nail schedule row per
nail joint with the nails to buy; every rafter is tied down, its uplift carried to the sole plate, and the anchors
are bought rows of the BOM. The loads read from the model (plan rev 2 item 6, C): the ceiling ties' and end
rafters' nails carry their rafters' thrust, the birdsmouths' notch shear, the ridge and the door header under point
loads, and every wall, sheathed in OSB, resists racking under the wind."""
import re
import shutil
from pathlib import Path

import pytest

from aicad import build_file

SHED = Path(__file__).parent.parent / "examples" / "shed"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")


@pytest.fixture(scope="module")
def result(tmp_path_factory):
    root = Path(shutil.copytree(SHED, tmp_path_factory.mktemp("s") / "shed", ignore=IGNORE))
    return build_file("parts/shed.py", root=root)


def test_it_builds_clean(result):
    assert result.built is not None
    bad = [c for c in result.checks if not c.passed]
    assert not bad, [c.message for c in bad]
    loud = [d for d in result.diagnostics if d.level in ("error", "warning") and d.suppressed_reason is None]
    assert not loud, [(d.code, d.message[:200]) for d in loud]
    framing = [c for c in result.checks if c.name.startswith("framing ")]
    assert len([c for c in framing if c.name.startswith("framing span")]) == 8  # + 4 end rafters, ridge, header
    assert len([c for c in framing if c.name.startswith("framing sheet")]) == 10
    assert len([c for c in framing if c.name.startswith("framing nails_hold")]) == 8  # the inner rafters' ties
    assert len([c for c in framing if c.name.startswith("framing racking")]) == 4
    assert len(framing) > 150 and not [c for c in framing if c.warns]
    assert len([c for c in framing if " tied to " in c.name]) == 12 + 24 + 12  # + hold-downs


def test_every_rafter_is_held_down_to_the_sole(result):
    lifts = [c for c in result.checks if c.name.startswith("framing uplift")]
    assert len(lifts) == 12
    for c in lifts:
        assert c.passed and "H2.5A resist 2.30kN" in c.message and c.message.count("SSP resist 1.78kN") == 2
        assert float(c.measured.rstrip("%")) < 50, c.message


def test_the_anchors_are_bought(result):
    from aicad.kernel.fab_bom import bom_build
    from aicad.profile import Profile

    bom = bom_build(result, getattr(result, "profile", None) or Profile())
    rows = {r.designation: r.qty for r in bom.rows if r.kind == "bought"}
    sheets = {k: n for k, n in rows.items() if k.startswith("OSB/3 9mm sheathing")}
    assert {k: n for k, n in rows.items() if k not in sheets} == {"Simpson Strong-Tie H2.5A hurricane tie": 12,
                                                                  "Simpson Strong-Tie SSP stud plate tie": 36}, rows
    assert sum(sheets.values()) == 10 and "OSB/3 9mm sheathing, cut 725 x 1900mm from a 1220 x 2440mm sheet" in sheets


def test_every_member_is_stock(result):
    stock = [d for d in result.diagnostics if d.code == "timber-stock"]
    assert len(stock) == 64
    assert all("C16" in d.message for d in stock)
    notched = [d.path.rsplit(".", 1)[1] for d in stock if "notched" in d.message]
    assert len(notched) == 12 and all("rafter" in n for n in notched)


def test_the_rafter_and_joist_spans(result):
    spans = {c.name.split(":")[1].split(" on ")[0].strip(): c for c in result.checks
             if c.name.startswith("framing span")}
    rafter = next(c for k, c in spans.items() if "rafter" in k)
    joist = next(c for k, c in spans.items() if "joist" in k)
    assert "span 1278mm" in rafter.message and "span 1000mm" in joist.message
    for c in (rafter, joist):
        share = float(re.search(r"\((\d+)%", c.message).group(1))
        assert share < 50, c.message


def test_the_timber_pack(result):
    from aicad.kernel.fab_bom import bom_build
    from aicad.kernel.fab_timber import write_timber
    from aicad.profile import Profile

    profile = getattr(result, "profile", None) or Profile()
    assert profile.timber_longest is not None
    text, gaps = write_timber(result.built, bom_build(result, profile), profile)
    assert not gaps, gaps
    cut = text.split("## Cut list")[1].split("##")[0]
    assert len([line for line in cut.splitlines() if line.startswith("| P")]) == 64
    buy = text.split("## Lengths to buy")[1].split("##")[0]
    for row in (line for line in buy.splitlines() if re.match(r"\| \d+ x \d+mm C16 \| [\d.]+ \|", line)):
        _, _, length, qty, pieces, off, _ = row.split("|")
        assert float(off) >= 0, row
        assert float(length) <= 4.8, row  # the shed's [timber] longest
    schedule = text.split("## Nail schedule")[1]
    joints = [line for line in schedule.split("| nail (d")[0].splitlines() if line.startswith("| ") and "---" not in line]
    nails = [c for c in result.checks if c.name.startswith("framing ") and " nailed " in c.name or "skew-nailed" in c.name]
    assert len(joints) - 1 == len(nails)
    assert re.search(r"Bought [\d.]+m, cut [\d.]+m: \d+% offcut and kerf", text)
    anchors = text.split("## Framing anchors")[1]
    assert "| Simpson Strong-Tie H2.5A hurricane tie | 12 | 2.30 (safe working load)" in anchors


@pytest.mark.slow
def test_its_erection_order(tmp_path_factory):
    """Item 2 of plan rev 2: the floor and four wall panels are assemblies of their own, framed flat and nailed to
    the floor and each other: the shed goes up floor, walls, gable posts and ridge, ties, rafters, then the anchors;
    each wall's own order is sole, studs, top plate."""
    root = Path(shutil.copytree(SHED, tmp_path_factory.mktemp("s") / "shed", ignore=IGNORE))
    r = build_file("parts/shed.py", root=root, deferred=True, only=["build_order"])
    orders = [c for c in r.checks if c.name.startswith("build_order")]
    assert len(orders) == 6 and all(c.passed for c in orders), [c.message for c in orders]
    top = next(c for c in orders if c.message.startswith("build_order: 40 steps"))
    parts = [line.split()[1] for line in top.message.splitlines() if line[:2].strip().isdigit()]
    assert parts[0] == "floor" and set(parts[1:5]) == {"f_wall", "k_wall", "l_wall", "r_wall"}, parts
    assert parts.index("ridge") < min(i for i, p in enumerate(parts) if "rafter" in p), parts
    assert all("anchor" in p for p in parts[-12:]), parts
    assert "(nailed to floor; " in top.message, top.message
    wall = next(c for c in orders if "stud_5  (nailed to sole; " in c.message)
    lines = [line.split()[1] for line in wall.message.splitlines() if line[:2].strip().isdigit()]
    assert lines[0] == "sole" and lines[7] == "top" and lines[-3:] == ["sheet_0", "sheet_1", "sheet_2"], lines
    assert "frame the wall flat on the floor deck, sheathe it, then stand it up" in wall.message


def test_the_nails_carry_the_rafters_thrust(result):
    holds = {c.name.split(":")[1].split(",")[0].strip(): c for c in result.checks
             if c.name.startswith("framing nails_hold")}
    assert all(c.passed for c in holds.values()), [c.message for c in holds.values() if not c.passed]
    tie = holds["tl_3"]  # 3 x 3.35x75 through the 47mm tie into the rafter: Johansen mode e, 732N each
    assert "F_v,Rk 732N (Johansen mode e" in tie.message and "1.35G + 1.5Q (medium, k_mod 0.8)" in tie.message
    # its three nails in one row along the tie's grain (the least favourable layout): n_ef 3^0.85 = 2.54
    assert "n_ef 2.54 of 3 (rows of 3" in tie.message and 80 < float(tie.measured.rstrip("%")) < 100, tie.message
    # an end rafter's top bears on the ridge over the gable's post (ridge="beam"): no thrust, so no nails_hold
    assert "l_rp_0" not in holds


def test_the_birdsmouth_ridge_and_header(result):
    spans = {c.name.split(":")[1].split(" on ")[0].strip(): c for c in result.checks
             if c.name.startswith("framing span")}
    # the deepest notch at the plate: the heel's over the sheathing (31.3mm), deeper than the seat's over the plate
    assert "notched 31.3mm over top and sheet_1 (h_ef 68.7 of 100mm" in spans["l_rafter_3"].message
    assert "k_v 0.68" in spans["l_rafter_3"].message
    ridge, header = spans["ridge"], spans["header"]
    # the end pairs' tops land just outside the gables' posts, on the ridge's overhangs
    assert re.search(r"0\.5\dkN at 24mm \(on its overhang\) and 0\.5\dkN at 2976mm \(on its overhang\)",
                     ridge.message), ridge.message
    assert re.search(r"0\.\d\dkN at 4\d\dmm: bending", header.message), header.message  # the ridge post
    assert ridge.passed and header.passed


def test_every_wall_resists_racking(result):
    racks = {c.name.split(":")[1].split(" under ")[0].strip(): c for c in result.checks
             if c.name.startswith("framing racking")}
    assert set(racks) == {"l_wall", "r_wall", "f_wall", "k_wall"}
    for c in racks.values():
        assert c.passed and "method A" in c.message, c.message
    door = racks["f_wall"]  # two 725mm sheets beside the door, nailed at 100mm, govern
    assert "sheet_0 725mm wide (c 0.76), nails at 100mm" in door.message
    assert float(door.measured.rstrip("%")) > float(racks["k_wall"].measured.rstrip("%"))
    # each sheathed run's ends held down to the sole: by the door, 1.78kN x 1.9 / 0.725 over 1.5 = 3.10kN on two SSPs
    assert "jack_l, stud_1 to sole: 2 x SSP resist 3.56kN of 3.10kN (87%)" in door.message, door.message
    assert "stud_0 to sole: 1 x SSP resist 1.78kN of 1.08kN" in racks["l_wall"].message
