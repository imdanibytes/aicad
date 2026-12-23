"""The brand kit (router enclosure spec §2): `brand.Brand` and `brand.GRAPHITE` as data, and `brand.style_ok` on a small
box (`cabinet_fixture`): each of its five rules fails on its seeded fault, naming the part and the fix, and passes on
the good box; the good box's line is a golden. The kit registers with no edit to the core: its help page and codes
come from the registry."""
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from aicad import Assembly, Part, build, deg, mm
from aicad.cache import BuildCache
from aicad.core.graph import ModelError
from aicad.kits import brand
from aicad.kits.brand.kernel import brand_style
from aicad.profile import Profile
from tests.brand import cabinet_fixture as fx

PROFILE = Profile(process="cnc", material="aluminium_6061")
GOLDEN = Path(__file__).resolve().parent / "golden" / "cabinet_pass.txt"
_BUILT: dict = {}


def check_of(cls, **params):
    """`cls(**params)` built, its one check (memoised for the module: each build is about a second)."""
    key = (cls, tuple(sorted((k, v.value) for k, v in params.items())))
    if key not in _BUILT:
        result = build(cls(**params), PROFILE)
        assert not [d for d in result.diagnostics if d.level == "error" and not d.suppressed_reason], \
            result.diagnostics
        [c] = result.checks
        _BUILT[key] = c
    return _BUILT[key]


def test_the_good_box_passes_and_its_line_is_the_golden():
    c = check_of(fx.Cabinet)
    assert c.passed, c.message
    line = f"{c.status}: {c.message}\n"
    if os.environ.get("AICAD_RECORD_GOLDEN"):
        GOLDEN.parent.mkdir(exist_ok=True)
        GOLDEN.write_text(line, encoding="utf-8")
    assert line == GOLDEN.read_text(encoding="utf-8"), "record it with AICAD_RECORD_GOLDEN=1"


def test_the_good_box_reads_every_rule():
    msg = check_of(fx.Cabinet).message
    assert "6 visible parts in its palette" in msg  # the panel, door, glass, handle, badge and boss (the back is open)
    assert "no fastener head on front, top, left, right (1 on the service side)" in msg  # the badge's, from inside
    assert "reveal door–panel 3mm" in msg and "window glass 52% of door" in msg and "2 bends at 2t" in msg


@pytest.mark.parametrize("cls, params, code, words", [
    (fx.RedHandle, {}, "brand-colour",
     ["handle is visible in red", 'colour="signal orange #F05A1A" (accent)']),
    (fx.FrontScrewed, {}, "brand-fastener",
     ["an M3 screw head on badge is on the front face at (80.0, -7.0, 75.0)", "drive it from inside",
      "move the joint to the back (the service face)"]),
    (fx.Cabinet, {"door_w": 118 * mm}, "brand-reveal",
     ["reveal door–panel is 1mm on the right, outside 3 ± 0.75mm: open it to 3mm",
      "reveal door–panel is 1mm on the left"]),
    (fx.Cabinet, {"door_w": 109 * mm}, "brand-reveal", ["reveal door–panel is 5.5mm on the left", "close it to 3mm"]),
    (fx.Cabinet, {"bend": 1.5 * mm}, "brand-bend",
     ["panel: cabinet.panel.left_side bends at an inside radius of 1.5mm in 1.5mm sheet", "2t = 3mm",
      "give it radius=3*mm"]),
    (fx.Cabinet, {"win_w": 40 * mm}, "brand-window",
     ["glass is 26% of door's face", "under 50%: enlarge the window to at least 54cm²"]),
], ids=["colour", "fastener", "reveal-tight", "reveal-wide", "bend", "window"])
def test_each_rule_fails_on_its_fault_naming_the_part_and_the_fix(cls, params, code, words):
    c = check_of(cls, **params)
    assert not c.passed and c.code == code, c.message
    for w in words:
        assert w in c.message, c.message
    assert c.location is not None


def test_a_reveal_just_inside_its_band_passes():
    c = check_of(fx.Cabinet, door_w=115.5 * mm)  # 2.25mm a side: the band's low edge
    assert c.passed, c.message
    assert "reveal door–panel 2.25mm to 3mm" in c.message  # the sides differ: top and bottom stay 3mm


def test_two_faults_are_both_named_the_first_rule_giving_the_code():
    c = check_of(fx.TwoFaults)
    assert c.code == "brand-colour" and "2 faults" in c.message
    assert "handle is visible in red" in c.message and "screw head on badge" in c.message


@pytest.mark.parametrize("colour", ["#f05a1a", "#F05A1A", "orange #f05A1a"])
def test_any_spelling_of_a_palette_colour_passes(colour):
    c = check_of(fx.painted(colour))
    assert c.passed, c.message


@pytest.mark.parametrize("colour", ["#C8102E", "safety yellow #ffd100"])
def test_a_safety_colour_on_a_part_that_is_no_safety_device_fails(colour):
    """The safety colours are a stop's and its legend's (IEC 60204-1 §10.7, ISO 13850), not a free accent."""
    c = check_of(fx.painted(colour))
    assert not c.passed and c.code == "brand-colour", c.message
    assert "handle is visible in" in c.message and "a safety colour" in c.message and "safety=" in c.message


def test_a_safety_yellow_cabinet_fails():
    c = check_of(fx.SafetyPanel)
    assert not c.passed and c.code == "brand-colour", c.message
    assert "panel is visible in safety yellow #FFD100, a safety colour" in c.message
    assert 'colour="' in c.message  # the palette's nearest offered


def test_a_safety_colour_on_a_declared_safety_device_passes():
    c = check_of(fx.SafetyHandle)
    assert c.passed, c.message


def test_a_pane_behind_its_window_counts_only_the_glass_seen_through_it():
    """A pane 100 x 84 clamped behind an 80 x 70 window shows 80 x 70: 52% of the 114 x 94 door, as the glass in the
    window's cut does, not its own 78%."""
    c = check_of(fx.PaneBehind)
    assert c.passed, c.message
    assert "window glass 52% of door" in c.message, c.message


def test_an_exempt_part_is_out_of_the_palette_rule():
    assert check_of(fx.Exempted).passed


def test_a_part_inside_the_closed_box_is_never_seen():
    c = check_of(fx.Closed)
    assert c.passed, c.message
    assert "8 visible parts" in c.message  # the block is not one of them; the boss is now inside too
    shown = check_of(fx.ClosedShown)
    assert not shown.passed and "block is visible in red" in shown.message  # held exterior= whatever the lines say


def test_a_reveal_between_two_faces_reads_gap():
    assert check_of(fx.FaceReveal).passed
    c = check_of(fx.FaceReveal, nominal=5 * mm)
    assert not c.passed and "reveal door.front–panel.front is 3mm on the gap, outside 5 ± 0.75mm" in c.message, \
        c.message


def test_a_colour_is_in_the_check_cache_key(tmp_path, monkeypatch):
    """The check reads the parts' colours: a repaint re-measures it, an unchanged rebuild replays it."""
    cache = BuildCache(None)
    got = []
    for colour in ("signal orange #F05A1A", "signal orange #F05A1A", "red"):
        monkeypatch.setattr(fx.Repainted, "handle_colour", colour)
        result = build(fx.Repainted(), PROFILE, cache=cache)
        [c] = result.checks
        got.append((c.status, c.seconds is None))
    assert got == [("pass", False), ("pass", True), ("fail", False)]


# --- declaring ------------------------------------------------------------------------------------------------------


def test_graphite_is_the_specs_table():
    g = brand.GRAPHITE
    assert g.name == "aicad Works Graphite"
    assert dict(g.palette) == {"shell": "graphite #2E3135", "door": "chalk #E8E6E1", "fascia": "chalk #E8E6E1",
                               "accent": "signal orange #F05A1A", "glazing": "smoke #6B7682", "seal": "black #111111"}
    assert g.safety_hex() == {"#C8102E", "#FFD100"}
    assert g.bend_radius == 2.0 and g.reveal == (3.0, 0.75) and g.window_share == 0.5
    assert [n for n, _ in g.show] == ["front", "top", "left", "right"] and g.service == ("back", (0.0, 1.0, 0.0))


@pytest.mark.parametrize("kwargs, words", [
    ({"palette": {}}, "palette is empty"),
    ({"palette": {"shell": "not a colour"}}, "Brand palette['shell']"),
    ({"palette": {"shell": "#2E3135"}, "safety": ("bright",)}, "Brand safety"),
    ({"palette": {"shell": "#2E3135"}, "bend_radius": 0}, "bend_radius"),
    ({"palette": {"shell": "#2E3135"}, "reveal": (1 * mm, 1 * mm)}, "leaves no gap"),
    ({"palette": {"shell": "#2E3135"}, "show": ("front", "back"), "service": "back"}, "also a show face"),
    ({"palette": {"shell": "#2E3135"}, "show": ("sideways",)}, "Brand show is one of front"),
    ({"palette": {"shell": "#2E3135"}, "window_share": 1.5}, "window_share"),
])
def test_a_brand_that_is_wrong_is_refused_naming_what(kwargs, words):
    with pytest.raises(ModelError) as err:
        brand.Brand("Test", **kwargs)
    assert words in str(err.value) and err.value.code == "bad-check-args"


def test_a_brand_takes_show_faces_as_directions():
    b = brand.Brand("Test", palette={"shell": "#2E3135"}, show=[(0, -2, 0), "top"], service=(0, 0, -1))
    assert b.show == (("front", (0.0, -1.0, 0.0)), ("top", (0.0, 0.0, 1.0))) and b.service[0] == "bottom"


def test_style_ok_refuses_what_is_not_a_product_or_a_brand():
    with pytest.raises(ModelError, match="takes the product"):
        brand.style_ok(fx.Door(), brand.GRAPHITE)
    with pytest.raises(ModelError, match="takes a Brand"):
        brand.style_ok(fx.Cabinet(), "graphite")
    with pytest.raises(ModelError, match="reveals= takes brand.reveal"):
        brand.style_ok(fx.Cabinet(), brand.GRAPHITE, reveals=["door"])
    cab = fx.Cabinet()
    with pytest.raises(ModelError, match="two parts .* or two faces"):
        brand.reveal(cab.door, cab.panel.front)


# --- the kit --------------------------------------------------------------------------------------------------------


def test_the_kit_is_built_in_with_its_help_and_codes(capsys):
    from aicad.kit import every_kit
    from aicad.cli import main
    from aicad.diagnostics import allowable, analysis_codes
    from aicad.help.pages import help_index_text, topic_names, topic_text
    from aicad.kits.brand.help import brand_text

    assert "brand" in [k.name for k in every_kit()]
    assert "brand" in topic_names() and topic_text("brand") == brand_text()
    assert "a product's look as data" in help_index_text()
    codes = {c.code for c in brand.CODES}
    assert codes <= set(allowable()) and not codes & set(analysis_codes())  # raised by a plain build
    assert main(["help", "brand"]) == 0 and "brand-reveal" in capsys.readouterr().out


def test_a_door_with_no_body_is_a_fault_of_its_rule():
    """#141: an empty door raised out of the style check."""
    class Empty(Part):
        def build(self):
            pass

    class Open(Assembly):
        def build(self):
            self.door, self.frame = Empty(), fx.Panel()

    r = build(Open(), PROFILE)
    faults: list = []
    reveal = SimpleNamespace(a=r.part.door, b=r.part.frame, label="door-panel", source=None)
    assert brand_style._reveal_parts(r.built, reveal, faults) == []
    window = SimpleNamespace(door=r.part.door, glass=r.part.frame, share=None, source=None)
    brand_style._windows(r.built, SimpleNamespace(windows=[window], brand=brand.GRAPHITE), faults)
    assert [f[0] for f in faults] == ["brand-reveal", "brand-window"] and "door has no body" in faults[0][2]


def test_a_turned_box_reads_as_it_does_square():
    """#141: the reveals and the window were read along the model's axes: a box turned 30deg failed its own rules."""
    class Turned(Assembly):
        def build(self):
            self.box = fx.Cabinet().at(0 * mm, 0 * mm, 0 * mm, turn=30 * deg)

    [c] = build(Turned(), PROFILE).checks
    assert c.passed and "reveal door–panel 3mm" in c.message and "window glass 52% of door" in c.message, c.message
