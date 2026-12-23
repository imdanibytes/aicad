"""`aicad help solid`: the solid kit's page (`aicad.kits.solid`). Pure Python: never imports OCP or `aicad.kernel`."""


def solid_text() -> str:
    """`aicad help solid`."""
    return "\n".join([
        "aicad help solid: the stress in solid parts by finite elements",
        "",
        "    from aicad import N, Sim, deg, given, rpm",
        "    from aicad.kits import solid",
        "    def sims(self):                                         # what happens, once, for every analysis",
        "        yield Sim(\"redline\", given(self.cycle, turn=360 * deg, speed=6500 * rpm))",
        "    def checks(self):",
        "        yield solid.strong_ok(self.rod.rod, self.rod.cap, *self.rod.bolts, moves_with=self.cycle,",
        "                              preload=20000 * N, margin=1.5)",
        "        yield solid.strong_ok(self.arm, held=[self.arm.foot], margin=2)",
        "",
        "solid.strong_ok(*parts, moves_with= or held=, preload=, margin=1.5, friction=0.15): the parts, children of one",
        "assembly, are meshed as built; the screws among them are tightened to preload= and left so; each settled",
        "state of the assembly's sims() is then solved on top, and every part's highest von Mises stress is held to",
        "its yield less the margin. Parts that touch press and rub on each other; they come apart where they are",
        "pulled apart. A screw is held to its yield by its pull over its stress area: its thread is not drawn.",
        "",
        "What a sim may give: a linkage's turn= (or travel=) and speed=; a face port's pressure=, on these parts or on",
        "anything the linkage carries; a face port's force=(x, y, z); a part's temperature=. With moves_with= the pins'",
        "forces and the parts' own inertia follow from those and the weights as built (aicad.kits.mech.forces): rigid",
        "links, no friction, no play. A pin presses on its bore as the cosine of the angle from its push.",
        "",
        "The answer is solved on two meshes, the second finer where the stress is highest: a peak that still moves by",
        "5% is stress-unresolved. So is one at a sharp inside corner, which rises without end as the mesh gets finer:",
        "draw the fillet. Neither is a pass.",
        "",
        "Not read: yielding (the answer is elastic), fatigue, impact, a slider's guide. The material needs modulus and",
        "yield_strength in project.toml's [materials.<name>].",
        "Heavy alone: aicad build --level heavy. Needs pip install 'aicad[solid]'.",
        "",
    ])
