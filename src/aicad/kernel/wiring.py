"""`wiring_ok`'s rules measured (W5 spec §4): thin, since the landings, the nets and the rules are pure
(`aicad.parts.landing`, `aicad.parts.nets`, `aicad.parts.wiring`), landed and joined once per run from the machine's
root (`kernel.measure.landings_for`, `nets_for`). A failure carries no code but a landing's refusal (`bad-wiring`); a
passing `polarity` with a reversed winding warns `winding-reversed`."""
from aicad.checks import FAIL


def _root(part):
    while part.owner is not None:
        part = part.owner
    return part


def measure_wiring(node, decl):
    """`decl` (a `WiringRule`) as a `CheckResult`."""
    from aicad.kernel.measure import _result, nets_for
    from aicad.parts.wiring import measure

    status, message, code, inputs = measure(decl, nets_for(_root(decl.machine)))
    return _result(node, decl, status, message, code=code if status == FAIL else None,
                   warns=None if status == FAIL else code, inputs=inputs)


def run_wiring(node, decl, call):
    """`wiring_ok`'s rules' measurer (`aicad.checks.Measured`)."""
    return measure_wiring(node, decl)
