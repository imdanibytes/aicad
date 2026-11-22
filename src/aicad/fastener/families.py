"""The fastener families (`Family`): one per standard, saying what it makes (a screw, a nut, a washer), its head or
style, its drive, its table, and the words a designation or a catalog query names it by. `FAMILIES` holds every one,
metric then inch. Pure Python."""
from dataclasses import dataclass, field

from aicad.fastener import inch as _inch
from aicad.fastener import metric as _metric
from aicad.fastener.table import FastenerError, StandardTable

KINDS = ("screw", "nut", "washer")
HEADS = ("socket", "flat", "button", "hex", "pan", "cheese", "oval", "none")  # a screw's; "none" a set screw's
DRIVES = ("hex", "hexalobular", "cross", "slot")
NUT_STYLES = ("hex", "thin", "nyloc", "flange", "cap", "square", "square_thin")
WASHER_STYLES = ("plain", "chamfered", "small", "large", "spring")
POINTS = ("flat", "cone", "dog", "cup")


@dataclass(frozen=True)
class Family:
    """One standard's fasteners: `standard` ("ISO 4762"), `kind` ("screw", "nut", "washer"), `title`, `table`, `style`
    (a screw's head, a nut's or washer's style), `drive` (a screw's: "hex" socket, "hexalobular", "cross", "slot", or
    None: a hex head is turned by a spanner), `point` (a set screw's), `unit` ("metric", "inch"), `words` the words a
    designation or a query names it by ("shcs", "button", "nyloc"), `also` the other standards' numbers it answers to
    ("DIN 912" is ISO 4762's), `default` whether it is its kind's default for its style (the first a bare "M8 nut"
    reads), `threaded` a screw's thread: "part" (its `b` columns), "full", or "rule" (a formula, `b_rule`)."""

    standard: str
    kind: str
    title: str
    table: StandardTable
    style: str
    unit: str = "metric"
    drive: str | None = None
    point: str | None = None
    words: tuple = ()
    also: tuple = ()
    default: bool = False
    threaded: str = "full"
    angle: float | None = None  # a countersunk head's included angle, deg
    note: str = field(default="", compare=False)

    @property
    def sizes(self) -> tuple:
        return self.table.sizes

    @property
    def names(self) -> tuple:
        """Every name it answers to, its own standard first."""
        return (self.standard, *self.also)


def _f(*args, **kw) -> Family:
    return Family(*args, **kw)


M, I = _metric, _inch
FAMILIES: dict[str, Family] = {f.standard: f for f in (
    # --- metric screws
    _f("ISO 4762", "screw", "hexagon socket head cap screw", M.ISO_4762, "socket", drive="hex",
       words=("socket", "socket head", "cap screw", "shcs", "allen"), also=("DIN 912",), default=True,
       threaded="part"),
    _f("ISO 10642", "screw", "hexagon socket countersunk head screw", M.ISO_10642, "flat", drive="hex",
       words=("flat", "countersunk", "csk", "fhcs", "flat head"), also=("DIN 7991",), default=True, angle=90.0),
    _f("ISO 7380-1", "screw", "hexagon socket button head screw", M.ISO_7380_1, "button", drive="hex",
       words=("button", "button head", "bhcs"), default=True),
    _f("ISO 7380-2", "screw", "hexagon socket button head screw with collar", M.ISO_7380_2, "button", drive="hex",
       words=("button", "flanged", "collar", "flange")),
    _f("ISO 4014", "screw", "hexagon head bolt, part threaded", M.ISO_4014, "hex",
       words=("hex", "hexagon", "hex bolt", "hex head", "bolt"), also=("DIN 931",), threaded="part"),
    _f("ISO 4017", "screw", "hexagon head screw, fully threaded", M.ISO_4017, "hex",
       words=("hex", "hexagon", "hex screw", "hex head", "set screw", "tap bolt"), also=("DIN 933",), default=True),
    _f("ISO 4026", "screw", "hexagon socket set screw with flat point", M.ISO_4026, "none", drive="hex",
       point="flat", words=("set", "grub", "set screw", "grub screw", "flat point"), also=("DIN 913",)),
    _f("ISO 4027", "screw", "hexagon socket set screw with cone point", M.ISO_4027, "none", drive="hex",
       point="cone", words=("set", "grub", "cone point"), also=("DIN 914",)),
    _f("ISO 4028", "screw", "hexagon socket set screw with dog point", M.ISO_4028, "none", drive="hex",
       point="dog", words=("set", "grub", "dog point"), also=("DIN 915",)),
    _f("ISO 4029", "screw", "hexagon socket set screw with cup point", M.ISO_4029, "none", drive="hex",
       point="cup", words=("set", "grub", "set screw", "grub screw", "cup point"), also=("DIN 916",), default=True),
    _f("ISO 7045", "screw", "pan head screw, type H cross recess", M.ISO_7045, "pan", drive="cross",
       words=("pan", "pan head", "phillips", "cross"), default=True),
    _f("ISO 7046-1", "screw", "countersunk flat head screw, type H cross recess", M.ISO_7046_1, "flat",
       drive="cross", words=("flat", "countersunk", "csk", "phillips", "cross"), also=("DIN 965",), angle=90.0),
    _f("ISO 14580", "screw", "hexalobular socket cheese head screw", M.ISO_14580, "cheese", drive="hexalobular",
       words=("cheese", "torx", "hexalobular"), default=True),
    _f("ISO 1207", "screw", "slotted cheese head screw", M.ISO_1207, "cheese", drive="slot",
       words=("cheese", "slotted", "slot"), also=("DIN 84",)),
    # --- metric nuts
    _f("ISO 4032", "nut", "hexagon regular nut", M.ISO_4032, "hex", words=("nut", "hex nut", "plain nut",
       "regular nut"), also=("DIN 934",), default=True),
    _f("ISO 4035", "nut", "hexagon thin nut", M.ISO_4035, "thin", words=("thin", "jam", "lock", "thin nut",
       "jam nut"), also=("DIN 439",), default=True),
    _f("ISO 7040", "nut", "prevailing torque hexagon nut with non-metallic insert", M.ISO_7040, "nyloc",
       words=("nyloc", "lock nut", "locknut", "nylon", "nylon insert"), also=("DIN 985",), default=True),
    _f("ISO 4161", "nut", "hexagon nut with flange", M.ISO_4161, "flange", words=("flange", "flanged",
       "flange nut", "serrated"), also=("DIN 6923",), default=True),
    _f("DIN 1587", "nut", "hexagon domed cap nut", M.DIN_1587, "cap", words=("cap", "dome", "domed", "acorn",
       "cap nut"), default=True),
    _f("DIN 557", "nut", "square nut", M.DIN_557, "square", words=("square", "square nut"), default=True),
    _f("DIN 562", "nut", "square thin nut", M.DIN_562, "square_thin", words=("square", "thin", "square nut"),
       default=True),
    # --- metric washers
    _f("ISO 7089", "washer", "plain washer, normal series", M.ISO_7089, "plain", words=("washer", "plain",
       "flat washer"), also=("DIN 125",), default=True),
    _f("ISO 7090", "washer", "plain washer, chamfered, normal series", M.ISO_7090, "chamfered",
       words=("washer", "chamfered"), also=("DIN 125-B",), default=True),
    _f("ISO 7092", "washer", "plain washer, small series", M.ISO_7092, "small", words=("washer", "small"),
       also=("DIN 433",), default=True),
    _f("ISO 7093-1", "washer", "plain washer, large series", M.ISO_7093_1, "large", words=("washer", "large",
       "penny", "fender"), also=("ISO 7093", "DIN 9021"), default=True),
    _f("DIN 127 B", "washer", "spring lock washer, square ends", M.DIN_127B, "spring", words=("washer", "spring",
       "split", "lock washer", "split washer"), also=("DIN 127",), default=True),
    # --- inch screws
    _f("ASME B18.3 SHCS", "screw", "socket head cap screw", I.SHCS, "socket", unit="inch", drive="hex",
       words=("socket", "socket head", "cap screw", "shcs", "allen"), default=True, threaded="rule"),
    _f("ASME B18.3 FHCS", "screw", "flat countersunk head socket cap screw", I.FHCS, "flat", unit="inch",
       drive="hex", words=("flat", "countersunk", "csk", "fhcs", "flat head"), default=True, angle=82.0),
    _f("ASME B18.3 BHCS", "screw", "button head socket cap screw", I.BHCS, "button", unit="inch", drive="hex",
       words=("button", "button head", "bhcs"), default=True),
    _f("ASME B18.3 SSS", "screw", "socket set screw, cup point", I.SSS, "none", unit="inch", drive="hex",
       point="cup", words=("set", "grub", "set screw", "grub screw", "sss", "cup point"), default=True),
    _f("ASME B18.2.1", "screw", "hex cap screw", I.HEX_CAP, "hex", unit="inch", words=("hex", "hex bolt",
       "hex head", "hex cap", "bolt", "tap bolt"), default=True, threaded="rule"),
    _f("ASME B18.6.3 pan", "screw", "pan head machine screw, type I cross recess", I.PAN, "pan", unit="inch",
       drive="cross", words=("pan", "pan head", "phillips", "cross", "machine screw"), default=True),
    _f("ASME B18.6.3 flat", "screw", "82deg flat countersunk head machine screw, type I cross recess", I.FLAT,
       "flat", unit="inch", drive="cross", words=("flat", "countersunk", "csk", "phillips", "machine screw"),
       angle=82.0),
    _f("ASME B18.6.3 oval", "screw", "82deg oval countersunk head machine screw, type I cross recess", I.OVAL,
       "oval", unit="inch", drive="cross", words=("oval", "oval head", "phillips", "machine screw"), default=True,
       angle=82.0),
    # --- inch nuts
    _f("ASME B18.2.2", "nut", "hex nut", I.HEX_NUT, "hex", unit="inch", words=("nut", "hex nut", "finished hex"),
       default=True),
    _f("ASME B18.2.2 jam", "nut", "hex jam nut", I.JAM_NUT, "thin", unit="inch", words=("thin", "jam",
       "jam nut"), default=True),
    _f("ASME B18.6.3 nut", "nut", "hex machine screw nut", I.MS_NUT, "hex", unit="inch", words=("nut", "hex nut",
       "machine screw nut")),
    _f("ASME B18.16.6", "nut", "nylon insert hex lock nut", I.NYLOC, "nyloc", unit="inch", words=("nyloc",
       "lock nut", "locknut", "nylon", "nylon insert"), default=True),
    # --- inch washers
    _f("ASME B18.22.1 N", "washer", "plain washer, type A narrow", I.WASHER_N, "plain", unit="inch",
       words=("washer", "plain", "flat washer", "narrow", "sae", "n"), default=True),
    _f("ASME B18.22.1 W", "washer", "plain washer, type A wide", I.WASHER_W, "large", unit="inch",
       words=("washer", "wide", "uss", "large", "w"), default=True),
)}


def family(name: str) -> Family:
    """The family a standard's name (or another number it answers to, "DIN 912") names, case and spacing ignored."""
    key = norm(name)
    for f in FAMILIES.values():
        if any(norm(n) == key for n in f.names):
            return f
    raise FastenerError(f"no fastener standard {name!r} in aicad: it has {', '.join(FAMILIES)} (aicad help "
                        f"fasteners)")


def norm(text: str) -> str:
    return " ".join(text.upper().replace("-", " ").split())


def of_kind(kind: str, unit: str | None = None) -> list[Family]:
    return [f for f in FAMILIES.values() if f.kind == kind and (unit is None or f.unit == unit)]
