"""The checks a spec-made `Holes` brings (M6a spec §4), and the screw stack's numbers (`screw_fits`, Task 6).
Pure Python: never imports OCP or `aicad.kernel`."""


def auto_checks(part) -> list:
    """A `HoleCheck` per `CheckSpec` of each spec-made `Holes` among `part`'s own features, in timeline order,
    each sourced at its feature's line: what `kernel.measure` appends to the part's own `checks()`."""
    from aicad.checks import HoleCheck
    from aicad.core.features import Holes

    return [HoleCheck(holes=f, kind=c.kind, source=f._source) for f in part.features
            if isinstance(f, Holes) and f.spec is not None for c in f.spec.checks]
