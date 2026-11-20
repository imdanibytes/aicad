"""Sheet goods (`process = "board"`, plan rev 2 item 10): `framing.sheet`'s refusals and `framing.under`; a sheet
nailed to the members under it (`kernel.framing.sheet_nail_facts`): the fewest nails at Eurocode 5's sheathing
spacings, 150mm where the sheet's edge lands and 300mm on an intermediate support, too few or too short nails failing,
a nail run out of the far side warning, end grain refused; a sheet never nailed into; the `board-stock` and
`board-size` lints and `[board]`; `aicad.kits.wood.guillotine.nest` and `nail_row`; the fab pack's `boards.md` and its layouts."""
import math

import pytest

from aicad import Assembly, Box, Part, build, mm
from aicad.kits.wood import guillotine
from aicad.kits.wood.guillotine import Piece
from aicad.kits.framing import board_rules as rules
from aicad.cards import timber
from aicad.kits import framing

S = timber.metric(47, 100)


def at(*c):
    return tuple(v * mm for v in c)


class Deck(Assembly):
    """Three joists on edge 600mm apart and a 1220 x 1247mm sheet on them, its edges flush with the outer joists'
    outer sides (each edge lands on a joist), nailed to each joist `framing.under` names."""

    spec, thickness, product, material = timber.osb(18), None, None, None
    size, nails, up, post = "2.65x50", None, (0, 0, 1), False

    def build(self):
        z = 50 if self.up == (0, 0, 1) else 23.5  # on edge, or laid flat (47mm deep)
        joists = []
        for k, y in enumerate((23.5, 623.5, 1223.5)):
            joist = framing.member(at(0, y, z), at(1220, y, z), spec=S, up=self.up)
            setattr(self, f"joist_{k}", joist)
            joists.append(joist)
        top = 2 * z
        kw = {"spec": self.spec} if self.spec is not None else {
            "thickness": self.thickness, "product": self.product, "material": self.material}
        self.deck = framing.sheet(at(610, 0, top), at(610, 1247, top), width=1220 * mm, out=(0, 0, 1), **kw)
        if self.post:  # a post standing under the sheet's middle: its end grain on the sheet
            self.post_ = framing.member(at(610, 300, 0), at(610, 300, top), spec=S, up=(1, 0, 0))
            self.np = framing.nail(self.deck, self.post_, nails=4, size=self.size)
        for k, m in enumerate(framing.under(self.deck, joists + ([self.post_] if self.post else []))):
            setattr(self, f"n_{k}", framing.nail(self.deck, m, size=self.size, nails=self.nails))

    def checks(self):
        yield from framing.checks(self)


def deck(**kw):
    return build(type("D", (Deck,), kw)())


def nails_of(result):
    return {c.name.split(": ")[1].split()[0]: c for c in result.checks if c.name.startswith("framing n")}


def test_a_sheet_is_nailed_at_the_sheathing_spacings():
    r = deck()
    checks = {c.name.split()[1].rstrip(":"): c for c in r.checks if c.name.startswith("framing n_")}
    assert set(checks) == {"n_0", "n_1", "n_2"}
    assert all(c.passed and c.warns is None for c in checks.values()), [c.message for c in checks.values()]
    # 1220mm along each joist less 3d (7.95mm) at each of the sheet's edges: 1204mm usable
    usable = 1220 - 2 * rules.PANEL_EDGE * 2.65
    edge, field = math.ceil(usable / 150) + 1, math.ceil(usable / 300) + 1
    for k, n in (("n_0", edge), ("n_1", field), ("n_2", edge)):
        assert f"{n} x 2.65x50mm through deck (18mm) into joist_" in checks[k].message, checks[k].message
    assert "the sheet's edge on it: at most 150mm" in checks["n_0"].message
    assert "an intermediate support: at most 300mm" in checks["n_1"].message
    assert "32mm in it (8d 21.2mm)" in checks["n_0"].message
    assert not [d for d in r.diagnostics if d.level in ("error", "warning") and d.suppressed_reason is None]


def test_too_few_nails_fail_with_the_count_to_use():
    checks = [c for c in deck(nails=3).checks if c.name.startswith("framing n_")]
    assert len(checks) == 3 and all(not c.passed for c in checks)
    edge = next(c for c in checks if c.name.startswith("framing n_0"))
    assert "3 nails along 1204mm are 602mm apart, over 150mm (the sheet's edge on it" in edge.message, edge.message
    assert "10.8): use 10 (" in edge.message, edge.message


def test_too_many_nails_fail():
    checks = [c for c in deck(nails=200).checks if c.name.startswith("framing n_")]
    assert checks and all(not c.passed and "don't fit" in c.message for c in checks)


def test_a_nail_short_of_8d_fails():
    r = deck(spec=None, thickness=40 * mm, product="40mm LVL", material="plywood")
    c = next(c for c in r.checks if c.name.startswith("framing n_0"))
    assert not c.passed and "under 8d (21.2mm" in c.message and "at least 61mm long" in c.message, c.message


def test_a_nail_out_of_the_far_side_warns():
    r = deck(spec=timber.plywood(12), size="3.35x75", up=(0, 1, 0))  # 63mm into a 47mm deep joist
    c = next(c for c in r.checks if c.name.startswith("framing n_0"))
    assert c.passed and c.warns == "framing-nail-through", c.message


def test_end_grain_is_refused_and_under_leaves_it_out():
    r = deck(post=True)
    c = next(c for c in r.checks if c.name.startswith("framing np"))
    assert not c.passed and "not its end grain" in c.message, c.message
    assert len([c for c in r.checks if c.name.startswith("framing n_")]) == 3  # the joists, not the post


def _refused(build_body, words):
    class Bad(Assembly):
        def build(self):
            build_body(self)

    errors = [d.message for d in build(Bad()).diagnostics if d.level == "error"]
    assert any(words in e for e in errors), errors


def pts(*points):
    return [at(*q) for q in points]


def _sheet(**kw):
    args = {"width": 1220 * mm, "out": (0, 0, 1), "spec": timber.osb(18), **kw}
    return framing.sheet(at(0, 0, 100), at(0, 2440, 100), **args)


@pytest.mark.parametrize("kw, words", [
    ({"spec": timber.metric(47, 100)}, "a timber card sheet"),
    ({"spec": None}, "names what the sheet is"),
    ({"thickness": 18 * mm}, "not both"),
    ({"out": (0, 1, 0)}, "runs along the sheet"),
    ({"out": "up"}, "is a direction"),
    ({"width": 0 * mm}, "more than 0mm"),
    ({"outline": pts((0, 0), (1000, 0))}, "three or more points"),
    ({"outline": pts((0, -610), (2440, -610), (2440, 700))}, "lies outside the sheet"),
    ({"outline": pts((0, -610), (2440, -610), (1200, 0), (2440, 610), (0, 610))}, "a convex shape"),
    ({"openings": [at(0, -100, 500, 100)]}, "an opening at an edge is the outline's"),
    ({"grain": "yes"}, "grain= is True or False"),
])
def test_sheet_refusals(kw, words):
    _refused(lambda s: setattr(s, "deck", _sheet(**kw)), words)


def test_nail_refusals_with_a_sheet():
    def joist(s):
        return framing.member(at(0, 23.5, 50), at(1220, 23.5, 50), spec=S, up=(0, 0, 1))

    def into_a_sheet(s):
        s.j, s.deck = joist(s), framing.sheet(at(610, 0, 100), at(610, 1247, 100), width=1220 * mm, out=(0, 0, 1),
                                              spec=timber.osb(18))
        s.n = framing.nail(s.j, s.deck)

    def skewed(s):
        s.j, s.deck = joist(s), framing.sheet(at(610, 0, 100), at(610, 1247, 100), width=1220 * mm, out=(0, 0, 1),
                                              spec=timber.osb(18))
        s.n = framing.nail(s.deck, s.j, skew=True)

    def apart(s):  # a joist 5mm under the sheet: no contact to count nails on
        s.j = framing.member(at(0, 23.5, 45), at(1220, 23.5, 45), spec=S, up=(0, 0, 1))
        s.deck = framing.sheet(at(610, 0, 100), at(610, 1247, 100), width=1220 * mm, out=(0, 0, 1),
                               spec=timber.osb(18))
        s.n = framing.nail(s.deck, s.j)

    _refused(into_a_sheet, "is a sheet: nail the sheet onto the member it lies on")
    _refused(skewed, "nailed square through its face")
    _refused(apart, "doesn't lie flat on a side of j")


def test_a_raked_sheet_builds_to_its_outline_and_its_opening():
    class Gable(Assembly):
        def build(self):
            self.clad = framing.sheet(at(0, 0, 0), at(0, 0, 1200), width=1200 * mm, out=(-1, 0, 0),
                                      spec=timber.plywood(12), grain=True,
                                      outline=pts((0, -600), (600, -600), (1200, 0), (600, 600), (0, 600)),
                                      openings=[at(200, -100, 400, 100)])

    r = build(Gable())
    assert r.built is not None and not [d for d in r.diagnostics if d.level == "error"]
    from aicad.kits.framing.kernel.fab_boards import board_nodes
    from aicad.kernel.faces import volume
    from aicad.profile import Profile

    [node] = board_nodes(r.built, Profile())
    face = 1200 * 600 + 600 * 1200 / 2 - 200 * 200  # the rectangle below, the triangle above, the opening out
    assert volume(node.local_body.shape) == pytest.approx(face * 12, rel=1e-6)
    [stock] = [d for d in r.diagnostics if d.code == "board-stock"]
    assert "12mm plywood, cut 1200 x 1200mm, its grain along the sheet's; cut to its outline (5 sides), 1 opening " \
           "cut out" in stock.message, stock.message


def test_board_size_warns_past_every_sheet_sold_and_board_sheets_lifts_it():
    from aicad.profile import Profile

    class Big(Assembly):
        grain = False

        def build(self):
            self.wide = framing.sheet(at(0, 0, 0), at(0, 2440, 0), width=1300 * mm, out=(0, 0, 1),
                                      spec=timber.plywood(18), grain=self.grain)

    [d] = [d for d in build(Big()).diagnostics if d.code == "board-size"]
    assert d.level == "warning" and "2440 x 1300mm is bigger than every sheet sold (2440 x 1220mm)" in d.message
    assert "allow('board-size'" in d.message
    roomy = Profile(sections={"board": {"sheets": ((3050 * mm, 1525 * mm),)}})
    assert not [d for d in build(Big(), roomy).diagnostics if d.code == "board-size"]

    class Tall(Assembly):  # 1200 x 2400 fits only turned: refused when its grain must run along the sheet
        grain = True

        def build(self):
            self.tall = framing.sheet(at(0, 0, 0), at(0, 1200, 0), width=2400 * mm, out=(0, 0, 1),
                                      spec=timber.plywood(18), grain=self.grain)

    assert [d for d in build(Tall()).diagnostics if d.code == "board-size"]
    assert not [d for d in build(type("T", (Tall,), {"grain": False})()).diagnostics if d.code == "board-size"]


def test_a_plain_board_part_is_read_from_its_body():
    class Panel(Part):
        process = "board"
        material = "mdf"

        def build(self):
            self.body = Box(600 * mm, 9 * mm, 400 * mm)

    [d] = [d for d in build(Panel()).diagnostics if d.code == "board-stock"]
    assert "9mm mdf, cut 600 x 400mm" in d.message, d.message


def test_board_reads_from_the_profile(tmp_path):
    from aicad.errors import AicadError
    from aicad.profile import Profile, load_profile

    (tmp_path / "aicad.toml").write_text('[board]\nsheets = [["2500mm", "1250mm"], ["3050mm", "1525mm"]]\n'
                                         'kerf = "4mm"\n')
    p = load_profile(tmp_path / "aicad.toml")
    board = p.settings("board")
    assert board.sheets == ((2500 * mm, 1250 * mm), (3050 * mm, 1525 * mm)) and board.kerf == 4 * mm
    assert Profile().settings("board").sheets is None and Profile().settings("board").kerf == 3 * mm
    for bad in ('kerf = "30mm"', 'kerf = "3deg"', 'sheets = [["2440mm"]]', 'sheets = [["0mm", "1220mm"]]',
                'sheets = []', 'size = "2440mm"'):
        (tmp_path / "aicad.toml").write_text(f"[board]\n{bad}\n")
        with pytest.raises(AicadError) as exc:
            load_profile(tmp_path / "aicad.toml")
        assert "board." in str(exc.value.path), bad


# --- nesting ---------------------------------------------------------------------------------------------------------

def _nest(pieces):
    """The sheet goods' nest (`aicad.kits.wood.guillotine.nest`) on the sheets sold with the saw's kerf."""
    return guillotine.nest(pieces, rules.SHEETS, rules.KERF)


def test_two_pieces_share_a_sheet_with_the_kerf_between():
    sheets, unplaced = _nest([Piece("a", 1200, 1200), Piece("b", 1200, 1200)])
    assert not unplaced and len(sheets) == 1 and sheets[0].size == (2440.0, 1220.0)
    a, b = sorted(sheets[0].placed, key=lambda p: p.x)
    assert b.x - (a.x + a.dx) >= rules.KERF - 1e-9
    # two 1219mm pieces and a 3mm kerf don't fit 2440mm: a second sheet
    assert len(_nest([Piece("a", 1219, 1220), Piece("b", 1219, 1220)])[0]) == 2


def test_a_sheet_is_bought_as_the_smallest_size_that_holds_it():
    [sheet], _ = _nest([Piece("a", 2000, 1000)])
    assert sheet.size == (2400.0, 1200.0) and sheet.yield_ == pytest.approx(2000 * 1000 / (2400 * 1200))
    assert sheet.used + sheet.offcut == pytest.approx(2400 * 1200)
    assert all(x + dx <= 2400 + 1e-9 and y + dy <= 1200 + 1e-9 for x, y, dx, dy in sheet.free)


def test_a_piece_turns_only_where_its_grain_lets_it():
    pieces = [Piece("a", 2440, 600), Piece("b", 600, 1220, turns=True)]
    sheets, _ = _nest(pieces)
    turned = {p.piece.key: p.turned for s in sheets for p in s.placed}
    assert turned == {"a": False, "b": True} and len(sheets) == 1  # b turned across into a's offcut strip
    fixed = _nest([Piece("a", 2440, 600), Piece("b", 600, 1220, turns=False)])[0]
    assert not any(p.turned for s in fixed for p in s.placed) and len(fixed) == 2


def test_a_piece_too_big_for_every_sheet_is_unplaced():
    sheets, unplaced = _nest([Piece("big", 3000, 1300), Piece("ok", 500, 500)])
    assert [p.key for p in unplaced] == ["big"] and len(sheets) == 1
    assert _nest([Piece("x", 1200, 2400, turns=False)])[1]  # fits only turned
    assert not _nest([Piece("x", 1200, 2400)])[1]


def test_nail_row_counts_and_edges():
    outline = [(0, -610), (1220, -610), (1220, 610), (0, 610)]
    edge = rules.nail_row([(0, -610), (1220, -610), (1220, -563), (0, -563)], (1, 0), outline, 2.65)
    field = rules.nail_row([(0, -23.5), (1220, -23.5), (1220, 23.5), (0, 23.5)], (1, 0), outline, 2.65)
    assert edge.edge and not field.edge and edge.most == 150 and field.most == 300
    assert edge.usable == pytest.approx(1220 - 2 * 3 * 2.65) and edge.fewest == math.ceil(edge.usable / 150) + 1
    assert field.least == pytest.approx(0.85 * 10 * 2.65) and field.room == math.floor(field.usable / field.least) + 1
    sliver = rules.nail_row([(0, -610), (1220, -610), (1220, -605), (0, -605)], (1, 0), outline, 2.65)
    assert sliver.fewest == 0 and sliver.room == 0  # 5mm: under 3d + 5d across


# --- the fab pack ----------------------------------------------------------------------------------------------------

def test_the_boards_pack(tmp_path):
    from aicad.kernel.fab_bom import bom_build
    from aicad.kits.framing.kernel.fab_boards import pack, write_boards
    from aicad.profile import Profile

    r, profile = deck(), Profile()
    text, files, gaps = write_boards(r.built, bom_build(r, profile), tmp_path, profile)
    assert not gaps
    assert "| `deck` | 18mm OSB/3 | 1247 x 1220mm | yes | - |" in text, text
    assert "| 18mm OSB/3 | 1 | 2440 x 1220 |" in text  # one sheet, the smallest OSB/3 sold
    [svg] = files
    assert svg.name == "18mm-osb-3-1.svg" and svg.read_text().startswith("<svg")
    assert pack(r.built, bom_build(r, profile), tmp_path, profile)[1] is True

    class Bare(Assembly):
        def build(self):
            self.j = framing.member(at(0, 0, 50), at(1000, 0, 50), spec=S, up=(0, 0, 1))

    bare = build(Bare())
    assert write_boards(bare.built, bom_build(bare, profile), None, profile)[0] == ""
    assert pack(bare.built, bom_build(bare, profile), tmp_path, profile) == (None, False, [])


def test_the_bom_blank_names_the_sheet():
    from aicad.kernel.fab_bom import bom_build
    from aicad.profile import Profile

    r = deck()
    stocks = [row.stock for row in bom_build(r, Profile()).rows]
    assert "1247 x 1220mm, cut from 18mm OSB/3 sheet (boards.md)" in stocks, stocks
