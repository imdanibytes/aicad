"""Hardware catalog: bolts, heat-set inserts, bearings, connectors and
battery contacts, and the clearance / insert-hole / fit helpers that turn
a catalog item plus a printer `Profile` into a dimension to model.

Pure Python: never imports OCP or `aicad.kernel` (see `.superpowers/sdd/m1b-constraints.md`)."""
import re
from dataclasses import dataclass, field
from typing import ClassVar

from aicad.core.units import Quantity, mm, require, value_text
from aicad.errors import AicadError
from aicad.profile import Profile, active_profile


FITS = ("close", "normal", "loose")  # ISO 273's fine, medium and coarse series
BOLT_HEADS = ("socket", "flat")
FLAT_WORDS = ("flat", "countersunk", "csk", "10642")  # the words that find a flat head (M6a)


class CatalogError(AicadError):
    """An unknown fit name, or an item this catalog has no data for."""

    code = "unknown-hardware"


@dataclass(frozen=True)
class Bolt:
    """A machine screw: ISO 4762 socket-head cap screw dimensions, plus the
    ISO 4032 hex nut it takes. One the catalog lacks is your own:
    `Bolt(name="M8", d=8*mm, head_d=13*mm, head_h=8*mm, nut_af=13*mm,
    nut_h=6.8*mm, clearances={"close": 8.4*mm, "normal": 9*mm, "loose":
    10*mm})`; `clearances` (its ISO 273 holes per fit) is optional when a
    catalog bolt has the same `d`, whose holes `clearance()` then uses.
    `head` is `"socket"` (ISO 4762, every bolt before M6a) or `"flat"` (a countersunk head, ISO 10642's for the
    catalog's `M3_FLAT` to `M6_FLAT`), `head_angle` a flat head's cone (included), `pitch` its coarse thread pitch (a
    tapped hole's drill is d - P), `source` the head's table. A flat head of your own: `Bolt(name="M3_FLAT_MINE",
    d=3*mm, head_d=6.72*mm, head_h=1.86*mm, nut_af=5.5*mm, nut_h=2.4*mm, head="flat", head_angle=90*deg,
    pitch=0.5*mm)`."""

    name: str
    d: Quantity
    head_d: Quantity
    head_h: Quantity
    nut_af: Quantity
    nut_h: Quantity
    clearances: dict | None = field(default=None, compare=False, hash=False, repr=False)
    head: str = "socket"
    head_angle: Quantity | None = None
    pitch: Quantity | None = None
    source: str | None = field(default=None, compare=False)
    kind: str = field(default="bolt", init=False, repr=False)
    # Words `lookup()` also matches ("nut" finds the bolts, whose nuts they list).
    aliases: ClassVar[tuple[str, ...]] = ("bolt", "screw", "cap screw", "nut", "hex nut")

    def __post_init__(self):
        if self.head not in BOLT_HEADS:
            raise CatalogError(f"Bolt {self.name} head must be one of {', '.join(BOLT_HEADS)}, got "
                               f"{value_text(self.head)}", code="bad-feature-args")
        if (self.head_angle is None) == (self.head == "flat"):
            raise CatalogError(f"Bolt {self.name}: a flat head gives head_angle (its cone, 90*deg for ISO 10642), "
                               "a socket head none", code="bad-feature-args")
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
    """A battery contact (M2e Task 8), from its maker's drawing: `style`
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
    """A wood screw (M2e Task 9), a US gauge (`gauge` 6, 8, 10 or 12) of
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


# `data` defines the actual catalog values; it imports the classes above back
# from this (still-initializing) module, so it must come after them.
from aicad.catalog.data import (  # noqa: E402
    BEARING_608,
    CLEARANCE,
    COUNTERBORE,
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
    """`bolt`'s clearance holes per fit (before the printing allowance):
    its own `clearances`, the catalog's for its name, or the catalog's for
    a bolt of the same `d`; None when there are none."""
    if bolt.clearances is not None:
        return bolt.clearances
    if bolt.name in CLEARANCE:
        return CLEARANCE[bolt.name]
    same = next((b for b in ITEMS if isinstance(b, Bolt) and b.d == bolt.d and b.name in CLEARANCE), None)
    return CLEARANCE[same.name] if same is not None else None


def counterbore(bolt: Bolt) -> tuple[Quantity, str] | None:
    """The counterbore diameter for a socket head and its source (DIN 974-1, M2.5 Machinery's Handbook): by the
    bolt's name, else a catalog socket bolt's of the same `d`; None for a flat head or a size with no table."""
    if bolt.head != "socket":
        return None
    if bolt.name in COUNTERBORE:
        return COUNTERBORE[bolt.name]
    same = next((b for b in ITEMS if isinstance(b, Bolt) and b.head == "socket" and b.d == bolt.d
                 and b.name in COUNTERBORE), None)
    return COUNTERBORE[same.name] if same is not None else None


def insert_hole(insert: Insert, allowance: Quantity = 0 * mm) -> tuple[Quantity, Quantity]:
    """The hole `(diameter, depth)` to print for `insert`. The catalog's
    `hole_d` is already the designed melt-in size (undersized on purpose, so
    the insert grips) — unlike `clearance()`, no printing allowance is added
    by default. `allowance` (a length) is added to the diameter only if the
    caller passes one explicitly; `depth` is always the insert's own."""
    allowance = require(allowance, "length", "insert_hole allowance")
    return insert.hole_d + allowance, insert.depth


def fit(item: "Bearing | Quantity", mode: str, profile: Profile | None = None) -> Quantity:
    """The bore for `item` at fit `mode` (`"press" | "close" | "clearance"`,
    `profile.fits`'s own keys): a bearing's OD, or a plain diameter (a
    shaft or wheel seat, `fit(24*mm, "press")`), plus `profile`'s allowance
    for `mode` (negative for a press fit: the bore is smaller). `profile`
    defaults to the active one, as for `clearance()`."""
    p = profile if profile is not None else active_profile()
    if mode not in p.fits:
        raise CatalogError(f"fit: unknown fit {value_text(mode)} (fits: {', '.join(p.fits)})")
    item = getattr(item, "spec", None) or item  # an aicad.parts part is its spec
    if isinstance(item, Bearing) or (hasattr(item, "od") and getattr(item, "bought_in", False)):
        d = item.od  # a ball bearing's, or a bought-in linear bearing's
    elif isinstance(item, Quantity):
        d = require(item, "length", "fit diameter")
    else:
        raise CatalogError(f"fit: expected a bearing like BEARING_608 or LM8UU, or a diameter like 24*mm, "
                           f"got {value_text(item)}")
    return d + p.fits[mode]


def import_name(item: object) -> str | None:
    """The name `item` is imported by (`from aicad import UNC6_32`), when it is a catalog item: its `name`
    unless that is no Python name (the bolt `6-32`)."""
    from aicad.catalog import data

    return next((k for k, v in vars(data).items() if v is item and k.isupper()), None)


def all_items() -> list[object]:
    """The catalog's items, then the bought-in parts' (`aicad.parts.data.ITEMS`, D1; `aicad.parts.drive_data.ITEMS`,
    G2b; `aicad.parts.screw_data.ITEMS`, `aicad.parts.frame_data.ITEMS` and `aicad.parts.tool_data.ITEMS`, R1;
    `aicad.cables.catalogue.ITEMS`, W1; `aicad.cables.clip_catalogue.ITEMS`, W2; `aicad.electrics.device_catalogue.ITEMS`, W3; `aicad.electrics.mains_catalogue.ITEMS`, W4), read when called: the catalog never imports `aicad.parts` while it loads."""
    from aicad.cables.catalogue import ITEMS as CABLES_AND_TERMINALS
    from aicad.cables.clip_catalogue import ITEMS as CLIPS_AND_TIES
    from aicad.parts.data import ITEMS as BOUGHT_IN
    from aicad.parts.drive_data import ITEMS as DRIVES
    from aicad.electrics.device_catalogue import ITEMS as ELECTRICS
    from aicad.parts.clinch_data import ITEMS as CLINCH
    from aicad.parts.fastener_data import ITEMS as FASTENERS
    from aicad.parts.plastic_screw_data import ITEMS as PLASTIC_SCREWS
    from aicad.parts.frame_data import ITEMS as FRAMES
    from aicad.parts.pin_data import ITEMS as PINS
    from aicad.parts.gearbox_data import ITEMS as GEARBOX  # hardware spec §5: circlips, seals, shims, plugs
    from aicad.electrics.mains_catalogue import ITEMS as MAINS
    from aicad.parts.screw_data import ITEMS as SCREWS
    from aicad.parts.tool_data import ITEMS as TOOLS

    return [*ITEMS, *BOUGHT_IN, *DRIVES, *SCREWS, *FRAMES, *TOOLS, *CABLES_AND_TERMINALS, *CLIPS_AND_TIES, *ELECTRICS, *MAINS, *FASTENERS,
            *PINS, *CLINCH, *PLASTIC_SCREWS, *GEARBOX]


def lookup(query: str) -> list[object]:
    """Items whose name, import name, kind or aliases match `query`,
    case-insensitively: either the whole query is a substring, or every
    whitespace-separated word in it is (so `"m3 heat"` finds `M3_HEATSET`,
    and `"m4 nut"` the M4 bolt, which carries its nut's dimensions). A
    leading `#` on a word is the US gauge mark: `"#6-32"` finds `6-32`, as
    `UNC6_32` does (and `UNC1_4_20` the camera screw `1/4-20`). A battery
    contact's query words also match its own `words` (its cell, maker and
    style), each whole: `"aa spring"` finds the AA spring contacts, not
    the AAA one, `"d contact"` the D contacts and `"c contact"` the C
    ones (a one-letter word, like a bare number, is whole for an item
    with its own words). A wood screw's own words are
    its gauge and head: `"#8 wood screw"` finds `WOOD_8` and `WOOD_8_PAN`,
    `"8 pan"` the pan head. A flat-head bolt (`M3_FLAT`) is found only when a query word names its head (`flat`,
    `countersunk`, `csk`, `10642`): `"m3"` stays the socket head. A shaft's own words are `d` for a D-shaft
    (`"d shaft"`), a panel part's its `also` (`"jack"`). A bought-in part (`aicad.parts`, D1) is found by its name or
    import name (a query word a substring of them), or by its kind and aliases as whole words (`"screw"` is a lead
    screw, not a screwdriver; `"lm8uu bearing"`, `"mgn12 rail"`, `"hex key 2.5"`), its kind also as the catalogue
    prints it (`"drag_chain"`, `"drag_chain r48"`); a query that is another kind's name alone (its `not_alone`: `"tie"`)
    does not find it by its name (`TIE_SLOT` is a clip: `"tie slot"` finds it)."""
    words = [w.lstrip("#") for w in query.strip().lower().split()]
    q = " ".join(words)
    results = []
    for item in all_items():
        if getattr(item, "head", None) == "flat" and not any(f in w for w in words for f in FLAT_WORDS):
            continue  # M6a: a flat head is found by naming its head; a bare size or "bolt" means the socket head
        # `M2_5` is also found as "m2.5"
        # D1: a bought-in part is found by its name or import name (a query word a substring of them, as ever), and
        # by its kind and aliases as whole words: "screw" finds the lead screws, not the screwdrivers; "bearing" the
        # LM, ball and housed bearings; "lm8uu bearing" and "mgn12 rail" name a size and a kind
        bought = getattr(item, "bought_in", False)
        if bought:
            named = " ".join((item.name, item.name.replace("_", "."), item.import_name or "")).lower()
            kind_words = " ".join((item.kind.replace("_", " "), *item.aliases)).lower()
            haystack = f"{named} {kind_words}"
        else:
            named = haystack = " ".join((item.kind, item.name, item.name.replace("_", "."), import_name(item) or "",
                                         *item.aliases)).lower()
            kind_words = ""
        # an item's own `words` (a contact's cell, "AA") match whole, so "aa" is not "aaa"; and an item with own words
        # takes a bare number whole too, a token of its haystack or one of its words ("#2" is not WOOD_12)
        own = {t for w in getattr(item, "words", ()) for t in w.lower().split()}
        tokens = set(re.split(r"[^a-z0-9.]+", haystack)) | own
        # a panel part takes bare numbers whole too, with or without words of its own ("8 pan" is not PANEL_M8)
        strict = bool(own) or item.kind == "panel_part"

        def short(w: str) -> bool:  # a bare number or one letter: never part of a longer word ("c" in "contact")
            return w.isdigit() or len(w) == 1

        def hit(w: str) -> bool:
            if strict and short(w):
                return w in tokens
            if bought and len(w) == 1:  # "d shaft" is the D-shaft, not ROD8 (a "d" in its name) as a "linear shaft"
                return w in tokens
            # quick fix 8: a kind as the catalogue prints it, "drag_chain", as well as spaced
            return w in named or w in own or (bought and (w == item.kind or w in set(re.split(r"[^a-z0-9.]+",
                                                                                             kind_words))))

        whole = q in named and not (strict and any(short(w) for w in words))  # "2 wood screw" in "wood_12 wood .."
        if bought and re.search(rf"(?<![a-z0-9]){re.escape(q)}(?![a-z0-9])", kind_words):
            whole = True  # an alias or kind phrase, whole words ("lead screw")
        if bought and q in getattr(item, "phrases", ()):
            whole = True  # R1 batch 8: a phrase matched only whole ("collet nut"; "nut" alone is a bolt's)
        if bought and q in getattr(item, "not_alone", ()):
            continue  # W2 fix: another kind's name alone ("tie") finds that kind, not a clip named for it (TIE_SLOT)
        needs = getattr(item, "needs", ())  # bought, or a thread-forming screw (hardware spec §5)
        if needs and not any(t in needs for w in words for t in re.split(r"[^a-z0-9]+", w)):
            continue  # hardware spec §2: pivot hardware is found by a word naming it ("m8 nyloc"); "m8" stays the bolt
        if whole or (words and all(hit(w) for w in words)):
            results.append(item)
    # W3 (a deviation from the plan, which asked for KIND_QUERIES' order): a narrow rule, not a general ranking. It
    # reorders only a one-word query that is an alias and one word of a multi-word kind; "controller" still lists the
    # boards before the speed controllers, and "key" the hex keys before the battery contacts (tests/test_w3_fix2_rows.py
    # pins these orders so a later change is seen).
    # A kind that is named by the query ranks first: "driver" lists the stepper drivers (a kind of two words, one
    # of them the query) before the screwdrivers, whose alias it also is; then (W3 fix 5, fix 2's re-review n5) an
    # item whose own phrase is the whole query: "inductive sensor" lists the inductive rows before the kind's levers;
    # the order is otherwise the catalogue's
    return sorted(results, key=lambda i: (0 if getattr(i, "bought_in", False) and len(q.split()) == 1 and q in
                                          i.aliases and q in i.kind.split("_") and len(i.kind.split("_")) > 1 else 1,
                                          0 if getattr(i, "bought_in", False) and q in getattr(i, "phrases", ())
                                          else 1))


__all__ = [
    "D_SHAFT_6", "JACK_712A", "M3_FLAT", "M4_FLAT", "M5_FLAT", "M6_FLAT", "PANEL_M8", "PANEL_M12", "SHAFT_1_4",
    "BEARING_608", "KEYSTONE_204", "KEYSTONE_209", "KEYSTONE_228", "KEYSTONE_238", "KEYSTONE_290", "KEYSTONE_291",
    "KEYSTONE_5240", "KEYSTONE_5241", "KEYSTONE_5250", "KEYSTONE_5251", "M2", "M2_5", "M2_5_HEATSET", "M2_HEATSET",
    "M3", "M3_HEATSET", "M4", "M4_HEATSET", "M5", "M6", "M8", "M10", "M12", "UNC1_4_20", "UNC3_8_16", "UNC6_32", "USB_C", "WOOD_6", "WOOD_6_PAN", "WOOD_8",
    "WOOD_8_PAN", "WOOD_10", "WOOD_10_PAN", "WOOD_12", "WOOD_12_PAN", "Bearing", "Bolt", "CatalogError", "Connector",
    "Contact", "Insert", "PanelPart", "Shaft", "WoodScrew", "all_items", "clearance", "clearance_table", "counterbore", "fit", "import_name", "insert_hole", "lookup",
]
