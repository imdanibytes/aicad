"""Bought-in parts' data (D1 spec §1): what every catalogue builds on (`_BoughtIn`, a row's reply, `PartError`, the
maker's holes a row's screw takes), and the tools that reach a screw (DIN 911 hex keys, screwdrivers, the hand that
turns them). Every dimension is a `Sourced` value (the cards' type: a `Quantity` with its `Source`), so each cites its
drawing or standard; a value from a vendor listing or a search summary sits on a `typical` source and says "typical,
check your part". A size the tables lack is `bad-part`, naming the sizes they have. The kits' catalogues build on it
(the mech kit's motion parts, `aicad.kits.mech.catalogue.data`; the cnc kit's frame and boards).

The numbers come from docs/superpowers/research/research_notes/Design know-how for printed mechanisms/
bought_in_parts.md (retrieved 2026-10-10), each source's URL below.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
import sys
from dataclasses import dataclass, fields
from typing import ClassVar

from aicad.cards._core import Source, Sourced, sourced
from aicad.catalog import Bolt
from aicad.core.units import Quantity, mm, value_text
from aicad.errors import AicadError, caller_source
from aicad.hole import clearance


class PartError(AicadError):
    """A bought-in part with an unknown size or variant (D1 spec §7), naming the sizes that exist."""

    code = "bad-part"

# --- sources --------------------------------------------------------------------------------------------------------

DIN_911 = Source("DIN 911 hex keys (Böllhoff's data sheet)", "s, e max, l1, l2", "standard",
                 url="https://eshop-cz.boellhoff.com/out/media/pdf/DIN_911_Stahl_10.9___en.pdf")
WIHA_PH1 = Source("Wiha PicoFinish PH1 (261P series, Voltimum's listing)", "shaft Ø4, blade 60, handle Ø18",
                  "typical", url="https://cdn.automationdirect.com/static/specs/cutsheet/WT26110_cutsheet.pdf",
                  note="AutomationDirect's WT26110 sheet confirms 4.0 x 60mm")
WIHA_PH2 = Source("Wiha SoftFinish PH2", "shaft Ø6, handle Ø36 (search summary); blade 100mm", "typical",
                  url="https://aimsindustrial.com.au/products/wiha-softfinish-phillips-screwdriver")
SCREW_FOR_HOLE = Source("the screw a maker's hole takes", "the metric screw whose ISO 273 clearances (close to "
                        "loose) bracket the hole", "typical",
                        note="assumed: the drawings give the hole, not the screw (R1: aicad names the screw so "
                             "screw_fits and reach can read the hole)")
HAND_TYPICAL = Source("the hand turning a key or a driver", "a Ø20 x 20mm zone beyond its shaft", "typical",
                      note="the D1 spec's Ø20mm; no source on tool-swing room: the reach check is conservative")


def _plain(q: Quantity) -> Quantity:
    """`q` as a plain `Quantity` (a `Sourced` value's number and dimension): what a part's geometry takes."""
    return Quantity(q.value, q.dim)


# (carry-over 1): how much wider than a maker's stated hole a screw's head must be to bear on it
HEAD_BEARS = Source("a screw head's bearing on a maker's stated hole", "the head at least 1mm wider than the hole "
                    "(0.5mm a side)", "typical",
                    note="assumed: no maker states one; it covers ISO 4762's least head diameter (0.22mm under the "
                         "nominal on an M4) and the hole's edge chamfer. An M4's 7mm head on a BK10's 6.6mm hole "
                         "bears 0.2mm a side and pulls through")
HEAD_MARGIN = sourced(1.0 * mm, HEAD_BEARS)

# (fuzz B21): the largest size a part's length takes, aicad's bound (not a maker's number): far past it
# OpenCascade loses its fixed tolerances and fails, hangs (a BallScrew 3.6e81mm long spun in its fuse) or crashes (a
# face 1e200mm out segfaults: OCCT-050). The kernel refuses a sketch past it (`kernel.sketch.sketch_face`).
SIZE_LIMIT = Quantity(1e6, "length")


def check_size(value: Quantity, what: str, source) -> None:
    """Refuse a part's length `value` that is not finite or is larger than `SIZE_LIMIT` (a kilometre), naming `what`
    (`DragChain("IGUS_08_20_R38") stroke`) and the limit (fuzz B17, B21). Its sign is the caller's to
    check."""
    v = value.value
    if not math.isfinite(v):
        raise PartError(f"{what} is {value}, not a size: give a finite length (up to {SIZE_LIMIT}, a kilometre)",
                        source=source)
    if abs(v) > SIZE_LIMIT.value:
        raise PartError(f"{what} is {value}: aicad takes a part's sizes up to {SIZE_LIMIT} (a kilometre; far past it "
                        f"OpenCascade fails or crashes, OCCT-050): give its real size", source=source)


def _maker_holes(screw, d: Quantity, cbore: tuple | None = None, named: bool = False):
    """What `Holes(...)` takes for a bought part's mounting holes (R1): the maker's hole of diameter `d` (and, with
    `cbore=(diameter, depth)`, its counterbore) for the spec's `screw`, as `hole.clearance(screw, d=, cbore=)`, so
    `screw_fits` (any screw thinner than `d`, its head wider) and `reach` read it; a bare diameter `d` when the spec
    names no `screw` (a spec of your own: `screw_fits` and `reach` then say which spec field to give). A bare hole cannot state its
    counterbore, so `cbore` is not cut here then: the part cuts it as its own blind hole, `_bare_cbore`. `d` and
    `cbore` may be `Sourced` values: they are read plain. W3 fix 5: `named=True`, the maker's drawing names `screw` for
    the hole (`hole.clearance(..., named=True)`: a hole no wider than the screw passes it at no clearance, said)."""
    d = _plain(d)
    if screw is None:
        return d
    return clearance(screw, d=d, cbore=None if cbore is None else tuple(_plain(c) for c in cbore), named=named)


def _bare_cbore(screw, cbore_d: Quantity, cbore_h: Quantity) -> tuple | None:
    """What a part cuts as its own blind counterbore, `Holes(*_bare_cbore(...), at=)`: `(diameter, depth)` plain when
    the spec names no `screw` (its hole is bare and cannot state one), else None (`_maker_holes` states it)."""
    return None if screw is not None else (_plain(cbore_d), _plain(cbore_h))


def _screw_hardware(screw) -> dict:
    """The `hardware=` keyword of a port on a part's mounting holes: `**_screw_hardware(s.screw)`, nothing when the
    spec names no screw."""
    return {} if screw is None else {"hardware": screw}


def _s(values, source: Source, unit: Quantity = mm) -> tuple:
    """`values` as `Sourced` quantities of `unit` (mm: lengths) on `source`."""
    return tuple(sourced(v * unit, source) for v in values)


def _sizes(values) -> str:
    return ", ".join(f"{v:g}" for v in values)


def _source_text(value: Sourced, said: bool = True) -> str:
    """`value`'s source with its URL; a typical one begins "typical, check your part: " (`said`) or ends "(typical)"."""
    text = str(value.source) + (f" ({value.source.url})" if value.source.url else "")
    if not value.typical:
        return text
    return ("typical, check your part: " + text) if said else text + " (typical)"


# The keys of a bought part's catalog reply (`aicad catalog`, `actions.catalog_item`): the reply is flat, a spec's
# dimensions and extras are added by name, so none may take one of these. `name` and `source` are the spec's own text
# fields (not dimensions), and `kind` its class variable, so only these three can be a spec's field.
REPLY_FIELDS = {"module": "the import's module (aicad.parts)", "part": "how to place it",
                "values": 'whether its values are "typical" or the "datasheet"\'s'}
REPLY_KEYS = ("kind", "name", "module", "part", "import", "values", "source")


def _own_annotations(cls) -> dict:
    """The annotations `cls` itself declares (its dataclass fields and class variables), by name."""
    try:
        import annotationlib  # Python 3.14: annotations are evaluated lazily; a forward reference stays a name
    except ImportError:
        import inspect

        return inspect.get_annotations(cls)
    return annotationlib.get_annotations(cls, format=annotationlib.Format.FORWARDREF)


def check_reply_keys(item) -> None:
    """Refuses a bought part whose dimension or extra takes a key of the catalog reply (`REPLY_KEYS`), naming it."""
    for where, keys in (("field", item.values()), ("extra", item.extra())):
        for key in keys:
            if key in REPLY_KEYS:
                raise PartError(f"{type(item).__name__} {item.name} has the {where} `{key}`, a key of the catalog's "
                                f"reply: rename it (`grid` rather than `module`), or the line loses what it names",
                                source=caller_source())


@dataclass(frozen=True)
class Supplied:
    """Something a bought part comes with that the model draws no part for (F1, spec §1.1): a coupler's clamp screws,
    a foot's stud. `designation` what it is ("ISO 4762 M3, length as supplied"), `qty` how many per part, `why` the
    words the BOM's "comes with" row prints, `source` the spec's `Source` it is read from (its text where none)."""

    designation: str
    qty: int
    why: str
    source: object


def _spec_source(spec, value):
    """`value`'s `Source` where it is sourced, else `spec`'s own text (your own's)."""
    return value.source if isinstance(value, Sourced) else (getattr(spec, "source", "") or "your own (no source given)")


class _BoughtIn:
    """What every bought-in spec has: its values with their sources, how to place it, its catalog words. A spec's
    dimensions are fields (and `extra()` keys) that the catalog reply lists by name: none may be called `module`,
    `part` or `values`, which the reply keeps for itself (`REPLY_FIELDS`)."""

    bought_in: ClassVar[bool] = True
    aliases: ClassVar[tuple[str, ...]] = ()
    words: ClassVar[tuple[str, ...]] = ()

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        for name in _own_annotations(cls):
            if name in REPLY_FIELDS:
                raise PartError(f"{cls.__name__} has a field `{name}`, which the catalog's reply keeps for "
                                f"{REPLY_FIELDS[name]}: rename it (`grid` rather than `module`), or its catalog line "
                                f"loses what that key names", source=caller_source())

    def values(self) -> dict[str, Quantity]:
        """Its dimensions by field name, in field order (a `Sourced` value each in the tables)."""
        out = {}
        for f in fields(self):
            value = getattr(self, f.name)
            if isinstance(value, Quantity):
                out[f.name] = value
        return out

    def sources(self) -> dict[str, str]:
        """Each dimension's source as text; a user's plain value its item's `source`."""
        own = getattr(self, "source", "") or "your own (no source given)"
        return {k: _source_text(v) if isinstance(v, Sourced) else own for k, v in self.values().items()}

    @property
    def source_text(self) -> str:
        """Its sources, once each, a typical one marked "(typical)": the catalog line says "typical values: check
        your part" once."""
        own = getattr(self, "source", "") or "your own (no source given)"
        texts = (_source_text(v, said=False) if isinstance(v, Sourced) else own for v in self.values().values())
        return "; ".join(dict.fromkeys(texts))

    @property
    def typical(self) -> bool:
        return any(isinstance(v, Sourced) and v.typical for v in self.values().values())

    @property
    def import_name(self) -> str | None:
        """The name `from aicad.parts import ...` takes for this very item, or None (looked up in the module that
        defines its class: `data` or `drive_data`)."""
        import sys

        module = sys.modules.get(type(self).__module__)
        found = vars(module) if module is not None else globals()
        return next((k for k, v in found.items() if v is self and k.isupper()), None)

    def extra(self) -> dict:
        """More to show in the catalog than its dimensions (a motor's lengths)."""
        return {}

    def supplied(self) -> tuple:
        """What it comes with that the model draws no part for (F1: `Supplied` rows, the BOM's "comes with"): none."""
        return ()

    def __str__(self) -> str:
        return self.name

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self.name})"


def _screw_extra(screw, source: Source = SCREW_FOR_HOLE) -> dict:
    """The catalog's line for the screw a part's holes take (R1), its source named; nothing when it names none."""
    return {} if screw is None else {"screw": f"{screw.name} ({source.where})"}


def _span(v: float, lo: float, hi: float, source: Source, unit: Quantity = mm) -> Sourced:
    """`v` (in `unit`) sourced to `source`, its makers' spread `lo` to `hi` its tolerance."""
    return sourced(v * unit, source, tolerance=(lo * unit, hi * unit))


def _refuse(what: str, given, have: str, own: str):
    """Refuse an unknown catalogue name, saying whose catalogue has what: `aicad.parts`', or a kit's (its rows'
    module, the caller's, `aicad.kits.<kit>...`: "the mech kit has ...")."""
    caller = sys._getframe(1).f_globals.get("__name__", "")
    kit = caller.split(".")[2] if caller.startswith("aicad.kits.") else None
    who = f"the {kit} kit" if kit else "aicad.parts"
    raise PartError(f"{what} {value_text(given)}: {who} has {have}; a part of your own is {own}",
                    source=caller_source())


# --- the tools that reach the screws ---------------------------------------------------------------------------------

@dataclass(frozen=True, repr=False)
class HexKey(_BoughtIn):
    """A DIN 911 hex key: `s` across flats, `e` across corners (max), `l1` the long arm, `l2` the short."""

    kind: ClassVar[str] = "hex_key"
    aliases: ClassVar[tuple[str, ...]] = ("hex key", "allen key", "allen wrench", "key")

    s: Quantity
    e: Quantity
    l1: Quantity
    l2: Quantity

    @property
    def name(self) -> str:
        return f"KEY{self.s.value:g}"

    @property
    def part(self) -> str:
        return f"reach(..., tool=hex_key({self.s.value:g}))"


KEYS = {s: HexKey(*_s((s, e, l1, l2), DIN_911)) for s, e, l1, l2 in (
    (1.5, 1.68, 45, 14), (2, 2.25, 50, 16), (2.5, 2.82, 56, 18), (3, 3.39, 63, 20), (4, 4.53, 70, 25),
    (5, 5.67, 80, 28), (6, 6.81, 90, 32), (8, 9.09, 100, 36))}
# thread d -> key s: DIN 912 (Böllhoff's data sheet, https://eshop-cz.boellhoff.com/out/media/pdf/DIN_912_Stahl_8.8___en.pdf;
# M2 1.5mm and M2.5 2mm from ISO 4762's table, not in the sheet read)
KEY_FOR = {2: 1.5, 2.5: 2, 3: 2.5, 4: 3, 5: 4, 6: 5, 8: 6}
# thread d -> key s of a socket countersunk (flat) head: ISO 10642's s, one size under the cap screw's from M4 (the
# vise's finding: an M6 flat head takes a 4mm key, not the cap screw's 5mm)
ISO_10642_KEYS = Source("ISO 10642 socket countersunk head screws", "s, the socket's across-flats, by thread",
                        "standard", url="https://engineersedge.com/hardware/bs_en_iso_10642_14583.htm",
                        note="M3 2mm, M4 2.5mm, M5 3mm, M6 4mm, M8 5mm: from the standard's table")
FLAT_KEY_FOR = {3: 2, 4: 2.5, 5: 3, 6: 4, 8: 5}
# thread d -> key s of a hex socket set screw (a grub screw): ISO 4026 (DIN 913), the key across flats; M2 and M2.5
# take 0.9 and 1.3mm keys, which DIN 911 (KEYS) does not list, so they are left out (SMALL_SET_KEYS: named in the
# refusal)
ISO_4026 = Source("ISO 4026 (DIN 913) hex socket set screws", "s, the socket's across-flats, by thread", "standard",
                  note="M2 0.9mm, M2.5 1.3mm, M3 1.5mm, M4 2mm, M5 2.5mm, M6 3mm, M8 4mm: from the standard's table")
SET_KEY_FOR = {3: 1.5, 4: 2, 5: 2.5, 6: 3, 8: 4}
SMALL_SET_KEYS = {2: 0.9, 2.5: 1.3}


@dataclass(frozen=True, repr=False)
class SetScrew(Bolt):
    """A hex socket set screw (a grub screw, ISO 4026) of a catalog `Bolt`'s thread: `set_screw(M3)`. It is a
    `Bolt` (its thread, its name "M3", its kind "bolt"), but headless: its key is ISO 4026's, smaller than a socket
    head's (`key_for`), and it reads "M3 set screw" (`str`: in reach's messages, the tree), its `source` ISO 4026.
    A coupler's `set_a`/`set_b` ports carry one."""

    def __str__(self) -> str:
        return f"{self.name} set screw"

    def __repr__(self) -> str:
        return f"SetScrew({self.name})"


def set_screw(bolt: Bolt) -> SetScrew:
    """The set screw of `bolt`'s thread (`set_screw(M3)`: an M3 grub screw, a 1.5mm key)."""
    if not isinstance(bolt, Bolt):
        _refuse("a set screw of", bolt, "set screws of a catalog Bolt (set_screw(M3))", "a Bolt(...) of your own")
    if isinstance(bolt, SetScrew):
        return bolt
    return SetScrew(**({f.name: getattr(bolt, f.name) for f in fields(bolt) if f.init} | {"source": str(ISO_4026)}))


def hex_key(s: float) -> HexKey:
    """The DIN 911 key of size `s` (mm across flats, a number: `hex_key(2.5)`)."""
    if isinstance(s, Quantity):
        s = s.value
    if s not in KEYS:
        _refuse("hex key", s, f"DIN 911's {', '.join(f'{k:g}' for k in KEYS)}mm keys", "reach(..., room=...)")
    return KEYS[s]


def key_for(screw: Bolt) -> HexKey:
    """The key a socket screw of `screw`'s thread takes: a cap screw DIN 912's, a flat (countersunk) head ISO 10642's
    (`FLAT_KEY_FOR`, one smaller from M4: an M6's 4mm); a `SetScrew` (a grub screw) takes ISO 4026's, smaller: an
    M3's 1.5mm."""
    if not isinstance(screw, Bolt):
        _refuse("a hex key for", screw, "keys for a catalog Bolt, M2 to M8 (key_for(M3))",
                "reach(..., tool=hex_key(<its key>))")
    d = round(screw.d.value, 6)
    if isinstance(screw, SetScrew):
        if d not in SET_KEY_FOR:
            small = (f"ISO 4026 gives it a {SMALL_SET_KEYS[d]:g}mm key, which DIN 911 does not list: check it with "
                     f"DIN 911's smallest, 1.5mm, a conservative stand-in, reach(..., tool=hex_key(1.5))"
                     if d in SMALL_SET_KEYS else
                     f"give the key it takes, one of DIN 911's {', '.join(f'{k:g}' for k in KEYS)}mm: reach(..., "
                     f"tool=hex_key(4))")
            raise PartError(f"a hex key for the {screw}: aicad.parts has set-screw keys for M3 to M8 (ISO 4026); "
                            f"{small}", source=caller_source())
        return KEYS[SET_KEY_FOR[d]]
    if getattr(screw, "head", None) == "flat" and d in FLAT_KEY_FOR:
        return KEYS[FLAT_KEY_FOR[d]]
    if d not in KEY_FOR:
        _refuse("a hex key for", screw.name, "keys for M2 to M8", "reach(..., tool=hex_key(<its key>))")
    return KEYS[KEY_FOR[d]]


@dataclass(frozen=True, repr=False)
class Screwdriver(_BoughtIn):
    """A Phillips screwdriver: `shaft_d` x `blade` (its shaft's length), then a `handle_d` handle."""

    kind: ClassVar[str] = "screwdriver"
    aliases: ClassVar[tuple[str, ...]] = ("screwdriver", "driver", "phillips")

    tip: str
    shaft_d: Quantity
    blade: Quantity
    handle_d: Quantity

    @property
    def name(self) -> str:
        return self.tip

    @property
    def part(self) -> str:
        return f'reach(..., tool=screwdriver("{self.tip}"))'


PH1 = Screwdriver("PH1", *_s((4, 60, 18), WIHA_PH1))
PH2 = Screwdriver("PH2", *_s((6, 100, 36), WIHA_PH2))
SCREWDRIVERS = {"PH1": PH1, "PH2": PH2}


def screwdriver(tip: str) -> Screwdriver:
    if tip not in SCREWDRIVERS:
        _refuse("screwdriver", tip, "PH1 and PH2", "reach(..., room=...)")
    return SCREWDRIVERS[tip]


HAND_D, HAND_L = (sourced(20 * mm, HAND_TYPICAL),) * 2
FINGERS = sourced(20 * mm, HAND_TYPICAL)  # a thumb screw's finger zone: its knob + this across


def pin_source(source: Source, said: str = "") -> str:
    """W5: a pin set's `Pin.source` text from its `Source`: its kind first ("maker: ...", "typical: ..."), so a pin
    set no maker prints reads as typical wherever its source is shown; `said` adds what this pin set takes from it."""
    url = f" <{source.url}>" if source.url else ""
    note = f"; {source.note}" if source.note else ""
    return f"{source.kind}: {source.title}, {source.where}{url}{note}" + (f"; {said}" if said else "")


ITEMS = [*KEYS.values(), PH1, PH2]

__all__ = [
    "FINGERS", "HAND_D", "HAND_L", "ITEMS", "KEYS", "PH1", "PH2", "HexKey", "PartError", "Screwdriver",
    "hex_key", "key_for", "SET_KEY_FOR", "SetScrew", "set_screw", "screwdriver",
]


def _key(name) -> str | None:
    return " ".join(name.strip().upper().replace("_", " ").split()) if isinstance(name, str) else None


def _find(table: dict, what: str, name, own: str):
    key = _key(name)
    found = {_key(k): v for k, v in table.items()}
    if key not in found:
        _refuse(what, name, ", ".join(table), own)
    return found[key]
