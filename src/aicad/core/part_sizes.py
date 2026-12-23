"""One part in several sizes: a part class and a table of its params, built and checked together.

    class Casing(Part):
        bore: Length = 80*mm
        bolts: Count = 8
        VARIANTS = {"DN80": {}, "DN125": {"bore": 125*mm, "bolts": 12}}

`variant(Casing, "DN125")` is that part; `build_variants(Casing)` builds every one, so a change to the class says at once
which of its sizes it breaks."""
from aicad.core.graph import ModelError, bad_feature_args
from aicad.core.part import Part
from aicad.core.units import value_text


def table(cls: type[Part]) -> dict[str, dict]:
    """`cls`'s variants, by name."""
    rows = vars(cls).get("VARIANTS") or {}
    if not rows or not all(isinstance(k, str) and isinstance(v, dict) for k, v in rows.items()):
        raise bad_feature_args(f"{cls.__name__}.VARIANTS is a table {{name: {{param: value}}}}, got {value_text(rows)}",
                               cls._source)
    return rows


def variant(cls: type[Part], name: str, **params) -> Part:
    """`cls` in the size `name`, `params` over its own."""
    rows = table(cls)
    if name not in rows:
        raise ModelError(f"{cls.__name__} has no variant {value_text(name)} (variants: {', '.join(rows)})", code="unknown-variant",
                         source=cls._source)
    return cls(**{**rows[name], **params})
