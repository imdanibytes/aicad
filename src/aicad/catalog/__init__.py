"""Hardware catalog: bolts, heat-set inserts, bearings, connectors and
battery contacts, and the clearance / insert-hole / fit helpers that turn
a catalog item plus a printer `Profile` into a dimension to model.

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass, field
from typing import ClassVar

from aicad.core.units import Quantity, mm, require, value_text
from aicad.errors import AicadError
from aicad.profile import Profile, active_profile


FITS = ("close", "normal", "loose")  # ISO 273's fine, medium and coarse series
BOLT_HEADS = ("socket", "flat", "button", "hex", "pan", "cheese", "oval", "none")  # `aicad.fastener.HEADS`
ANGLED = ("flat", "oval")  # the countersunk heads, which take a head_angle
FLAT_WORDS = ("flat", "countersunk", "csk", "10642")  # the words that find a flat head (M6a)


class CatalogError(AicadError):
    """An unknown fit name, or an item this catalog has no data for."""

    code = "unknown-hardware"


@dataclass(frozen=True)
class Bolt:
    """A screw or bolt: its thread (`d`, `pitch`), its head, the nut it takes, its clearance holes. Every standard
    one is made by `aicad.fastener` from the standards' tables (`fastener.screw("ISO 4762 M8")`, which `M8` is);
    `standard`, `drive` (`hex` socket, `hexalobular`, `cross`, `slot`, or None), `lengths` (its stock lengths, mm)
    and `form` (an `aicad.fastener.ScrewForm`: what its geometry needs) are the generator's. `head` is `"socket"`
    (ISO 4762), `"flat"` (countersunk: ISO 10642, ISO 7046-1), `"button"`, `"hex"`, `"pan"`, `"cheese"`, `"oval"`
    or `"none"` (a set screw); `head_angle` a countersunk head's cone (included); `head_d` the head's diameter (a hex
    head's across its corners), `head_h` its height; `nut_af`, `nut_h` its plain hex nut's (ISO 4032, ASME B18.2.2).

    One no standard here makes is your own: `Bolt(name="M8_MINE", d=8*mm, head_d=13*mm, head_h=8*mm, nut_af=13*mm,
    nut_h=6.8*mm, clearances={"close": 8.4*mm, "normal": 9*mm, "loose": 10*mm}, pitch=1.25*mm)`; `clearances`
    (its holes per fit) is optional when a standard screw of the same `d` has them, whose holes `clearance()` then
    uses. A flat head of your own: `Bolt(name="M3_FLAT_MINE", d=3*mm, head_d=6.72*mm, head_h=1.86*mm,
    nut_af=5.5*mm, nut_h=2.4*mm, head="flat", head_angle=90*deg, pitch=0.5*mm)`."""

    name: str
    d: Quantity
    head_d: Quantity
    head_h: Quantity
    nut_af: Quantity | None
    nut_h: Quantity | None
    clearances: dict | None = field(default=None, compare=False, hash=False, repr=False)
    head: str = "socket"
    head_angle: Quantity | None = None
    pitch: Quantity | None = None
    source: str | None = field(default=None, compare=False)
    standard: str | None = field(default=None, compare=False)
    drive: str | None = field(default=None, compare=False)
    lengths: tuple = field(default=(), compare=False, repr=False)
    form: object = field(default=None, compare=False, hash=False, repr=False)
    kind: str = field(default="bolt", init=False, repr=False)
    # Words `lookup()` also matches ("nut" finds the bolts, whose nuts they list).
    aliases: ClassVar[tuple[str, ...]] = ("bolt", "screw", "cap screw", "nut", "hex nut")

    def __post_init__(self):
        if self.head not in BOLT_HEADS:
            raise CatalogError(f"Bolt {self.name} head must be one of {', '.join(BOLT_HEADS)}, got "
                               f"{value_text(self.head)}", code="bad-feature-args")
        if (self.head_angle is None) == (self.head in ANGLED):
            raise CatalogError(f"Bolt {self.name}: a countersunk (flat or oval) head gives head_angle (its cone, "
                               f"90*deg for ISO 10642), any other head none", code="bad-feature-args")
        if self.head_angle is not None:
            angle = require(self.head_angle, "angle", f"Bolt {self.name} head_angle")
            if not 0 < angle.value < 180:
                raise CatalogError(f"Bolt {self.name} head_angle must be between 0 and 180deg, got {angle}",
                                   code="bad-feature-args")
        if self.pitch is not None:
            pitch = require(self.pitch, "length", f"Bolt {self.name} pitch")
            if not pitch.value > 0:
                raise CatalogError(f"Bolt {self.name} pitch must be positive, got {pitch}", code="bad-feature-args")
        if self.clearances is None:
            return
        if not isinstance(self.clearances, dict) or not self.clearances or not set(self.clearances) <= set(FITS):
            raise CatalogError(f"Bolt {self.name} clearances= takes a dict of fits {', '.join(FITS)} to hole "
                               f"diameters, like {{\"normal\": 2.4*mm}}, got {value_text(self.clearances)}",
                               code="bad-feature-args")
        for f, d in self.clearances.items():
            require(d, "length", f"Bolt {self.name} clearances[{value_text(f)}]")

    @property
    def metric(self) -> bool:
        """Whether it is a metric screw: the generator's says; your own by its name (`M8_MINE`)."""
        form = self.form
        return form.unit == "metric" if form is not None else self.name.upper().startswith("M")

    @property
    def thread_length(self) -> Quantity | None:
        """Its thread's length on its longest stock length's band as the standard gives it (`b`), or None when it is
        threaded to its head (`b(length)` reads it for a length)."""
        form = self.form
        if form is None or form.b is None:
            return None
        return form.b[0][1] * mm

    def b(self, length: float) -> float | None:
        """Its thread's length (mm) on a screw `length` mm long; None when it is threaded to its head there."""
        return None if self.form is None else self.form.thread_length(length)

    @property
    def words(self) -> tuple[str, ...]:
        """Its own words for `lookup()`: a flat head's (`FLAT_WORDS`), which a query must name to find it; a socket
        head has none."""
        return FLAT_WORDS if self.head == "flat" else ()

    def __str__(self) -> str:
        return self.name

    def __repr__(self) -> str:
        return f"Bolt({self.name})"


@dataclass(frozen=True)
class Insert:
    """A heat-set threaded insert: the hole it needs (diameter x depth) and
    the bolt it takes. One the catalog lacks is your own:
    `Insert(name="M5_HEATSET", bolt=M5, hole_d=6.4*mm, depth=9.5*mm)` (the
    maker's recommended hole). `min_wall` is the least wall round its hole (the maker's; the `insert wall` check of
    `hole.insert`), `source` its datasheet."""

    name: str
    bolt: Bolt
    hole_d: Quantity
    depth: Quantity
    min_wall: Quantity | None = None
    source: str | None = field(default=None, compare=False)
    kind: str = field(default="insert", init=False, repr=False)
    # Words `lookup()` also matches ("nut" finds the bolts, whose nuts they list).
    aliases: ClassVar[tuple[str, ...]] = ("insert", "heat-set insert", "heatset", "threaded insert")

    def __str__(self) -> str:
        return self.name

    def __repr__(self) -> str:
        return f"Insert({self.name})"


@dataclass(frozen=True)
class Bearing:
    """A radial ball bearing: bore, outer diameter, width."""

    name: str
    bore: Quantity
    od: Quantity
    width: Quantity
    kind: str = field(default="bearing", init=False, repr=False)
    # Words `lookup()` also matches ("nut" finds the bolts, whose nuts they list).
    aliases: ClassVar[tuple[str, ...]] = ("bearing", "ball bearing")

    def __str__(self) -> str:
        return self.name

    def __repr__(self) -> str:
        return f"Bearing({self.name})"

    def answers(self, number: str) -> bool:
        """Whether a maker's `number` ("608") is this bearing."""
        return number.strip().upper() == self.name.upper()


@dataclass(frozen=True)
class Connector:
    """A cable connector (M2d): the socket's opening (`socket_w` x
    `socket_h`), the plug's tip that enters it (`tip_w` x `tip_h`, inserted
    `tip_length`) and the overmold behind the tip (`overmold_w` x
    `overmold_h`, `overmold_length` long), and `max_recess`, how far the
    socket's mouth may sit behind the outside (1mm, typical). The catalog's values are typical
    (`typical`); `Connector(...)` takes a datasheet's numbers. A `Plug`
    (`aicad.kits.electronics`) is the clearance envelope it cuts."""

    name: str
    socket_w: Quantity
    socket_h: Quantity
    tip_w: Quantity
    tip_h: Quantity
    tip_length: Quantity
    overmold_w: Quantity
    overmold_h: Quantity
    overmold_length: Quantity
    typical: bool = False  # the values are typical ones, not one maker's datasheet
    # how far the socket's mouth may sit behind the outer face of the wall in front of it (typical: the M2d
    # research §6, "flush with, or just short of" the outside, "within about 1 mm"): a cable's overmold stops
    # on the wall, so a deeper mouth leaves the plug short of its seat. The `opening-too-small` lint reads it.
    max_recess: Quantity = 1 * mm
    kind: str = field(default="connector", init=False, repr=False)
    # Words `lookup()` also matches.
    aliases: ClassVar[tuple[str, ...]] = ("connector", "plug", "socket", "receptacle", "usb-c", "type-c")

    def __post_init__(self):
        for name in ("socket_w", "socket_h", "tip_w", "tip_h", "tip_length", "overmold_w", "overmold_h",
                     "overmold_length", "max_recess"):
            value = require(getattr(self, name), "length", f"Connector {name}")
            if value.value < 0 or (value.value == 0 and name != "max_recess"):  # a mouth may have to be flush
                raise CatalogError(f"Connector {name} must be positive, got {value}", code="bad-feature-args")

    def __str__(self) -> str:
        return self.name

    def __repr__(self) -> str:
        return f"Connector({self.name})"


CONTACT_STYLES = ("spring", "button", "dual")


@dataclass(frozen=True)
class Contact:
    """A battery contact, from its maker's drawing: `style`
    `"spring"` (the cell's negative end presses it), `"button"` (the flat
    contact the cell's positive button touches) or `"dual"` (a button and a
    spring side by side, `pitch` apart, joining two cells in series), for
    `cell` (`"AA"`, `"AAA"`, `"C"`, `"D"`).

    Every reach is measured from the contact's seat, the face it mounts on,
    facing the cell: a snap-on contact's panel's inner face, a plate
    contact's wall. `spring_free` is how far the spring's face stands from
    its seat at rest, `spring_working` the least it is pressed to in use (the
    maker's own layout, holding the longest standard cell), `button_reach`
    how far a button's face stands. `width` x `height` is its outline on
    the seat. A snap-on contact clips over a panel `panel_min` to
    `panel_max` thick (None: a plate contact, on a wall); `maker` names the
    maker (`"Keystone"`, the part number in `name`); `mate` names the
    contact the maker's layout pairs it with, `layout` that layout's
    seat-to-seat length. `source` cites the drawing. A pair the catalog
    lacks is your own, a spring and a button, which the `cells` card sizes
    a bay from as a pair:
    `spring = Contact(name="MY_SPRING", maker="Acme", style="spring",
    cell="AA", spring_free=6*mm, spring_working=3*mm, width=8*mm,
    height=12*mm, source="Acme's drawing")`,
    `button = Contact(name="MY_BUTTON", maker="Acme", style="button",
    cell="AA", button_reach=0.6*mm, width=8*mm, height=11*mm,
    source="Acme's drawing")`, `cells.holder("AA", 1, (spring, button))`."""

    name: str
    maker: str
    style: str
    cell: str
    width: Quantity
    height: Quantity
    source: str
    spring_free: Quantity | None = None
    spring_working: Quantity | None = None
    button_reach: Quantity | None = None
    pitch: Quantity | None = None
    panel_min: Quantity | None = None
    panel_max: Quantity | None = None
    mate: str | None = None
    layout: Quantity | None = None
    url: str | None = None
    kind: str = field(default="contact", init=False, repr=False)
    # Words `lookup()` also matches (with each contact's own `words`, whole: its cell, maker and style).
    aliases: ClassVar[tuple[str, ...]] = ("contact", "battery contact", "battery", "cell contact")

    def __post_init__(self):
        if self.style not in CONTACT_STYLES:
            raise CatalogError(f"Contact {self.name} style must be one of {', '.join(CONTACT_STYLES)}, got "
                               f"{value_text(self.style)}", code="bad-feature-args")
        spring, button = self.style in ("spring", "dual"), self.style in ("button", "dual")
        wanted = {"spring_free": spring, "spring_working": spring, "button_reach": button,
                  "pitch": self.style == "dual"}
        for name, needed in wanted.items():
            if needed and getattr(self, name) is None:
                raise CatalogError(f"Contact {self.name}: a {self.style} contact gives {name}", code="bad-feature-args")
            if not needed and getattr(self, name) is not None:
                raise CatalogError(f"Contact {self.name}: a {self.style} contact has no {name}",
                                   code="bad-feature-args")
        if (self.panel_min is None) != (self.panel_max is None):
            raise CatalogError(f"Contact {self.name}: give both panel_min and panel_max (a snap-on contact) or "
                               "neither (a plate contact)", code="bad-feature-args")
        for name in ("width", "height", "spring_free", "spring_working", "button_reach", "pitch", "panel_min",
                     "panel_max", "layout"):
            value = getattr(self, name)
            if value is None:
                continue
            value = require(value, "length", f"Contact {name}")
            if value.value < 0 or (value.value == 0 and name != "button_reach"):
                raise CatalogError(f"Contact {name} must be positive, got {value}", code="bad-feature-args")
        if spring and self.spring_working.value >= self.spring_free.value:
            raise CatalogError(f"Contact {self.name}: spring_working ({self.spring_working}) must be less than "
                               f"spring_free ({self.spring_free}): the spring is pressed from its free reach",
                               code="bad-feature-args")
        if self.panel_min is not None and self.panel_min.value > self.panel_max.value:
            raise CatalogError(f"Contact {self.name}: panel_min is over panel_max", code="bad-feature-args")

    @property
    def words(self) -> tuple[str, ...]:
        """Its own words for `lookup()`, each matched whole: its cell, its maker, and what it has, a spring, a
        button (a flat contact) or both (`"aa spring"` finds the AA springs, not the AAA one; `"aa dual"` the AA
        duals)."""
        has = {"spring": ("spring",), "button": ("button", "flat"), "dual": ("dual", "spring", "button", "flat")}
        return self.cell, self.maker, *has[self.style]

    def __str__(self) -> str:
        return self.name

    def __repr__(self) -> str:
        return f"Contact({self.name})"


WOOD_SCREW_HEADS = ("countersunk", "pan")


@dataclass(frozen=True)
class WoodScrew:
    """A wood screw, a US gauge (`gauge` 6, 8, 10 or 12) of
    ASME B18.6.1: `d` its body (major thread) diameter, `root_d` its thread's
    root; `head` `"countersunk"` (a flat head, its cone `head_angle`
    included, `head_d` across at the top and `head_h` deep) or `"pan"` (a
    flat underside, `head_d` across, `head_h` high). `clearances` are its
    shank (clearance) holes per fit, as a bolt's, so `clearance()` takes it:
    required, with `"normal"` the shank hole the makers' charts give;
    `pilot_softwood` and `pilot_hardwood` its pilot (lead) holes for the
    thread. `source` cites the tables. One the catalog lacks is your own,
    which the `wood_screws` card takes as it takes a gauge:
    `MY_4MM = WoodScrew(name="MY_4MM", gauge=8, d=4*mm, root_d=2.6*mm,
    head="countersunk", head_d=8*mm, head_h=2.8*mm, head_angle=90*deg,
    pilot_softwood=2.5*mm, pilot_hardwood=3*mm, clearances={"normal":
    4.5*mm}, source="the maker's drawing")`, then
    `wood_screws.screw(MY_4MM, 40*mm)`."""

    name: str
    gauge: int
    d: Quantity
    root_d: Quantity
    head: str
    head_d: Quantity
    head_h: Quantity
    pilot_softwood: Quantity
    pilot_hardwood: Quantity
    clearances: dict = field(compare=False, hash=False, repr=False)
    source: str
    head_angle: Quantity | None = None
    url: str | None = None
    kind: str = field(default="wood_screw", init=False, repr=False)
    # Words `lookup()` also matches (with each screw's own `words`, whole: its gauge and its head).
    aliases: ClassVar[tuple[str, ...]] = ("wood screw", "woodscrew", "wood_screw")

    def __post_init__(self):
        if self.head not in WOOD_SCREW_HEADS:
            raise CatalogError(f"WoodScrew {self.name} head must be one of {', '.join(WOOD_SCREW_HEADS)}, got "
                               f"{value_text(self.head)}", code="bad-feature-args")
        if (self.head_angle is None) != (self.head == "pan"):
            raise CatalogError(f"WoodScrew {self.name}: a countersunk head gives head_angle (its cone, 82*deg for a "
                               "US flat head), a pan head none", code="bad-feature-args")
        if isinstance(self.gauge, bool) or not isinstance(self.gauge, int) or self.gauge < 0:
            raise CatalogError(f"WoodScrew {self.name} gauge must be a whole number (8 for #8), got "
                               f"{value_text(self.gauge)}", code="bad-feature-args")
        for name in ("d", "root_d", "head_d", "head_h", "pilot_softwood", "pilot_hardwood"):
            value = require(getattr(self, name), "length", f"WoodScrew {name}")
            if value.value <= 0:
                raise CatalogError(f"WoodScrew {name} must be positive, got {value}", code="bad-feature-args")
        if self.head_angle is not None:
            require(self.head_angle, "angle", "WoodScrew head_angle")
        if not self.root_d.value < self.d.value:
            raise CatalogError(f"WoodScrew {self.name}: root_d ({self.root_d}) must be less than d ({self.d})",
                               code="bad-feature-args")
        if self.pilot_softwood.value > self.pilot_hardwood.value:
            raise CatalogError(f"WoodScrew {self.name}: pilot_softwood is over pilot_hardwood (a softwood's pilot "
                               "is the smaller)", code="bad-feature-args")
        if (not isinstance(self.clearances, dict) or "normal" not in self.clearances
                or not set(self.clearances) <= set(FITS)):
            raise CatalogError(f"WoodScrew {self.name} clearances= takes a dict of fits {', '.join(FITS)} to hole "
                               f"diameters, with \"normal\" the shank hole, like {{\"normal\": 4.5*mm}}, got "
                               f"{value_text(self.clearances)}", code="bad-feature-args")
        for f, d in self.clearances.items():
            require(d, "length", f"WoodScrew {self.name} clearances[{value_text(f)}]")

    @property
    def words(self) -> tuple[str, ...]:
        """Its own words for `lookup()`, each matched whole: its gauge and its head (`"#8 pan"` finds the #8 pan
        head, `"10 flat"` the #10 countersunk)."""
        return str(self.gauge), *(("countersunk", "flat", "csk") if self.head == "countersunk" else ("pan",))

    def __str__(self) -> str:
        return self.name

    def __repr__(self) -> str:
        return f"WoodScrew({self.name})"


@dataclass(frozen=True)
class Shaft:
    """A shaft a hole fits round (M6a): `d` its diameter, `flat` the size across a D-shaft's flat (from the flat to
    the far side; None: round), `length` its length where the maker gives one, `source` its drawing. One the
    catalog lacks is your own, which `hole.bore()` takes: `Shaft(name="MY_SHAFT", d=5*mm, flat=4.5*mm,
    source="the motor's datasheet")`."""

    name: str
    d: Quantity
    source: str
    flat: Quantity | None = None
    length: Quantity | None = None
    kind: str = field(default="shaft", init=False, repr=False)
    # Words `lookup()` also matches (with each shaft's own `words`: a D's "d", a round one's "round").
    aliases: ClassVar[tuple[str, ...]] = ("shaft", "pot shaft", "knob shaft")

    def __post_init__(self):
        d = require(self.d, "length", f"Shaft {self.name} d")
        if not d.value > 0:
            raise CatalogError(f"Shaft {self.name} d must be positive, got {d}", code="bad-feature-args")
        if self.flat is not None:
            flat = require(self.flat, "length", f"Shaft {self.name} flat")
            if not 0 < flat.value < d.value:
                raise CatalogError(f"Shaft {self.name} flat must be between 0 and d ({d}), got {flat}",
                                   code="bad-feature-args")
        if self.length is not None and not require(self.length, "length", f"Shaft {self.name} length").value > 0:
            raise CatalogError(f"Shaft {self.name} length must be positive, got {self.length}", code="bad-feature-args")

    @property
    def words(self) -> tuple[str, ...]:
        """Its own words for `lookup()`, each matched whole: `"d shaft"` finds a D-shaft, not a round one."""
        return ("d", "d-shaft", "flatted") if self.flat is not None else ("round",)

    def __str__(self) -> str:
        return self.name

    def __repr__(self) -> str:
        return f"Shaft({self.name})"


@dataclass(frozen=True)
class PanelPart:
    """A panel-mount part (M6a): its `thread` (a designation; None where no source confirms it), the panel hole
    `hole_d` its maker draws, `flat` across its anti-rotation flat, from the flat to the far side of the hole (a D's
    height; None: a round hole), and the panel it clamps, `panel_min` to `panel_max` thick. `source` cites the
    drawing; `also` are more words `lookup()` matches (`"jack"`); `what` says what the part is (`aicad catalog`
    prints it). Your own, which `hole.panel()` takes: `PanelPart(name="MY_JACK", thread="M8x0.75",
    hole_d=8.2*mm, panel_min=1*mm, panel_max=3*mm, source="the jack's datasheet")`."""

    name: str
    thread: str | None
    hole_d: Quantity
    panel_min: Quantity
    panel_max: Quantity
    source: str
    flat: Quantity | None = None
    also: tuple[str, ...] = ()
    what: str | None = None
    kind: str = field(default="panel_part", init=False, repr=False)
    # Words `lookup()` also matches (with each part's `also`).
    aliases: ClassVar[tuple[str, ...]] = ("panel", "panel mount", "panel-mount", "bushing")

    def __post_init__(self):
        hole = require(self.hole_d, "length", f"PanelPart {self.name} hole_d")
        if not hole.value > 0:
            raise CatalogError(f"PanelPart {self.name} hole_d must be positive, got {hole}", code="bad-feature-args")
        if self.flat is not None:
            flat = require(self.flat, "length", f"PanelPart {self.name} flat")
            if not 0 < flat.value < hole.value:
                raise CatalogError(f"PanelPart {self.name} flat must be between 0 and hole_d ({hole}), got {flat}",
                                   code="bad-feature-args")
        lo = require(self.panel_min, "length", f"PanelPart {self.name} panel_min")
        hi = require(self.panel_max, "length", f"PanelPart {self.name} panel_max")
        if lo.value < 0 or not hi.value > 0:
            raise CatalogError(f"PanelPart {self.name}: panel_min is 0mm or more and panel_max over 0mm, got {lo} "
                               f"and {hi}", code="bad-feature-args")
        if lo.value > hi.value:
            raise CatalogError(f"PanelPart {self.name}: panel_min is over panel_max", code="bad-feature-args")

    @property
    def words(self) -> tuple[str, ...]:
        return tuple(self.also)

    def __str__(self) -> str:
        return self.name

    def __repr__(self) -> str:
        return f"PanelPart({self.name})"


from aicad.fastener import metric as _fastener_metric  # noqa: E402
from aicad.fastener import thread_sizes as _fastener_threads  # noqa: E402

# `data` defines the actual catalog values; it imports the classes above back
# from this (still-initializing) module, so it must come after them.
from aicad.catalog.data import (  # noqa: E402
    BEARING_608,
    D_SHAFT_6,
    ITEMS,
    JACK_712A,
    M2,
    M2_5,
    M2_5_HEATSET,
    M2_HEATSET,
    M3,
    M3_FLAT,
    M3_HEATSET,
    M4,
    M4_FLAT,
    M4_HEATSET,
    M5,
    M5_FLAT,
    M6_FLAT,
    PANEL_M8,
    PANEL_M12,
    SHAFT_1_4,
    KEYSTONE_204,
    KEYSTONE_209,
    KEYSTONE_228,
    KEYSTONE_238,
    KEYSTONE_290,
    KEYSTONE_291,
    KEYSTONE_5240,
    KEYSTONE_5241,
    KEYSTONE_5250,
    KEYSTONE_5251,
    M6,
    M8,
    M10,
    M12,
    OVERMOLD_RANGES,
    UNC1_4_20,
    UNC3_8_16,
    UNC6_32,
    USB_C,
    WOOD_6,
    WOOD_6_PAN,
    WOOD_8,
    WOOD_8_PAN,
    WOOD_10,
    WOOD_10_PAN,
    WOOD_12,
    WOOD_12_PAN,
)


def clearance(bolt: Bolt, fit: str = "normal", profile: Profile | None = None) -> Quantity:
    """The clearance-hole diameter for `bolt`, following ISO 273's
    fine/medium/coarse series (`fit` is `"close" | "normal" | "loose"`; the
    inch camera screws `1/4-20` and `3/8-16` take ASME B18.2.8's inch
    close/normal/loose instead, and `6-32` ISO 273's M3.5 row; a wood
    screw, `WOOD_8`, its shank hole, the makers' one "normal" fit), plus
    the printing clearance allowance `profile.fits["clearance"]`. `profile`
    defaults to the active one: the profile passed to `aicad.build()` inside
    a build, `Profile()` outside. A bolt of your own uses its `clearances`,
    or, without them, the catalog bolt of the same `d`'s."""
    table = clearance_table(bolt)
    if table is None:
        raise CatalogError(
            f"clearance: no ISO 273 data for {bolt} (d {value_text(bolt.d)}: no catalog bolt of that size); give "
            f"its holes: Bolt(..., clearances={{\"close\": ..., \"normal\": ..., \"loose\": ...}}), or use "
            f"fit({bolt.name}.d, \"clearance\")")
    if fit not in table:
        fits = ", ".join(sorted(table))
        raise CatalogError(f"clearance: no ISO 273 data for {bolt} fit {value_text(fit)} (fits: {fits})")
    p = profile if profile is not None else active_profile()
    return table[fit] + p.fits["clearance"]


def clearance_table(bolt: Bolt) -> dict | None:
    """`bolt`'s clearance holes per fit (before the printing allowance): its own `clearances`, else the thread
    standard's for a metric size of the same `d` (ISO 273, `aicad.fastener`), else a catalog bolt's of the same `d`
    (an inch `6-32`'s); None when there are none."""
    if bolt.clearances is not None:
        return bolt.clearances
    holes = _fastener_threads.clearances(_fastener_threads.metric_size(round(bolt.d.value, 3)))
    if holes is not None:
        return {k: v * mm for k, v in holes.items()}
    same = next((b for b in ITEMS if isinstance(b, Bolt) and b.d == bolt.d and b.clearances), None)
    return None if same is None else same.clearances


def counterbore(bolt: Bolt) -> tuple[Quantity, str] | None:
    """The counterbore diameter for a socket head and its source (DIN 974-1, `aicad.fastener`), by the bolt's size
    (a metric size of its `d` for a bolt of your own); None for another head, an inch size or a size with no row."""
    if bolt.head != "socket":
        return None
    size = bolt.form.size if bolt.form is not None else _fastener_threads.metric_size(round(bolt.d.value, 3))
    d1 = _fastener_threads.counterbore(size)
    if d1 is None:
        return None
    src = _fastener_metric.DIN_974_1.source
    return d1 * mm, f"DIN 974-1 counterbore diameters: {src}" + (f" ({src.url})" if src.url else "")


def insert_hole(insert: Insert, allowance: Quantity = 0 * mm) -> tuple[Quantity, Quantity]:
    """The hole `(diameter, depth)` to print for `insert`. The catalog's
    `hole_d` is already the designed melt-in size (undersized on purpose, so
    the insert grips) — unlike `clearance()`, no printing allowance is added
    by default. `allowance` (a length) is added to the diameter only if the
    caller passes one explicitly; `depth` is always the insert's own."""
    allowance = require(allowance, "length", "insert_hole allowance")
    return insert.hole_d + allowance, insert.depth


def fit(item: "Bearing | Shaft | Quantity", mode: str, profile: Profile | None = None) -> Quantity:
    """The bore for `item` at fit `mode` (`"press" | "close" | "clearance"`,
    `profile.fits`'s own keys): a bearing's OD, a shaft's nominal diameter, or
    a plain diameter (a shaft or wheel seat, `fit(24*mm, "press")`), plus
    `profile`'s allowance for `mode` (negative for a press fit: the bore is
    smaller). `profile` defaults to the active one, as for `clearance()`."""
    p = profile if profile is not None else active_profile()
    if mode not in p.fits:
        raise CatalogError(f"fit: unknown fit {value_text(mode)} (fits: {', '.join(p.fits)})")
    item = getattr(item, "spec", None) or item  # an aicad.parts part is its spec
    if isinstance(item, Bearing) or (hasattr(item, "od") and getattr(item, "bought_in", False)):
        d = item.od  # a ball bearing's, or a bought-in linear bearing's
    elif isinstance(item, Shaft):
        d = item.d
    elif isinstance(item, Quantity):
        d = require(item, "length", "fit diameter")
    else:
        raise CatalogError(f"fit: expected a bearing like BEARING_608 or LM8UU, a shaft, or a diameter like 24*mm, "
                           f"got {value_text(item)}")
    return d + p.fits[mode]


def import_name(item: object) -> str | None:
    """The name `item` is imported by (`from aicad import UNC6_32`), when it is a catalog item: its `name`
    unless that is no Python name (the bolt `6-32`)."""
    from aicad.catalog import data

    return next((k for k, v in vars(data).items() if v is item and k.isupper()), None)


__all__ = [
    "D_SHAFT_6", "JACK_712A", "M3_FLAT", "M4_FLAT", "M5_FLAT", "M6_FLAT", "PANEL_M8", "PANEL_M12", "SHAFT_1_4",
    "BEARING_608", "KEYSTONE_204", "KEYSTONE_209", "KEYSTONE_228", "KEYSTONE_238", "KEYSTONE_290", "KEYSTONE_291",
    "KEYSTONE_5240", "KEYSTONE_5241", "KEYSTONE_5250", "KEYSTONE_5251", "M2", "M2_5", "M2_5_HEATSET", "M2_HEATSET",
    "M3", "M3_HEATSET", "M4", "M4_HEATSET", "M5", "M6", "M8", "M10", "M12", "UNC1_4_20", "UNC3_8_16", "UNC6_32", "USB_C", "WOOD_6", "WOOD_6_PAN", "WOOD_8",
    "WOOD_8_PAN", "WOOD_10", "WOOD_10_PAN", "WOOD_12", "WOOD_12_PAN", "Bearing", "Bolt", "CatalogError", "Connector",
    "Contact", "Insert", "PanelPart", "Shaft", "WoodScrew", "clearance", "clearance_table", "counterbore", "fit", "import_name", "insert_hole",
]
