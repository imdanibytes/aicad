"""Helpers for a card's tests (M2e Tasks 5 to 10): a build's card checks by rule id, the rules that failed, and
`assert_fails_alone`, the "each rule broken alone" assertion every card test makes.

    from tests.cards._helpers import assert_fails_alone, failed, rules_of

They read the checks of the built part's first `follows()` record (the one on the top part): a card test builds one
part that follows one spec. A check is the record's when its name is `<spec>: <rule text>`."""
from aicad.cards import Spec


def _record_spec(result) -> Spec | None:
    records = result.built.part.follows_records if result.built else []
    return records[0].spec if records else None


def rules_of(result) -> dict:
    """The checks of the top part's first `follows()` record by rule id, in the card's order."""
    spec = _record_spec(result)
    if spec is None:
        return {}
    ids = {r.text: r.id for r in type(spec).rules}
    prefix = f"{spec}: "
    return {ids[c.name[len(prefix):]]: c for c in result.checks if c.name.startswith(prefix)}


def failed(result) -> list[str]:
    """The ids of the record's rules that failed, each a `follows-rule` check (a measuring or card bug is not)."""
    checks = rules_of(result)
    assert all(c.code == "follows-rule" for c in checks.values()), [(c.code, c.message) for c in checks.values()]
    return [rid for rid, c in checks.items() if not c.passed]


def source_of(spec: Spec, rule_id: str) -> str:
    """The source `spec`'s rule `rule_id` cites, as its failure message ends: `(<title>, <where>)`."""
    return str(next(r.source for r in type(spec).rules if r.id == rule_id))


def assert_fails_alone(result, rule_id: str, spec: Spec | None = None):
    """Assert the build failed `rule_id` and no other rule, its message ending with the rule's source (that of
    `spec`'s class, by default the record's own spec), and return the failed check."""
    spec = spec if spec is not None else _record_spec(result)
    assert failed(result) == [rule_id]
    check = rules_of(result)[rule_id]
    assert check.message.endswith(f"({source_of(spec, rule_id)})"), check.message
    assert not result.ok
    return check
