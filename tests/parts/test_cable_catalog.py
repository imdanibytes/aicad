"""Cables and terminals in the catalogue (W1 spec §1, §2): each cable row the research's (od, g/m, k, the radius it
needs), each terminal's allowance and rating with its source, the stock leads, a cable or terminal of your own; the
`lead` ports where a bought part's cable leaves; a chain's separator and clamps; a Plug refuses a Terminal. And
(the review's) every value of your own labelled given and checked, a drag chain of your own refused unless its inside
is inside its outside, a Nema lead of your own named by the route that works."""
import pytest

from aicad.kits.cnc import chain_data
from aicad import Box, Datum, Part, evaluate, mm
from aicad.library.catalogue_search import lookup
from aicad.kernel.faces import bounds, volume
from aicad.parts import PartError
from aicad.kits.wiring import CABLES, TERMINALS, CableSpec, Terminal, cable, terminal
from aicad.kits.mech import Nema, Servo
from aicad.kits.cnc import DragChain, Spindle
from aicad.kits.wiring import cable_catalogue as cd

RESEARCH = [  # the spec's table (the research's): od mm, g/m, k moving, the chain radius it needs
    ("CF9_3X014", 4.0, 15, 5, 20), ("CF9_INI_4X034", 5.0, 31, 5, 25), ("CF9_4X05", 5.5, 36, 5, 27.5),
    ("CF10_4X025C", 6.5, 52, 5, 32.5), ("CF10_4X05C", 7.0, 68, 5, 35), ("CF130UL_4G05", 6.5, 60, 7.5, 48.75),
    ("CF5_4G075", 7.0, 68, 6.8, 47.6), ("CF10_4G15C", 9.0, 144, 5, 45),
    ("LAPP_SERVO_FD796CP_4G15", 9.1, None, 7.5, 68.25), ("LAPP_UNITRONIC_FDCP_2X2X025", 6.6, None, 7.5, 49.5)]


@pytest.mark.parametrize("name, od, gm, k, need", RESEARCH)
def test_the_rows_are_the_researchs(name, od, gm, k, need):
    c = cable(name)
    assert c.od.value == od and c.k_moving.value == k and c.radius(True) == pytest.approx(need) and c.flex_rated
    assert (c.g_per_m is None) == (gm is None) and (gm is None or c.g_per_m.value == gm)
    assert c.k_fixed.value == (4.0 if name.startswith("LAPP") else 5.0)  # igus' conservative 5·d, LAPP's 4·d
    assert c.od.source.kind in ("maker", "public") and not c.typical


def test_cf130ul_keeps_the_2012_values_and_says_why():
    c = cable("CF130UL_4G05")
    assert (c.od.value, c.g_per_m.value) == (6.5, 60) and "6.0mm and 48g/m were not verified" in c.od.source.note
    # every step of its life names its figure (research cable_data.md §4: 8.5·d at 7.5M, 9.5·d at 10M)
    assert c.life == ((7.5, 5_000_000), (8.5, 7_500_000), (9.5, 10_000_000))
    assert all(f"{k:g} x d at {n}" in c.life_source.where for k, n in ((7.5, "5 million"), (8.5, "7.5 million"),
                                                                      (9.5, "10 million")))


def test_each_allowance_source_names_what_it_is():
    """Task 2 review: a plain end (no terminal, or USB_C) cited "a crimp housing's cable allowance"; the ferrules' row
    came from search snippets with no note, as JST PH's has."""
    assert "no terminal, or a panel connector" in cd.PLAIN_END.source.title and cd.PLAIN_END.value == 10 and \
        cd.PLAIN_END.typical and "crimp housing" not in cd.PLAIN_END.source.title
    assert "search snippets" in cd.PHOENIX_AI.note and "not opened" in cd.JST_PH_SOURCE.note


def test_the_cable_module_leaves_items_to_data():
    """Task 2 review: `aicad.parts` star-imports every *_data module; only parts.data's ITEMS is the package's."""
    import aicad.parts
    from aicad.parts import data

    assert "ITEMS" not in cd.__all__ and aicad.parts.ITEMS is data.ITEMS
    assert set(cd.ITEMS) == {*CABLES.values(), *TERMINALS.values()}


def test_the_stock_leads():
    a, b = cable("LEAD_17HS19"), cable("LEAD_23HS22")
    assert (a.stock.value, a.tolerance.value, b.stock.value, b.tolerance.value) == (1000, 15, 500, 10)  # its drawing
    assert a.pins == ("A+", "A-", "B+", "B-") and a.colors == ("BK", "GN", "RD", "BU")
    assert not a.flex_rated and a.typical and a.od.source is cd.LEAD_OD and a.mm2 is None
    assert a.radius(True) == a.radius(False) == 40.0 and a.k_moving.source is cd.KABELSCHLEPP_10D


def test_a_chain_takes_cables_up_to_its_radius_over_k():
    """Spec §10: d_max = R/k at 5·d: 3.6, 5.0, 5.6, 7.6 and 9.6mm at R18, R25, R28, R38 and R48."""
    radii = sorted({c.r.value for c in chain_data.CHAINS.values()})
    assert radii == [18, 25, 28, 38, 48]
    assert [r / 5 for r in radii] == pytest.approx([3.6, 5.0, 5.6, 7.6, 9.6])
    fits = [n for n, c in CABLES.items() if c.flex_rated and c.radius(True) <= 18]
    assert fits == []  # the generic R18 carries no catalogued chain cable


def test_a_cable_of_your_own():
    plain = CableSpec("MY_LEAD", od=6 * mm, cores=4, flex_rated=False)
    assert plain.radius(True) == 60 and plain.k_moving.source is cd.KABELSCHLEPP_10D
    mine = CableSpec("MINE", od=6 * mm, cores=4, k_moving=7.5, k_fixed=4, source="its datasheet")
    assert mine.radius(False) == 24 and mine.k_moving.source.title == "its datasheet"
    assert mine.od.source.title == "its datasheet" and mine.od.typical  # every value of your own says where from
    lead = CableSpec("SG90_LEAD", od=3 * mm, cores=3, flex_rated=False, stock=250 * mm, source="stated: the servo's")
    assert lead.stock.value == 250 and lead.stock.source.title == "stated: the servo's" and lead.radius(False) == 30
    with pytest.raises(PartError, match=r"give k_moving= from its datasheet .* or flex_rated=False"):
        CableSpec("BAD", od=6 * mm, cores=4)
    with pytest.raises(PartError, match="od is its outer diameter, a length over 0"):
        CableSpec("BAD", od=0 * mm, cores=4, k_moving=5, k_fixed=5)


def test_every_value_of_your_own_is_labelled_given():
    """Decision 38: a plain od, section, weight, stock, tolerance and life of your own are labelled given (a typical
    source titled with your source= text, or "your own cable (no source given)"), as its plain bend factors are; the
    catalogue's own values keep theirs. Every rule reads a value's source."""
    from aicad.core.units import g, m, mm2

    own = CableSpec("MY_CABLE", od=6 * mm, cores=4, k_moving=7.5, k_fixed=4, mm2=0.5 * mm2, g_per_m=40 * g / m,
                    stock=500 * mm, tolerance=10 * mm,
                    life=((7.5, 5_000_000),), source="its datasheet")
    for what in ("od", "mm2", "g_per_m", "stock", "tolerance"):
        value = getattr(own, what)
        assert value.source.title == "its datasheet" and value.typical and value.source.note == \
            "given with CableSpec(...)", what
    assert (own.od.value, own.mm2.value, own.g_per_m.value, own.stock.value, own.tolerance.value) == (6, 0.5, 40,
                                                                                                         500, 10)
    assert own.life_source.title == "its datasheet" and own.life == ((7.5, 5_000_000),)
    anon = CableSpec("MY_LEAD", od=4 * mm, cores=4, flex_rated=False, stock=300 * mm)
    assert anon.od.source.title == anon.stock.source.title == "your own cable (no source given)"
    assert cable("LEAD_17HS19").stock.source is cd.STEPPERONLINE_LEAD  # the catalogue's keep their own
    assert own.extra()["k_moving"] == "7.5 x d (its datasheet)"


@pytest.mark.parametrize("given, words", [
    ({"od": 6}, "od is its outer diameter, a length over 0 (od=6*mm), got 6"),
    ({"od": float("nan") * mm}, "od is its outer diameter, a length over 0 (od=6*mm), got nanmm"),
    ({"mm2": 0.5}, "mm2 is each core's section, an area over 0 (mm2=0.5*mm2), got 0.5"),
    ({"mm2": -0.5 * mm * mm}, "mm2 is each core's section, an area over 0 (mm2=0.5*mm2), got -0.5mm²"),
    ({"g_per_m": 40}, "g_per_m is its weight per metre, over 0 (g_per_m=40*g/m), got 40"),
    ({"stock": 250}, "stock is the length it comes in, a length over 0 (stock=500*mm), got 250"),
    ({"stock": -5 * mm}, "stock is the length it comes in, a length over 0 (stock=500*mm), got -5mm"),
    ({"stock": float("inf") * mm}, "stock is the length it comes in, a length over 0 (stock=500*mm), got infmm"),
    ({"stock": 500 * mm, "tolerance": -1 * mm}, "tolerance is its stock length's ± tolerance, 0mm or more and under "
                                                 "its stock (tolerance=15*mm), got -1mm"),
    ({"stock": 500 * mm, "tolerance": 500 * mm}, "tolerance is its stock length's ± tolerance, 0mm or more and under "
                                                  "its stock (tolerance=15*mm), got 500mm"),
    ({"tolerance": 15 * mm}, "tolerance is its stock length's ± tolerance: give stock= with it (stock=500*mm, "
                             "tolerance=15*mm)"),
    ({"life": ((7.5,),)}, "life is ((k, double strokes), ...), the maker's guaranteed life at each bend factor "
                          "(life=((7.5, 5_000_000),)), got ((7.5,),)"),
    ({"life": ((0, 5_000_000),)}, "life is ((k, double strokes), ...)"),
    ({"life_source": "igus"}, "life_source is its life's Source (aicad.cards.Source), or None: your source= text"),
    ({"colors": "BK GN"}, "colors is each core's colour, a tuple of text (colors=(\"BK\", \"GN\", \"RD\", \"BU\")), "
                          "got 'BK GN'"),
    ({"pins": (1, 2)}, "pins is each core's pin name, a tuple of text (pins=(\"A+\", \"A-\", \"B+\", \"B-\")), got "
                       "(1, 2)"),
    # W1 fix batch 4 (final review m11): "no" is truthy, and the harness wrote shield: true; pins and colours a
    # harness writes against its core count
    ({"shielded": "no"}, "shielded is whether it has a screen, True or False (shielded=True), got 'no'"),
    ({"flex_rated": 1}, "flex_rated is whether it is rated for a moving chain, True or False (flex_rated=False), got "
                        "1"),
    ({"pins": ("A+", "A-", "B+")}, "pins is each core's pin name, one for each of its 4 cores, got 3"),
    ({"colors": ("BK", "GN", "RD", "BU", "YE")}, "colors is each core's colour, one for each of its 4 cores, got 5"),
    ({"name": ""}, "a CableSpec's name is its catalogue name, text (name=\"MY_CABLE\"), got ''"),
    ({"source": 5}, "source is your text naming where its values come from (source=\"its datasheet\"), got 5"),
])
def test_a_cable_of_your_own_is_refused_naming_the_field(given, words):
    """Each refusal a PartError at your line naming the field and a value that passes: never an AttributeError or a
    TypeError later, in a rule."""
    args = {"name": "MY_CABLE", "od": 6 * mm, "cores": 4, "k_moving": 7.5, "k_fixed": 4, **given}
    with pytest.raises(PartError) as err:
        CableSpec(**args)
    assert words in err.value.message, err.value.message
    assert err.value.source is not None and err.value.source.startswith(__file__), err.value.source


@pytest.mark.parametrize("name, allowance, rating, by", [
    ("JST_XH", 10, 3.0, "Digi-Key"), ("JST_PH", 10, 2.0, "JST ePH"), ("MICROFIT_3", 10, 5.0, "RS"),
    ("HARWIN_254", 10, None, None), ("GX16", 10, 5.0, "GX16"), ("FERRULE_05", 11, None, None),
    ("FERRULE_15", 15, None, None)])
def test_the_terminals(name, allowance, rating, by):
    t = terminal(name)
    assert t.allowance.value == allowance and t.rating == rating
    assert by is None or t.rating_source.title.startswith(by)
    assert t.allowance.typical == (name not in ("FERRULE_05", "FERRULE_15"))  # a crimp housing's 10mm is typical


def test_gx16s_rating_is_typical_and_says_why():
    assert TERMINALS["GX16"].rating_source.kind == "typical" and "4 to 7A" in TERMINALS["GX16"].rating_source.note


def test_the_catalog_finds_them():
    names = lambda query: {getattr(i, "name", None) for i in lookup(query)}  # noqa: E731
    assert {"CF10_4X05C", "LEAD_17HS19"} <= names("cable") and "CF9_3X014" in names("chainflex")
    assert {"JST_XH", "FERRULE_05"} <= names("terminal") and "FERRULE_15" in names("ferrule")
    assert {"USB_C", "JST_XH", "GX16"} <= names("connector")  # both kinds
    assert "CF10_4X05C" in names("cf10")


def test_a_cables_catalog_line():
    from aicad.actions import catalog_item
    from aicad.profile import Profile

    out = catalog_item(cable("CF10_4G15C"), Profile())
    assert out["kind"] == "cable" and out["part"].startswith('Cable("CF10_4G15C", ends=')
    assert out["k_moving"] == "5 x d (igus chainflex catalogue 2012-06 (mirror))" and out["needs"] == "R45 in a chain"
    assert out["values"] == "datasheet" and out["import"] == "CF10_4G15C"
    lead = catalog_item(cable("LEAD_23HS22"), Profile())
    assert lead["values"] == "typical" and lead["weight"] == "unpublished: no mass"
    assert "section" not in lead and lead["mm2"]["value"] == pytest.approx(0.3255, abs=1e-4)  # AWG 22, its drawing
    assert catalog_item(cable("LEAD_17HS19"), Profile())["section"] == "unpublished"


def _made(line: str, call: str):
    """The `call(...)` a hint line shows, evaluated."""
    from aicad.core.units import mm2

    start, depth = line.index(call + "("), 0
    for i in range(start, len(line)):
        depth += 1 if line[i] == "(" else -1 if line[i] == ")" else 0
        if depth == 0 and line[i] == ")":
            return eval(line[start:i + 1], {"CableSpec": CableSpec, "Terminal": Terminal, "mm": mm, "mm2": mm2})


def test_your_own_lines_make_one():
    """Each hint makes one whose catalogue line reads, every value with its source (the terminal's hint once gave a
    rating with no rating_source, and its extra() raised)."""
    from aicad.actions import catalog_item
    from aicad.profile import Profile
    from aicad.replies import own_lines

    for kind, call in (("cable", "CableSpec"), ("terminal", "Terminal")):
        line = own_lines(kind)[0]
        made = _made(line, call)
        assert made.name.startswith("MY_"), line
        out = catalog_item(made, Profile())
        assert out["kind"] == kind and out["values"] == "typical", out
    plug = _made(own_lines("terminal")[0], "Terminal")
    assert plug.allowance.source.title == plug.rating_source.title == "its datasheet" and plug.allowance.typical
    assert catalog_item(plug, Profile())["rating"] == "4A per contact (its datasheet, typical)"


def test_the_two_terminal_hints_agree():
    """replies.py's line and terminal()'s refusal show the same call."""
    from aicad.replies import own_lines

    with pytest.raises(PartError) as err:
        terminal("NOPE")
    assert _made(err.value.message, "Terminal") == _made(own_lines("terminal")[0], "Terminal")
    assert _made(err.value.message, "Terminal").rating_source.title == "its datasheet"


def test_a_terminal_of_your_own():
    """Labelled given as a cable's values are: its allowance a typical Source titled with your text; a rating with no
    rating_source takes that Source; the catalogue's keep their own."""
    plug = Terminal("MY_PLUG", allowance=12 * mm, rating=4, pins=4, source="its datasheet")
    assert plug.allowance.value == 12 and plug.allowance.typical and plug.allowance.source.title == "its datasheet"
    assert plug.rating == 4.0 and plug.rating_source.title == "its datasheet" and plug.pins == 4
    assert plug.extra()["rating"] == "4A per contact (its datasheet, typical)"
    bare = Terminal("MY_END", allowance=0 * mm)
    assert bare.allowance.source.title == "your own terminal (no source given)" and bare.rating_source is None
    assert bare.extra()["rating"] == "unpublished: not checked"
    assert terminal("JST_XH").allowance.source is cd.STRIP_TYPICAL and terminal("JST_XH").rating_source is \
        cd.DIGIKEY_XH


@pytest.mark.parametrize("given, words", [
    ({"allowance": 12}, "allowance is the cable length it takes (strip and embedded), a length of 0mm or more "
                        "(allowance=12*mm), got 12"),
    ({"allowance": -5 * mm}, "allowance is the cable length it takes (strip and embedded), a length of 0mm or more "
                             "(allowance=12*mm), got -5mm"),
    ({"allowance": float("nan") * mm}, "a length of 0mm or more (allowance=12*mm), got nanmm"),
    ({"rating": "4A"}, "rating is amps per contact, a number over 0 (rating=4.0), or None: unpublished, not checked; "
                       "got '4A'"),
    ({"rating": 0}, "rating is amps per contact, a number over 0 (rating=4.0)"),
    ({"rating": float("inf")}, "rating is amps per contact, a number over 0 (rating=4.0)"),
    ({"rating": 4.0, "rating_source": "JST"}, "rating_source is its rating's Source (aicad.cards.Source), or None: "
                                              "your source= text, got 'JST'"),
    ({"pins": 0}, "pins is how many contacts it takes, a whole number over 0 (pins=4), or None: any count; got 0"),
    ({"pins": 4.0}, "pins is how many contacts it takes, a whole number over 0 (pins=4)"),
    # fix batch 2 (data re-review): per_core, a ferrule's count by the cores, was read as any truthy value
    ({"per_core": "yes"}, "per_core is True for a terminal that goes on each core (a ferrule), False for one per end "
                          "(a housing); got 'yes'"),
    ({"per_core": 1}, "per_core is True for a terminal that goes on each core (a ferrule), False for one per end"),
    ({"name": None}, "a Terminal's name is its catalogue name, text (name=\"MY_PLUG\"), got None"),
    ({"what": 5}, "what is a few words on what it is, text (what=\"a 4-pin crimp housing\"), got 5"),
    ({"source": 5}, "source is your text naming where its values come from (source=\"its datasheet\"), got 5"),
])
def test_a_terminal_of_your_own_is_refused_naming_the_field(given, words):
    """Never short: a negative allowance would shorten the cut; each refusal a PartError at your line."""
    args = {"name": "MY_PLUG", "allowance": 12 * mm, **given}
    with pytest.raises(PartError) as err:
        Terminal(**args)
    assert words in err.value.message, err.value.message
    assert err.value.source is not None and err.value.source.startswith(__file__), err.value.source


def test_a_plug_cuts_a_connector_not_a_terminal():
    """Spec §1: Plug(connector=JST_XH) is refused, naming the difference."""
    from aicad.core.part import ParamError
    from aicad.kits.electronics import Plug

    with pytest.raises(ParamError) as err:
        Plug(connector=cd.JST_XH)
    assert "JST_XH is a Terminal (a cable's end: a crimp housing or a ferrule, no envelope): a Plug cuts a " \
           "Connector's envelope, like USB_C" in err.value.message, err.value.message
    with pytest.raises(ParamError) as err:
        Plug(connector=Terminal("MY_PLUG", allowance=12 * mm))
    assert "MY_PLUG is a Terminal (a cable's end" in err.value.message, err.value.message


@pytest.mark.parametrize("given", ["USB_C", cd.CF9_4X05, 5])
def test_a_plug_given_anything_else_keeps_its_old_refusal(given):
    """The Terminal wording is the spec's for a Terminal only: a string, a bolt or a cable is refused as before W1."""
    from aicad.catalog import M3
    from aicad.core.part import ParamError
    from aicad.kits.electronics import Plug

    for value in (given, M3):
        with pytest.raises(ParamError) as err:
            Plug(connector=value)
        assert err.value.message.startswith("Plug.connector: expected a Connector like USB_C, got "), \
            err.value.message
        assert "a cable's end" not in err.value.message and err.value.code == "unknown-param"


def test_a_nemas_cable_leaves_its_connector():
    """Spec §2: the lead port on the connector keep-out's face (rear, -y), n out of the motor."""
    motor = Nema(17, 40 * mm)
    frame = evaluate(motor).frame_of(motor.ports["lead"].ref)
    assert tuple(frame.origin) == pytest.approx((0, -(42.3 / 2 + 7), -40 + 11 / 2)) and \
        tuple(frame.n) == pytest.approx((0, -1, 0))
    assert Nema(23, model="23HS22-2804S").spec.lead == "LEAD_23HS22" and Nema(17, 40 * mm).spec.lead == ""
    assert Nema(17, 40 * mm, lead="LEAD_17HS19").spec.lead == "LEAD_17HS19"
    with pytest.raises(PartError, match=r"Nema lead 'CF9_4X05'.*stock leads LEAD_17HS19, LEAD_23HS22"):
        Nema(17, 40 * mm, lead="CF9_4X05")


# --- cable-probe b's stuck point 6: which side a motor's lead leaves (Nema(lead_at=)) --------------------------------

SIDES = {"-y": (0, -1), "+y": (0, 1), "+x": (1, 0), "-x": (-1, 0)}


def _tip_bounds(motor) -> tuple:
    """The bounds of the motor's shaft over its D-flat's length (the tip's last `flat_length`), its own axes."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
    from OCP.gp import gp_Pnt

    from aicad.kernel.faces import bounds

    s = motor.spec
    tip = s.pilot_h.value + s.shaft_length.value
    box = BRepPrimAPI_MakeBox(gp_Pnt(-50, -50, tip - s.flat_length.value + 0.1), gp_Pnt(50, 50, tip + 1)).Shape()
    return bounds(BRepAlgoAPI_Common(evaluate(motor).shape, box).Shape())


@pytest.mark.parametrize("side", list(SIDES))
@pytest.mark.parametrize("make", [lambda **k: Nema(17, 40 * mm, lead="LEAD_17HS19", **k),
                                  lambda **k: Nema(23, model="23HS22-2804S", **k)], ids=["17", "23"])
def test_a_nemas_lead_leaves_the_side_lead_at_names(make, side):
    """lead_at= turns the motor on its shaft as its square of screws allows (a quarter or half turn): its connector
    keep-out and its `lead` port leave that side (n out of it, 7mm proud of the flange square, 5.5mm up its rear end),
    and the shaft's D-flat turns with them, facing away; its face, screws and body read the same."""
    motor = make(lead_at=side)
    assert motor.lead_at == side
    s = motor.spec
    f, L = s.flange.value, s.length.value
    w, h, proud = (c.value for c in s.connector)
    u, v = SIDES[side]
    built = evaluate(motor)
    frame = built.frame_of(motor.ports["lead"].ref)
    out = f / 2 + proud
    assert tuple(frame.origin) == pytest.approx((u * out, v * out, -L + h / 2)), frame.origin
    assert tuple(frame.n) == pytest.approx((u, v, 0)), frame.n
    plain = make()
    x0, y0, z0, x1, y1, z1 = bounds(built.shape)
    assert (x0, y0, x1, y1) == pytest.approx((-out if u < 0 else -f / 2, -out if v < 0 else -f / 2,
                                              out if u > 0 else f / 2, out if v > 0 else f / 2), abs=1e-6)
    assert volume(built.shape) == pytest.approx(volume(evaluate(plain).shape), rel=1e-9)
    # the flat faces away from the lead: the shaft's tip is cut back on that side alone
    d, across = s.shaft.value, s.flat.value
    tx0, ty0, _, tx1, ty1, _ = _tip_bounds(motor)
    near = across - d / 2  # the flat's offset from the axis
    want = {"-y": (-d / 2, -d / 2, d / 2, near), "+y": (-d / 2, -near, d / 2, d / 2),
            "+x": (-near, -d / 2, d / 2, d / 2), "-x": (-d / 2, -d / 2, near, d / 2)}[side]
    assert (tx0, ty0, tx1, ty1) == pytest.approx(want, abs=1e-6)


@pytest.mark.parametrize("given", ["+z", "left", 90, None])
def test_lead_at_is_one_of_the_four_sides(given):
    if given is None:  # not given: the drawing's side, -y
        assert Nema(17, 40 * mm).lead_at == "-y"
        return
    with pytest.raises(PartError) as exc:
        Nema(17, 40 * mm, lead_at=given)
    assert 'lead_at is the side its lead leaves, square to its shaft, in its own axes: "+x", "-x", "+y" or "-y" ' \
           '(the drawing\'s -y unless given; it turns the motor on its square of screws)' in exc.value.message, \
        exc.value.message
    assert "test_cable_catalog.py" in str(exc.value.source), exc.value.source


def test_two_motors_whose_leads_leave_different_sides_are_two_bodies():
    """lead_at is part of what the motor is built from (the build cache keys on it)."""
    from aicad import Assembly, build

    class Two(Assembly):
        def build(self):
            self.a = Nema(17, 40 * mm, lead_at="+x")
            self.b = Nema(17, 40 * mm).at(100 * mm, 0 * mm, 0 * mm)

    built = build(Two()).built
    a, b = (bounds(built.children[k].shape) for k in ("a", "b"))
    assert a[3] == pytest.approx(28.15, abs=1e-6) and b[1] == pytest.approx(-28.15, abs=1e-6), (a, b)


def test_a_nemas_lead_of_your_own_is_a_cable_from_its_lead_port():
    """Task 2 review: the refusal named a registration that doesn't exist. It names the route that works: no lead=,
    and your lead a Cable from the motor's lead port with its CableSpec (stock=), which the rules read as given. The
    catalogue's own lead passed as itself is taken by its name."""
    assert Nema(17, 40 * mm, lead=cd.LEAD_17HS19).spec.lead == "LEAD_17HS19"
    mine = CableSpec("MY_LEAD", od=4 * mm, cores=4, flex_rated=False, stock=500 * mm, source="its drawing")
    for given in ("MY_LEAD", mine):
        with pytest.raises(PartError) as err:
            Nema(17, 40 * mm, lead=given)
        message = err.value.message
        assert "registered" not in message and "stock leads LEAD_17HS19, LEAD_23HS22" in message, message
        assert "a lead of your own is no lead= here and Cable(CableSpec(" in message and \
            "ends=(motor.lead, junction))" in message, message
        shown = _made(message[message.index("Cable(CableSpec(") + len("Cable("):], "CableSpec")
        assert shown.stock.value == 500 and not shown.flex_rated and shown.stock.source.title == "its drawing"


def test_a_spindles_and_a_servos_cable_leave_them():
    spindle = Spindle("DC52_500W", nose=45 * mm)
    top = evaluate(spindle).frame_of(spindle.ports["lead"].ref)
    assert tuple(top.n) == pytest.approx((0, 0, 1)) and top.origin[2] == pytest.approx(spindle.spec.body_l.value)
    servo = Servo("SG90")
    side = evaluate(servo).frame_of(servo.ports["lead"].ref)
    s = servo.spec
    assert tuple(side.n) == pytest.approx((1, 0, 0))
    assert tuple(side.origin) == pytest.approx((s.body_l.value - s.shaft_from_end.value, 0, 4))  # the far end, 4mm up
    from aicad.kits.mech.catalogue import servos

    assert servos.LEAD_UP.value == 4 and servos.LEAD_UP.typical and servos.LEAD_UP.source.note.startswith("assumed:")


def test_a_chain_names_its_separator_and_its_clamps():
    assert chain_data.IGUS_08_CHAINS["IGUS_08_20_R38"].separator is None and chain_data.CHAIN_10X15.separator is None
    chain = DragChain("IGUS_08_20_R38", stroke=300 * mm, separator=1.5 * mm)
    assert chain.separator_t().value == 1.5 and DragChain("IGUS_08_20_R38").separator_t() is None
    assert chain.clamps == ("bracket", "bracket")
    with pytest.raises(PartError, match=r"clamps is \(fixed, moving\), each end's strain relief"):
        DragChain("IGUS_08_20_R38", clamps=("bracket",))


def test_a_chains_clamps_take_none_or_a_frame_port():
    """Each end's clamp: "bracket", None or an external clamp's frame port; a face port, or a value that isn't one of
    them (an array once raised a bare ValueError), is refused."""
    import numpy as np

    class Post(Part):
        process = "none"
        material = "aluminium_6061"

        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)
            self.clamp_frame = Datum.frame(at=(0 * mm, 0 * mm, 5 * mm), normal="-x")
            self.port("clamp", self.clamp_frame)
            self.port("face", self.body.top)

    post = Post()
    evaluate(post)
    assert DragChain("IGUS_08_20_R38", clamps=(None, post.clamp)).clamps == (None, post.clamp)
    for bad in ((post.face, None), (np.array([1, 2]), None), ("clamp", "bracket")):
        with pytest.raises(PartError, match=r"clamps is \(fixed, moving\), each end's strain relief"):
            DragChain("IGUS_08_20_R38", clamps=bad)


def test_a_negative_separator_is_refused():
    """Task 2 review: separator=-1.5*mm read as unpublished; a thickness is 0 or more, as pitch's own check says."""
    with pytest.raises(PartError, match=r"separator is a separator's thickness, 0mm or more \(0: its spec's; "
                                        r"separator=1.5\*mm\), got -1.5mm"):
        DragChain("IGUS_08_20_R38", separator=-1.5 * mm)
    own = chain_data.ChainSpec("MINE", *(v * mm for v in (15, 20, 19.3, 28.2, 38, 95, 110)), pitch=20 * mm,
                       separator=-1 * mm)
    with pytest.raises(PartError, match=r"its ChainSpec MINE's separator is a separator's thickness, 0mm or more "
                                        r"\(None: unpublished; separator=1.5\*mm\), got -1mm"):
        DragChain(spec=own, stroke=300 * mm)


@pytest.mark.parametrize("inner_h, inner_w, words", [
    (19.3, 28.2, "its ChainSpec MINE's inner_h 19.3mm is its inside height, over 0 and under outer_h 19.3mm"),
    (25, 40, "its ChainSpec MINE's inner_h 25mm is its inside height, over 0 and under outer_h 19.3mm"),
    (15, 28.2, "its ChainSpec MINE's inner_w 28.2mm is its inside width, over 0 and under outer_w 28.2mm"),
    (0, 20, "its ChainSpec MINE's inner_h 0mm is its inside height, over 0 and under outer_h 19.3mm"),
    (15, float("nan"), "its ChainSpec MINE's inner_w nanmm is its inside width, over 0 and under outer_w 28.2mm"),
])
def test_a_chain_of_your_own_is_wider_and_taller_outside(inner_h, inner_w, words):
    """Task 4 review: the open channel's walls are (outer − inner)/2; inner == outer crashed build() with a bare
    ZeroDivisionError, inner over outer gave a negative density and a clockwise sketch. Refused at the DragChain line,
    naming the field and igus' sizes."""
    spec = chain_data.ChainSpec("MINE", inner_h * mm, inner_w * mm, 19.3 * mm, 28.2 * mm, 38 * mm, 95 * mm, 110 * mm,
                        pitch=20 * mm)
    with pytest.raises(PartError) as err:
        DragChain(spec=spec, stroke=300 * mm)
    assert words in err.value.message and "(outer − inner)/2 thick; a catalogue chain that builds: IGUS_08_20_R38, " \
        "inner 15 x 20mm, outer 19.3 x 28.2mm)" in err.value.message, err.value.message  # fix batch 2: by name
    assert err.value.source is not None and err.value.source.startswith(__file__)
