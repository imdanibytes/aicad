"""The PDF writer (M9 spec §5): sheets as a PDF 1.4 written by hand, one page per sheet. Pure.

- Objects: the catalog, the pages, the one font (Helvetica, base 14, `/WinAnsiEncoding`), the document info (a
  `/Title` where given, UTF-16BE when it isn't WinAnsi, `/Producer`; no `/CreationDate`), then each page and its content stream, compressed with zlib
  at level 9 (deterministic). The xref's offsets are counted from the bytes as written, and the trailer's `/ID` is
  the first 16 bytes of a SHA-256 of everything before the xref, so the same sheets give the same bytes.
- Each content stream draws in sheet mm (a `cm` of 72/25.4 first), layer by layer as `drawing.paint.scene` gives
  them: strokes with their width and dash (`d`; a dashed line has butt caps, `paint.dashes`), arcs as cubic Béziers of at most 90°, fills with `f`, and text
  runs as `Tj` in Helvetica at their size, turned by `Tm`. Text is WinAnsi (`drawing.text.winansi`, `?` for what
  WinAnsi lacks; the drawing symbols are paths), its bytes over 126 and the delimiters escaped, so a reader extracts
  `Ø`, `±` and `–` as they are.
- Every number goes through `paint.num`."""
import hashlib
import math
import zlib

from aicad.drawing import text as metrics
from aicad.drawing.model import Arc, Poly, Seg
from aicad.drawing.paint import Fill, Stroke, dashes, num, scene

PT = 72 / 25.4  # points per mm
PRODUCER = "aicad"


def _pdf_string(raw: bytes) -> bytes:
    out = bytearray(b"(")
    for b in raw:
        if b in b"()\\":
            out += b"\\" + bytes([b])
        elif b < 32 or b > 126:
            out += b"\\%03o" % b
        else:
            out.append(b)
    return bytes(out + b")")


def _text_string(s: str) -> bytes:
    return _pdf_string(metrics.winansi(s, replace="?"))


def _title_string(s: str) -> bytes:
    """The document title: WinAnsi where it can be, else UTF-16BE with its byte-order mark (PDF 1.4 §3.8.1)."""
    try:
        return _pdf_string(metrics.winansi(s))
    except metrics.TextError:
        return _pdf_string(b"\xfe\xff" + s.encode("utf-16-be"))


def _bezier(arc: Arc) -> list:
    """The arc as cubic Béziers of at most 90°: `[(p1, p2, p3)]` after its start point."""
    sweep = arc.a1 - arc.a0
    n = max(1, math.ceil(sweep / 90 - 1e-9))
    step = math.radians(sweep / n)
    k = 4 / 3 * math.tan(step / 4)
    out = []
    for i in range(n):
        t0 = math.radians(arc.a0) + i * step
        t1 = t0 + step
        p0 = (arc.c[0] + arc.r * math.cos(t0), arc.c[1] + arc.r * math.sin(t0))
        p3 = (arc.c[0] + arc.r * math.cos(t1), arc.c[1] + arc.r * math.sin(t1))
        p1 = (p0[0] - k * arc.r * math.sin(t0), p0[1] + k * arc.r * math.cos(t0))
        p2 = (p3[0] + k * arc.r * math.sin(t1), p3[1] - k * arc.r * math.cos(t1))
        out.append((p1, p2, p3))
    return out


def _pt(q) -> str:
    return f"{num(q[0])} {num(q[1])}"


def _path_ops(path) -> list:
    if isinstance(path, Seg):
        return [f"{_pt(path.a)} m", f"{_pt(path.b)} l"]
    if isinstance(path, Poly):
        return [f"{_pt(path.points[0])} m"] + [f"{_pt(q)} l" for q in path.points[1:]]
    ops = [f"{_pt(path.point(path.a0))} m"]
    ops += [f"{_pt(p1)} {_pt(p2)} {_pt(p3)} c" for p1, p2, p3 in _bezier(path)]
    if path.full:
        ops.append("h")
    return ops


def content(sheet) -> bytes:
    """The page's content stream, uncompressed."""
    ops = [f"{PT:.6f} 0 0 {PT:.6f} 0 0 cm", "1 J 1 j 0 G 0 g"]  # mm; round caps and joins; black
    width, dash = None, (None, None)
    for layer, items in scene(sheet):
        ops.append(f"% {layer}")
        for it in items:
            if isinstance(it, Stroke):
                if it.width != width:
                    width = it.width
                    ops.append(f"{num(width)} w")
                if (it.dash, it.width) != dash:  # dashed: butt caps and dashes at least the width long, as the PNG
                    dash = (it.dash, it.width)
                    ops.append(("0 J [" + " ".join(num(v) for v in dashes(it.dash, it.width)) + "] 0 d")
                               if it.dash else "1 J [] 0 d")
                ops += _path_ops(it.path)
                ops.append("S")
            elif isinstance(it, Fill):
                ops.append(f"{_pt(it.points[0])} m")
                ops += [f"{_pt(q)} l" for q in it.points[1:]]
                ops.append("h f")
            else:
                c, s = math.cos(math.radians(it.angle)), math.sin(math.radians(it.angle))
                ops.append(f"BT /F1 {num(it.size)} Tf {num(c)} {num(s)} {num(-s)} {num(c)} {_pt(it.at)} Tm")
                ops.append(_text_string(it.text).decode("latin-1") + " Tj ET")
    return ("\n".join(ops) + "\n").encode("latin-1")


def write_pdf(sheets, title: str | None = None) -> bytes:
    """`sheets` (a `Sheet` or a list of them) as one PDF, a page each, in order."""
    sheets = [sheets] if not isinstance(sheets, (list, tuple)) else list(sheets)
    n = len(sheets)
    objs = {1: b"<< /Type /Catalog /Pages 2 0 R >>",
            2: b"<< /Type /Pages /Kids [" + b" ".join(b"%d 0 R" % (5 + 2 * i) for i in range(n)) +
               b"] /Count %d >>" % n,
            3: b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
            4: b"<< " + (b"/Title " + _title_string(title) + b" " if title else b"") +
               b"/Producer " + _text_string(PRODUCER) + b" >>"}
    for i, sh in enumerate(sheets):
        page, stream = 5 + 2 * i, 6 + 2 * i
        box = f"[0 0 {num(sh.width * PT)} {num(sh.height * PT)}]".encode()
        objs[page] = (b"<< /Type /Page /Parent 2 0 R /MediaBox " + box +
                      b" /Resources << /Font << /F1 3 0 R >> >> /Contents %d 0 R >>" % stream)
        data = zlib.compress(content(sh), 9)
        objs[stream] = b"<< /Length %d /Filter /FlateDecode >>\nstream\n" % len(data) + data + b"\nendstream"
    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for k in sorted(objs):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % k + objs[k] + b"\nendobj\n"
    ident = hashlib.sha256(bytes(out)).hexdigest()[:32].encode()
    xref = len(out)
    out += b"xref\n0 %d\n" % (len(objs) + 1) + b"0000000000 65535 f \n"
    out += b"".join(b"%010d 00000 n \n" % o for o in offsets)
    out += (b"trailer\n<< /Size %d /Root 1 0 R /Info 4 0 R /ID [<" % (len(objs) + 1) + ident + b"> <" + ident +
            b">] >>\nstartxref\n%d\n%%%%EOF\n" % xref)
    return bytes(out)
