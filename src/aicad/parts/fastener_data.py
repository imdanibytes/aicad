"""Pivot and joint hardware, bought (hardware spec §2), that no screw standard makes: shoulder bolts (ISO 7379),
Chicago screws (a barrel and its screw, a maker's), solid round-head rivets (DIN 660), open-end blind rivets
(ISO 15977) and spacer sleeves (a precision steel tube, EN 10305-1, cut to length). Hex bolts, nuts and washers of any
size come from `aicad.fastener` (`fastener.screw("ISO 4014 M8")`, `fastener.nut("ISO 7040 M8")`). Every dimension is
a `Sourced` value; what no page read gave sits on a `typical` source that says what it was drawn from.

Read on 2026-10-28 (WebFetch): the standards' own preview pages (iTeh: ISO 15977:2002), a distributor's restatements
(fasten.it: ISO 7379, DIN 660, ISO 15977) and makers' pages (Ganter: ISO 7379 shoulder lengths; Accu: a Chicago
screw's barrel; Pet Hardware: a Chicago screw's grip rule).

The grip rules that read these are `aicad.parts.grip_rules`. Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass, field
from typing import ClassVar

from aicad.cards._core import Source, sourced
from aicad import fastener
from aicad.catalog import M3, M4, M5, M6, M8, M10, M12, Bolt
from aicad.core.units import Quantity, mm
from aicad.parts.data import PartError, _BoughtIn, _refuse
from aicad.parts.data import _key, _find
from aicad.fastener import FastenerError

_DAY = "read 2026-10-28 (hardware spec §2)"

# --- sources --------------------------------------------------------------------------------------------------------

ISO_7379 = Source("ISO 7379 hexagon socket head shoulder screws (fasten.it's table)", "ds, d3 thread, b max, dk max, k "
                  "max", "public", url="https://fasten.it/en/norms/norm/iso_7379",
                  note=f"{_DAY}; the shoulder f9, its length +0.25/0 (Ganter's ISO 7379 page)")
GANTER_7379 = Source("Ganter ISO 7379 shoulder screws (maker's page)", "d1 f9, the shoulder lengths l1 (+0.25), d3, "
                     "l2, l3; the 4 (M3) and 5 (M4) shoulders, which ISO 7379 lacks", "maker",
                     url="https://ganternorm.com/en/products/3.2-Mounting-positioning-levelling-with-screws-clamping-"
                         "and-supporting-elements/Swing-bolts-Shoulder-screws-Thrust-bolts/ISO-7379-Shoulder-screws",
                     note=f"{_DAY}; Ganter's M5 and M10 shoulders are 6 and 12, ISO 7379's 6.5 and 13: the shoulder "
                          "lengths are read for both")
ACCU_BARREL = Source("Accu socket button head barrel nut M4 x 20 (APC Z1604M, maker's page)", "barrel Ø6, head Ø10.5 "
                     "x 4, barrel thread 9.5; the range M4 to M8, 12 to 50mm long", "maker",
                     url="https://www.accu.co.uk/socket-button-head-barrel-nuts/766021-Z1604M", note=_DAY)
CHICAGO_TYPICAL = Source("Chicago screws (barrel and screw) M5 and M6", "barrels Ø6.5 and Ø9, heads Ø12 and Ø15, 2 "
                         "and 3mm high (Fastenright's sex-bolt table); post lengths in 5mm steps", "typical",
                         url="https://www.fastenright.com/general-fixings/socket-button-sex-bolts/sb02",
                         note=f"{_DAY}; the table read garbled (its columns unlabelled): check your part")
CHICAGO_LENGTHS = Source("Chicago screw post lengths", "12 to 50mm (Accu's range), in 4 to 5mm steps", "typical",
                         url=ACCU_BARREL.url, note="the steps assumed: a maker lists its own")
CHICAGO_GRIP = Source("Pet Hardware's Chicago screw sizing", "the post 2mm shorter than the stack it clamps", "maker",
                      url="https://www.pethardware.com/en/screw-posts/steel-screw-post-5-6-mm-brushed-gun-metal-6216/"
                          "index.md",
                      note=f"{_DAY}; a clamp in soft goods (leather); a pivot's post is longer than its stack by its "
                           "play instead, as a shoulder bolt's shoulder")
CHICAGO_ENGAGE = Source("a Chicago screw's barrel thread", "9.5mm, Accu's M4 barrel's (ACCU_BARREL) taken for M5 and "
                        "M6; the screw engaged at least one d", "typical", url=ACCU_BARREL.url,
                        note="Accu sells M4 to M8 barrels; only the M4 page was read: check your part's tapped depth")
DIN_660 = Source("DIN 660 round head rivets (fasten.it's table, 2012 edition)", "d1, dk nom, k", "public",
                 url="https://fasten.it/en/norms/norm/din_660", note=_DAY)
RIVET_LENGTHS = Source("DIN 660 rivet lengths", "the usual series from d to 40mm", "typical",
                       url=DIN_660.url, note="the page's mass table runs from d to 40mm; the steps assumed")
RIVET_ALLOWANCE = Source("Bharat Skills' fitter notes, riveting", "a round (snap) closing head: L = T + 1.3 to 1.6 d",
                         "public",
                         url="https://blendedlearning.bharatskills.gov.in/pluginfile.php/22749/mod_resource/content/1/"
                             "Fitter%20Week%2016.pdf",
                         note=f"{_DAY}; the same notes give L = T + 1.5D for a snap head and T + 0.6D countersunk")
ISO_15977 = Source("ISO 15977:2002 open end blind rivets, break pull mandrel, protruding head, AlA/St", "Table 1: d, "
                   "dk max, k max, dm max; the clearance holes dh1", "standard",
                   url="https://cdn.standards.iteh.ai/samples/29619/49f14fd35d504f5eb7f34d3fa5cff250/ISO-15977-2002.pdf",
                   note=f"{_DAY}; the standard's preview")
ISO_15977_GRIP = Source("DIN EN ISO 15977 grip ranges (fasten.it's table)", "the grip range of each nominal length",
                        "public", url="https://fasten.it/en/norms/norm/din_en_iso_15977",
                        note=f"{_DAY}; the standard's preview read its length rows but not their columns")
TUBE_RANGE = Source("precision steel tube, EN 10305-1 (Zelpo's standard range)", "OD 4 to 125mm, wall 0.5 to 12mm",
                    "typical", url="https://archiv.steeltube.sk/standard",
                    note=f"{_DAY}; the range, not each size: the sizes here are within it, chosen to clear ISO 273's "
                         "medium hole of each bolt; check your stockist's list")
TUBE_STOCK = Source("E. Horst, seamless precision tube EN 10305-1 30 x 1.5 E235 (stockist's page)", "sold by the 6m "
                    "length, mill lengths ('HL') 5 to 7m", "public",
                    url="https://www.ehorst.de/en/Seamless-Precision-Tube-EN-10305-1-30-0-x-1-5-mm-E235-HL-5-7-mtr-"
                        "1282911.html",
                    note=f"{_DAY}; one size's page: the smaller tubes here are taken as sold the same way")

# --- the specs ------------------------------------------------------------------------------------------------------


def _s(v: float, src: Source):
    return sourced(v * mm, src)


def _lengths_text(lengths) -> str:
    return ", ".join(f"{v:g}" for v in lengths) + "mm"


@dataclass(frozen=True, repr=False)
class ShoulderBoltSpec(_BoughtIn):
    """A shoulder bolt (ISO 7379): its shoulder `shoulder` across (f9), then the `thread` (a catalog `Bolt`)
    `thread_length` long; a socket head `dk` across, `k` high; its stock shoulder `lengths` (mm, +0.25/0)."""

    kind: ClassVar[str] = "shoulder_bolt"
    aliases: ClassVar[tuple[str, ...]] = ("shoulder bolt", "shoulder screw", "stripper bolt")
    needs: ClassVar[tuple[str, ...]] = ("shoulder", "stripper", "7379")
    length_tol: ClassVar[float] = 0.25  # mm, the shoulder's length +0.25/0 (Ganter)

    name: str
    shoulder: Quantity
    thread: Bolt
    thread_length: Quantity
    dk: Quantity
    k: Quantity
    lengths: tuple = ()
    source: str = field(default="", compare=False)

    @property
    def size(self) -> str:
        return self.thread.name

    @property
    def pitch(self) -> Quantity:
        return self.thread.pitch

    @property
    def part(self) -> str:
        return f'ShoulderBolt("{self.name}", length={self.lengths[0]:g}*mm)'

    def extra(self) -> dict:
        return {"lengths": _lengths_text(self.lengths) + " (the shoulder's, +0.25/0; the shoulder f9)"}


@dataclass(frozen=True, repr=False)
class ChicagoScrewSpec(_BoughtIn):
    """A Chicago screw (a binding post, a sex bolt): a barrel `barrel` across with a head `head_d` x `head_h`, tapped
    for its `thread`, and the screw with the same head; its stock post `lengths` (mm); `clamp` how much shorter than
    the stack a clamping post is (the maker's rule; a pivot's post is longer by its play); `engage` the barrel's
    thread length, which the screw fills when the post meets the screw's head: a post short of its stack by more
    than that, less a thread engagement of one d (`CHICAGO_ENGAGE`), leaves the screw too little thread."""

    kind: ClassVar[str] = "chicago_screw"
    aliases: ClassVar[tuple[str, ...]] = ("chicago screw", "chicago bolt", "binding post", "binding screw", "sex bolt",
                                          "screw post")
    needs: ClassVar[tuple[str, ...]] = ("chicago", "binding", "sex", "post")

    name: str
    thread: Bolt
    barrel: Quantity
    head_d: Quantity
    head_h: Quantity
    clamp: Quantity
    lengths: tuple = ()
    source: str = field(default="", compare=False)
    engage: Quantity | None = None  # the barrel's thread, which its screw fills when the post meets its head

    @property
    def size(self) -> str:
        return self.thread.name

    @property
    def part(self) -> str:
        return f'ChicagoScrew("{self.name}", length={self.lengths[0]:g}*mm)'

    def extra(self) -> dict:
        return {"lengths": _lengths_text(self.lengths) + " (the post's)"}


@dataclass(frozen=True, repr=False)
class RivetSpec(_BoughtIn):
    """A solid round head rivet (DIN 660): shank `d`, head `dk` x `k`; `allowance` (lo, hi) its closing head's length
    past the grip as multiples of d (`RIVET_ALLOWANCE`'s 1.3 to 1.6); its stock `lengths` (mm)."""

    kind: ClassVar[str] = "rivet"
    aliases: ClassVar[tuple[str, ...]] = ("rivet", "rivets", "solid rivet", "round head rivet", "snap head rivet")
    needs: ClassVar[tuple[str, ...]] = ("rivet", "rivets", "660")

    name: str
    d: Quantity
    dk: Quantity
    k: Quantity
    allowance: tuple = (1.3, 1.6)  # the closing head's length past the grip, x d (RIVET_ALLOWANCE)
    lengths: tuple = ()
    source: str = field(default="", compare=False)

    @property
    def size(self) -> str:
        return f"{self.d.value:g}"

    @property
    def part(self) -> str:
        return f'SolidRivet("{self.name}", length={self.lengths[0]:g}*mm)'

    def extra(self) -> dict:
        return {"lengths": _lengths_text(self.lengths),
                "allowance": f"the closing head: L = grip + {self.allowance[0]:g} to {self.allowance[1]:g} x d ({RIVET_ALLOWANCE})"}


@dataclass(frozen=True, repr=False)
class BlindRivetSpec(_BoughtIn):
    """An open end blind rivet (ISO 15977, aluminium body, steel mandrel): body `d`, head `dk` x `k`, its hole `hole`,
    and the grip range (min, max) of each stock length, `grips` ((length, min, max), ...) mm."""

    kind: ClassVar[str] = "blind_rivet"
    aliases: ClassVar[tuple[str, ...]] = ("blind rivet", "pop rivet", "pull rivet")
    needs: ClassVar[tuple[str, ...]] = ("blind", "pop", "pull", "15977")

    name: str
    d: Quantity
    dk: Quantity
    k: Quantity
    hole: Quantity
    grips: tuple = ()
    source: str = field(default="", compare=False)

    @property
    def lengths(self) -> tuple:
        return tuple(g[0] for g in self.grips)

    @property
    def size(self) -> str:
        return f"{self.d.value:g}"

    @property
    def part(self) -> str:
        return f'BlindRivet("{self.name}", length={self.lengths[0]:g}*mm)'

    def extra(self) -> dict:
        return {"grips": ", ".join(f"{l:g}: {a:g}-{b:g}" for l, a, b in self.grips) + "mm"}


@dataclass(frozen=True, repr=False)
class SleeveSpec(_BoughtIn):
    """A spacer sleeve: a precision steel tube `od` x `wall` (its bore `od - 2 wall`), cut to the length a stack
    needs, for bolts up to `thread`."""

    kind: ClassVar[str] = "spacer_sleeve"
    aliases: ClassVar[tuple[str, ...]] = ("spacer sleeve", "spacer", "spacers", "sleeve", "spacer tube", "bush")
    needs: ClassVar[tuple[str, ...]] = ("spacer", "spacers", "sleeve", "10305", "bush")

    name: str
    od: Quantity
    wall: Quantity
    thread: Bolt
    source: str = field(default="", compare=False)

    @property
    def bore(self) -> float:
        return self.od.value - 2 * self.wall.value

    @property
    def stock(self) -> str:
        """The piece a sleeve is cut from, as the cut list orders it."""
        return (f"cut from steel tube {self.od.value:g} x {self.wall.value:g} (EN 10305-1), sold by the 6m length "
                f"(mill lengths 5 to 7m; {TUBE_STOCK.title.split(',')[0]})")

    @property
    def part(self) -> str:
        return f'Sleeve("{self.name}", length=10*mm)'


# --- the tables -----------------------------------------------------------------------------------------------------

# M14, the size of the sleeve over ISO 7379's 13 shoulder (not a catalog bolt): the generator's ISO 4762 M14
_M14 = fastener.screw("ISO 4762 M14")

#        shoulder, thread, b, dk, k, lengths (Ganter's for the shoulder of that thread), source
_SHOULDERS = (
    (4.0, M3, 7.0, 7.0, 3.0, (4, 5, 6, 8, 10, 12, 16, 20, 25, 30), GANTER_7379),
    (5.0, M4, 8.0, 9.0, 4.0, (5, 6, 8, 10, 12, 16, 20, 25, 30, 40), GANTER_7379),
    (6.5, M5, 9.75, 10.0, 4.5, (10, 12, 16, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 80), ISO_7379),
    (8.0, M6, 11.25, 13.0, 5.5, (16, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 80, 90, 100), ISO_7379),
    (10.0, M8, 13.25, 16.0, 7.0, (16, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 80, 90, 100), ISO_7379),
    (13.0, M10, 16.4, 18.0, 9.0, (16, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 80, 90, 100), ISO_7379),
    (16.0, M12, 18.4, 24.0, 11.0, (25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 80, 90, 100), ISO_7379),
)
SHOULDER_BOLTS = {f"ISO 7379 {d:g} {t.name}": ShoulderBoltSpec(
    f"ISO 7379 {d:g} {t.name}", _s(d, src), t, _s(b, src), _s(dk, src), _s(k, src), tuple(float(v) for v in ls))
    for d, t, b, dk, k, ls, src in _SHOULDERS}

_CHICAGO_STEPS = (12, 16, 20, 25, 30, 35, 40, 45, 50)
CHICAGO_SCREWS = {
    "CHICAGO M4": ChicagoScrewSpec("CHICAGO M4", M4, _s(6.0, ACCU_BARREL), _s(10.5, ACCU_BARREL), _s(4.0, ACCU_BARREL),
                                   _s(2.0, CHICAGO_GRIP), tuple(float(v) for v in _CHICAGO_STEPS),
                                   engage=_s(9.5, ACCU_BARREL)),
    "CHICAGO M5": ChicagoScrewSpec("CHICAGO M5", M5, _s(6.5, CHICAGO_TYPICAL), _s(12.0, CHICAGO_TYPICAL),
                                   _s(2.0, CHICAGO_TYPICAL), _s(2.0, CHICAGO_GRIP),
                                   tuple(float(v) for v in _CHICAGO_STEPS), engage=_s(9.5, CHICAGO_ENGAGE)),
    "CHICAGO M6": ChicagoScrewSpec("CHICAGO M6", M6, _s(9.0, CHICAGO_TYPICAL), _s(15.0, CHICAGO_TYPICAL),
                                   _s(3.0, CHICAGO_TYPICAL), _s(2.0, CHICAGO_GRIP),
                                   tuple(float(v) for v in _CHICAGO_STEPS), engage=_s(9.5, CHICAGO_ENGAGE)),
}

#        d, dk, k (DIN 660)
_RIVETS = ((3.0, 5.2, 1.8), (4.0, 7.0, 2.4), (5.0, 8.8, 3.0), (6.0, 10.5, 3.6), (8.0, 14.0, 4.8))
_RIVET_STEPS = (4, 5, 6, 8, 10, 12, 14, 16, 18, 20, 22, 25, 28, 30, 35, 40)
RIVETS = {f"DIN 660 {d:g}": RivetSpec(f"DIN 660 {d:g}", _s(d, DIN_660), _s(dk, DIN_660), _s(k, DIN_660),
                                      (1.3, 1.6), tuple(float(v) for v in _RIVET_STEPS if v >= d))
          for d, dk, k in _RIVETS}

#        d, dk max, k max, hole (dh1 min), grips {length: (min, max)} (fasten.it)
_BLIND = (
    (3.2, 6.7, 1.3, 3.3, ((6, 1, 3), (8, 3, 5), (10, 5, 6.5), (12, 6.5, 8.5), (16, 8.5, 12.5), (20, 12.5, 16.5),
                          (25, 16.5, 21))),
    (4.0, 8.4, 1.7, 4.1, ((6, 1.5, 2.5), (8, 2.5, 4), (10, 4, 6), (12, 6, 8), (16, 8, 12), (20, 12, 15), (25, 15, 20),
                          (30, 20, 25))),
    (4.8, 10.1, 2.0, 4.9, ((6, 1.5, 2.5), (8, 2.5, 4), (10, 4, 6), (12, 6, 8), (16, 8, 12), (20, 12, 15),
                           (25, 15, 20), (30, 20, 25))),
    (5.0, 10.5, 2.1, 5.1, ((6, 1.5, 2.5), (8, 2.5, 4), (10, 4, 6), (12, 6, 8), (16, 8, 12), (20, 12, 15),
                           (25, 15, 20), (30, 20, 25))),
    (6.4, 13.4, 2.7, 6.5, ((12, 3, 6), (16, 6, 10), (20, 10, 14), (25, 14, 18), (30, 18, 23))),
)
BLIND_RIVETS = {f"ISO 15977 {d:g}": BlindRivetSpec(
    f"ISO 15977 {d:g}", _s(d, ISO_15977), _s(dk, ISO_15977), _s(k, ISO_15977), _s(hole, ISO_15977),
    tuple((float(l), float(a), float(b)) for l, a, b in grips)) for d, dk, k, hole, grips in _BLIND}
BLIND_GRIP_SOURCE = ISO_15977_GRIP

#        od x wall, the largest bolt it clears at ISO 273's medium hole
#        (18 x 2 and 20 x 1.5: bores 14 and 17, over ISO 7379's 13 and 16 shoulders)
_TUBES = ((6, 1.0, M3), (8, 1.5, M4), (8, 1.0, M5), (10, 1.5, M6), (12, 1.5, M8), (16, 2.5, M10), (18, 2.0, M12),
          (20, 1.5, _M14))
SLEEVES = {f"TUBE {od:g}x{w:g}": SleeveSpec(f"TUBE {od:g}x{w:g}", _s(od, TUBE_RANGE), _s(w, TUBE_RANGE), b)
           for od, w, b in _TUBES}

# --- lookups --------------------------------------------------------------------------------------------------------


def shoulder_bolt(name: str = "ISO 7379 10 M8") -> ShoulderBoltSpec:
    """`shoulder_bolt("ISO 7379 10 M8")`: by its shoulder and thread."""
    return _find(SHOULDER_BOLTS, "ShoulderBolt", name, "ShoulderBolt(spec=ShoulderBoltSpec(...))")


def chicago_screw(name: str = "CHICAGO M5") -> ChicagoScrewSpec:
    return _find(CHICAGO_SCREWS, "ChicagoScrew", name, "ChicagoScrew(spec=ChicagoScrewSpec(...))")


def rivet(name: str = "DIN 660 5") -> RivetSpec:
    return _find(RIVETS, "SolidRivet", name, "SolidRivet(spec=RivetSpec(...))")


def blind_rivet(name: str = "ISO 15977 4.8") -> BlindRivetSpec:
    return _find(BLIND_RIVETS, "BlindRivet", name, "BlindRivet(spec=BlindRivetSpec(...))")


def sleeve(name: str = "TUBE 12x1.5") -> SleeveSpec:
    return _find(SLEEVES, "Sleeve", name, "Sleeve(spec=SleeveSpec(...))")


def sleeve_for(thread: Bolt) -> SleeveSpec:
    """The catalogue's sleeve for a bolt of `thread`: the smallest that clears it."""
    for spec in SLEEVES.values():
        if spec.thread.d.value >= thread.d.value - 1e-9:
            return spec
    raise PartError(f"no spacer sleeve in aicad.parts clears an {thread.name} bolt: it has "
                    f"{', '.join(SLEEVES)}; a sleeve of your own is Sleeve(spec=SleeveSpec(...))")


def any_spec(name: str):
    """A fastener spec by its name, whatever its kind (`Pivot(fastener=...)`): a shoulder bolt, a Chicago screw, a
    rivet, else any screw `aicad.fastener` reads ("ISO 4014 M8")."""
    key = _key(name)
    for table in (SHOULDER_BOLTS, CHICAGO_SCREWS, RIVETS, BLIND_RIVETS):
        found = {_key(k): v for k, v in table.items()}
        if key in found:
            return found[key]
    try:
        return fastener.screw(name)
    except FastenerError:
        _refuse("Pivot fastener", name, "any screw aicad.fastener makes (ISO 4014 M8), shoulder bolts (ISO 7379 10 "
                "M8), Chicago screws (CHICAGO M5) and rivets (DIN 660 5, ISO 15977 4.8)",
                "a spec of your own: Pivot(fastener=ShoulderBoltSpec(...))")


ITEMS = [*SHOULDER_BOLTS.values(), *CHICAGO_SCREWS.values(),
         *RIVETS.values(), *BLIND_RIVETS.values(), *SLEEVES.values()]

__all__ = ["BLIND_RIVETS", "BlindRivetSpec", "CHICAGO_SCREWS", "ChicagoScrewSpec", "RIVETS", "RivetSpec",
           "SHOULDER_BOLTS", "SLEEVES", "ShoulderBoltSpec", "SleeveSpec", "any_spec", "blind_rivet", "chicago_screw",
           "rivet", "shoulder_bolt", "sleeve", "sleeve_for"]
