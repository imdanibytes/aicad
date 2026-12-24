"""Plies wound on a liner (the COPV, 2026-10-28): `composite.wound(self.helical, onto=self.liner)` in an Assembly's
build() records that the plies were wound and cured on the part, never fitted to it: a build order takes them off
with it, as one (`aicad.kits.joins`, the glue-ups of `aicad.kernel.build_order`). Pure Python: never imports
OCP or aicad.kernel."""
from aicad.core.part import Assembly, Part
from aicad.errors import caller_source
from aicad.kits import Join, KitJoint, check_call


def wound(plies: Part, *, onto: Part, reason: str | None = None) -> KitJoint:
    """`plies` wound and cured on `onto` (a liner, or the plies under them). Assigned (`self.hw = composite.wound(
    self.helical, onto=self.liner)`), it makes no node: it records the pair."""
    source = caller_source()
    check_call("composite.wound", plies, onto, reason, source)
    return KitJoint("composite.wound", reason, {}, source, {"plies": plies.name, "onto": onto.name})


def joints_of(assembly: Assembly) -> list:
    """`(plies, onto)` of each `composite.wound` call `assembly` recorded, in order."""
    return [(getattr(assembly, c.args["plies"]), getattr(assembly, c.args["onto"]))
            for c in assembly.__dict__.get("_kit_calls", ()) if c.call == "composite.wound"]


def joins(assembly: Assembly) -> list:
    """Each part's plies and what they are wound on (`Kit(joins=...)`)."""
    return [Join(plies, onto, for_good=True, bench="wound and cured as one") for plies, onto in joints_of(assembly)]
