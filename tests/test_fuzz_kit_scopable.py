"""Findings and allows round two, task 5 fuzz: a kit's `scopable` codes (`Kit(scopable=)`, a subset of its
`warnings`) are scopable exactly while it is registered; one outside its warnings is refused. `ci` and `fuzz`
profiles (`tests/conftest.py`)."""
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from aicad import kit as registry
from aicad.diagnostics import allowable, scopable
from aicad.kit import Kit, KitError


@settings(max_examples=max(10, settings.default.max_examples // 2))
@given(st.lists(st.sampled_from(["pot-crack", "pot-glaze", "pot-warp", "pot-chip"]), unique=True),
       st.data())
def test_a_kits_scopable_codes_are_scopable_while_it_is_registered(warnings, data):
    """Findings and allows round two: a kit's `scopable` (a subset of its `warnings`) joins `scopable()` while it is
    registered, and leaves with it; a code outside its warnings is refused."""
    picked = tuple(data.draw(st.lists(st.sampled_from(warnings), unique=True))) if warnings else ()
    before = scopable()
    with registry.registered(Kit(name="pottery_t5", module="tests.pottery_t5", warnings=tuple(warnings),
                                 scopable=picked)):
        now = scopable()
        assert set(now) == set(before) | set(picked) and set(now) <= set(allowable())
        assert len(now) == len(set(now))
    assert scopable() == before
    with pytest.raises(KitError, match="is none of its warnings"):
        Kit(name="pottery_t5", module="tests.pottery_t5", warnings=tuple(warnings), scopable=("pot-other",))
