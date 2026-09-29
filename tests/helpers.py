"""Small helpers shared by the test modules."""


def without_deprecated(diagnostics):
    """`diagnostics` without the `deprecated` warnings (spec §3.7): a
    fixture that still uses a 1d spelling (a `Part` with child parts,
    `mate()`) builds exactly as before, plus those rows. Accepts
    `Diagnostic`s or their `to_dict()` form."""
    return [d for d in diagnostics if (d["code"] if isinstance(d, dict) else d.code) != "deprecated"]
