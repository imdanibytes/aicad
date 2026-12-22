"""A load path as one frame (E1 spec §3): each path part's members (`kernel.members`), the ties between them
(a screw group a joint: rigid in the rigid bound, in the pinned bound free to turn about its screws' line (a row) or
every way (one screw); a planar contact one-way along its normal; a rod pressed in a bore held across its axis; a
bare `joint()` rigid, or a ball), the loads where they reach the path, the supports. Built once (the slicing is the
cost), tied once per bound. R2 (spec §5): a carriage on its rail is a guide spring in place of their one-way
contacts, and a ball-screw drive whose nut and fixed support stand on the path an axial spring along its screw
(`kernel.springs`): each spring at its band's stiff end with the joints rigid, at its soft end with them pinned, so the
bounds still bracket."""
from dataclasses import dataclass, field

import numpy as np

from aicad.core.units import Quantity, record_text
from aicad.kernel.connections import corners, on_face
from aicad.kernel.loads import entry
from aicad.kernel.members import build_member, member_modulus, section_reduction
from aicad.structure.frame import BeamFrame, Spring, Tie

BOUNDS = ("rigid", "pinned")
LINE = 0.5  # mm: screws within this of one line are a row (a hinge in the pinned bound)


@dataclass
class FrameJoint:
    """A screw group joining path parts `a` and `b` (the screws through one contact patch, or one screw alone): its
    `screws`, `point` (their centroid), `frame` (rows: the screws' axis n, the row's line (or any), n x line), its
    `pattern` ("single", "line", "spread"), the `contact` its screws pass through (or None), and `lap` (both parts'
    members cross the screw axis: a lap, whose moment about the line is a couple across the plies) with `lever` (mm,
    the plies' mid-planes apart)."""

    a: str
    b: str
    screws: list
    point: np.ndarray
    frame: tuple
    pattern: str
    contact: object = None
    lap: bool = False
    lever: float = 0.0
    nodes: tuple = (0, 0)
    edge: tuple | None = None  # its contact patch's extent (u_min, u_max, v_min, v_max) from its centroid
    plies: tuple = (0.0, 0.0)  # the material along the screws in a and in b at the first screw (mm)
    grip: list = field(default_factory=list)  # its patch's corners: (a's node, b's node, the patch's rows)
    where: str = ""  # where it is, when another joint joins the same two parts ("at x -247mm")
    support: bool = False  # a support's screw group: one of its parts is off the path (R-I2)
    kept: bool = False  # held whole in both bounds, by more than its screws (`FrameModel.keep`)

    def held(self, bound: str) -> tuple:
        if bound == "rigid" or self.kept or self.pattern == "spread":
            return (0, 1, 2, 3, 4, 5)
        return (0, 1, 2, 3, 5) if self.pattern == "line" else (0, 1, 2)

    @property
    def name(self) -> str:
        from aicad.hole.checks import size_name

        size = size_name(self.screws[0].screw) if self.screws else ""
        return f"{self.a}–{self.b} ({len(self.screws)} {size}{' ' + self.where if self.where else ''})"


@dataclass
class FrameModel:
    """The frame of a path: `frame` (members, arms), `members` by name, `joints`, `bonds` (ties other than joints:
    `(kind, a, b, tie, what, bound)` for contacts, touches, sliding joints and bare joint()s, `bound` the one it is
    tied in, or None for both), `loads` (node -> carried loads), `supports` (`(Held, node)`), `anchor` (the node a
    balanced case is held at)."""

    frame: BeamFrame
    members: dict
    joints: list = field(default_factory=list)
    bonds: list = field(default_factory=list)
    load_nodes: dict = field(default_factory=dict)
    supports: list = field(default_factory=list)  # (Held, its path node, its ground node)
    spares: list = field(default_factory=list)  # supports held back: a part off the path that holds a free part
    anchor: int = 0
    base_ties: int = 0
    held_joints: dict = field(default_factory=dict)  # id(Held) -> the Joint of its screw group, rated from its reaction
    near: dict = field(default_factory=dict)  # a path part -> the children it joins (belts left out): a mechanism's fix
    # pairs whose joint() is read as what else joins them (faces that touch: a contact), not as a rigid bare joint():
    # a mechanism's fix says so (fuzz B10: it offered "or a joint()", which was there)
    read_jointed: set = field(default_factory=set)
    springs: list = field(default_factory=list)  # R2: `kernel.springs.PlacedSpring`, guides and drives

    def keep(self, moving) -> None:
        """Hold every joint and bond between the parts `moving` and the rest as rigid in both bounds: what joins them
        is a declared motion, held by its own spring or lock, so its freedom is no question of the joints' fixity."""
        def crosses(a, b) -> bool:
            return (a in moving) != (b in moving)

        for j in self.joints:
            j.kept = crosses(j.a, j.b)
        self.bonds = [(kind, a, b, tie, what, None if crosses(a, b) and only == "rigid" else only)
                      for kind, a, b, tie, what, only in self.bonds if not (crosses(a, b) and only == "pinned")]

    def tied(self, bound: str, supports: bool = True, extra: tuple = (), axial: dict | None = None) -> BeamFrame:
        """The frame with its joints, bonds and (when `supports`) supports and the `extra` spares tied for `bound` (a
        support ties its path node to its ground node), and its springs at their band's stiff end (rigid) or soft
        end (pinned), a drive's nut read at the axial force `axial` (N)."""
        ties = list(self.frame.ties[:self.base_ties])
        for h, on, ground in ((*self.supports, *extra) if supports else ()):
            ties.append(Tie(ground, on, h.frame, h.dofs if bound == "rigid" else h.pinned_dofs, tag=("support", h)))
        for j in self.joints:
            ties.append(Tie(j.nodes[0], j.nodes[1], j.frame, j.held(bound), tag=("joint", j)))
            # a screwed lap's plies act as one section: held together across its patch
            if (bound == "rigid" or j.kept) and j.lap:
                ties += [Tie(i, k, rows, (0, 1, 2), tag=("grip", j)) for i, k, rows in j.grip]
        for kind, a, b, tie, what, only in self.bonds:
            if only is not None and only != bound:
                continue
            ties.append(tie)
        end = "stiff" if bound == "rigid" else "soft"
        springs = [Spring(*p.nodes, p.band((axial or {}).get(id(p), 1.0)).at(end), p.rows, tag=(p.kind, p))
                   for p in self.springs]
        return BeamFrame(self.frame.nodes, self.frame.beams, ties, springs)


def _frame_of(n) -> tuple:
    n = np.asarray(n, float) / np.linalg.norm(n)
    a = np.cross(n, (1.0, 0.0, 0.0) if abs(n[0]) < 0.9 else (0.0, 1.0, 0.0))
    a /= np.linalg.norm(a)
    return tuple(map(tuple, (n, a, np.cross(n, a))))


def _group(screws, contacts) -> list[tuple[list, object]]:
    """The screws of one link grouped by the contact patch they pass through (one screw alone when none)."""
    groups: dict = {}
    for s in screws:
        k = next((i for i, c in enumerate(contacts) if on_face(c, s.point, s.axis)), None)
        key = ("patch", k) if k is not None else ("alone", s.point)
        groups.setdefault(key, []).append(s)
    return [(ss, contacts[key[1]] if key[0] == "patch" else None) for key, ss in groups.items()]


def _joint(a: str, b: str, screws, contact) -> FrameJoint:
    """The joint of a screw group: `a` the heads' part and `b` the part they are driven into (the screws' own, whatever
    order the link names them), its rows, its pattern."""
    a, b = screws[0].a, screws[0].b
    pts = np.array([s.point for s in screws], float)
    point = pts.mean(axis=0)
    n = np.mean([s.axis for s in screws], axis=0)
    n /= np.linalg.norm(n)
    if contact is not None:  # the screws carry the joint where its parts meet: on the contact's plane
        point = point - n * float((point - np.asarray(contact.centre, float)) @ n)
    if len(screws) == 1:
        return FrameJoint(a, b, screws, point, _frame_of(n), "single", contact)
    d = pts - point
    d -= np.outer(d @ n, n)
    w, V = np.linalg.eigh(d.T @ d)
    line = V[:, -1] - n * float(V[:, -1] @ n)
    line /= np.linalg.norm(line)
    off = np.linalg.norm(d - np.outer(d @ line, line), axis=1).max()
    frame = tuple(map(tuple, (n, line, np.cross(n, line))))
    return FrameJoint(a, b, screws, point, frame, "line" if off <= LINE else "spread", contact)


def _laps(ma, mb, contact) -> bool:
    """Whether a screwed patch between members `ma` and `mb` is a lap: both run across its normal."""
    n = np.asarray(contact.normal, float)
    return abs(float(ma.axis @ n)) < 0.5 and abs(float(mb.axis @ n)) < 0.5


def _bearing_points(contact, screws, outline) -> list:
    """Where a screwed patch that is not a lap bears: under a row of screws (a joint free to turn about it when
    pinned) at the two ends of the patch's extent along the row, its `outline` (`corners`) projected on it; else at
    the patch's centre."""
    j = _joint("", "", screws, contact)
    if j.pattern != "line":
        return [contact.centre]
    line = np.asarray(j.frame[1], float)
    along = [float((np.asarray(q, float) - j.point) @ line) for q in outline]
    return [tuple(j.point + min(along) * line), tuple(j.point + max(along) * line)]


def _edge(j: FrameJoint) -> tuple | None:
    """The joint's contact patch's extent in its rows (u along the line, v across), from the screws' centroid."""
    if j.contact is None:
        return None
    from OCP.BRep import BRep_Tool

    from aicad.kernel.faces import vertices_of

    u, v = np.asarray(j.frame[1]), np.asarray(j.frame[2])
    pts = [np.array((p.X(), p.Y(), p.Z())) - j.point for f in j.contact.faces
           for p in (BRep_Tool.Pnt_s(x) for x in vertices_of(f))]
    us, vs = [float(p @ u) for p in pts], [float(p @ v) for p in pts]
    return (min(us), max(us), min(vs), max(vs))


def _ply(shape, j: FrameJoint, way: int) -> float:
    """How much material a part has along its screws beside the first one (a ray 1.5 x d off the axis, clear of a
    nut's pocket), from the joint's contact plane (else the into hole's mouth): `way` -1 back toward the heads (the
    through part), +1 on into the other."""
    from aicad.hole.kernel.hole_checks import Rays

    s = j.screws[0]
    n = np.asarray(j.frame[0], float)
    point = np.asarray(s.point, float)
    if j.contact is not None:  # the plies meet at the contact's plane
        point = point - n * float((point - np.asarray(j.contact.centre)) @ n)
    side = np.asarray(j.frame[2], float) * 1.5 * s.screw.d.value
    start = point + side + way * n * 1e-3
    run = Rays(shape).run(tuple(start), tuple(way * n))
    return float(run) if run is not None else 0.0


def _where(joints: list) -> None:
    """Two joints between the same parts told apart by where they are ("at x -247mm")."""
    for j in joints:
        same = [x for x in joints if {x.a, x.b} == {j.a, j.b}]
        if len(same) > 1:
            spread = np.ptp(np.array([x.point for x in same]), axis=0)
            k = int(np.argmax(spread))
            j.where = f"at {'xyz'[k]} {record_text(Quantity(float(j.point[k]), 'length'))}"


def build_model(node, graph, path: list, profile, links: dict, carried: list, held: list, spare: list = ()) -> FrameModel:
    """The path's frame: members sliced along their own axes (the attach points of their links, loads and supports
    decide which), the joints and bonds between path parts, the loads' and supports' nodes."""
    from aicad.kits.mech.kernel.spring_measured import drives_on, guide_of
    from aicad.process import mechanical_of

    attach = {p: [] for p in path}
    guides = {}  # R2: (a, b) -> the guide between a carriage and its rail, in place of their contacts
    for (a, b) in links:
        got = guide_of(node, graph, a, b)
        if got is not None:
            guides[(a, b)] = got
    drives = drives_on(node, graph, path)
    for d in drives:  # its spring's point on both sides' members
        attach[d.a].append(d.point)
        attach[d.b].append(d.point)
    joins = {p: [] for p in path}  # where each part joins the rest of the path: what decides its axis
    groups = {}
    patch = {}  # a contact's corners: where it bears when it tips
    for (a, b), link in links.items():

        joins[a].append(entry(link))
        joins[b].append(entry(link))
        groups[(a, b)] = _group(link.screws, link.contacts)
        for ss, _ in groups[(a, b)]:
            for s in ss:
                attach[a].append(s.point)
                attach[b].append(s.point)
                for mid, p in s.clamped:  # a ply it clamps, held by its shank
                    if mid in attach:
                        attach[s.a].append(p)
                        attach[mid].append(p)
        screwed = {id(c) for _, c in groups[(a, b)] if c is not None}
        for c in link.contacts:  # a screwed patch's corners: where a rigid lap's plies are held together
            patch[id(c)] = corners(c)
            for p in (c.centre, *(patch[id(c)] if id(c) in screwed else ())):
                attach[a].append(p)
                attach[b].append(p)
        if link.touch is not None:
            attach[a].append(link.touch.point)
            attach[b].append(link.touch.point)
        for s in link.slides:
            attach[a].append(s.point)
            attach[b].append(s.point)
        if link.jointed is not None:
            attach[a].append(link.jointed.point)
            attach[b].append(link.jointed.point)
    for c in carried:
        attach[c.holder].append(c.point)
    for h in (*held, *spare):
        attach[h.holder].append(h.point)
    frame = BeamFrame()
    members = {}
    for p in path:
        b = node.children[p]
        name, data = mechanical_of(b.part, profile)
        walls_t, phi = section_reduction(b.part, profile, data)
        from aicad.kernel.members import member_axis

        # its axis runs where its load travels: from a load on it to the farthest place it leaves (a join, a
        # support); without a load on it, between its farthest joins; else between any two attach points
        ends = [*joins[p], *(h.point for h in held if h.holder == p)]
        loaded = [c.point for c in carried if c.holder == p]
        if loaded and ends:
            decide = max(((q, e) for q in loaded for e in ends), key=lambda qe: float(np.linalg.norm(
                np.subtract(qe[0], qe[1]))))
        elif len({tuple(np.round(x, 3)) for x in joins[p]}) >= 2:
            decide = joins[p]
        else:
            decide = attach[p]
        axis = member_axis(b, decide)
        members[p] = build_member(frame, b, member_modulus(data, b.part, profile, axis, b), attach[p],
                                  walls_t=walls_t, phi=phi, axis=axis, strength=True,
                                  g=getattr(data, "g", None) and data.g.value)  # R1: a maker's G (Hydro's 6063)
    model = FrameModel(frame, members)
    for (a, b), link in links.items():
        screwed = {id(c) for _, c in groups[(a, b)] if c is not None}
        if (a, b) in guides:  # R2: a guide spring, not their one-way contacts
            g = guides[(a, b)]
            g.nodes = (members[g.a].attach(frame, g.point), members[g.b].attach(frame, g.point))
            model.springs.append(g)
        for c in ([] if (a, b) in guides else link.contacts):
            rows = _frame_of(c.normal)
            if id(c) in screwed:
                # the patch a joint's screws pass through bears where it can without holding the joint's pinned
                # freedom: a lap's at its centre (on its row of screws, its hinge line; a rigid lap grips it at its
                # corners instead, below); any other's under a row of screws at the patch's extent along that row
                # (E1 Fix C1: a foot's tip bears where statics needs it; at its centre, off the row, it could not,
                # and the joint's own moment took it); else at its centre. A rigid joint holds it whole
                lap = _laps(members[c.a], members[c.b], c)
                for q in ([c.centre] if lap else _bearing_points(c, next(ss for ss, x in groups[(a, b)] if x is c),
                                                                  patch[id(c)])):
                    i, k = members[c.a].attach(frame, q), members[c.b].attach(frame, q)
                    model.bonds.append(("contact", c.a, c.b, Tie(i, k, rows, (0,), one_way=True, tag=("contact", c)),
                                        c, "pinned" if lap else None))
                continue
            # any other patch bears at its corners, each side's held by arms to its member at the patch's centre (a
            # bearing plate: it tips, it does not stiffen the member it spans)
            na, nb = members[c.a].nearest(frame, c.centre), members[c.b].nearest(frame, c.centre)
            for p in patch[id(c)]:
                i, k = frame.node(p), frame.node(p)
                frame.ties += [Tie(na, i, arm=True, tag=("arm", c.a)), Tie(nb, k, arm=True, tag=("arm", c.b))]
                model.bonds.append(("contact", c.a, c.b, Tie(i, k, rows, (0,), one_way=True, tag=("contact", c)), c,
                                    None))
        for ss, contact in groups[(a, b)]:
            j = _joint(a, b, ss, contact)
            ma, mb = members[j.a], members[j.b]  # the heads' part first, whichever order the link names them
            j.nodes = (ma.attach(frame, j.point), mb.attach(frame, j.point))
            n = np.asarray(j.frame[0])
            j.lap = abs(float(ma.axis @ n)) < 0.5 and abs(float(mb.axis @ n)) < 0.5
            if j.lap:
                ca, cb = frame.nodes[ma.nearest(frame, j.point)], frame.nodes[mb.nearest(frame, j.point)]
                j.lever = abs(float(np.subtract(cb, ca) @ np.asarray(j.frame[0])))
            j.edge = _edge(j)
            j.plies = (_ply(node.children[j.a].shape, j, -1), _ply(node.children[j.b].shape, j, +1))
            # its patch's corners, each at its ply's own station; rows from a into b. Bearing at a corner is the
            # tipping limit: the longest lever from a shoulder to the screws, so the couple across a seam read from it
            # is a lower bound (an elastic shoulder bears at least a third of its depth inside its edge: up to 1.5x
            # the couple), and it equals the research's mid-plane reading only for equal plies. The corners hang on
            # arms from each ply's node at the patch centre's station: a long patch (a rail on a plate) joins its
            # members at that one station only (E1 Fix C1, for the spec's Outcome)
            if j.lap and contact is not None:
                rows = _frame_of(np.asarray(contact.normal, float) * (1.0 if contact.a == j.a else -1.0))
                j.grip = [(ma.attach(frame, p), mb.attach(frame, p), rows) for p in patch[id(contact)]]
            model.joints.append(j)
        for s in link.screws:  # each ply a screw clamps between its two parts is held across it by its shank
            for mid, p in s.clamped:
                if mid in members:
                    i, k = members[s.a].attach(frame, p), members[mid].attach(frame, p)
                    model.bonds.append(("clamp", s.a, mid, Tie(i, k, _frame_of(s.axis), (1, 2), tag=("clamp", s)),
                                        s, None))
        if link.touch is not None:
            t = link.touch
            i, k = members[t.a].attach(frame, t.point), members[t.b].attach(frame, t.point)
            tie = (Tie(i, k, _frame_of(t.axis), (1, 2), tag=("touch", t)) if t.axis is not None else
                   Tie(i, k, _frame_of((0, 0, 1)), (0, 1, 2), tag=("touch", t)))
            model.bonds.append(("touch", t.a, t.b, tie, t, None))
        for t in link.slides:  # A1: across its axis, force and (joints rigid) moment; nothing along or about it
            i, k = members[t.a].attach(frame, t.point), members[t.b].attach(frame, t.point)
            for bound, dofs in (("rigid", (1, 2, 4, 5)), ("pinned", (1, 2))):
                model.bonds.append(("slide", t.a, t.b, Tie(i, k, _frame_of(t.axis), dofs, tag=("slide", t)), t,
                                    bound))
        if link.jointed is None and graph.joined(a, b):
            model.read_jointed.add(frozenset((a, b)))
        if link.jointed is not None and not (link.screws or link.contacts or link.touch or link.slides):
            jd = link.jointed
            i, k = members[jd.a].attach(frame, jd.point), members[jd.b].attach(frame, jd.point)
            for bound, dofs in (("rigid", (0, 1, 2, 3, 4, 5)), ("pinned", (0, 1, 2))):
                model.bonds.append(("jointed", jd.a, jd.b, Tie(i, k, _frame_of((0, 0, 1)), dofs, tag=("jointed", jd)),
                                    jd, bound))
    _where(model.joints)
    for d in drives:
        d.nodes = (members[d.a].attach(frame, d.point), members[d.b].attach(frame, d.point))
        model.springs.append(d)
    for c in carried:
        k = members[c.holder].attach(frame, c.point)
        model.load_nodes.setdefault(k, []).append(c)
    for h in held:
        on = members[h.holder].attach(frame, h.point)
        model.supports.append((h, on, frame.node(h.point)))
        if h.rated and h.screws:  # its screw group, read as a joint is: rated from the support's reaction
            j = _joint(h.holder, h.by, list(h.screws), h.contact)
            j.support, j.nodes = True, (on, on)
            j.edge = _edge(j)
            j.plies = (_ply(node.children[j.a].shape, j, -1), _ply(node.children[j.b].shape, j, +1))
            model.held_joints[id(h)] = j
    _where(list(model.held_joints.values()))
    for h in spare:
        on = members[h.holder].attach(frame, h.point)
        model.spares.append((h, on, frame.node(h.point)))
    from aicad.kernel.loads import _structural

    model.near = {p: [nb for nb in graph.neighbours(p) if _structural(graph, nb)] for p in path}
    first = members[path[0]]
    model.anchor = next(iter(first.nodes.values()))
    model.base_ties = len(frame.ties)
    return model
