"""Fuzz the small gaps' invariants (`ci` and `fuzz` profiles, `--hypothesis-profile=fuzz` for the long run): a colour
reads back as the value it was written in, in any case, bare or after a name, and anything else is `bad-colour`, never
another error; a clip's tapped mount is drilled at least as deep as its thread and no deeper than its wall, 0.5·D past
the thread or through; the BOM keys alike rows of two colours apart, and one colour's rows as before."""
import string

from hypothesis import given
from hypothesis import strategies as st

from aicad import catalog
from aicad.colour import ColourError, parse, rgb
from aicad.fab.bom import Row, key
from aicad.cables import clip_rules as clr
from aicad.cables.clip_catalogue import CLIPS

HEX6 = st.text(alphabet="0123456789abcdefABCDEF", min_size=6, max_size=6)
NAME = st.text(alphabet=string.ascii_letters + " ", min_size=1, max_size=20).filter(lambda t: t.strip())


@given(HEX6, st.one_of(st.none(), NAME))
def test_a_colour_reads_back_as_written(h, name):
    text = f"#{h}" if name is None else f"{name} #{h}"
    got_name, value = parse(text)
    assert value == f"#{h.upper()}"
    assert rgb(text) == tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    if name is not None:
        assert got_name == " ".join(name.split())


@given(st.one_of(st.text(max_size=30), st.integers(), st.floats(allow_nan=False), st.none()))
def test_anything_reads_or_is_bad_colour(value):
    try:
        _, h = parse(value)
    except ColourError as err:
        assert err.code == "bad-colour"
    else:
        assert len(h) == 7 and h[0] == "#" and all(c in "0123456789ABCDEF" for c in h[1:])


SCREWED = [name for name, spec in CLIPS.items() if spec.family in ("screw_base", "adhesive_base", "p_clip")]


@given(st.sampled_from(SCREWED), st.floats(1.0, 30.0))
def test_a_tapped_mount_is_drilled_past_its_thread_or_through(name, wall):
    plan = clr.mount_plan(CLIPS[name], "screw", None, "cnc", wall, allowance=0.2, suggest=False)
    if plan.refused or plan.engagement is None or not plan.shapes:
        return
    [cyl] = [s for s in plan.shapes if hasattr(s, "d")]
    drilled, thread = -cyl.bottom, plan.engagement
    d = getattr(catalog, plan.screw).d.value
    assert thread - 1e-9 <= drilled <= wall + 1e-9
    assert drilled - thread >= 0.5 * d - 1e-9 or abs(drilled - wall) < 1e-9
    assert abs(drilled - wall) < 1e-9 or wall - drilled >= 1.5 - 1e-9  # no skin under Hubs' wall


@given(st.text(min_size=1, max_size=10), st.lists(st.sampled_from(["", "Red", "White"]), min_size=1, max_size=5))
def test_the_bom_keys_two_colours_apart_and_one_as_before(designation, colours):
    rows = [Row("", "bought", designation, 1, "each", "none", "", "", "", "", "", colour=c) for c in colours]
    keys = {key(r) for r in rows}
    assert len(keys) == len(set(colours))
    assert key(Row("", "bought", designation, 1, "each", "none", "", "", "", "", "")) == ("bought", designation)
