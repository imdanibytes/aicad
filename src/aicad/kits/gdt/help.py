"""`aicad help gdt`: the gdt kit's page, the text the CLI prints and the MCP resource `aicad://reference/gdt` serves.
Pure Python: never imports OCP or `aicad.kernel`."""

_LINES = (
    "aicad gdt: datums, geometric tolerances and what they add up to (from aicad.kits import gdt)",
    "",
    "On a part, in build(), after the features (sizes are the core's: self.fit(self.seat, \"k6\"))",
    "  gdt.datum(self, \"A\", self.base.bottom)   the feature or face is datum A; \"A-B\" in a tolerance is one datum of two",
    "  gdt.position(self, self.bore, 0.05 * mm, \"A\", \"B\")   the axis within a cylinder 0.05 wide about its place, from A "
    "then B; mmc=True: the zone grows as the hole does",
    "  gdt.perpendicular / parallel / angular(self, self.shoulder, 0.01 * mm, \"A\")   which way it faces, wherever it lies",
    "  gdt.runout(self, self.seat_b, 0.01 * mm, \"A\")   total run-out about datum A's axis",
    "  gdt.profile(self, self.top.end, 0.1 * mm, \"A\", shift=-0.05 * mm)   a face's band about its modelled place; shift= "
    "moves it out of the material",
    "  gdt.flat(self, face, t), gdt.cylindrical(self, round, t)   form: no datum, and no part in a stack-up",
    "  the drawing shows them, a STEP file carries them (AP242) and a release holds the part to them",
    "",
    "Across an assembly, in checks()",
    "  yield gdt.stack_ok(self.bearing.top, self.cap.spigot.top, at_least=0.05 * mm, at_most=0.1 * mm)",
    "    the distance between two faces, two parallel axes, or two rounds on one axis stays in its limits for every set "
    "of parts within their tolerances, in three dimensions",
    "    no chain is given: it reads the relations (relate(), a joint's kind=) in the order they are made, as datums are "
    "read: the first holds all it can, the next what is left free",
    "    how=\"likely\": root-sum-square of the tolerances; loose fits are still taken at their worst",
    "    filled=shim.spec.thicknesses: a shim chosen at assembly from the parts as measured, up to three together",
    "  stack-up: out of limits, with what takes up the range, largest first",
    "  stack-loose: a surface on the way has no tolerance, or a part no relation, that holds it",
    "  stack-jammed: two mates hold one part in the same way and cannot both be met",
    "",
    "Not in aicad yet: whether every set of parts can be put together at all, parts that bend or warm, a bearing's inner "
    "play, faces that are not flat or round, projected zones, patterns whose holes each have their own tolerance",
)


def gdt_text() -> str:
    """The text of `aicad help gdt` and of `aicad://reference/gdt` (no trailing newline)."""
    return "\n".join(_LINES)
