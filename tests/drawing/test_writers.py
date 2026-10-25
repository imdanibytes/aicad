"""M9 Task 5 (spec §5): the SVG, PDF and PNG writers on a composed sheet: the SVG parses and has only the writer's
elements and layers, the PDF opens in pypdf (its title and a callout with Ø extract) and in poppler where installed,
the PNG is the spec's size, the drawing symbols are paths, and the bytes are the same twice."""
import io
import shutil
import subprocess
import xml.etree.ElementTree as ET

import pypdf
import pytest
from PIL import Image

from aicad.drawing import paint, sheet
from aicad.drawing.model import Arc, Hatch, Poly, Seg, Text, View2D
from aicad.drawing.pdf import write_pdf
from aicad.drawing.png import write_png
from aicad.drawing.sheet import CutMark, Item
from aicad.drawing.svg import ELEMENTS, write_svg

NS = "{http://www.w3.org/2000/svg}"
CALLOUT = "4× Ø6.6 THRU"


def plate_sheet(**kw):
    """A 120 x 80 x 16 plate: front with a hidden hole, top with the hole's circle and centre cross, a section with
    its hatch, a callout with symbols, the title block."""
    outline = Poly(((0.0, 0.0), (120.0, 0.0), (120.0, 16.0), (0.0, 16.0), (0.0, 0.0)))
    front = View2D.of("front", [outline, Seg((27.0, 0.0), (27.0, 16.0), "hidden"),
                                Seg((33.0, 0.0), (33.0, 16.0), "hidden"), Seg((30.0, -2.0), (30.0, 18.0), "centre")])
    top = View2D.of("top", [Poly(((0.0, 0.0), (120.0, 0.0), (120.0, 80.0), (0.0, 80.0), (0.0, 0.0))),
                            Arc((30.0, 40.0), 3.0, 0.0, 360.0), Arc((30.0, 40.0), 4.0, 0.0, 270.0, "thread"),
                            Seg((25.0, 40.0), (35.0, 40.0), "centre"), Seg((30.0, 35.0), (30.0, 45.0), "centre"),
                            Text((40.0, 50.0), CALLOUT, 3.5), Text((40.0, 44.0), "⌀8 H7 ↧12 ⌴⌵□", 3.5),
                            Text((100.0, 20.0), "±0.1 20°", 2.5, "end", 90.0)])
    cut = View2D.of("A", [Poly(((0.0, 0.0), (80.0, 0.0), (80.0, 16.0), (0.0, 16.0), (0.0, 0.0))),
                          Hatch((((0.0, 0.0), (37.0, 0.0), (37.0, 16.0), (0.0, 16.0)),
                                 ((43.0, 0.0), (80.0, 0.0), (80.0, 16.0), (43.0, 16.0))))])
    s = sheet.slots("first")
    items = [Item("front", front, s["front"], marks=(CutMark("A", (30.0, 0.0), (0.0, 1.0), (1.0, 0.0)),)),
             Item("top", top, s["top"]), Item("A", cut, None, label="A–A")]
    fields = {"title": "Bracket plate", "number": "kit-P01", "part": "kit.plate", "material": "6061",
              "process": "cnc", "mass": "414 g", "tolerance": "ISO 2768-m", "revision": "abc1234",
              "version": "aicad 0.0.1"}
    return sheet.compose(items, fields, **kw)


def test_svg_parses_with_only_the_writers_elements():
    sh = plate_sheet()
    root = ET.fromstring(write_svg(sh).encode())
    assert root.tag == NS + "svg" and root.get("viewBox") == f"0 0 {paint.num(sh.width)} {paint.num(sh.height)}"
    assert {e.tag[len(NS):] for e in root.iter()} <= set(ELEMENTS)
    layers = [g.get("id") for g in root if g.tag == NS + "g"]
    assert layers == [n for n in paint.LAYERS if n in layers]
    assert {"visible", "hidden", "centre", "thread", "thin", "hatch", "text", "frame"} <= set(layers)
    texts = ["".join(t.itertext()) for t in root.iter(NS + "text")]
    assert CALLOUT in texts and "Bracket plate" in texts and "A–A" in texts
    # the symbols are paths: none of their characters reaches a <text>
    assert not any(c in t for t in texts for c in "⌀⌴⌵↧□")
    assert "8 H7 " in texts  # the text around the symbols stays text
    hidden = next(g for g in root if g.get("id") == "hidden")
    assert hidden.find(NS + "g").get("stroke-dasharray") == "3,0.75"  # ISO 128: 12d and 3d at 0.25mm


def test_dash_patterns_scale_with_the_line_width():
    assert paint.pattern_of("hidden", 0.25) == (3.0, 0.75)
    assert paint.pattern_of("centre", 0.25) == (6.0, 0.75, 0.125, 0.75)
    assert paint.pattern_of("cut", 0.5) == (12.0, 1.5, 0.25, 1.5)
    assert paint.pattern_of("visible", 0.5) is None
    pieces = paint.dash([(0.0, 0.0), (10.0, 0.0)], (3.0, 1.0))
    assert [round(p[-1][0] - p[0][0], 9) for p in pieces] == [3.0, 3.0, 2.0]


def test_num_is_the_one_formatter():
    assert [paint.num(x) for x in (1.0, -0.0001, 2.5004, 2.5006, 1e-9, 100)] == ["1", "0", "2.5", "2.501", "0", "100"]


def test_pdf_opens_and_extracts():
    sh = plate_sheet()
    data = write_pdf([sh, plate_sheet(sheet="A3")], title="Bracket plate")
    r = pypdf.PdfReader(io.BytesIO(data), strict=True)
    assert len(r.pages) == 2
    assert r.metadata.title == "Bracket plate" and "/CreationDate" not in r.metadata
    text = r.pages[0].extract_text()
    for s in ("Bracket plate", CALLOUT, "A–A", "±0.1 20°", "kit-P01"):
        assert s in text, s
    w, h = (float(v) for v in r.pages[1].mediabox[2:])
    assert abs(w - 420 * 72 / 25.4) < 0.01 and abs(h - 297 * 72 / 25.4) < 0.01
    assert data.startswith(b"%PDF-1.4\n") and b"/WinAnsiEncoding" in data and b"/BaseFont /Helvetica" in data


@pytest.mark.skipif(shutil.which("pdftoppm") is None, reason="poppler's pdftoppm is not installed")
def test_poppler_renders_the_pdf(tmp_path):
    pdf = tmp_path / "s.pdf"
    pdf.write_bytes(write_pdf([plate_sheet()]))
    got = subprocess.run(["pdftoppm", "-r", "30", "-png", str(pdf), str(tmp_path / "p")], capture_output=True, check=False,
                         text=True)
    assert got.returncode == 0 and not got.stderr.strip(), got.stderr
    im = Image.open(next(tmp_path.glob("p*.png"))).convert("L")
    assert im.getextrema()[0] < 128  # something is drawn


def test_png_size_and_ink():
    sh = plate_sheet()
    im = Image.open(io.BytesIO(write_png(sh)))
    assert im.size == (round(1600 * sh.width / 420), round(1600 * sh.width / 420 * sh.height / sh.width))
    assert im.getpixel((0, 0)) == 255 and im.getextrema()[0] == 0
    assert Image.open(io.BytesIO(write_png(plate_sheet(sheet="A3")))).size == (1600, 1131)
    assert Image.open(io.BytesIO(write_png(sh, width=800))).size[0] == 800


def test_png_draws_what_the_font_lacks():
    from aicad.drawing import png
    for c in "–×Ø":
        assert not png._has(c)  # the bundled font has no glyph: the writer draws these
    assert png._shown("é") == "e" and png._shown("µ") == "u" and png._shown("A") == "A"


def test_the_bytes_are_the_same_twice():
    a, b = plate_sheet(), plate_sheet()
    assert write_svg(a) == write_svg(b)
    assert write_pdf([a]) == write_pdf([b])
    assert write_png(a) == write_png(b)


def test_pdf_xref_offsets():
    data = write_pdf([plate_sheet()])
    xref = int(data.rsplit(b"startxref\n", 1)[1].split(b"\n")[0])
    assert data[xref:xref + 4] == b"xref"
    rows = data[xref:].split(b"\n")[3:]
    for k, row in enumerate(rows[:6], start=1):
        off = int(row[:10])
        assert data[off:].startswith(b"%d 0 obj" % k)


def test_the_cut_line_is_a_narrow_chain_wide_at_its_ends():
    items = paint.items_of(Seg((0.0, 0.0), (0.0, 40.0), "cut"))
    chain, *ends = items
    assert chain.width == paint.WIDTH_NARROW and chain.dash == paint.pattern_of("cut", paint.WIDTH_NARROW)
    assert [e.width for e in ends] == [paint.WIDTH_WIDE] * 2 and all(e.dash is None for e in ends)
    assert sorted(tuple(map(tuple, e.path.points)) for e in ends) == [((0.0, 0.0), (0.0, 5.0)),
                                                                      ((0.0, 40.0), (0.0, 35.0))]
