"""E1 (c): `mech.turns_ok`'s argument refusals, word for word, as a table: each call shape (a slide, a list of one, two
slides, a swing and its follower either way round, a linkage and its port, a train, a planetary, a pair, what is no
motion) with no keyword, each keyword alone and the pairs of the ones that refuse, and what each call gives: the
refusal's class and text, or the declaration's outline (name, code, steps, stroke, pairs, first labels). The texts are
`tests/mech/golden/turns_refusals.json`, recorded before the generic builder took any kind over; object addresses
(`0x7f...`) read as `0x?`.

Re-record (only on purpose):

    AICAD_RECORD_GOLDEN=1 uv run pytest tests/mech/test_e1_turns_refusals.py
"""
import itertools
import json
import os
import re
from pathlib import Path

import pytest

from aicad import deg, mm
from aicad.kits import mech
from tests.mech.test_lead_screw import Stand
from tests.mech.test_linkage import FourBar
from tests.mech.test_slide import Glide
from tests.mech.test_swing import PenLift
from tests.mech.test_turns import GB
from tests.mech.test_turns import Train as Planetary

GOLDEN = Path(__file__).resolve().parent / "golden" / "turns_refusals.json"
RECORDING = os.environ.get("AICAD_RECORD_GOLDEN") == "1"

KW = {"mesh": GB.sun_planet, "crank": 5 * deg, "sun": "SUN", "planets": "PL", "ring": "RING", "over": 5 * deg,
      "overmm": 10 * mm, "allow": [], "also": [], "steps": 3, "steps0": 0, "name": "n"}
COMBOS = [()] + [(k,) for k in KW] + list(itertools.combinations(["mesh", "crank", "sun", "over", "allow", "also"], 2))


def _shapes():
    g, p, f, s = Glide().record(), PenLift().record(), FourBar().record(), Stand().record()
    pl = Planetary(crank=2 * deg).record()
    sl, x = g.slide(), mech.Slide(g.carriage, along="+x", range=(-5 * mm, 5 * mm))
    sw = p.lift()
    fo = mech.Follower(p.collar, along="+z", rides_on=sw)
    tr = s.train()
    shapes = [
        ("slide", g, sl), ("slide_list1", g, [sl]), ("slide_tuple1", g, (sl,)), ("slides2", g, [sl, x]),
        ("slides_empty", g, []), ("slide_part", g, [sl, g.base]),
        ("swing", p, sw), ("swing_list", p, [sw]), ("swing_fol", p, [sw, fo]), ("fol_swing", p, [fo, sw]),
        ("fol", p, fo), ("fol_list", p, [fo]), ("swing2", p, [sw, sw]),
        ("slide_swing", p, [mech.Slide(p.collar, along="+z", range=(0 * mm, 5 * mm)), sw]),
        ("lk", f, f.lk), ("lk_port", f, f.crank_motion), ("lk_list", f, [f.lk]), ("lk2", f, [f.lk, f.lk]),
        ("train", s, tr), ("train_list", s, [tr]),
        ("planetary", pl, GB), ("pair_part", pl.sun, pl.planets.instances[0]),
        ("none", g, None), ("int", g, 3),
    ]
    return shapes, pl, g


def _outline(r) -> list:
    from aicad.checks import RigidSweep

    if isinstance(r, RigidSweep):
        steps = r.steps or ()
        return ["RigidSweep", r.name, r.code, len(steps), r.stroke, len(r.pairs or ()),
                [label for label, _ in steps][:3], bool(r.belt_links)]
    return [type(r).__name__, getattr(r, "name", None)]


def _text(err: Exception) -> str:
    return re.sub(r"0x[0-9a-f]+", "0x?", str(err))


def table() -> dict:
    shapes, pl, g = _shapes()
    out = {}
    for label, first, second in shapes:
        for combo in COMBOS:
            kw = {}
            for k in combo:
                v = KW[k]
                if v in ("SUN", "PL", "RING"):
                    v = {"SUN": pl.sun, "PL": pl.planets, "RING": pl.ring}[v] if first is pl else g.base
                kw[{"overmm": "over", "steps0": "steps"}.get(k, k)] = v
            try:
                got = _outline(mech.turns_ok(first, second, **kw))
            except Exception as err:  # noqa: BLE001 - the refusal is what is recorded
                got = [type(err).__name__, _text(err)]
            out[f"{label} {'+'.join(combo) or '-'}"] = got
    return json.loads(json.dumps(out))


@pytest.mark.skipif(not RECORDING, reason="records the golden only with AICAD_RECORD_GOLDEN=1")
def test_record_the_refusals():
    GOLDEN.write_text(json.dumps(table(), indent=1, sort_keys=True) + "\n")


@pytest.mark.skipif(RECORDING, reason="recording the golden")
def test_turns_ok_refuses_each_call_shape_as_recorded():
    golden, now = json.loads(GOLDEN.read_text()), table()
    assert set(now) == set(golden)
    changed = [f"{k}:\n  golden {golden[k]}\n  now    {now[k]}" for k in golden if now[k] != golden[k]]
    assert not changed, f"{len(changed)} calls changed:\n" + "\n".join(changed[:20])
