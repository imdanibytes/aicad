"""Every size of a part (`core/part_sizes.py`) built and checked together."""
from aicad._build import BuildResult, build
from aicad.core.part import Part
from aicad.core.part_sizes import table, variant


def build_variants(cls: type[Part], profile=None, *, cache=None, only=None) -> dict[str, BuildResult]:
    """Each variant (`only` those named) built and checked, one that fails like any other."""
    return {name: build(variant(cls, name), profile, cache=cache) for name in table(cls) if only is None or name in only}
