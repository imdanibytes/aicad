"""The timber-framed garden shed (`examples/shed`): it builds with every check passing and no warning; every member is
C16 at an EN 336 size inside the longest length sold; the middle rafter and joist pass their span checks; and the fab
pack's `timber.md`: a cut list row per member, every length bought holding its pieces, and a nail schedule row per
nail joint with the nails to buy; every rafter is tied down, its uplift carried to the sole plate, and the anchors
are bought rows of the BOM. The loads read from the model (plan rev 2 item 6, C): the ceiling ties' and end
rafters' nails carry their rafters' thrust, the birdsmouths' notch shear, the ridge and the door header under point
loads, and every wall, braced by its cladding, resists racking under the wind. The sheet goods (plan rev 2 item 10):
the floor deck, the walls' cladding and the roof's sheathing are stock sheets, each nailed to every member under it
at Eurocode 5's spacings, and the fab pack's `boards.md` nests them on the sheets sold."""
import re
import shutil
from pathlib import Path

import pytest

from aicad import build_file
from tests.examples.golden import golden_test

SHED = Path(__file__).parents[2] / "examples" / "shed"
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
    assert rows == {"Simpson Strong-Tie H2.5A hurricane tie": 12, "Simpson Strong-Tie SSP stud plate tie": 36}, rows


def test_every_member_is_stock(result):
    stock = [d for d in result.diagnostics if d.code == "timber-stock"]
    assert len(stock) == 66  # the 64 framing members and the two trimmer joists under the deck's edges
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
    from aicad.kits.framing.kernel.fab_timber import write_timber
    from aicad.profile import Profile

    profile = getattr(result, "profile", None) or Profile()
    assert profile.settings("timber").longest is not None
    text, gaps = write_timber(result.built, bom_build(result, profile), profile)
    assert not gaps, gaps
    cut = text.split("## Cut list")[1].split("##")[0]
    assert len([line for line in cut.splitlines() if line.startswith("| P")]) == 66
    buy = text.split("## Lengths to buy")[1].split("##")[0]
    for row in (line for line in buy.splitlines() if re.match(r"\| \d+ x \d+mm C16 \| [\d.]+ \|", line)):
        _, _, length, qty, pieces, off, _ = row.split("|")
        assert float(off) >= 0, row
        assert float(length) <= 4.8, row  # the shed's [timber] longest
    schedule = text.split("## Nail schedule")[1]
    joints = [line for line in schedule.split("### Skew nails")[0].splitlines() if line.startswith("| ")
              and "---" not in line]
    nails = [c for c in result.checks if c.name.startswith("framing ") and " nailed " in c.name or "skew-nailed" in c.name]
    assert len(joints) - 1 == len(nails)
    # wood and timber round two: where each skew nail goes, a line read from the members as cut, its lengths in the
    # two members within its own
    skew = [line for line in schedule.split("### Skew nails")[1].split("| nail (d")[0].splitlines()
            if re.match(r"\| \S+ \| \d+ \|", line)]
    skewed = [c for c in nails if "skew-nailed" in c.name]
    assert len(skew) == 2 * len(skewed) == 108, len(skew)
    for row in skew:
        cells = [c.strip() for c in row.split("|")]
        size = next(c.name for c in skewed if c.name.split(": ")[0].endswith(cells[1].rsplit(".", 1)[-1]))
        length = float(re.search(r"x(\d+)\)", size).group(1))
        assert 0 < float(cells[6]) and 0 < float(cells[7]) and float(cells[6]) + float(cells[7]) <= length + 0.5, row
    assert re.search(r"Bought [\d.]+m, cut [\d.]+m: \d+% offcut and kerf", text)
    anchors = text.split("## Framing anchors")[1]
    assert "| Simpson Strong-Tie H2.5A hurricane tie | 12 | 2.30 (safe working load)" in anchors


def test_the_sheets_are_stock_and_nailed_down(result):
    stock = [d for d in result.diagnostics if d.code == "board-stock"]
    # 3 deck sheets, 6 on the side walls, 9 on the gables (4 of them raked), 6 on the roof
    assert len(stock) == 24, [d.path for d in stock]
    kinds = {}
    for d in stock:
        product = d.message.split(": ", 1)[1].split(",")[0]
        kinds[product] = kinds.get(product, 0) + 1
    assert kinds == {"18mm OSB/3": 3, "12mm plywood": 15, "11mm OSB/3": 6}, kinds
    boards = {d.path.rsplit(".", 1)[1] for d in stock}
    nails = [c for c in result.checks if c.name.startswith("framing ") and c.name.split(": ")[1].split()[0] in boards]
    nailed = {c.name.split(": ")[1].split()[0] for c in nails}
    assert nailed == boards, boards - nailed  # every sheet nailed down
    assert all(c.passed and not c.warns for c in nails), [c.message for c in nails if not c.passed or c.warns]
    edge = [c for c in nails if "the sheet's edge on it: at most 150mm" in c.message]
    field = [c for c in nails if "an intermediate support: at most 300mm" in c.message]
    assert edge and field and len(edge) + len(field) == len(nails)
    for c in nails:  # the row's spacing inside its limit
        gap, most = re.search(r"(\d+)mm apart \((?:the sheet's edge on it|an intermediate support): at most (\d+)mm",
                              c.message).groups()
        assert int(gap) <= int(most), c.message


def test_the_boards_pack(result, tmp_path):
    from aicad.kernel.fab_bom import bom_build
    from aicad.kits.framing.kernel.fab_boards import write_boards
    from aicad.profile import Profile

    profile = getattr(result, "profile", None) or Profile()
    text, files, gaps = write_boards(result.built, bom_build(result, profile), tmp_path, profile)
    assert not gaps, gaps
    cut = text.split("## Cut list")[1].split("##")[0]
    rows = [line for line in cut.splitlines() if line.startswith("| P")]
    assert len(rows) == 24
    assert all("no: grain along the sheet" in r for r in rows if "plywood" in r)  # the cladding's grain up the wall
    assert len([r for r in rows if "cut to its outline (5 sides)" in r]) == 4  # the gables' raked sheets
    totals = text.split("| product | sheets |")[1]
    for product, n in (("18mm OSB/3", 3), ("12mm plywood", 12), ("11mm OSB/3", 6)):
        assert re.search(rf"\| {re.escape(product)} \| {n} \|", totals), totals
    svgs = [f for f in files if f.suffix == ".svg"]
    assert len(svgs) == 21 and all(f.read_text().startswith("<svg") for f in svgs)
    for row in (line for line in text.split("## Sheets to buy")[1].splitlines() if re.match(r"\| \d+mm ", line)):
        cells = [c.strip() for c in row.split("|")]
        if " x " in cells[3]:  # a sheet's row (not a total's): its yield a share of what it holds
            assert 0 < int(cells[7].rstrip("%")) <= 100, row
    # the timber pack no longer lists the sheets as not given
    from aicad.kits.framing.kernel.fab_timber import write_timber
    timber, _ = write_timber(result.built, bom_build(result, profile), profile)
    assert "floor deck" not in timber.split("Not given")[1] and "`boards.md`" in timber


@pytest.mark.slow
def test_its_erection_order(tmp_path_factory):
    """Item 2 of plan rev 2: the floor and four wall panels are assemblies of their own, framed flat and nailed to
    the floor and each other: the shed goes up floor, walls, gable posts and ridge, ties, rafters, then the anchors;
    each wall's own order is sole, studs, top plate; the sheets go on after what they are nailed to."""
    root = Path(shutil.copytree(SHED, tmp_path_factory.mktemp("s") / "shed", ignore=IGNORE))
    r = build_file("parts/shed.py", root=root, level="heavy", only=["build_order"])
    orders = [c for c in r.checks if c.name.startswith("build_order")]
    assert len(orders) == 6 and all(c.passed for c in orders), [c.message for c in orders]
    top = next(c for c in orders if c.message.startswith("build_order: 64 steps"))
    parts = [line.split()[1] for line in top.message.splitlines() if line[:2].strip().isdigit()]
    assert parts[0] == "floor" and set(parts[1:5]) == {"f_wall", "k_wall", "l_wall", "r_wall"}, parts
    assert parts.index("ridge") < min(i for i, p in enumerate(parts) if "rafter" in p), parts
    # each anchor after its rafter; the sheets (plan rev 2 item 10) after what they are nailed to: the deck and the
    # cladding after the walls, each roof sheet after its rafters
    anchors = [p for p in parts if "anchor" in p]
    assert len(anchors) == 12 and all(parts.index(p) > parts.index(p.replace("_ties[", "_rafters[").removesuffix(
        "_anchor")) for p in anchors), parts
    walls = max(parts.index(w) for w in ("f_wall", "k_wall", "l_wall", "r_wall"))
    assert all(parts.index(p) > walls for p in parts if "deck" in p or "clad" in p), parts
    for p in (p for p in parts if "_roof[" in p):
        nailed = top.message.split(f" {p}  (nailed to ")[1].split(";")[0].split(", ")
        assert nailed and all(parts.index(r) < parts.index(p) for r in nailed), (p, nailed)
    assert "(nailed to floor; " in top.message, top.message
    wall = next(c for c in orders if "studs[5]  (nailed to sole; " in c.message)
    lines = [line.split()[1] for line in wall.message.splitlines() if line[:2].strip().isdigit()]
    assert lines[0] == "sole" and lines[7] == "top", lines
    assert "frame the wall flat on the floor deck, then stand it up" in wall.message


def test_the_nails_carry_the_rafters_thrust(result):
    holds = {c.name.split(":")[1].split(",")[0].strip(): c for c in result.checks
             if c.name.startswith("framing nails_hold")}
    assert all(c.passed for c in holds.values()), [c.message for c in holds.values() if not c.passed]
    tie = holds["tl[2]"]  # 3 x 3.35x75 through the 47mm tie into the rafter: Johansen mode e, 732N each
    assert "F_v,Rk 732N (Johansen mode e" in tie.message and "1.35G + 1.5Q (medium, k_mod 0.8)" in tie.message
    # its three nails in one row along the tie's grain (the least favourable layout): n_ef 3^0.85 = 2.54
    assert "n_ef 2.54 of 3 (rows of 3" in tie.message and 80 < float(tie.measured.rstrip("%")) < 100, tie.message
    # an end rafter's top bears on the ridge over the gable's post (ridge="beam"): no thrust, so no nails_hold
    assert "l_nailed[0]" not in holds


def test_the_birdsmouth_ridge_and_header(result):
    spans = {c.name.split(":")[1].split(" on ")[0].strip(): c for c in result.checks
             if c.name.startswith("framing span")}
    # the deepest notch at the plate: the heel's over the cladding (31.6mm), deeper than the seat's over the plate
    assert "notched 31.6mm over top and l_clad[1] (h_ef 68.4 of 100mm" in spans["l_rafters[3]"].message
    assert "k_v 0.67" in spans["l_rafters[3]"].message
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
    door = racks["f_wall"]  # two 725mm plywood sheets beside the door govern; the sheet over it is not counted
    assert "f_clad[0] 725mm wide (c 0.76), its edge nails at 138mm at most" in door.message, door.message
    assert "f_clad[2] is not nailed to both the wall's sole and its top plate: not counted" in door.message
    assert "F_f,Rd 541N" in door.message  # a 2.65 x 50 nail through 12mm plywood into C16, x1.2 at an edge
    assert float(door.measured.rstrip("%")) > float(racks["k_wall"].measured.rstrip("%"))
    # each clad run's ends held down to the sole: by the door, 2.40kN x 1.9 / 0.725 over 2 runs = 3.14kN on two SSPs
    assert "jack_l, studs[1] to sole: 2 x SSP resist 3.56kN of 3.14kN (88%)" in door.message, door.message
    # 1.08kN before the rafters' tails were cut plumb (round two): the end rafter's face in the wind is a little less
    assert "studs[0] to sole: 1 x SSP resist 1.78kN of 1.07kN" in racks["l_wall"].message


def test_the_rafter_tails_are_cut_plumb_and_the_skew_nails_are_lines(result):
    """Wood and timber round two (D): each rafter's tail is cut plumb on the fascia's line (`framing.end_cut`), and
    each skew nail is a line whose lengths in its two members are read from the bodies as built."""
    cuts = [c for c in result.checks if c.name.startswith("framing ") and "'s end a cut plumb" in c.name]
    assert len(cuts) == 12 and all(c.passed for c in cuts), [c.message for c in cuts if not c.passed]
    assert all("25deg off square, 109.6cm3 off" in c.message for c in cuts), cuts[0].message
    stock = [d for d in result.diagnostics if d.code == "timber-stock" and "rafter" in d.path]
    assert len(stock) == 12 and all("its start angled 25.0deg" in d.message for d in stock), stock[0].message
    skew = {c.name.split(":")[0].split()[-1]: c for c in result.checks if "skew-nailed into" in c.name}
    assert len(skew) == 54 and all(c.passed and not c.warns for c in skew.values())
    # a rafter on its 47mm plate: a 90mm nail started 30mm up at 30deg ran 1mm out of the plate's underside, so it is
    # a 75mm one, 29mm in the rafter and 46mm in the plate (two thirds of 90, 60mm, before round two)
    assert "29mm in l_rafters[1], 46mm in top (8d 26.8mm)" in skew["l_nailed[1]"].message, skew["l_nailed[1]"].message
    assert "35mm in joists[1], 55mm in bearers[1] (8d 30.0mm)" in skew["on_bearers[4]"].message, \
        skew["on_bearers[4]"].message
    # the gable stud is 75mm deep and the end rafter 47mm thick: the nail on its outer face crosses the joint beyond
    # the rafter and reaches only 34mm into it, still over 8d
    assert "34 to 55mm in l_rafters[0]" in skew["f_gr[0]"].message, skew["f_gr[0]"].message


# the example's golden (tests/examples/golden.py)
test_unchanged = golden_test("shed/parts/shed.py")
