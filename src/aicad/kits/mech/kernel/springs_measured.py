"""`mech.springs_ok`'s measurer (E4, engine spec §2.4): each spring member re-solved between its ends at each pose
(`kernel.member_body.state_at`, the ends moved by the pose's moves: `measure._step_moves`), its limits read there,
and its spec's own checks. The message reads every pose: each spring's length, force and body stress at each
distinct place of its ends (poses that leave it where another put it are named once, with how many more), and each
limit broken at its worst pose."""
from aicad.checks import FAIL, PASS, RigidSweep, short_name
from aicad.kernel.measure import _result, _step_moves
from aicad.kernel.member_body import state_at

PLACES = 2  # mm decimals: two poses whose spring lengths round alike are one row


def _spec_failures(spec) -> list:
    """Its spec's own checks that fail (`ExtensionSpec.checks`: index, initial tension), as text."""
    return [f"{c.name} {c.measured}, expected {c.expected}: {c.fix}" for c in spec.checks() if not c.ok] \
        if hasattr(spec, "initial_band") else []


def readings(node, decl) -> list:
    """`(member, [(label, MemberState), ...])` for each member of `decl.members` at each of `decl.poses`."""
    stub = RigidSweep(name=decl.label, source=decl.source)
    poses = [(label, _step_moves(node, stub, motions) if motions else None) for label, motions in decl.poses]
    return [(m, [(label, state_at(node, m, moves)) for label, moves in poses]) for m in decl.members]


def _row(label: str, state, more: int) -> str:
    body = next((x.measured.split(" at ")[0] for x in state.limits if x.name in ("body stress", "stress")), "")
    return f"{label}{f' (+{more})' if more else ''}: {state.length:.1f}mm {state.force:.1f}N {body}".rstrip()


def run_springs_ok(node, decl, call):
    """Each member of `decl.members` at each of `decl.poses`."""
    texts, failures = [], []
    for member, states in readings(node, decl):
        who = short_name(member)
        broken: dict = {}  # limit name -> (its worst pose's label, the limit, how many poses)
        places: dict = {}  # its rounded length -> [first label, its state, how many more]
        for label, state in states:
            row = places.setdefault(round(state.length, PLACES), [label, state, -1])
            row[2] += 1
            for limit in state.limits:
                if limit.ok:
                    continue
                got = broken.get(limit.name)
                worse = got is None or abs(state.force) > abs(got[3])
                broken[limit.name] = ((label, limit) if worse else got[:2]) + ((got[2] if got else 0) + 1,
                                                                               state.force if worse else got[3])
        for name, (label, limit, n, _) in broken.items():
            failures.append(f"{who}'s {name} {limit.measured} at {label}, expected {limit.expected}"
                            + (f" ({n} poses)" if n > 1 else "") + (f": {limit.fix}" if limit.fix else ""))
        failures += [f"{who}: {t}" for t in _spec_failures(member.spec)]
        lengths = [s.length for _, s in states]
        forces = [s.force for _, s in states]
        texts.append(f"{who} ({member.spec.name}) over {len(states)} poses, {min(lengths):.1f} to {max(lengths):.1f}mm, "
                     f"{min(forces):.1f} to {max(forces):.1f}N: "
                     + "; ".join(_row(label, s, more) for label, s, more in places.values()))
    reading = " | ".join(texts)
    if failures:
        return _result(node, decl, FAIL, f"{decl.label}: " + "; ".join(failures) + " | " + reading,
                       f"{len(failures)} limits broken", "every limit at every pose")
    return _result(node, decl, PASS, f"{decl.label}: every limit holds at every pose | " + reading,
                   f"{len(decl.members)} springs at {len(decl.poses)} poses", "every limit at every pose")
