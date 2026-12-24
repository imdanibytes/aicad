"""W5 Task 3 fuzz (spec §3, criterion 5): the nets (`aicad.kits.wiring.nets`) are a partition of the nodes every landed core
touches: each node on exactly one net, a core's pins (both ends, a bridge's every pin) on one net; adding a core never
splits a net; on parts with `-` and `PE` pins (fix batch 3) each part's ground and chassis are one net and an
isolated or `common=False` port's `-` never its part's ground of itself; and on the bed's machines every node a
landing touches is on a net, named by one of its own nodes."""
from hypothesis import given
from hypothesis import strategies as st

from aicad import Pin
from aicad.kits.wiring.landing import Core, LandedPin
from aicad.kits.wiring.nets import Nets, nets, node_label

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


terms = st.builds(lambda p, n, r: LandedPin(PORTS[p], _pin(f"{n}", r)), st.integers(0, 4), st.integers(1, 4),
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


# ---- fix batch 3, minor 8: the internal commons (`pins.commons`) on parts with `-` and `PE` pins -----------------

class OwnedPort:
    """A port declared on a fake part (`owner`), with its own pins: its `-` joins the part's ground unless `isolated`
    or `common` False (a low-side switched output); its `PE` the part's chassis."""

    def __init__(self, owner, i, pins, isolated=False, common=True):
        self.owner, self.name, self.pins, self.power = owner, f"q{i}", tuple(pins), None
        self.via, self.kind = None, "frame"
        self.isolated, self.common = isolated, common

    def __str__(self):
        return f"root.{self.owner.name}.{self.name}"


class FakePart:
    def __init__(self, name):
        self.name, self._ports = name, {}


OWN_ROLES = ("+", "-", "PE", "out", "in")


@st.composite
def owned(draw):
    """Two to four parts, each with one to three ports of one to three pins (`+`, `-`, `PE`, a signal), some
    isolated or common=False, and cores between their pins."""
    parts = [FakePart(f"u{i}") for i in range(draw(st.integers(2, 4)))]
    ports = []
    for part in parts:
        for j in range(draw(st.integers(1, 3))):
            roles = draw(st.lists(st.sampled_from(OWN_ROLES), min_size=1, max_size=3))
            port = OwnedPort(part, j, [_pin(f"{r}{k}", r) for k, r in enumerate(roles)],
                             isolated=draw(st.booleans()), common=draw(st.booleans()))
            part._ports[port.name] = port
            ports.append(port)
    every = [LandedPin(p, pin) for p in ports for pin in p.pins]
    picks = st.lists(st.sampled_from(every), min_size=1, max_size=2)
    landed = draw(st.lists(st.builds(lambda a, b: Core(1, None, tuple(a), tuple(b), "declared", "declared"),
                                     picks, picks), min_size=1, max_size=6))
    return parts, ports, landed


@given(owned())
def test_the_commons_join_each_parts_ground_and_chassis_and_keep_a_partition(case):
    parts, _ports, landed = case
    found = _nets(landed)
    seen = [k for n in found for k in n.nodes]
    assert len(seen) == len(set(seen))  # still a partition
    for c in landed:
        assert len({id(found.of(t.key)) for t in (*c.a, *c.b)}) == 1
    touched = {id(t.port.owner) for c in landed for t in (*c.a, *c.b)}
    for part in parts:
        if id(part) not in touched:
            continue  # a part no core reaches is never met
        ports_ = list(part._ports.values())
        ground = [(p, q.name) for p in ports_ if not p.isolated and p.common for q in p.pins if q.role == "-"]
        chassis = [(p, q.name) for p in ports_ for q in p.pins if q.role == "PE"]
        for group in (ground, chassis):
            if len(group) >= 2:
                assert len({id(found.of(k)) for k in group}) == 1  # one node inside the part
                assert all(found.of(k) is not None for k in group)
        landed_keys = {t.key for c in landed for t in (*c.a, *c.b)}
        for port in ports_:  # an isolated or switched (common=False) port's -: never the part's ground of itself
            minus = [(port, q.name) for q in port.pins if q.role == "-"]
            if (port.common and not port.isolated) or not minus or any(k in landed_keys for k in minus):
                continue
            for k in minus:
                net = found.of(k)
                assert net is None or set(net.nodes) <= set(minus), (k, net.nodes)
