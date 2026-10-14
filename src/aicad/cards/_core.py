"""The card machinery: sourced values, specs, roles, rules, conventions and the registry (M2e spec section 1 and 3).

A card is one standard or convention family, a module in `aicad.cards`. It defines spec constructors (functions that
return a frozen `Spec`), registers a `Card` describing itself, and gives its rules as `Rule`s over a `Measure`.

Pure Python: never imports OCP or `aicad.kernel`. A rule reaches geometry only through the `Measure` protocol, which
the kernel side implements."""
import difflib
import importlib
import importlib.util
import math
import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field, fields
from typing import ClassVar, Protocol

from aicad.core.sketch import Sketch
from aicad.core.units import Quantity
from aicad.errors import AicadError
from aicad.profile import active_profile

SOURCE_KINDS = ("standard", "maker", "public", "typical")
ROLE_KINDS = ("face", "pattern", "feature", "part")
# the card modules, each imported by `card_index()` when it exists
CARD_MODULES = ("vesa", "nema_wd6", "iso_1222", "arca", "cells", "wood_screws", "timber", "nema_motor", "gridfinity")
_EPS = 1e-9  # a value exactly on a limit passes, whatever float rounding did to it


class CardError(AicadError):
    """A malformed card (`bad-card`), a card that does not exist (`unknown-card`), a size a spec constructor has
    none of (`unknown-spec`: `vesa.MIS_D(90)`, naming the sizes it has), or a value a rule cannot measure
    (`not-measurable`)."""

    code = "bad-card"


@dataclass(frozen=True)
class Source:
    """Where a card value, rule or convention comes from. `title` names the publication, `where` the section,
    table or figure, `kind` is one of `SOURCE_KINDS`: `standard`, `maker` (a manufacturer's published drawing or
    datasheet), `public` (a public summary, only where no standard or maker source is open) or `typical`
    (common practice, `note` names the sources it is drawn from). `str()` reads `<title>, <where>`."""

    title: str
    where: str
    kind: str
    url: str | None = None
    note: str | None = None

    def __post_init__(self):
        if self.kind not in SOURCE_KINDS:
            raise CardError(f"source kind {self.kind!r} of {self.title!r} is not one of {', '.join(SOURCE_KINDS)}",
                            code="bad-card")

    def __str__(self) -> str:
        return f"{self.title}, {self.where}"


@dataclass(frozen=True)
class Sourced(Quantity):
    """A quantity with the source it was taken from: equal to, and computing as, its plain quantity."""

    source: Source = field(default=None, compare=False, kw_only=True)
    tolerance: tuple[Quantity, Quantity] | None = field(default=None, compare=False, kw_only=True)
    typical: bool = field(default=False, compare=False, kw_only=True)

    def __post_init__(self):
        if not isinstance(self.source, Source):  # probe FINDINGS quick fix 9: the working form, not just the rule
            title = self.source if isinstance(self.source, str) and self.source else "its datasheet"
            raise CardError(f"{self} has no Source: give one, sourced({self.value:g}*{self.to_plain()['unit']}, "
                            f"Source(\"{title}\", \"its table or page\", \"typical\")), its kind standard, maker, "
                            f"public or typical: every card value names where it comes from", code="bad-card")

    def __eq__(self, other):
        # the generated __eq__ also demands the same class; a Sourced equals the plain quantity it carries
        if not isinstance(other, Quantity):
            return NotImplemented
        return self.value == other.value and self.dim == other.dim

    __hash__ = Quantity.__hash__


def sourced(q: Quantity, source: Source, tolerance: tuple[Quantity, Quantity] | None = None,
            typical: bool = False) -> Sourced:
    """`q` as a `Sourced` value: `sourced(100 * mm, FDMI)`. A value on a `typical` source is typical whatever
    `typical` says (an author's own screw or contact, `aicad card`'s "typical")."""
    typical = typical or getattr(source, "kind", None) == "typical"
    return Sourced(q.value, q.dim, source=source, tolerance=tolerance, typical=typical)


def plain(q: Quantity) -> Quantity:
    """`q` as the plain quantity geometry takes: a `Sourced`'s value and dimension, its source dropped (a sketch or
    a hole keeps no source)."""
    return Quantity(q.value, q.dim)


# --- helpers the card modules share (M2e final review): text, sizes, the project's allowance, sketches ------------


def range_text(lo: Quantity, hi: Quantity) -> str:
    """`2 to 3mm`: a band, its unit once (a rule's text, from the `Sourced` values it rests on)."""
    return f"{lo.value:g} to {hi}"


def by_text(w: Quantity, h: Quantity) -> str:
    """`117 x 117mm`: a size, its unit once."""
    return f"{w.value:g} x {h}"


def as_length(x: float) -> Quantity:
    """A length in mm as a `Quantity`, to 1e-6mm (never `-0mm`): a measured value for an `Outcome`."""
    return Quantity(round(x, 6) + 0.0, "length")


def whole(n) -> int | None:
    """A size as a spec constructor takes it: an int, or a float with an integral value (`100.0`, as 100); anything
    else (`100.5`, `"100"`, `100 * mm`, `True`) None, for the constructor to refuse as `unknown-spec`."""
    if isinstance(n, bool):
        return None
    if isinstance(n, int):
        return n
    if isinstance(n, float) and n.is_integer():
        return int(n)
    return None


def whole_count(n) -> int | None:
    """A count as a spec constructor takes it: `whole(n)` of at least 1, else None."""
    n = whole(n)
    return n if n is not None and n >= 1 else None


def project_allowance() -> Quantity:
    """The build's own clearance allowance (`[fits] clearance`), as `clearance()` adds it: the build's profile while
    rules run, `Profile()` outside a build."""
    return active_profile().fits["clearance"]


def rounded_rect(w: Quantity, h: Quantity, r: Quantity) -> Sketch:
    """A `w` x `h` rectangle about the origin (`w` along u), its corners rounded `r`, each made a plain length (a
    sketch keeps no source)."""
    u, v, r = plain(w) / 2, plain(h) / 2, plain(r)
    return (Sketch.path(start=(-u, -v)).line_to((u, -v)).fillet(r).line_to((u, v)).fillet(r)
            .line_to((-u, v)).fillet(r).close(fillet=r))


def countersink_mouth(head_d: Quantity, allowance: Quantity) -> Sketch:
    """A countersink's mouth on its face: a circle the head's `head_d` plus `allowance` across."""
    return Sketch.circle((plain(head_d) + allowance) / 2)


def countersink_depth(head_d: Quantity, allowance: Quantity, d: Quantity, taper: Quantity) -> Quantity:
    """How deep a countersink cut with `taper` (half the cone's angle) goes from a mouth `head_d` plus `allowance`
    across: until it narrows to the screw's diameter `d`, inside the hole, so the cone meets the hole's wall."""
    across = plain(head_d) + allowance - plain(d)
    return across / 2 / math.tan(math.radians(taper.value))


@dataclass(frozen=True)
class Role:
    """A feature or face a spec constrains. `kind` is one of `ROLE_KINDS`, or several joined by " or " (M2e Task 8:
    `"face or part"`, a role that takes either, as a battery contact's seat or the modelled contact); an `optional`
    role may stay unbound."""

    name: str
    kind: str
    doc: str
    optional: bool = False

    def __post_init__(self):
        if not self.kinds or any(k not in ROLE_KINDS for k in self.kinds):
            raise CardError(f"role {self.name!r} has kind {self.kind!r}, not one of {', '.join(ROLE_KINDS)} (or "
                            "several joined by \" or \")", code="bad-card")

    @property
    def kinds(self) -> tuple[str, ...]:
        """The kinds the role takes: `("face", "part")` for `"face or part"`."""
        return tuple(self.kind.split(" or ")) if isinstance(self.kind, str) else ()


@dataclass(frozen=True)
class Outcome:
    """What a rule found: whether it holds, the value measured and what was expected (text, e.g. `<= 115mm`)."""

    ok: bool
    measured: object
    expected: object


@dataclass(frozen=True)
class Rule:
    """A measurable predicate over a spec's bound roles: `fn(m: Measure, spec) -> Outcome`. `needs` names the
    roles it reads; the rule is skipped when one of them is unbound."""

    id: str
    text: str
    source: Source
    needs: tuple[str, ...]
    fn: Callable[["Measure", "Spec"], Outcome]


def rule(id: str, text: str, *, source: Source, needs: tuple[str, ...]):
    """Declare a rule: decorates `fn(m, spec) -> Outcome`, and the name becomes the `Rule`."""

    def wrap(fn):
        return Rule(id, text, source, tuple(needs), fn)

    return wrap


@dataclass(frozen=True)
class Convention:
    """A short Check item the agent must answer, for what aicad cannot measure (yet)."""

    id: str
    text: str
    source: Source


@dataclass(frozen=True)
class Spec:
    """The base of every spec: a frozen dataclass whose `Sourced` fields are its values. A subclass sets the class
    attributes `card`, `roles`, `rules` and `conventions`. `label` names the instance (`MIS-D 100`)."""

    card: ClassVar[str]
    roles: ClassVar[tuple[Role, ...]] = ()
    rules: ClassVar[tuple[Rule, ...]] = ()
    conventions: ClassVar[tuple[Convention, ...]] = ()

    label: str

    def values(self) -> dict[str, Sourced]:
        """The instance's `Sourced` fields by name."""
        return {f.name: getattr(self, f.name) for f in fields(self) if isinstance(getattr(self, f.name), Sourced)}

    def __str__(self) -> str:
        return f"{self.card} {self.label}"


@dataclass(frozen=True)
class Card:
    """What a card module says about itself, for `aicad card` and discovery. `specs` names the module's spec
    constructors; `module` is the dotted module that defines them."""

    name: str
    title: str
    summary: str
    keywords: tuple[str, ...]
    specs: tuple[str, ...]
    module: str


CARDS: dict[str, Card] = {}
# each card module of `CARD_MODULES` that does not import: its name and why (`<type>: <message>`), so the others still
# serve (`card_index()` skips it, the index lists it as broken, `get_card()` of it is `bad-card`)
BROKEN: dict[str, str] = {}


def register_card(card: Card) -> Card:
    if card.name in CARDS:
        raise CardError(f"card {card.name!r} is registered twice", code="bad-card")
    CARDS[card.name] = card
    return card


def loaded_modules() -> Iterator[tuple[str, object]]:
    """Each module of `CARD_MODULES` that exists and imports: `(name, module)`. One that raises on import (a
    `SyntaxError`, an `ImportError`, a `bad-card` value) is recorded in `BROKEN` once and skipped, never retried (a
    second import would only meet its own card registered twice)."""
    for name in CARD_MODULES:
        if name in BROKEN:
            continue
        try:
            if importlib.util.find_spec(f"aicad.cards.{name}") is None:
                continue
            module = importlib.import_module(f"aicad.cards.{name}")
        except Exception as err:  # builtin-ok: one broken card module must not take the others down
            BROKEN[name] = f"{type(err).__name__}: {err}"
            continue
        yield name, module


def card_index() -> list[Card]:
    """Every card, sorted by name: imports each module of `CARD_MODULES` that exists, skipping one that does not
    import (`BROKEN`, listed by `broken_modules()`)."""
    for _ in loaded_modules():
        pass
    return sorted(CARDS.values(), key=lambda c: c.name)


def broken_modules() -> dict[str, str]:
    """The card modules of `CARD_MODULES` that do not import, each with why, in `CARD_MODULES` order (after
    `card_index()` has tried them)."""
    card_index()
    return {name: BROKEN[name] for name in CARD_MODULES if name in BROKEN}


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def find_cards(query: str) -> list[Card]:
    """The cards whose name, title or a keyword contains `query` (case-insensitive). A query under 3 characters
    matches whole words only (`6` is a word of "WD 6", not of "2x6" or "M6"), as the `card-available` hint does."""
    q = query.strip().lower()
    if len(q) < 3:
        wanted = _words(q)
        return [c for c in card_index() if wanted and set(wanted) <= {w for t in (c.name, c.title, *c.keywords)
                                                                      for w in _words(t)}]
    return [c for c in card_index()
            if q in c.name.lower() or q in c.title.lower() or any(q in k.lower() for k in c.keywords)]


def _did_you_mean(name: str) -> str:
    """Close matches over card names and keywords alike (`vsea` is a typo of the VESA card's keyword), each
    keyword shown with the card that has it: `; did you mean vesa (toycard)?`."""
    owner = {k.lower(): c.name for c in CARDS.values() for k in c.keywords}
    owner.update({c.name.lower(): c.name for c in CARDS.values()})  # a name wins over a keyword
    close = difflib.get_close_matches(name.lower(), list(owner), n=3, cutoff=0.6)
    if not close:
        return ""
    shown = dict.fromkeys(w if w == owner[w] else f"{w} ({owner[w]})" for w in close)
    return f"; did you mean {', '.join(shown)}?"


def get_card(name: str) -> Card:
    """The card `name`; else the one card whose name (in any case) or keyword it is (`stepper`, `NEMA17`: probe
    FINDINGS quick fix 8). A keyword of several cards (`nema`) is `unknown-card` listing them with their titles; a
    name of none, `unknown-card` naming the close matches."""
    card_index()
    if name in CARDS:
        return CARDS[name]
    if name in BROKEN:
        raise CardError(f"card module aicad.cards.{name} does not load: {BROKEN[name]}", code="bad-card")
    key = " ".join(name.lower().split())
    owners = [c for c in sorted(CARDS.values(), key=lambda c: c.name)
              if key == c.name.lower() or key in {" ".join(k.lower().split()) for k in c.keywords}]
    if len(owners) == 1:
        return owners[0]
    if owners:
        listed = " or ".join(f"aicad card {c.name} ({c.title})" for c in owners)
        raise CardError(f"no card named '{name}': {name} is a keyword of {len(owners)} cards: {listed}",
                        code="unknown-card")
    known = f" The cards are: {', '.join(sorted(CARDS))}." if CARDS else ""
    raise CardError(f"no card named {name!r}{_did_you_mean(name)}.{known}", code="unknown-card")


# --- the comparisons: each returns an Outcome whose `expected` is the limit's text ---------------------------------


def _same_dim(op: str, *quantities: Quantity) -> None:
    """Refuse to compare quantities of different dimensions, as `Quantity` comparisons do."""
    first = quantities[0]
    for other in quantities[1:]:
        first._same(other, op)


def at_most(measured: Quantity, limit: Quantity) -> Outcome:
    _same_dim("compare", measured, limit)
    return Outcome(measured.value <= limit.value + _EPS, measured, f"<= {limit}")


def at_least(measured: Quantity, limit: Quantity) -> Outcome:
    _same_dim("compare", measured, limit)
    return Outcome(measured.value >= limit.value - _EPS, measured, f">= {limit}")


def within(measured: Quantity, lo: Quantity, hi: Quantity) -> Outcome:
    _same_dim("compare", measured, lo, hi)
    return Outcome(lo.value - _EPS <= measured.value <= hi.value + _EPS, measured, f"{lo} to {hi}")


def equal(measured: Quantity, expected: Quantity, tol: Quantity) -> Outcome:
    _same_dim("compare", measured, expected, tol)
    return Outcome(abs(measured.value - expected.value) <= tol.value + _EPS, measured, f"{expected} +/- {tol}")


class Measure(Protocol):
    """What a rule measures with. Every method takes a role name and returns world-space values, as placed. It
    raises `CardError("not-measurable")` with a plain message when a value cannot be measured."""

    def extent(self, role: str, seen_from: str | None = None) -> tuple[Quantity, Quantity]:
        """A planar face set's two in-plane extents, larger first. With `seen_from`, a planar face role: `role`'s
        faces of any kind (a feature role: the faces it contributes, an opening's walls) seen square to that face,
        the extents of their projection onto its plane."""

    def extent_axes(self, role: str, seen_from: str | None = None) -> tuple[tuple[float, float, float],
                                                                              tuple[float, float, float]]:
        """The directions of `extent`'s two sides: `(long_dir, short_dir)`, unit vectors in world coordinates
        along the larger and the smaller extent of the same rectangle, each up to its sign. A face's own axes, as
        placed and turned: take a part's long axis from here, never by probing. `seen_from` as for `extent`."""

    def silhouette(self, role: str) -> tuple[Quantity, Quantity]:
        """The two extents, larger first, of the whole body of the part a planar face role belongs to, seen square
        to that face: a plate's outline seen from its front, however its front edge is bevelled."""

    def countersinks(self, role: str) -> list[dict | None]:
        """For each hole of a pattern, in `points` order: the cone its wall opens into, coaxial with it and meeting
        it, as `{"angle", "diameter", "mouth"}` (its included angle, its widest diameter and the centre of that
        widest circle, a point), or None where no cone meets the wall (a plain hole or a flat counterbore)."""

    def span(self, role: str, axis: tuple[float, float, float]) -> tuple[Quantity, Quantity]:
        """The least and the greatest position along the world direction `axis` (made a unit vector) of a role's
        faces, a feature role's contribution, or a part role's placed body, however it is turned: tight bounds,
        exact for planes, cylinders and cones, perhaps slightly loose on a freeform surface. A plane's
        position on the same line is `dot(point on it, axis)`, so `span(screw, n)[1] - dot(face centre, n)` is how
        far a screw reaches past a face with normal `n`. A hole-pattern role (a `Holes`, one hole of it, or a port of
        either) spans its holes' faces (M2e Task 9)."""

    def body_span(self, role: str, axis: tuple[float, float, float]) -> tuple[Quantity, Quantity]:
        """As `span`, of the whole body of the part a face role belongs to (or of a part role's body), as placed
        (M2e Task 10): a Gridfinity bin's height is its two ends apart along its footprint's normal."""

    def in_body(self, role: str, point: tuple[Quantity, Quantity, Quantity]) -> bool:
        """Whether the world `point` lies in the solid body of the part a face role belongs to (or of a part role),
        its surface included (M2e Task 10): for probing a section no face is bound to, a bin's feet or a baseplate's
        sockets, at points where material must be or must not be."""

    def axis(self, role: str) -> tuple[float, float, float]:
        """The direction, a world unit vector up to its sign, of the axis of a role's round faces (its cylinders,
        all parallel: a bore's wall, a curved floor) or of a hole pattern's holes (M2e Task 8 fix 1)."""

    def flat_axes(self, role: str) -> tuple[tuple[float, float, float], ...]:
        """A part role's body's own axes from its flat faces (M2e Task 9), world unit vectors each up to its sign:
        `n1` the normal of its largest set of parallel flat faces (their areas summed), `n2` the next set's made square
        to it, and `n1 x n2`. A board's or panel's `n1` is its thickness; its width and length lie along the other two
        (which way round depends on their faces' areas). `span` along each gives its three sizes, however it is turned
        or its ends are cut. A body with one set of flat faces (a disc) gives `(n1,)` alone. An oblique second set of
        faces (a steeply tapered leg's sloping edges) skews `n2`, and so the width read along it."""

    def bbox(self, role: str) -> dict:
        """`{"min", "max", "size"}`, each a tuple of three `Quantity`."""

    def area(self, role: str) -> Quantity: ...

    def normal(self, role: str) -> tuple[float, float, float]: ...

    def center(self, role: str) -> tuple[Quantity, Quantity, Quantity]:
        """The area centroid of the face set as cut: holes and other cut-outs shift it off the outline's middle."""

    def diameter(self, role: str) -> Quantity:
        """A face set's diameter, or a hole pattern's: its holes' walls, all of one diameter."""

    def round_wall(self, role: str) -> tuple[Quantity, tuple[Quantity, Quantity, Quantity]]:
        """The diameter of a role's round wall (its cylinders, a hole pattern's holes' walls) and a point on its
        axis (D1): a teardrop's arc, a round hole's wall. Cylinders of different radii, or on different axis lines
        (a slot's two arcs), are `not-measurable`."""

    def process(self, role: str) -> str:
        """The effective process (`"fdm"`, `"none"`, ...) of the part a role belongs to: a part role itself, a face's
        or a feature's part (D1)."""

    def points(self, role: str) -> list[tuple[Quantity, Quantity, Quantity]]:
        """A pattern's hole centres on the face they pierce."""

    def distance(self, a: str, b: str) -> Quantity: ...

    def angle(self, a: str, b: str) -> Quantity: ...

    def inside(self, face_role: str, point: tuple[Quantity, Quantity, Quantity]) -> bool:
        """Whether `point` lies on the face set as cut. A hole's centre is in the hole, so it is never on the face
        the hole pierces: for "the pattern lies within the pad", compare the points against the pad's `extent` or
        outline, not `inside` on the hole centres."""

    def kind(self, role: str) -> str:
        """What a role was bound to, one of `ROLE_KINDS`: `"face"` (a face or a face port), `"pattern"` (a `Holes`
        feature, one hole of it, or a hole-pattern port), `"feature"` or `"part"`; for a role that takes several kinds
        (`"face or part"`), which it got."""

    def bound(self, role: str) -> bool:
        """Whether an optional role was bound."""

    def path(self, role: str) -> str: ...
