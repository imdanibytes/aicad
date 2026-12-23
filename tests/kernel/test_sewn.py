"""Sewn textile (`process = "sewn"`, plan rev 2 item 10 §3): a fabric panel cut from a roll (`sewn.panel`), its ends
hemmed or sewn into a sleeve round a rail (`sewn.sleeve`), the sleeve's inside clear of the rail. The sewn lints read
its cut pattern: `sewn-stock` the fabric, sizes and sleeves; `sewn-width` a piece wider than the roll. `[sewn]
roll_width` sets the roll; the BOM words the blank; the fab pack writes `sewn.md` and a 1:1 SVG pattern per row."""
import math

import pytest

from aicad import Assembly, Box, Part, build, mm
from aicad.errors import AicadError
from aicad.kits import sewn, weld
from aicad.profile import Profile, load_profile

STEEL = Profile(process="none", material="steel")
OD, WALL = 19.05, 1.245
R = OD / 2
GAP = 1.0


def _seat(length=370.0, width=400.0, gap=GAP, at_x=0.0, rail_y=220.0, front=True, axis=(0, -1, 0)):
    class Seat(Assembly):
        def build(self):
            self.back = weld.tube((0 * mm, -rail_y * mm, 0 * mm), (0 * mm, rail_y * mm, 0 * mm), od=OD * mm,
                                  wall=WALL * mm)
            self.front = weld.tube((length * mm, -rail_y * mm, 0 * mm), (length * mm, rail_y * mm, 0 * mm),
                                   od=OD * mm, wall=WALL * mm)
            # own x along +x, own y up, own z along -y (the rails' way)
            self.canvas = sewn.panel(length * mm, width * mm).at(at_x * mm, 0 * mm, (R + gap) * mm, axis=axis)
            sewn.sleeve(self.canvas, round=self.back)
            if front:
                sewn.sleeve(self.canvas, round=self.front)

    return Seat()


def _codes(result, code):
    return [d for d in result.diagnostics if d.code == code]


def _error(result):
    [d] = [d for d in result.diagnostics if d.level == "error"]
    return d


def _wrap(ri, t=1.0):
    return 1.5 * math.pi * (ri + t / 2) + ri - sewn.SLIT


def test_a_panel_sleeved_round_two_rails_is_clear_of_them_and_reads_its_pattern():
    from aicad.kernel.faces import volume

    r = build(_seat(), STEEL)
    assert r.built is not None, [(d.code, d.message) for d in r.diagnostics]
    assert not _codes(r, "parts-overlap") and not _codes(r, "sewn-width")
    ri = R + GAP
    canvas = r.built.children["canvas"]
    assert canvas.part.sleeves == ((0, pytest.approx(ri), "back"), (1, pytest.approx(ri), "front"))
    # the cloth as modelled: the flat span and two wraps of 270deg and their return legs, 1mm thick, 400mm wide
    assert math.isclose(volume(canvas.local_body.shape), 400 * 1.0 * (370 + 2 * _wrap(ri)), rel_tol=1e-6)
    p = sewn.pattern(canvas.part)
    assert p["cut"] == pytest.approx((370 + 2 * (12 + _wrap(ri)), 400 + 4 * 12))
    assert len(p["fold_lines"]) == 2 + 4 and len(p["sew_lines"]) == 2 + 2  # a turn-under an end; the sides' hems
    [d] = _codes(r, "sewn-stock")
    assert d.level == "info" and "polyester_canvas 1mm (400g/m²) from a 1524mm roll" in d.message, d.message
    assert "finished 370mm x 400mm" in d.message and "sleeves round back and front" in d.message
    assert f"{p['area'] * 400 / 1e6:.0f}g" in d.message


def test_a_hemmed_panel_and_the_roll():
    class Hung(Assembly):
        def build(self):
            self.flag = sewn.panel(1000 * mm, 2000 * mm, hem=10 * mm)

    r = build(Hung(), STEEL)
    p = sewn.pattern(r.built.children["flag"].part)
    assert p["cut"] == pytest.approx((1040, 2040)) and len(p["fold_lines"]) == 8 and len(p["sew_lines"]) == 4
    assert "both ends hemmed 10mm" in _codes(r, "sewn-stock")[0].message
    assert not _codes(r, "sewn-width")  # 1040 across a 1524mm roll
    assert sewn.roll_length((1040, 2040), 1524) == 2040 and sewn.roll_length((500, 1200), 1524) == 500
    assert sewn.roll_length((1600, 2040), 1524) is None
    wide = build(Hung(), Profile(process="none", material="steel", sections={"sewn": {"roll_width": 900 * mm}}))
    [d] = _codes(wide, "sewn-width")
    assert d.level == "warning" and "1040mm across at its narrowest, wider than the 900mm roll" in d.message


def test_refusals():
    d = _error(build(_seat(axis=(0, 0, 1)), STEEL))  # its own z up: the rails cross its width
    assert d.code == "bad-feature-args" and "does not run along" in d.message, d.message
    d = _error(build(_seat(at_x=5), STEEL))
    assert d.code == "bad-feature-args" and "from canvas's nearest end" in d.message, d.message
    d = _error(build(_seat(gap=-0.5), STEEL))
    assert d.code == "bad-feature-args" and "0.5mm into its outside" in d.message and "9.775mm" in d.message, d.message
    d = _error(build(_seat(gap=0.1), STEEL))
    assert "only 0.1mm clear" in d.message, d.message
    d = _error(build(_seat(rail_y=150), STEEL))
    assert "run off the tube's end" in d.message, d.message

    class Twice(Assembly):
        def build(self):
            self.back = weld.tube((0 * mm, -220 * mm, 0 * mm), (0 * mm, 220 * mm, 0 * mm), od=OD * mm, wall=WALL * mm)
            self.canvas = sewn.panel(370 * mm, 400 * mm).at(0 * mm, 0 * mm, (R + 1) * mm, axis=(0, -1, 0))
            sewn.sleeve(self.canvas, round=self.back)
            sewn.sleeve(self.canvas, round=self.back)

    assert "sleeved already" in _error(build(Twice(), STEEL)).message

    class NotATube(Assembly):
        def build(self):
            self.bar = Rag()
            self.canvas = sewn.panel(370 * mm, 400 * mm)
            sewn.sleeve(self.canvas, round=self.bar)

    assert "not a tube placed by weld.tube" in _error(build(NotATube(), STEEL)).message

    class Short(Assembly):
        def build(self):
            self.canvas = sewn.panel(10 * mm, 400 * mm)
            self.canvas.sleeves = ((0, 10.0, "a"), (1, 10.0, "b"))

    assert "return legs" in _error(build(Short(), STEEL)).message


class Rag(Part):
    process = "sewn"
    material = "polyester_canvas"

    def build(self):
        self.body = Box(100 * mm, 100 * mm, 1 * mm)


def test_a_sewn_part_not_a_panel_has_no_pattern():
    [d] = _codes(build(Rag(), STEEL), "sewn-stock")
    assert "not a sewn.panel" in d.message


def test_the_sewn_section_reads_and_refuses(tmp_path):
    f = tmp_path / "project.toml"
    f.write_text('[sewn]\nroll_width = "1370mm"\n')
    assert load_profile(f).settings("sewn").roll_width == 1370 * mm
    for body in ('roll_width = "0mm"', 'roll_width = "11m"', 'roll_width = 3', 'width = "1m"'):
        f.write_text(f"[sewn]\n{body}\n")
        with pytest.raises(AicadError) as exc:
            load_profile(f)
        assert exc.value.path.startswith("sewn."), body
    with pytest.raises(AicadError):
        Profile(sections={"sewn": {"roll_width": -1 * mm}})


def test_the_blank_and_the_fab_pack(tmp_path):
    from aicad.kernel.fab_bom import bom_build
    from aicad.kits.sewn.kernel.fab_sewn import pack
    from aicad.kits.sewn.kernel.sewn_lints import blank

    r = build(_seat(), STEEL)
    canvas = r.built.children["canvas"]
    cut = sewn.pattern(canvas.part)["cut"]
    assert blank(canvas, None, "x", "polyester_canvas", STEEL) == \
        f"{round(cut[0], 1):g} x {round(cut[1], 1):g} mm cut from a 1524mm roll (sewn.md)"
    text, listed, gaps = pack(r.built, bom_build(r, STEEL), tmp_path, STEEL)
    assert listed and not gaps
    [row] = [line for line in text.splitlines() if line.startswith("| P")]
    assert "| 1 | polyester_canvas 1mm | 370 x 400 |" in row and "sleeves round back and front" in row, row
    assert "a sleeve round `back` (inside Ø21.1mm" in text
    assert f"| polyester_canvas | 1524 | {cut[1] / 1000:.2f} |" in text  # 448mm along the roll, 518 across it
    [svg] = list((tmp_path / "sewn").glob("*.svg"))
    body = svg.read_text()
    assert f'width="{cut[0] + 20:.2f}mm"' in body and 'viewBox="-10.00 -10.00' in body
    assert body.count('class="cut"') == 4 and body.count('class="fold"') == 6 and body.count('class="sew"') == 4


def test_the_two_ends_hems_fit_on_the_panel_together():
    """#73: each 12mm hem fits a 10mm panel's own check alone; the two together do not."""
    d = _error(build(sewn.panel(20 * mm, 100 * mm, hem=12 * mm), STEEL))
    assert "hem" in d.message
    assert build(sewn.panel(40 * mm, 100 * mm, hem=12 * mm), STEEL).ok
