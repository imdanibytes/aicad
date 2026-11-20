"""Fuzz the second round of small fixes (2026-10-28): a length override reads the same in every unit the param system
knows (`profile.parse_quantity`); a cut's no-effect noise is never more than the tool's and never more than the
target's (`ops._no_effect`); a card on many parts names each spec once with its parts counted (`replies._card_why`).
`ci` profile in the suite; `--hypothesis-profile=fuzz` for more."""
from hypothesis import given
from hypothesis import strategies as st

from aicad.settings import parse_quantity
from aicad.replies import CARD_WHYS, _card_why

UNITS = {"mm": 1.0, "cm": 10.0, "m": 1000.0, "um": 0.001, "µm": 0.001, "in": 25.4}


@given(st.floats(0.001, 1e4, allow_nan=False), st.sampled_from(sorted(UNITS)), st.booleans())
def test_every_length_unit_reads_as_its_mm(number, unit, spaced):
    q = parse_quantity(f"{number!r}{' ' if spaced else ''}{unit}")
    assert q is not None and q.dim == "length"
    assert abs(q.value - number * UNITS[unit]) <= 1e-9 * max(1.0, number * UNITS[unit])


@given(st.floats(1.0, 1e12), st.floats(1.0, 1e12), st.floats(0.0, 1e7))
def test_a_cuts_noise_is_bounded_by_the_tool_and_the_target(tool, target, change):
    from aicad.kernel import ops
    from aicad.kernel import op_guards

    body = op_guards.box("b", 1, 1, target).shape  # a 1 x 1 x target box: its volume is `target`
    gone = op_guards._no_effect("cut", change, tool, body)
    assert gone == (change <= op_guards._noise(min(tool, op_guards._guard_volume(body))))
    if change > op_guards._noise(tool):
        assert not gone  # never stricter than the tool's noise alone
    assert op_guards._no_effect("fuse", change, tool, body) == (change <= op_guards._noise(tool))


@given(st.dictionaries(st.sampled_from(["T 100", "T 75", "T 50"]), st.integers(1, 30), min_size=1))
def test_a_card_summary_names_each_spec_once_and_counts_its_parts(counts):
    on = {spec: [f"p.{spec[2:]}_{i}" for i in range(n)] for spec, n in counts.items()}
    why = [f"follows on {p}" for paths in on.values() for p in paths]
    text = _card_why({"why": why, "on": on})
    if len(why) <= CARD_WHYS:
        assert text == "; ".join(why)
        return
    for spec, paths in on.items():
        assert text.count(f"{spec} on ") == 1
        assert (f"{spec} on {len(paths)} parts" in text) == (len(paths) > 1)
