"""`belt_ok(belt, slide=None, *, slack=None)` (G2b spec §2): one check per Gates rule a belt drive keeps, each
named, sourced and measured on the solved belt (`aicad.kits.mech.kernel.belt_measured`). Geometric rules carry the verdicts:
an error where a rule protects function (two teeth in mesh, a clamp off its span, a span not parallel to its
slide, a closed loop no stock length fits), a warning (an allowable code, `allow(code, reason=...)`) where it protects
life and quiet running (teeth 3 to 5, a small idler, a narrow face, a tensioner), info for the tension targets.

    yield from mech.belt_ok(self.y_belt, slide=y_slide)

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass

from aicad.checks import Declaration, Measured, check_part, short_name
from aicad.core.graph import ModelError
from aicad.core.units import require, value_text
from aicad.errors import caller_source
from aicad.checks import declares
from aicad.structure import loading
from aicad.structure.holds import Holds

RULES = ("teeth", "wrap", "smallest", "idlers", "faces", "clamps", "spans", "length", "tensioner", "tension", "frame")


@dataclass(frozen=True, eq=False)
class BeltRule(Declaration):
    """One of `mech.belt_ok`'s rules (G2b spec §2; `RULES`) for `belt`, a direct child
    `mech.Belt`, against `slide` (or None), `slack` the installation slack (or None: the default); measured by
    `aicad.kits.mech.kernel.belt_measured`."""

    measured_by = Measured("aicad.kits.mech.kernel.belt_measured:run_belt_rule")
    scope = "assembly"

    belt: object = None
    rule: str = ""
    slide: object = None
    slack: object = None

    def default_name(self) -> str:
        return f"belt_ok({short_name(self.belt)}): {self.rule}"

    def warn_flags(self) -> frozenset:
        """What its warning flags: its belt, so `allow("belt-idler", on=self.belt, ...)` covers that belt's rule
        only, not a second belt's (#58.3)."""
        return frozenset({self.belt})

    def depends_on(self, declared: list) -> list:
        """The `holds` and the checks that load the frame (`drives`) of the same checks(): the frame rule's loads and the belt's peak tension."""
        return [d for d in declared if isinstance(d, Holds) or loading.of(d) is not None]

    def facet_reads(self) -> tuple:
        """The frame rule's members' `modulus`, `strength` and `temperature` (as `holds_ok`'s, `Holds.facet_reads`)."""
        return (("modulus", None), ("strength", None), ("temperature", None)) if self.rule == "frame" else ()


@declares(many=True)
def belt_ok(belt, slide=None, *, slack=None) -> tuple:
    """Each of `RULES` for `belt` (a child `mech.Belt` of this assembly), against `slide` (the `mech.Slide` its clamps
    ride on: the spans that change length must be parallel to it) when given; `slack` the installation slack, as
    idler travel (default `drive_data.INSTALL_SLACK`, 2mm: aicad's heuristic). A tuple of `BeltRule`s, its arguments
    checked at the call (a generator refused inside the caller's `yield from`)."""
    from aicad.kits.mech.belt import Belt
    from aicad.kits.mech.slide import Slide

    source = caller_source()
    from aicad.core.part import export_target

    belt, slide = export_target(belt), export_target(slide)  # A1: a sub-assembly's belt and travel, exported
    if not isinstance(belt, Belt):
        got = f"{belt.path} ({type(belt).__name__})" if hasattr(belt, "kind") else value_text(belt)
        raise ModelError(f"belt_ok takes a child mech.Belt (self.y_belt), got {got}",
                         code="bad-check-args", source=source)
    check_part(belt, "belt_ok belt", source)
    if slide is not None and not isinstance(slide, Slide):
        raise ModelError(f"belt_ok slide is the mech.Slide the belt's clamps ride on, got {value_text(slide)}",
                         code="bad-check-args", source=source)
    if slide is not None and not belt.closed and not any(p in slide.moving for p in belt.end_owners):
        raise ModelError(f"belt_ok slide is the mech.Slide the belt's clamps ride on: {slide!r} moves "
                         f"{', '.join(p.path for p in slide.moving)}, not {', '.join(p.path for p in belt.end_owners)} "
                         f"(the clamps' part): give the carriage's slide", code="bad-check-args", source=source)
    if slack is not None:
        require(slack, "length", "belt_ok slack", source)
    return tuple(BeltRule(belt, rule, slide, slack, name=f"belt_ok({short_name(belt)}): {rule}", source=source)
                 for rule in RULES)
