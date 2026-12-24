"""W3 fix batch 11 fuzz (Task 9 review I1, I2): for any cables landing on one socket (each with its cores and the
cores it lands there), the harness gives each cable its own consecutive pins, none shared, their count the sum the
socket's note states; where that sum is over the poles, no cable is drawn to the socket. A junction port keeps one set
of pins both cables share."""
from hypothesis import given
from hypothesis import strategies as st

from aicad.kits.wiring.kernel.harness import harness


def _record(port_a, port_b, cores):
    return {n: type("I", (), {"value": v, "provenance": "declared"})() for n, v in {
        "cores": cores, "pins": "", "port a": port_a, "port b": port_b, "terminal a": "", "terminal b": "",
        "given": "", "cut": type("Q", (), {"value": 100.0})(), "spec": "X", "shielded": False, "mm2": "",
        "colors": ""}.items()}


@given(st.lists(st.tuples(st.integers(1, 8), st.integers(1, 8)), min_size=1, max_size=5), st.integers(1, 20))
def test_each_cable_at_a_socket_takes_its_own_pins(cables, poles):
    records, lands = {}, {}
    for i, (cores, pair) in enumerate(cables):
        path = f"m.c{i}"
        records[path] = _record("m.s", f"m.b{i}", cores)
        lands[path] = min(pair, cores)
    got = harness("m", records, {"m.s": ("BLK", poles, lands)})
    total = sum(lands.values())
    drawn = [pins for conn in got["connections"] for side in conn for port, pins in side.items() if port == "m.s"]
    note = got["connectors"]["m.s"]["notes"]
    if total > poles:
        assert drawn == [] and "not drawn" in note
        return
    flat = [p for pins in drawn for p in pins]
    assert sorted(flat) == list(range(1, total + 1))  # disjoint, consecutive, from pin 1
    assert all(pins == list(range(pins[0], pins[0] + len(pins))) for pins in drawn)
    assert f"{poles} poles, {total} used" in note


@given(st.integers(1, 8), st.integers(1, 8))
def test_a_junction_keeps_its_shared_pins(a, b):
    records = {"m.c0": _record("m.j", "m.x", a), "m.c1": _record("m.j", "m.y", b)}
    got = harness("m", records)
    at_j = [side["m.j"] for conn in got["connections"] for side in conn if "m.j" in side]
    assert at_j == [list(range(1, a + 1)), list(range(1, b + 1))]
    assert got["connectors"]["m.j"]["pincount"] == max(a, b)
