"""What a catalogue of bought-in parts is built on, here and in any kit: `BoughtIn`, a row's class (its values with their
sources, its reply in `aicad catalog`), `PartError` and `refuse` for a size the tables lack, the holes a maker's drawing
states (`maker_holes`), and what a part comes with (`Supplied`). A dimension is a `Sourced` value (`aicad.cards.sourced`),
so each cites its drawing or standard; one from a vendor listing or a search summary sits on a `typical` source and says
"typical, check your part".

Pure Python: never imports OCP or `aicad.kernel`."""
import math
import sys
from dataclasses import dataclass, fields
from typing import ClassVar

from aicad.cards._core import Source, Sourced, plain, sourced
from aicad.core.units import Quantity, mm, value_text
from aicad.errors import AicadError, caller_source
from aicad.hole import clearance


class PartError(AicadError):
    """A bought-in part with an unknown size or variant (D1 spec §7), naming the sizes that exist."""

    code = "bad-part"


SCREW_FOR_HOLE = Source("the screw a maker's hole takes", "the metric screw whose ISO 273 clearances (close to "
                        "loose) bracket the hole", "typical",
                        note="assumed: the drawings give the hole, not the screw (R1: aicad names the screw so "
                             "screw_fits and reach can read the hole)")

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


def maker_holes(screw, d: Quantity, cbore: tuple | None = None, named: bool = False):
    """What `Holes(...)` takes for a bought part's mounting holes (R1): the maker's hole of diameter `d` (and, with
    `cbore=(diameter, depth)`, its counterbore) for the spec's `screw`, as `hole.clearance(screw, d=, cbore=)`, so
    `screw_fits` (any screw thinner than `d`, its head wider) and `reach` read it; a bare diameter `d` when the spec
    names no `screw` (a spec of your own: `screw_fits` and `reach` then say which spec field to give). A bare hole cannot state its
    counterbore, so `cbore` is not cut here then: the part cuts it as its own blind hole, `bare_cbore`. `d` and
    `cbore` may be `Sourced` values: they are read plain. W3 fix 5: `named=True`, the maker's drawing names `screw` for
    the hole (`hole.clearance(..., named=True)`: a hole no wider than the screw passes it at no clearance, said)."""
    d = plain(d)
    if screw is None:
        return d
    return clearance(screw, d=d, cbore=None if cbore is None else tuple(plain(c) for c in cbore), named=named)


def bare_cbore(screw, cbore_d: Quantity, cbore_h: Quantity) -> tuple | None:
    """What a part cuts as its own blind counterbore, `Holes(*bare_cbore(...), at=)`: `(diameter, depth)` plain when
    the spec names no `screw` (its hole is bare and cannot state one), else None (`maker_holes` states it)."""
    return None if screw is not None else (plain(cbore_d), plain(cbore_h))


def screw_hardware(screw) -> dict:
    """The `hardware=` keyword of a port on a part's mounting holes: `**screw_hardware(s.screw)`, nothing when the
    spec names no screw."""
    return {} if screw is None else {"hardware": screw}


def each_sourced(values, source: Source, unit: Quantity = mm) -> tuple:
    """`values` as `Sourced` quantities of `unit` (mm: lengths) on `source`."""
    return tuple(sourced(v * unit, source) for v in values)


def sizes_text(values) -> str:
    return ", ".join(f"{v:g}" for v in values)


def source_text(value: Sourced, said: bool = True) -> str:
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


def spec_source(spec, value):
    """`value`'s `Source` where it is sourced, else `spec`'s own text (your own's)."""
    return value.source if isinstance(value, Sourced) else (getattr(spec, "source", "") or "your own (no source given)")


class BoughtIn:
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
        return {k: source_text(v) if isinstance(v, Sourced) else own for k, v in self.values().items()}

    @property
    def source_text(self) -> str:
        """Its sources, once each, a typical one marked "(typical)": the catalog line says "typical values: check
        your part" once."""
        own = getattr(self, "source", "") or "your own (no source given)"
        texts = (source_text(v, said=False) if isinstance(v, Sourced) else own for v in self.values().values())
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


def screw_extra(screw, source: Source = SCREW_FOR_HOLE) -> dict:
    """The catalog's line for the screw a part's holes take (R1), its source named; nothing when it names none."""
    return {} if screw is None else {"screw": f"{screw.name} ({source.where})"}


def ranged(v: float, lo: float, hi: float, source: Source, unit: Quantity = mm) -> Sourced:
    """`v` (in `unit`) sourced to `source`, its makers' spread `lo` to `hi` its tolerance."""
    return sourced(v * unit, source, tolerance=(lo * unit, hi * unit))


def refuse(what: str, given, have: str, own: str):
    """Refuse an unknown catalogue name, saying whose catalogue has what: `aicad.parts`', or a kit's (its rows'
    module, the caller's, `aicad.kits.<kit>...`: "the mech kit has ...")."""
    caller = sys._getframe(1).f_globals.get("__name__", "")
    kit = caller.split(".")[2] if caller.startswith("aicad.kits.") else None
    who = f"the {kit} kit" if kit else "aicad.parts"
    raise PartError(f"{what} {value_text(given)}: {who} has {have}; a part of your own is {own}",
                    source=caller_source())


def pin_source(source: Source, said: str = "") -> str:
    """W5: a pin set's `Pin.source` text from its `Source`: its kind first ("maker: ...", "typical: ..."), so a pin
    set no maker prints reads as typical wherever its source is shown; `said` adds what this pin set takes from it."""
    url = f" <{source.url}>" if source.url else ""
    note = f"; {source.note}" if source.note else ""
    return f"{source.kind}: {source.title}, {source.where}{url}{note}" + (f"; {said}" if said else "")


def _key(name) -> str | None:
    return " ".join(name.strip().upper().replace("_", " ").split()) if isinstance(name, str) else None


def _find(table: dict, what: str, name, own: str):
    key = _key(name)
    found = {_key(k): v for k, v in table.items()}
    if key not in found:
        refuse(what, name, ", ".join(table), own)
    return found[key]
