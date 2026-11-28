"""The rules a grown body's process lays on it (grown bodies spec §5a): `grow_rules_of(part, profile)`.

Until each process declares its own (`Process.grow`, plan T4), one reading serves: a process whose settings section
gives a casting's figures (`min_wall`, `fillet`, `draft`) grows with members no thinner than its wall, inside and
outside corners at its fillet, a taper of its draft and a closed opening costing a core; the allowables are the part's
material's strength (its yield, in tension and in compression alike) and its modulus. Any other process is refused,
naming it. Pure Python: never imports OCP."""
from aicad.core.graph import ModelError
from aicad.core.grow_types import GrowRules

FIGURES = ("min_wall", "fillet", "draft")  # what a settings section must give to be read here


def grow_rules_of(part, profile) -> GrowRules:
    """`part`'s `GrowRules` under `profile` (see the module): `grow-process` for a process with no rules,
    `grow-material` for a material with no strength."""
    from aicad.process import mechanical_of, process_of
    from aicad.settings import sections

    kind = process_of(part, profile).value
    settings = profile.settings(kind) if isinstance(kind, str) and kind in sections() else None
    if settings is None or not all(hasattr(settings, f) for f in FIGURES):
        raise ModelError(f"a grown body needs its process's shape rules, and process {kind!r} gives none yet: grow it "
                         "as a casting (process = \"cast\")", path=part.path, code="grow-process",
                         source=getattr(part, "_source", None))
    name, data = mechanical_of(part, profile)
    strength = getattr(data, "yield_", None)
    modulus = getattr(data, "e", None)
    if strength is None or modulus is None:
        raise ModelError(f"a grown body is sized by its material's strength and stiffness, and aicad has none for "
                         f"{name!r}: give the part a metal with a yield strength and a modulus", path=part.path,
                         code="grow-material", source=getattr(part, "_source", None))
    wall, fillet, draft = (float(getattr(settings, f).value) for f in FIGURES)
    return GrowRules(min_member=wall, min_gap=wall, inside_r=fillet, outside_r=fillet, taper_deg=draft,
                     hollows="cost", tension=float(strength.value), compression=float(strength.value),
                     modulus=float(modulus.value))
