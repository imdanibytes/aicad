"""`wiring_ok`'s rules measured (W5 spec §4): thin, since the landings, the nets and the rules are pure
(`aicad.kits.wiring.landing`, `aicad.kits.wiring.nets`, `aicad.kits.wiring.wiring_checks`), landed and joined once per run from the machine's
root (`electrics.landing.landings_for`, `nets_for`). A failure carries no code but a landing's refusal (`bad-wiring`); a
passing `polarity` with a reversed winding warns `winding-reversed`."""
from aicad.checks import FAIL
from aicad.core.graph import root_of as _root


def measure_wiring(node, decl):
    """`decl` (a `WiringRule`) as a `CheckResult`."""
    from aicad.kits.wiring.nets import nets_for
    from aicad.kernel.measure import check_result
    from aicad.kits.wiring.wiring_checks import measure

    status, message, code, inputs = measure(decl, nets_for(_root(decl.machine)))
    return check_result(node, decl, status, message, code=code if status == FAIL else None,
                   warns=None if status == FAIL else code, inputs=inputs)


def run_wiring(node, decl, call):
    """`wiring_ok`'s rules' measurer (`aicad.checks.Measured`)."""
    return measure_wiring(node, decl)
