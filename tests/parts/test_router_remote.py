"""The enclosure redesign (spec `2026-11-16-aicad-router-enclosure-design.md` §4) on the recorded router (no OCCT
build): the plain router keeps its mains box as W4 left it; `variants/remote_router.py` (its stop and start on a
control station, its inlet on a plate, its driver bay covered) passes electrics_ok, wiring_ok and estop_ok with their
rules unchanged; seeded faults in the three control cores fail them (the coil's core on the neutral fails wiring_ok,
the hold-in and coil cores swapped and the stop bypassed fail estop_ok); and, fuzzed, the stop cuts the circuit for
any order the cores are declared in, while any other landing of their box ends fails."""
import runpy
from pathlib import Path
from types import SimpleNamespace

import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad.checks import PASS
from aicad.kits.wiring.kernel.electrics_measured import measure_rule
from aicad.kits.wiring import Cable, electrics_ok, estop_ok, wiring_ok
from aicad.kits.wiring.nets import nets
from aicad.kits.wiring.wiring_checks import measure
from tests.helpers import example_lib

ROOT = Path(__file__).parents[2] / "examples" / "router"
CORES = ("feed", "hold", "coil")


def _ends(box, station):
    """The three control cores' ends as lib/remote.py's control_cores lands them."""
    return {"feed": (box.feed(), station.stop.line), "hold": (box.k.l3, station.stop.load),
            "coil": (box.k.a1, station.start.load)}


def record(seed=None, order=CORES, cls="RemoteRouter", **attrs):
    """The variant recorded, its control cores declared in `order` with `seed(box, station)`'s ends over the right
    ones (`seed` None: lib/remote.py's own control_cores); `cls` "Router" the plain router (`attrs` set on a
    subclass of it)."""
    with example_lib(ROOT):
        if cls == "Router":
            from parts.router import Router
            r = type("R", (Router,), attrs)()
            r.record()
            return r
        ns = runpy.run_path(str(ROOT / "variants" / "remote_router.py"), run_name="remote_router_seeded")
        variant = ns["RemoteRouter"]
        plain = variant.remote_parts.__globals__["control_cores"]

        def cores(owner, box, station, via=()):
            ends = _ends(box, station)
            ends.update(seed(box, station) if seed else {})
            gland = box.ctl_gland
            for name in order:
                i = CORES.index(name) + 1
                setattr(owner, f"ctl_{name}", Cable("H07V_K_1", ends=ends[name],
                                                    via=[getattr(gland, f"cable{i}"), getattr(gland, f"out{i}"), *via]))

        g = variant.remote_parts.__globals__
        g["control_cores"] = plain if seed is None and order == CORES else cores
        try:
            r = type("R", (variant,), attrs)()
            r.record()
        finally:
            g["control_cores"] = plain
        return r


def failures(r) -> dict:
    """Every failing mains rule's label and message: wiring_ok's, electrics_ok's and estop_ok's on the router's stop."""
    out, found = {}, nets(r)
    for d in wiring_ok(r):
        status, message, _, _ = measure(d, found)
        if status != PASS:
            out[d.label] = message
    for d in (*electrics_ok(r, rated="list", margin=0.1),
              estop_ok(r, r.stop(), cuts=[r.psu.dc_out, r.psu24.dc_out, r.governor.spindle])):
        status, message = measure_rule(SimpleNamespace(part=r), d)[:2]
        if status != PASS:
            out[d.label] = message
    return out


def test_the_plain_router_keeps_its_mains_box():
    r = record(cls="Router")
    box = r.mains.children
    assert {"inlet", "stop", "start", "w_stop", "w_in"} <= set(box), sorted(box)
    assert not {"lbar", "ctl_gland", "cord_gland"} & set(box)
    assert not {"station", "inlet_plate", "dcover", "station_stand"} & set(r.children)
    assert r.owns_mains() and r.stop() is r.mains.stop
    assert failures(r) == {}


def test_a_place_outside_the_two_is_refused():
    with pytest.raises(ValueError, match=r"Router.controls_at is one of box, remote, got 'door'"):
        record(cls="Router", controls_at="door")


def test_the_remote_router_passes_its_mains_rules_unchanged():
    r = record()
    assert {"station", "inlet_plate", "ctl_feed", "ctl_hold", "ctl_coil", "c_inlet", "dcover"} <= set(r.children)
    assert not {"stop", "start", "inlet"} & set(r.mains.children)
    assert r.stop() is r.station.stop and r.owns_mains()
    assert failures(r) == {}


def test_a_router_without_its_station_leaves_the_mains_checks_to_its_owner():
    """An enclosing assembly builds the router remote with no remote_parts() of its own: the router does not own its
    mains circuit (its checks() skip the three rules) and exports `mains` for the owner's cables."""
    r = record(cls="Router", controls_at="remote", inlet_at="remote", bays="covered")
    assert not r.owns_mains()
    assert "mains" in r.ports
    assert {"ctl_gland", "cord_gland", "lbar"} <= set(r.mains.children)


def test_the_driver_lid_records_its_entries_for_the_enclosure():
    r = record()
    names = [e[0] for e in r.dcover.entries]
    assert names == ["right", "front", "back"]
    sides = {e[0]: e[3] for e in r.dcover.entries}
    assert sides == {"right": "+x", "front": "-y", "back": "+y"}
    assert {"right_brush", "front_brush", "back_brush"} <= set(r.dcover.ports)


def test_the_coil_core_on_the_neutral_fails_wiring_ok():
    got = failures(record(lambda b, s: {"coil": (b.nbar.n, s.start.load)}))
    assert "wiring_ok(landed, ctl_coil)" in got, got
    assert "mains.nbar.n N1/N2/N3/N4/N5 (N), station.start.load 14 (L)" in got["wiring_ok(landed, ctl_coil)"]


def test_the_hold_in_and_coil_cores_swapped_fail_estop_ok():
    got = failures(record(lambda b, s: {"hold": (b.k.a1, s.stop.load), "coil": (b.k.l3, s.start.load)}))
    assert "estop_ok(station.stop)" in got, got
    assert "two sources on one circuit" in got["electrics_ok(fed, mains.k.a1)"]


def test_the_stop_bypassed_fails_estop_ok():
    """The feed landed on the stop's 12 beside the hold-in and the start's link (its 11 left bare): the stop is no
    longer in series, and 12 holds three conductors."""
    got = failures(record(lambda b, s: {"feed": (b.feed(), s.stop.load)}))
    assert "estop_ok(station.stop)" in got, got
    assert "station.stop.load.12 holds 3 conductors" in got["wiring_ok(landed, link)"]


@given(st.permutations(CORES))
def test_the_stop_cuts_for_any_order_the_cores_are_declared_in(order):
    r = record(order=tuple(order))
    assert failures(r) == {}


@given(st.permutations(CORES))
def test_any_other_landing_of_the_box_ends_fails(perm):
    """The three cores' box ends dealt out in `perm`: only the right landing passes; any other fails a mains rule."""
    def seed(b, s):
        right = _ends(b, s)
        return {name: (right[other][0], right[name][1]) for name, other in zip(CORES, perm)}

    got = failures(record(seed))
    assert (got == {}) == (tuple(perm) == CORES), (perm, sorted(got))
