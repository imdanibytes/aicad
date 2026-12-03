"""Studs (#64.2): a rod threaded at both ends, its metal end screwed into a tapped hole and a nut run onto its other,
the nut end. DIN 835's metal end is 2d long (for aluminium alloys); DIN 938's 1d (steel) and DIN 939's 1.25d (cast
iron). `stud("DIN 835 M8x40")` reads a designation; its length `l` is the nut end's, from the metal end's shoulder
(the casting's face) to the tip, as DIN gives it. Each table cites the page it was read from. Pure Python."""
from dataclasses import dataclass

from aicad.cards._core import sourced
from aicad.core.sources import Source
from aicad.core.units import mm
from aicad.fastener import thread_sizes as th
from aicad.fastener.designation import read
from aicad.fastener.table import FastenerError

_FASTEN_IT = "https://fasten.it/en/Norms/Norm/DIN%20835"
DIN_835_SRC = Source("fasten.it: DIN 835 (07-2010), studs, metal end approx. 2d", "b by l (<=125, 125 to 200, over "
                     "200), e, ds, x for M4 to M24; the lengths from its mass table", "public", url=_FASTEN_IT,
                     note="read 2026-12-03; reproduced by permission of DIN, whose edition governs; its value rows "
                          "list the coarse sizes M4 to M24 in order (the fine-pitch sizes, named in its header, share "
                          "their d's rows); b matches ISO 4014's b by length band size for size (aicad.fastener's "
                          "ISO 4014 table: a cross-check)")

# DIN 835: e the metal end (2d), b the nut end's thread by length band (l <= 125, <= 200, over 200; None: none listed)
#        size: (e, b1, b2, b3)
_835 = {"M4": (8, 14, 20, None), "M5": (10, 16, 22, None), "M6": (12, 18, 24, None), "M7": (14, 20, 26, None),
        "M8": (16, 22, 28, None), "M10": (20, 26, 32, 45), "M12": (24, 30, 36, 49), "M14": (28, 34, 40, 53),
        "M16": (32, 38, 44, 57), "M18": (36, 42, 48, 61), "M20": (40, 46, 52, 65), "M22": (44, 50, 56, 69),
        "M24": (48, 54, 60, 73)}
# the lengths its mass table lists, mm
_835_L = {
    "M4": (20, 22, 25, 28, 30, 35, 40),
    "M5": (22, 25, 28, 30, 35, 40, 45, 50),
    "M6": (25, 28, 30, 35, 40, 45, 50, 55, 60),
    "M7": (28, 30, 35, 40, 45, 50, 55, 60, 65, 70),
    "M8": (30, 35, 40, 45, 50, 55, 60, 65, 70, 75, 80),
    "M10": (35, 40, 45, 50, 55, 60, 65, 70, 75, 80, 85, 90, 95, 100),
    "M12": (40, 45, 50, 55, 60, 65, 70, 75, 80, 85, 90, 95, 100, 110, 120),
    "M14": (45, 50, 55, 60, 65, 70, 75, 80, 85, 90, 95, 100, 110, 120, 130, 140),
    "M16": (50, 55, 60, 65, 70, 75, 80, 85, 90, 95, 100, 110, 120, 130, 140, 150, 160),
    "M18": (55, 60, 65, 70, 75, 80, 85, 90, 95, 100, 110, 120, 130, 140, 150, 160, 170, 180),
    "M20": (60, 65, 70, 75, 80, 85, 90, 95, 100, 110, 120, 130, 140, 150, 160, 170, 180, 190, 200),
    "M22": (65, 70, 75, 80, 85, 90, 95, 100, 110, 120, 130, 140, 150, 160, 170, 180, 190, 200),
    "M24": (70, 75, 80, 85, 90, 95, 100, 110, 120, 130, 140, 150, 160, 170, 180, 190, 200),
}
# the fine pitches its header lists (ISO 262's selected fine pitch of each size from M8)
_835_FINE = {"M8": 1.0, "M10": 1.25, "M12": 1.5, "M14": 1.5, "M16": 1.5, "M18": 1.5, "M20": 1.5, "M22": 1.5,
             "M24": 2.0}


@dataclass(frozen=True)
class StudTable:
    """One stud standard: `standard`, `title`, `ratio` its metal end over d, `rows` {size: (e, b1, b2, b3)},
    `lengths` {size: (l, ...)}, `fine` {size: its fine pitch}, `source`, `words` it is named by."""

    standard: str
    title: str
    ratio: float
    rows: dict
    lengths: dict
    fine: dict
    source: Source
    words: tuple = ()

    @property
    def sizes(self) -> tuple:
        return tuple(self.rows)


STUDS = {t.standard: t for t in (
    StudTable("DIN 835", "studs, metal end approx. 2d (for aluminium alloys)", 2.0, _835, _835_L, _835_FINE,
              DIN_835_SRC, ("2d", "aluminium", "aluminum")),
)}


def stud_of(table: StudTable, size: str, pitch: float | None = None):
    if size not in table.rows:
        raise FastenerError(f"{table.standard} lists {', '.join(table.sizes)}, not {size}")
    coarse = th.coarse_pitch(size)
    if pitch is not None and abs(pitch - coarse) > 1e-9 and abs(pitch - table.fine.get(size, -1)) > 1e-9:
        fine = table.fine.get(size)
        raise FastenerError(f"{table.standard} {size} comes at {coarse:g}mm" + (f" or {fine:g}mm" if fine else "")
                            + f" pitch, not {pitch:g}mm")
    from aicad.parts.nut_data import StudSpec  # on aicad.parts.data, which builds on this package: on first use

    e, b1, b2, b3 = table.rows[size]
    src = table.source
    return StudSpec(table.standard, size, sourced(th.d_of(size) * mm, src),
                    sourced((coarse if pitch is None else pitch) * mm, src), sourced(e * mm, src),
                    tuple(float(v) for v in table.lengths[size]), ((125.0, b1), (200.0, b2), (float("inf"), b3)),
                    source=f"{src.title}: {src.url}")


def table_of(name: str) -> StudTable:
    from aicad.fastener.families import norm

    for t in STUDS.values():
        if norm(t.standard) == norm(name):
            return t
    raise FastenerError(f"no stud standard {name!r} in aicad: it has {', '.join(STUDS)}")


def parse_stud(designation_text: str) -> tuple:
    """`(spec, length or None)` of a stud's designation: `"DIN 835 M8x40"`, `"DIN 835 M10x1.25x60"`, `"M8x40
    stud"` (DIN 835, the default). A length is checked against its standard's."""
    import re

    text = designation_text if isinstance(designation_text, str) else ""
    std = next((t for t in STUDS.values() if re.search(rf"(?<![\w.]){t.standard.replace(' ', r'[\s-]*')}(?![\w.])",
                                                       text, re.IGNORECASE)), None)
    rest = text if std is None else re.sub(rf"{std.standard.replace(' ', r'[\s-]*')}", " ", text, flags=re.IGNORECASE)
    r = read(rest, "screw")
    table = std or STUDS["DIN 835"]
    spec = stud_of(table, r.size, r.pitch)
    if r.length is not None and not any(abs(r.length - v) < 1e-6 for v in spec.lengths):
        raise FastenerError(f"{spec.designation()} comes in {', '.join(f'{v:g}' for v in spec.lengths)}mm, not "
                            f"{r.length:g}mm")
    return spec, (None if r.length is None else r.length * mm)


def stud(designation_text: str):
    """A stud's spec by its designation (`stud("DIN 835 M8")`; a length in it is checked and dropped)."""
    return parse_stud(designation_text)[0]
