"""W5 Task 3 fuzz (spec §3, criterion 5): the nets (`aicad.parts.nets`) are a partition of the nodes every landed core
touches: each node on exactly one net, a core's pins (both ends, a bridge's every pin) on one net; adding a core never
splits a net; and on the bed's machines every node a landing touches is on a net, named by one of its own nodes."""
from hypothesis import given
from hypothesis import strategies as st

from aicad import Pin
from aicad.parts.landing import Core, Term
from aicad.parts.nets import Nets, nets, node_label

ROLES = ("+", "-", "out", "in", "coil")


class FakePort:
    """A port with no owner (so no commons) and no pins of its own (every node a junction's image)."""

    def __init__(self, i):
        self.name, self.owner, self.power, self.pins = f"p{i}", None, None, ()

    def __str__(self):
        return f"root.p{self.name[1:]}"


PORTS = [FakePort(i) for i in range(5)]


def _pin(name, role):
    net = {"out": "step", "in": "step", "coil": "A+"}.get(role)
    return Pin(name, role, net=net, source="fuzz")


terms = st.builds(lambda p, n, r: Term(PORTS[p], _pin(f"{n}", r)), st.integers(0, 4), st.integers(1, 4),
                  st.sampled_from(ROLES))
cores = st.builds(lambda a, b, spare: Core(1, None, tuple(a), tuple(b), "spare" if spare else "declared",
                                           "spare" if spare else "declared"),
                  st.lists(terms, max_size=3), st.lists(terms, max_size=3), st.booleans())


class _Landing:
    def __init__(self, cores):
        self.cores = tuple(cores)


def _nets(core_list):
    return Nets([_Landing(core_list)])


def _keys(core_list):
    return {t.key for c in core_list if not c.spare for t in (*c.a, *c.b)}


@given(st.lists(cores, max_size=12))
def test_nets_are_a_partition_of_the_landed_nodes(core_list):
    found = _nets(core_list)
    seen = [k for n in found for k in n.nodes]
    assert len(seen) == len(set(seen))  # each node on one net
    assert set(seen) == _keys(core_list)  # every landed node, and no spare's
    for n in found:
        assert all(found.of(k) is n for k in n.nodes)
        assert n.name in {node_label(k) for k in n.nodes}
    for c in core_list:
        if c.spare:
            continue
        ks = [t.key for t in (*c.a, *c.b)]
        assert len({id(found.of(k)) for k in ks}) <= 1  # a core's pins, both ends and a bridge, on one net


@given(st.lists(cores, max_size=10), cores)
def test_adding_a_core_never_splits_a_net(core_list, extra):
    before, after = _nets(core_list), _nets([*core_list, extra])
    for n in before:
        assert len({id(after.of(k)) for k in n.nodes}) == 1
    assert len(after) <= len(before) + len([t for t in (*extra.a, *extra.b)])


def test_the_bed_machines_nets_cover_every_landed_node():
    from tests.parts import w5_bed as bed

    for make in (bed.drive, bed.step, bed.limit, bed.mains, bed.analog, bed.two_outputs):
        asm = make()
        found = nets(asm)
        for ld in found.landings:
            for c in ld.cores:
                if not c.spare:
                    for t in (*c.a, *c.b):
                        assert found.of(t.key) is not None
        nodes = [k for n in found for k in n.nodes]
        assert len(nodes) == len(set(nodes))
