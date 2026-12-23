"""Parameters that are a choice, not a size: how many bolts, whether there is a drain, which of the styles.

    class Casing(Part):
        bore: Length = 80*mm
        bolts: Count = 8
        drain: Flag = True
        feet: Choice("none", "pair", "four") = "pair"

They are params like any other: a constructor keyword, an override (`-o bolts=12`, `-o drain=no`), part of the cache
key. So a family of one part is one class and a table of params (`aicad.core.part_sizes`), not a subclass for each."""
from dataclasses import dataclass

from aicad.core.graph import bad_feature_args
from aicad.errors import caller_source


@dataclass(frozen=True)
class OptionKind:
    """An annotation marker for a param that takes certain plain values: `name` as a declaration writes it."""

    name: str
    what: str  # what it takes, for a refusal
    values: tuple = ()  # the values it takes; none for a count

    def accepts(self, value: object) -> bool:
        if not self.values:
            return isinstance(value, int) and not isinstance(value, bool) and value >= 0
        return any(value is v or (type(value) is type(v) and value == v) for v in self.values)

    def read(self, text: object) -> object:
        """The value an override's text says; None when it says none of them."""
        if self.accepts(text):
            return text
        said = str(text).strip()
        if not self.values:
            return int(said) if said.isdecimal() else None
        if self is Flag:
            said = {"yes": "true", "no": "false"}.get(said.lower(), said.lower())
        return next((v for v in self.values if str(v).lower() == said.lower()), None)


Count = OptionKind("Count", "a whole number, 0 or more")
Flag = OptionKind("Flag", "True or False", (True, False))


def Choice(*values: str) -> OptionKind:  # noqa: N802 - an annotation, read as a type
    """One of `values`, as text."""
    if len(set(values)) < 2 or not all(isinstance(v, str) for v in values):
        raise bad_feature_args(f"Choice takes two different texts or more, got {values}", caller_source())
    listed = ", ".join(map(repr, values))
    return OptionKind(f"Choice({listed})", f"one of {listed}", values)
