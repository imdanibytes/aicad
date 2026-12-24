"""W5 Tasks 5 and 7 fuzz (spec §5, criteria 3 and 5): for any landing of the bed's machines (a motor cable declared in
any order of its cores, a switch wired NC or NO, a strict or an open-ENA driver), `wiring.md` and the harness agree
core for core, every terminal-table line has its cable-table line, and every core is in the cable table once; and
FluidNC's limit modifier is `:low` exactly where the input reads low when the switch trips. Fix batch 4: the BOM's
wiring rows buy one link wire a bridged pin past the first and one twin ferrule a pin wiring.md says takes one, and
every landed terminal row's pin is one its cable table lands."""
from hypothesis import given
from hypothesis import strategies as st

from aicad.kits.cnc import controller_tables as fc
from aicad.kits.wiring.wiring_tables import Index, harness_wires, parse_tables, sundries, twin_ferrule, wiring_md
from aicad.kits.wiring.kernel.harness import harness
from aicad.kits.wiring.nets import nets
from tests.parts import w5_bed as bed
from tests.test_wiring_outputs import _records, agree

COILS = ("A+", "A-", "B+", "B-")


def _check(asm) -> None:
    found = nets(asm)
    index = Index(found)
    landed = {ld.cable.path: w for ld in found.landings if (w := harness_wires(ld, index)) is not None}
    records = _records(found.landings)
    text = wiring_md(asm.path, found)
    agree(text, harness(asm.path, records, None, landed), asm.path)
    tables = parse_tables(text)
    for ld in found.landings:
        rows = tables["cables"][ld.cable.path.split(".", 1)[1]]
        assert [int(r["core"]) for r in rows] == [c.number for c in ld.cores]
    bought = sundries(found)
    links = sum(len(c.at(e)) - 1 for ld in found.landings for c, e in ld.bridges)
    assert sum(n for k, _, n, _, _, _ in bought if k == "stock") == links
    keys = {t.key for ld in found.landings for c in ld.cores for e in (0, 1) for t in c.at(e)}
    assert sum(n for k, _, n, _, _, _ in bought if k == "bought") == sum(
        1 for key in keys if twin_ferrule(found, key) is not None)


@given(st.permutations(COILS), st.permutations(COILS))
def test_any_declared_motor_cable_agrees(at_a, at_b):
    _check(bed.drive(motor_wiring={k + 1: (a, b) for k, (a, b) in enumerate(zip(at_a, at_b))}))


@given(st.sampled_from(("nc", "no")), st.booleans(), st.sampled_from(("step", "mains", "analog", "two_outputs")))
def test_the_bed_agrees_however_wired(wiring, strict, other):
    _check(bed.limit(wiring))
    _check(bed.step(strict=strict))
    _check(getattr(bed, other)())


@given(st.sampled_from(("nc", "no")), st.sampled_from(("-", "+")), st.booleans())
def test_low_exactly_where_a_trip_reads_low(contact, common, pulled):
    mods, why = fc.limit_modifiers(contact, common, pulled)
    # to GND the contact pulls the input low when closed; an NC is closed until it trips, an NO closes on the trip
    trips_low = (contact == "no") == (common == "-")
    assert (":low" in mods) == trips_low, why
    assert (":pu" in mods) == (common == "-" and not pulled)
