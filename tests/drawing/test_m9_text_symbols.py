"""Helvetica's AFM widths, the WinAnsi encoder and the drawing symbols' paths (M9 spec §5, Decision 3)."""
import ast
from pathlib import Path

import pytest

from aicad.drawing import symbols, text

DRAWING = Path(__file__).resolve().parents[2] / "src" / "aicad" / "drawing"


def test_afm_spot_widths():
    w = text.WIDTHS
    assert (w[" "], w["0"], w["9"], w["A"], w["W"], w["i"], w["m"], w["@"]) == (278, 556, 556, 667, 944, 222, 833, 1015)
    assert (w["Ø"], w["±"], w["°"], w["×"], w["µ"], w["€"], w["—"]) == (778, 584, 400, 584, 556, 556, 1000)
    assert len(w) == 224 - 6  # 32..255 less WinAnsi's six undefined codes
    assert all(d in w for d in "0123456789.,+-/()")


def test_width():
    assert text.width("", 5) == 0
    assert text.width("8", 1) == pytest.approx(0.556)
    assert text.width("40 ±0.05", 3.5) == pytest.approx((556 * 5 + 278 * 2 + 584) / 1000 * 3.5)
    assert text.width("WW", 2) == pytest.approx(2 * text.width("W", 2))
    # a symbol advances its own width (in capital heights) plus its gap; an unknown character as "?"
    assert text.width("⌀", 1) == pytest.approx((1.0 + symbols.GAP) * text.CAP_HEIGHT)
    assert text.width("✓", 1) == pytest.approx(text.width("?", 1))


def test_runs():
    assert text.runs("⌀8 H7") == [("symbol", "diameter"), ("text", "8 H7")]
    assert text.runs("⌴⌀11 ↧6") == [("symbol", "counterbore"), ("symbol", "diameter"), ("text", "11 "),
                                     ("symbol", "depth"), ("text", "6")]
    assert text.runs("40 ±0.05") == [("text", "40 ±0.05")]


def test_winansi():
    assert text.winansi("A-1 Ø±°×µ€") == b"A-1 \xd8\xb1\xb0\xd7\xb5\x80"
    assert text.winansi("") == b""
    with pytest.raises(text.TextError) as err:
        text.winansi("⌀8")
    assert err.value.code == "not-winansi"
    assert text.winansi("⌀8", replace="?") == b"?8"
    with pytest.raises(text.TextError):
        text.winansi("\x7f")


@pytest.mark.parametrize("name", sorted(symbols.SYMBOLS))
def test_symbols_inside_their_box(name):
    sym = symbols.SYMBOLS[name]
    assert sym.lines or sym.circles
    for x, y in sym.points():
        assert -1e-9 <= x <= sym.width + 1e-9 and -1e-9 <= y <= sym.height + 1e-9, (name, x, y)
    assert all(path[0] == path[-1] for path in sym.fills)


def test_symbol_scaled_and_by_char():
    s = symbols.symbol("⌀", 3.5, 10, 20)
    assert (s.width, s.height) == pytest.approx((3.5, 3.5))
    for x, y in s.points():
        assert 10 - 1e-9 <= x <= 13.5 + 1e-9 and 20 - 1e-9 <= y <= 23.5 + 1e-9
    assert set(symbols.SYMBOL_CHARS.values()) <= set(symbols.SYMBOLS)
    assert symbols.advance("8") is None


def test_projection_symbols():
    """ISO 5456-2: circles of 2h and h; first angle has the end view right of the front view, third angle left."""
    for name, end_view_right in (("first-angle", True), ("third-angle", False)):
        sym = symbols.SYMBOLS[name]
        assert sorted(r for _, _, r in sym.circles) == [0.5, 1.0]
        trap_x = [x for x, _ in sym.lines[0]]
        assert (sym.circles[0][0] > max(trap_x)) == end_view_right
        # the trapezoid's small end (h tall) faces the end view's side the viewer stands on: left in both
        small = [y for x, y in sym.lines[0] if x == min(trap_x)]
        assert max(small) - min(small) == pytest.approx(1.0)


def test_pure():
    """The drawing modules import neither OCP nor the kernel."""
    for path in DRAWING.glob("*.py"):
        tree = ast.parse(path.read_text())
        names = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        names |= {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
        assert not any(n.startswith(("OCP", "aicad.kernel", "build123d")) for n in names), path.name
