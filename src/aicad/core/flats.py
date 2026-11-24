"""Wrench flats (spec 2026-10-28 hardware-fits §4): two (or six, a hex) flats milled across a round diameter for a
spanner, by their width across flats, along a length. The valve's finding 14: a turned body with flats for a spanner
needed a `Revolve` then a cut, and aicad had no feature for it.

    self.flats = WrenchFlats(36 * mm, 16 * mm, flats=6)                   # a hex from the origin up +z
    self.flats = WrenchFlats(41 * mm, 14 * mm).at(0 * mm, 0 * mm, 66 * mm)  # two flats, normals along x
    self.flats = WrenchFlats(24 * mm, 12 * mm).on(Datum.frame(at=..., normal="+x"))  # on another axis

The axis is the placement's n through its origin (the owner's origin and +z unplaced, as a `Thread`'s), the flats
run `length` along +n from it, and the first flat faces the frame's +u turned `angle` about n (the others 180deg or
60deg on). The width across flats is one of ISO 272's (`ISO_272`) or a size ISO 3318 makes an open-end spanner for
(`ISO_3318`); anything else is refused naming the nearest. The kernel (`aicad.kernel.flats`) refuses flats that cut
nothing (the width across flats not smaller than the diameter there) or leave a flat narrower than a quarter of the
width across flats (a spanner's jaw would bear on its corners), each with its fix.

Faces (derived: no nominal frame): `flat`, every flat; `shoulder`, the faces square to the axis where the flats stop
in material. A milled flat on a turned part is no turned face: the turning lint (`turn-off-axis`) reports it allowed
on its own, "milled in a second setup".

`spanner(af)` is the open-end spanner of that size (ISO 3318's head widths, DIN 3110; its head's thickness and length
typical); `spanner_fits(flats)` checks the flats are at least as long as its jaw is thick. A spanner is not a `reach`
tool: reach sweeps a tool along a screw's axis, and a spanner comes at the flats square to it.

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass

from aicad.core.sources import Source
from aicad.core.features import SinglePlacement
from aicad.core.graph import Feature, ModelError
from aicad.core.units import Quantity, deg, mm, positive, require, value_text

ISO_272_SOURCE = Source("ISO 272:1982 Fasteners - Hexagon products - Widths across flats", "tables 1 and 2: the "
                        "normal and large series and the flanged products' (bolts, nuts) widths across flats s",
                        "standard", url="https://cdn.standards.iteh.ai/samples/4182/6ca794f3439e4e96b6dae186f88f189f/"
                                        "ISO-272-1982.pdf",
                        note="read 2026-10-28 from iTeh's sample (its OCR garbles the second table's last rows: "
                             "180 to 210 are the normal series' as printed)")
ISO_3318_SOURCE = Source("ISO 3318:2016 Assembly tools for screws and nuts - Open-ended wrenches, double-headed box "
                         "wrenches and combination wrenches - Maximum outside dimensions of heads", "table 1: s, "
                         "b1 max (the head's width) and b2 max, and the sizes ISO 272 does not cover", "standard",
                         url="https://cdn.standards.iteh.ai/samples/67581/c3c23db296c64dd5b250be74bb6aa7ff/"
                             "ISO-3318-2016.pdf", note="read 2026-10-28 from iTeh's sample; DIN 3110 cites it")
SPANNER_TYPICAL = Source("an open-end spanner's head thickness and length (DIN 3110 pattern)", "head about 0.35 s "
                         "+ 2.5mm thick, about 8 s + 60mm long", "typical",
                         note="neither ISO 3318 nor the makers' pages read (Stahlwille 10, Hoffmann 610100: 36x41 "
                              "375mm long) give the head's thickness; remembered from Gedore and Stahlwille "
                              "spanners, a 13mm's head about 7mm, a 36mm's about 15mm")

# ISO 272's widths across flats (mm): every series (normal, large, flanged) of table 1 and table 2's normal series
ISO_272 = (3.2, 4, 5, 5.5, 7, 8, 10, 11, 13, 15, 16, 18, 21, 24, 27, 30, 34, 36, 41, 46, 50, 55, 60, 65, 70, 75, 80,
           85, 90, 95, 100, 105, 110, 115, 120, 130, 135, 145, 150, 155, 165, 170, 180, 185, 200, 210)
# ISO 3318's open-end spanners: s -> (b1 max, b2 max) (mm); the sizes it marks not covered by ISO 272 (6, 9, 12, 14,
# 17, 19, 22, 25, 32: the old DIN 934 nuts' 17, 19, 22 and 32 among them) are spanners too
ISO_3318 = {3.2: (14, 7), 4: (15, 8), 5: (18, 10), 5.5: (19, 10.5), 6: (20, 11.5), 7: (22, 12.5), 8: (24, 14),
            9: (25, 16), 10: (28, 17), 11: (30, 18.5), 12: (31, 20), 13: (34, 21.5), 14: (36, 23), 15: (39, 24.5),
            16: (41, 26), 17: (42, 27), 18: (45, 29), 19: (47, 31), 20: (49, 31.5), 21: (51, 33.5), 22: (53, 35),
            23: (55, 36.5), 24: (57, 38), 25: (59, 39.5), 27: (64, 42.5), 30: (70, 47), 32: (74, 50), 34: (78, 53),
            36: (83, 56), 41: (93, 63.5), 46: (104, 71), 50: (112, 77), 55: (123, 84.5), 60: (133, 92),
            65: (140, 102)}
SIZES = tuple(sorted(set(ISO_272) | set(ISO_3318)))
FLATS = (2, 6)  # two flats across a diameter, or a hex
LEAST_FLAT = 0.25  # of the width across flats: the narrowest flat a spanner's jaw bears on (`aicad.kernel.flats`)


def nearest(af: float, below: float | None = None) -> list[float]:
    """The two sizes on `SIZES` nearest `af` (ISO 272's first), each under `below` when given."""
    pool = [s for s in SIZES if below is None or s < below - 1e-9]
    pool.sort(key=lambda s: (abs(s - af), s not in ISO_272))
    return sorted(pool[:2])


def _sizes(values) -> str:
    return " or ".join(f"{s:g}" for s in values)


@dataclass(frozen=True)
class Spanner:
    """An open-end spanner for `s` across flats (mm): its head `b1` wide and its jaws' outside `b2` across (ISO
    3318's maxima), its head `h` thick and the spanner `length` long (typical)."""

    s: float
    b1: float
    b2: float
    h: float
    length: float

    @property
    def sources(self) -> tuple[Source, Source]:
        return ISO_3318_SOURCE, SPANNER_TYPICAL


def spanner(af) -> Spanner:
    """The open-end spanner (DIN 3110, ISO 3318's heads) for `af` across flats (a length, or mm as a number)."""
    s = af.value if isinstance(af, Quantity) else float(af)
    if s not in ISO_3318:
        raise ModelError(f"no open-end spanner of {s:g}mm in ISO 3318 (its sizes run 3.2 to 65mm): "
                         f"{_sizes(nearest(s))}mm", code="bad-feature-args")
    b1, b2 = ISO_3318[s]
    return Spanner(s, float(b1), float(b2), round(0.35 * s + 2.5, 1), round(8 * s + 60))


class WrenchFlats(Feature, SinglePlacement):
    """Wrench flats across a round diameter (the module's docstring): `af` the width across flats (ISO 272's, or a
    size ISO 3318 makes a spanner for), `length` along the axis, `flats` 2 (two opposite flats) or 6 (a hex),
    `angle` the first flat's turn about the axis from the frame's +u. Placed `.on(face)` (a turned end face, a
    datum frame) or `.at(x, y, z, turn=)`, never a pattern; unplaced, from the owner's origin along +z.

    Faces: `flat` (every flat) and `shoulder` (where they stop in material). Milled: the turning lint accepts it by
    itself."""

    ROLES = ("flat", "shoulder")
    MILLED = "the wrench flats are milled, a second setup"  # the turning lint's allowance (`kernel.turn_lints`)

    def __init__(self, af: Quantity, length: Quantity, *, flats: int = 2, angle: Quantity = 0 * deg):
        super().__init__()
        src = self._source
        self.af = positive(af, "WrenchFlats af", src)
        self.length = positive(length, "WrenchFlats length", src)
        if isinstance(flats, bool) or flats not in FLATS:
            raise ModelError(f"WrenchFlats flats= is 2 (two opposite flats) or 6 (a hex), got {value_text(flats)}",
                             code="bad-feature-args", source=src)
        self.flats = flats
        self.angle = require(angle, "angle", "WrenchFlats angle", src).value
        if not any(abs(self.af - s) < 1e-9 for s in SIZES):
            raise ModelError(f"WrenchFlats af {self.af:g}mm is no standard width across flats: no spanner is made "
                             f"for it (ISO 272, ISO 3318); fix: af={_sizes(nearest(self.af))}*mm",
                             code="bad-feature-args", source=src)
        self.af = next(s for s in SIZES if abs(self.af - s) < 1e-9)
        self._placement = None

    @property
    def preferred(self) -> bool:
        """Whether the width across flats is one of ISO 272's (else a spanner size ISO 3318 lists beyond it)."""
        return self.af in ISO_272

    @property
    def spanner(self) -> Spanner | None:
        """The open-end spanner that turns it (None past ISO 3318's 65mm: a ring or slogging spanner)."""
        return spanner(self.af) if self.af in ISO_3318 else None

    @property
    def text(self) -> str:
        """Its size as a drawing calls it out: `AF 36 hex`, `AF 41 (2 flats)`."""
        return f"AF {self.af:g} " + ("hex" if self.flats == 6 else "(2 flats)")


def spanner_fits(flats: WrenchFlats, name: str | None = None, *, runs_at: str | None = None):
    """A check (in `checks()`): `flats` take their open-end spanner, its jaw (`spanner(af).h` thick, typical) wholly
    on them: the flats at least that long."""
    from aicad.core.declaration import Check, moved
    from aicad.errors import caller_source

    if not isinstance(flats, WrenchFlats):
        raise ModelError(f"spanner_fits takes a WrenchFlats (self.body.flats), got {value_text(flats)}",
                         code="bad-check-args", source=caller_source())
    tool = flats.spanner
    label = name or f"spanner on {flats.path}"
    if tool is None:
        return moved(Check(True, f"AF {flats.af:g}", None, name=label, source=caller_source(),
                           note=f"passed: AF {flats.af:g} is past ISO 3318's open-end spanners (65mm): a ring "
                                f"spanner"), runs_at)
    ok = flats.length >= tool.h - 1e-9
    measured, expected = f"{flats.length:g}mm long", f">= {tool.h:g}mm (a {tool.s:g}mm spanner's jaw, typical)"
    return moved(Check(ok, measured, expected, name=label, source=caller_source(),
                       note=f"passed: a {tool.s:g}mm open-end spanner (ISO 3318: head {tool.b1:g}mm wide), measured "
                            f"{measured}, expected {expected}" if ok else None,
                       fix=None if ok else f"make the flats at least {tool.h:g}mm long, or leave room for a thin "
                                           f"spanner"), runs_at)
