"""`aicad help vibration`: the vibration kit's page (`aicad.kits.vibration`).

Pure Python: never imports OCP or `aicad.kernel`."""

PAGE = """\
aicad help vibration: an assembly's first mode as a facet (the analysis layer, step P8)

    from aicad import Hz, N, mm
    from aicad.kits import structure
    from aicad.kits import vibration
    def checks(self):
        arm = structure.stiffness_ok(self.arm.end, self.base, load=10 * N, within=0.1 * mm)
        yield arm
        yield vibration.modes(of=arm)                 # first_mode[structure] from the check's loop
        yield vibration.mode_ok(at_least=30 * Hz)     # the lumped first mode over a floor

first_mode[structure] (Hz) is the first mode of a stiffness check's loop (structure.stiffness_ok, or a kit's check
built on it), the very model whose "first mode" lines that check prints (R3, aicad help stiffness): each load
direction at its worst pose, every part on the loop and every part a slide carries as a mass point with its rotary
inertia (the kernel's mass properties, its material's density), carried rigidly from its frame nodes, the structure
held at its standing feet (aicad.parts.Foot), every stiffness term at its band's centre. The structure's first mode
is the lowest of the directions' lumped modes; its band runs from the least Dunkerley lower bound to the least
Rayleigh upper bound. A mass nothing holds that way reads 0Hz; a direction the mode can't read leaves it missing,
with why. The entity is the checking assembly itself (aicad analyse prints it as <path>#structure).

modulus: the loop's members read their Young's modulus by facet name, so an analysis of the same checks() that
writes modulus (a hot modulus) is solved first and the mode is read on it (vibration.modes(modulus="<name>") where
several do); without one, the material's E in aicad.strength.data (aicad help materials). An enclosing assembly's
own modulus analysis does not reach it: the mode reads what its own checks() compose.

vibration.modes(of=None, modulus=None): of is the stiffness check's declaration (or its name); left out, the only
stiffness check of the same checks(). vibration.mode_ok(at_least=, modes=None): pass when the lumped first mode is
at or over at_least (30 * Hz, or a plain number of Hz), else fail mode-too-low.

What it leaves out: the stiffness check's own list (its feet's and the ground's give, each part's give between its
nodes), higher modes and mode shapes, damping, and any change of modulus with temperature (aicad.strength.data
states none). Both are heavy alone (aicad help levels): aicad analyse FILE, aicad build FILE --level heavy, or aicad
build FILE --only vibration."""


def vibration_text() -> str:
    """`aicad help vibration`."""
    return PAGE
