"""R3 feasibility (plates): build examples/router (a copy in a scratch folder, so the example's own cache is
untouched) running only its "tip_ok wood" check, and hand back what that check read: (node, decl, profile).
Then the R2 loop (`tip._shape`) as built, or with chosen plate members swapped for the Ritz superelement
(`plate_se`), by monkeypatching, inside the probe only:
  - `kernel.frame_model._joint`: every screw group the loop builds is recorded (its screws: a patch's points);
  - `kernel.members.build_member`: a swapped unit becomes a `PlateMember` (no beams; a node at each attach point);
  - `structure.frame._members` / `_node_stiffness`: the superelement's condensed stiffness added beside the beams
    (and an energy entry, (I, Kq, its dofs), in `kept`), each spring's reference scale read off it too.
Nothing in src/, tests/ or examples/ is changed."""
import contextlib
import dataclasses
import shutil
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import plate_se as ps  # noqa: E402

REPO = Path(__file__).resolve().parents[7]
ROUTER = REPO / "examples" / "router"


def build(only=("tip_ok wood",)):
    """(node, decls {name: decl}, profile, result, seconds): the router built with `only` checks run."""
    from aicad import build_file
    from aicad.kernel import tip, tip_report

    root = Path(tempfile.mkdtemp(prefix="r3plates_")) / "router"
    shutil.copytree(ROUTER, root, ignore=shutil.ignore_patterns("out", ".aicad", "__pycache__"))
    got = {}
    real, real_loop = tip_report.report, tip.build_loop

    def build_loop(node, decl, profile, declared=()):
        t0 = time.perf_counter()
        loop = real_loop(node, decl, profile, declared)
        got.setdefault(decl.name, {}).update(node=node, decl=decl, profile=profile, declared=declared, loop=loop,
                                            loop_s=time.perf_counter() - t0)
        return loop

    def report(node, decl, loop, readings, profile):
        got[decl.name]["readings"] = readings
        return real(node, decl, loop, readings, profile)

    tip_report.report, tip.build_loop = report, build_loop
    t0 = time.perf_counter()
    try:
        result = build_file("parts/router.py", root=root, only=list(only))
    finally:
        tip_report.report, tip.build_loop = real, real_loop
    return got, result, time.perf_counter() - t0


def swapped_loop(c, swap, how="rigid", N=20, slice_=True):
    """The check's loop with `swap` as superelements, bound as the check binds it, and solved (every pose, every band
    end) with the superelements in place: (loop, log, bands, readings, shape seconds, solve seconds)."""
    from aicad.kernel import tip

    t0 = time.perf_counter()
    STATE["slice"] = slice_
    with swapped(swap, how, N) as st:
        shape = tip._shape(c["node"], c["decl"], c["profile"])
        loop = tip._bind(shape, c["node"], c["decl"], c["declared"])
        nb = len(loop.frame.beams)
        order = [u for u, pm in st["plates"].items() if pm.points]
        for i, u in enumerate(order):  # its energy: the superelement's entry after the beams in `kept`
            t = loop.terms[u]
            t.band, t.uncertain, t.beams = None, False, [nb + i]
        t1 = time.perf_counter()
        try:
            b, readings, ts = bands(c["node"], loop, c["decl"])
            st["log"].append({"spectrum_ok": reference_spectrum(loop), "free": sorted({r.free for r in readings
                                                                                       if r.free})})
        except Exception as err:  # noqa: BLE001  the frame refused it: say what, and the reference's low spectrum
            b, readings, ts = None, [], 0.0
            import traceback

            st["log"].append({"error": repr(err)[:300] + " | " + traceback.format_exc()[-600:].replace("\n", " / "),
                              "spectrum": reference_spectrum(loop)})
        log = list(st["log"])
    return loop, log, b, readings, t1 - t0, ts


def reference_spectrum(loop, k=0):
    """The low end of the frame's reference at pose k (every spring at the frame's own stiffness where it acts): its
    Jacobi-scaled eigenvalues over the largest, as `frame._free_motions` reads them."""
    from aicad.kernel import tip
    from aicad.structure import frame as fr

    springs = loop.springs[k]
    lin = loop.linear
    lin.place([fr.Spring(s.i, s.j, (0.0,) * 6, s.rows, tag=s.term) for s in springs], at=loop.at[k])
    ks = [tip._k(s, "centre") for s in springs]
    kvec = lin._kvec(ks)
    ref = np.concatenate([fr.reference(kk, cc) for kk, cc in zip(kvec.reshape(-1, 6), lin._scales)])
    K = lin.A + (lin.H.T * ref) @ lin.H
    d = fr._jacobi(K)
    w = np.linalg.eigvalsh(K / d[:, None] / d[None, :])
    return w[:14] / w[-1]


# --- the swap --------------------------------------------------------------------------------------------------------

STATE = {"swap": set(), "how": "rigid", "N": 20, "joints": [], "plates": {}, "log": [], "graph": None, "node": None,
         "q": 12, "deflection": 1.0, "footprint": "screws", "drives": []}


class PlateMember:
    """A swapped plate: a frame node at each attach point (no beams); `groups` the R2 member's (for `_member_band`)."""

    def __init__(self, unit, built, e, member):
        self.name, self.built, self.e = unit, built, e
        self.groups, self.axis, self.slices, self.chains = member.groups, member.axis, member.slices, []
        self.nodes, self.beams = {}, []
        self.length, self.start = member.length, member.start
        self.points: list = []  # (node, point)
        self.frame_nodes = None
        self.Kq = None

    def attach(self, frame, p, tag=None) -> int:
        p = np.asarray(p, float)
        for k, q in self.points:
            if float(np.linalg.norm(q - p)) < 1e-6:
                return k
        k = frame.node(p)
        self.points.append((k, p))
        self.nodes[("se", len(self.points))] = k
        self.frame_nodes = frame.nodes
        return k

    def nearest(self, frame, p):
        return self.attach(frame, p)


def _screw_pts(screws):
    """[(point, d)] a screw, and where its axis runs in the plate's plane (a screw driven in from the plate's edge or
    a boss's side: the nut's six M4), the points 1.5·d either way along it too: projected on the mid-plane, a side
    face's pattern is a line, which holds nothing about it."""
    out = []
    for x in screws:
        p, d = np.asarray(x.point, float), float(x.screw.d.value)
        out.append((p, d))
        ax = np.asarray(x.axis, float)
        for sgn in (-1.0, 1.0):
            out.append((p + sgn * 1.5 * d * ax, d))
    return out


def _screws_near(unit, p, geom):
    """The screws whose washers are this attach point's patch, [(point, d)], and why: a recorded joint at p (its
    screws); a drive's node (the nut's holder at the fixed support's point, or the support's holder): that nut's or
    support's screws into the unit; else the unit's link whose nearest screw lies nearest p in the plate's plane
    (within 60mm), its screws within 45mm of p (at least its nearest 4); else none (a disc)."""
    for j in STATE["joints"]:
        if unit in (j.a, j.b) and float(np.linalg.norm(np.asarray(j.point) - p)) < 1e-6:
            return _screw_pts(j.screws), f"joint {j.name}"
    g = STATE["graph"]
    from aicad.kernel.members import own_axes

    for d in STATE["drives"]:  # a drive's node (on its screw's axis, often far off the plate): the nut's or the fixed
        # support's screws into this unit, the node on an arm off them
        sb = STATE["node"].children[d.screw]
        ax = own_axes(sb)[2]
        o = np.asarray(sb.to_world((0.0, 0.0, 0.0)), float)
        r = p - o
        if float(np.linalg.norm(r - ax * float(r @ ax))) > 1e-3:
            continue
        for holder, units in ((d.b, [d.nut]), (d.a, list(d.fixed))):
            if holder != unit:
                continue
            pts = [q for u in units for q in _screw_pts(g.link(unit, u).screws)]
            if pts:
                return pts, f"the drive {d.screw}: {', '.join(units)}'s screws"
    pl = geom.local(p)[:2]
    best = None
    for nb in g.neighbours(unit):
        link = g.link(unit, nb)
        pts = _screw_pts(link.screws)
        if not pts:
            continue
        d = [float(np.linalg.norm(geom.local(q)[:2] - pl)) for q, _ in pts]
        if best is None or min(d) < best[0]:
            best = (min(d), nb, pts, d)
    if best is not None and best[0] <= 60.0:
        _, nb, pts, d = best
        near = [q for q, dd in zip(pts, d) if dd <= 45.0]
        if len(near) < 3:
            near = [q for _, q in sorted(zip(d, pts), key=lambda x: x[0])[:4]]
        return near, f"{nb}'s screws"
    return [], "no screws near: a disc"


def patches_for(pm, geom, how):
    """One patch per attach node, at its screws' centres (a washer ring of 6 points at radius d round each screw too
    when the group has fewer than 3, so the patch holds all six motions): `how` "rigid" (each point held to the
    node's rigid motion) or "mean" (one RBE3 over them); a disc of radius 8mm round the node's foot where no screws
    are found. Nodes whose patches are the same points (one nut seen at several poses) share one patch: the first is
    the superelement's node, the others ride on it by a rigid arm (`slaves`)."""
    out, words, masters, slaves, seen = [], [], [], [], {}
    for k, p in pm.points:
        screws, why = _screws_near(pm.name, p, geom)
        loc = geom.local(p)
        centres = []
        for q, d in screws:  # projected; a screw along the plate's normal lands its three points on one
            c = geom.local(q)[:2]
            if all(float(np.linalg.norm(c - c0)) > 0.5 for c0, _ in centres):
                centres.append((c, d))
        how_k = how
        if len(centres) >= 3 and np.linalg.matrix_rank(np.array([c for c, _ in centres]) -
                                                       np.mean([c for c, _ in centres], axis=0), tol=1.0) >= 2:
            pts = np.array([c for c, _ in centres])
        else:  # one or two screws (or a line): their washers, coupled by an RBE3 at either end (rigid washer rings
            # lock: router_tip_rings_N16.out.txt)
            how_k = "mean"
            centres = centres or [(loc[:2], 8.0)]
            pts = np.array([c + d * np.array((np.cos(a), np.sin(a))) for c, d in centres
                            for a in np.arange(6) * np.pi / 3 + np.pi / 6] + [c for c, _ in centres])
        key = tuple(np.round(pts, 3).ravel())
        if key in seen:
            slaves.append((seen[key], k))
            words.append(f"{pm.name} node {k}: rides on node {seen[key]} (the same {len(pts)} points: {why})")
            continue
        seen[key] = k
        masters.append(k)
        out.append(ps.Patch(loc, pts, np.ones(len(pts)), how_k, name=f"{k}"))
        foot = float(np.linalg.norm(loc[:2] - pts.mean(axis=0)))
        on = int(ps.inside(geom.up_tris, pts[:, 0], pts[:, 1], tol=1e-6).sum())
        words.append(f"{pm.name} node {k} at {np.round(p, 1).tolist()}: {how_k}, {len(pts)} points ({why}; {on} on the "
                     f"outline, the rest in their holes), off the mid-plane {loc[2]:+.1f}mm, {foot:.0f}mm in plane "
                     f"from its patch's centre")
    return out, words, masters, slaves


def _superelement(pm):
    from aicad.structure.data import NU

    t0 = time.perf_counter()
    geom = ps.from_solid(pm.built.shape, STATE["deflection"], STATE["q"])
    t1 = time.perf_counter()
    pats, words, masters, slaves = patches_for(pm, geom, STATE["how"])
    Kl, info = ps.element(geom, pats, pm.e, NU.value, STATE["N"])
    Kw = ps.to_world(Kl, geom.R)
    nodes = masters
    pm.masters, pm.slaves = masters, slaves
    nz, low = ps.null_count(Kw)
    where = dict(pm.points)
    Rm = ps.rigid_modes([where[k] for k in masters])
    STATE["log"].append({"unit": pm.name, "nodes": len(nodes), "geom_s": t1 - t0, "assemble_s": info["assemble_s"],
                         "condense_s": info["condense_s"], "total_s": time.perf_counter() - t0, "null": nz,
                         "low": low, "rigid_resid": float(np.linalg.norm(Kw @ Rm) / np.linalg.norm(Kw)),
                         "rank": (info["rank"], info["rows"]), "geom": geom.info, "words": words,
                         "coefs": info["coefs"], "fallback": info.get("fallback", ""), "S_eig": info.get("S_eig"),
                         "resid": info.get("resid"), "Kdiag": (float(np.diag(info["K"]).min()),
                                                               float(np.diag(info["K"]).max()))})
    pm.Kq, pm.geom = Kw, geom
    return nodes, Kw


@contextlib.contextmanager
def swapped(swap, how="rigid", N=20, footprint="screws"):
    """Inside: `tip._shape` builds `swap` (units) as superelements."""
    from aicad.kernel import frame_model, members as mem
    from aicad.structure import frame as fr

    STATE.update(swap=set(swap), how=how, N=N, joints=[], plates={}, log=[], footprint=footprint)
    real_joint, real_build, real_members, real_ns = frame_model._joint, mem.build_member, fr._members, \
        fr._node_stiffness

    def joint(a, b, screws, contact):
        j = real_joint(a, b, screws, contact)
        STATE["joints"].append(j)
        return j

    def build_member(frame, b, e, attach, **kw):
        from aicad.kernel.units import uname
        from aicad.structure.frame import Frame

        unit = uname(b) or b.part.path
        if unit not in STATE["swap"]:
            return real_build(frame, b, e, attach, **kw)
        if STATE.get("slice", True):  # R2's slices too, so `_member_band` reads its band (the probe's own cost)
            m = real_build(Frame(), b, e, attach, **kw)
        else:  # as R3 would: no slicing; the term carries no band
            from aicad.kernel.members import Member

            m = Member(unit, b, np.asarray(kw.get("axis") if kw.get("axis") is not None else (0.0, 0.0, 1.0)), e, e)
        pm = PlateMember(unit, b, e, m)
        STATE["plates"][unit] = pm
        return pm

    def members(frame):
        K, kept = real_members(frame)
        for pm in STATE["plates"].values():
            if pm.frame_nodes is not frame.nodes or not pm.points:
                continue
            if pm.Kq is None:
                from aicad.structure.frame import Tie

                _superelement(pm)
                for m_, s_ in pm.slaves:  # nodes on a shared patch ride on its node (the frame's own ties)
                    frame.ties.append(Tie(m_, s_, arm=True, tag=("arm", pm.name)))
            idx = np.concatenate([np.arange(6 * k, 6 * k + 6) for k in pm.masters])
            K[np.ix_(idx, idx)] += pm.Kq
            kept.append((np.eye(len(idx)), pm.Kq, idx))
        return K, kept

    def node_stiffness(frame, kept, P, slaves):
        beams = [e for e in kept if len(e[2]) == 12]
        out = real_ns(frame, beams, P, slaves)
        for T, kl, idx in kept:
            if len(idx) == 12:
                continue
            for c in range(len(idx) // 6):
                a = int(idx[6 * c]) // 6
                blk = kl[6 * c:6 * c + 6, 6 * c:6 * c + 6]
                out[a] += (np.trace(blk[:3, :3]) / 3, np.trace(blk[3:, 3:]) / 3)
        return out

    from aicad.kernel import connections

    real_graph = connections.graph

    def graph(node):
        g = real_graph(node)
        STATE["graph"], STATE["node"] = g, node
        return g

    from aicad.kernel import tip as tipmod

    real_drives = tipmod._drives
    real_bent = fr._bent

    def bent(motions, beams, kept):  # an IllConditioned's words: the beams alone (the superelements follow them)
        return real_bent(motions, beams, kept[:len(beams)])

    fr._bent = bent
    real_motion = tipmod._motion

    def motion(loop, mode, springs=()):  # a mechanism's words: the beams alone (a superelement's entry is no beam)
        import copy

        view = copy.copy(loop)
        nb = len(loop.frame.beams)
        view.terms = {k: dataclasses.replace(t, beams=[b for b in t.beams if b < nb]) for k, t in loop.terms.items()}
        return real_motion(view, mode, springs)

    tipmod._motion = motion

    def drives(node, g, kinds):
        out = real_drives(node, g, kinds)
        STATE["drives"] = out
        return out

    frame_model._joint, mem.build_member, fr._members, fr._node_stiffness = joint, build_member, members, \
        node_stiffness
    connections.graph = graph
    tipmod._drives = drives
    try:
        yield STATE
    finally:
        frame_model._joint, mem.build_member, fr._members, fr._node_stiffness = real_joint, real_build, \
            real_members, real_ns
        connections.graph = real_graph
        tipmod._drives = real_drives
        fr._bent = real_bent
        tipmod._motion = real_motion


def bands(node, loop, decl):
    """{direction: {end: (µm, pose)}} over the 9 poses, from `tip.solve_loop`; a mechanism end reads None."""
    from aicad.kernel import tip

    t0 = time.perf_counter()
    readings = tip.solve_loop(node, loop, decl)
    dt = time.perf_counter() - t0
    out = {}
    for c in range(len(decl.loads)):
        out[c] = {}
        for end in (*tip.ENDS, *tip.BOUNDS):
            b = tip.band_of(readings, c, end)
            out[c][end] = None if b is None else (b[0] * 1000, b[1])
    return out, readings, dt


def energies(readings, end, direction):
    """Each term's share of the work at its worst pose, at `end`, along `direction`."""
    rs = [r for r in readings if r.end == end and r.direction == direction and not r.free]
    if not rs:
        return {}
    r = max(rs, key=lambda r: r.delta)
    tot = sum(r.energy.values()) or 1.0
    return {k: v / tot for k, v in sorted(r.energy.items(), key=lambda kv: -kv[1])}
