"""A toy card module for the card tests (M2e Task 4), shaped as a real card module: `register_card`, `Source`
constants, two specs (one with roles, a rule, conventions and helpers), a return-annotated spec constructor for each,
`EXAMPLES` (interleaved, so each must sort under its own constructor) and `WEAK_KEYWORDS`.

Loaded as `aicad.cards.toy` by the `toy` fixture (`tests/cards/conftest.py`), never imported by its own name."""
from dataclasses import dataclass
from typing import ClassVar

from aicad.cards import Card, Convention, Role, Source, Sourced, Spec, at_most, register_card, rule, sourced
from aicad.core.units import Quantity, mm

TOY_PAD = Source("Toy standard", "table 1, the pad", "standard")
TOY_PATTERN = Source("Toy standard", "figure 2, the pattern", "standard")
TOY_MAKER = Source("Toyco plate drawing", "sheet 1", "maker", url="https://example.com/toy.pdf")

register_card(Card(
    name="toy",
    title="Toy plates",
    summary="A toy standard for aicad's tests: a square hole pattern on a pad.",
    keywords=("TOY", "TOY 100", "TP", "plate"),
    specs=("Plate", "Rail"),
    module="aicad.cards.toy",
))

WEAK_KEYWORDS = ("plate",)  # a generic word: it only counts next to a strong keyword


@rule("pad-size", "the pad is at most its limit wide", source=TOY_PAD, needs=("pad",))
def pad_size(m, spec):
    return at_most(m.extent("pad")[0], spec.pad_max)


@dataclass(frozen=True)
class PlateSpec(Spec):
    card: ClassVar[str] = "toy"
    roles: ClassVar[tuple[Role, ...]] = (
        Role("pad", "face", "the face the pattern sits on"),
        Role("holes", "pattern", "the four mounting holes"),
        Role("body", "part", "the part as a whole", optional=True),
    )
    rules: ClassVar[tuple] = (pad_size,)
    conventions: ClassVar[tuple[Convention, ...]] = (
        Convention("stops", "a stop at each end of the pad", TOY_MAKER),
        Convention("face-down", "the pad prints face down", TOY_MAKER),
    )

    pitch: Sourced = sourced(100 * mm, TOY_PATTERN)
    pad_max: Sourced = sourced(115 * mm, TOY_PAD)
    size: int = 100
    screw: ClassVar[str] = "M4"  # a class attribute: listed with its type

    def corners(self, inset: float = 0.0) -> list[tuple[Quantity, Quantity]]:
        """The four holes' centres about the pad's middle, for `Holes(at=)`. Counter-clockwise from (-u, -v), each
        `inset` mm in from the pitch's corner."""
        h = self.pitch.value / 2 - inset
        return [(x * mm, y * mm) for x, y in ((-h, -h), (h, -h), (h, h), (-h, h))]

    @property
    def count(self) -> int:
        """How many holes the pattern has."""
        return 4

    @property
    def half_pitch(self) -> Sourced:
        """Half the pitch, a Sourced value of its own."""
        return sourced(self.pitch / 2, TOY_PATTERN)

    @property
    def limit(self) -> Sourced:
        """The pad's limit, `pad_max` by another name."""
        return self.pad_max

    def _hidden(self) -> None:
        """Private: not a helper."""


def Plate(size: int = 100) -> PlateSpec:
    """The TOY plate of `size` (75 or 100): its pattern pitch and pad limit."""
    return PlateSpec(f"T {size}", pitch=sourced(size * mm, TOY_PATTERN),
                     pad_max=sourced((size + 15) * mm, TOY_PAD), size=size)


@dataclass(frozen=True)
class RailSpec(Spec):
    card: ClassVar[str] = "toy"
    roles: ClassVar[tuple[Role, ...]] = (Role("rail", "part", "the rail the plates hang on"),)
    conventions: ClassVar[tuple[Convention, ...]] = (
        Convention("deburr", "the rail's cut ends are deburred", TOY_MAKER),
    )

    length: Sourced = sourced(200 * mm, TOY_MAKER)

    def cut_length(self, kerf: float = 0.0) -> Quantity:
        """The length to cut, `kerf` mm over the rail's."""
        return self.length + kerf * mm


def Rail(length: int = 200) -> RailSpec:
    """The TOY rail of `length`."""
    return RailSpec(f"R {length}", length=sourced(length * mm, TOY_MAKER))


EXAMPLES = (Plate(100), Rail(200), Plate(75))
