"""F1 §5 prototype: greedy disassembly with kernel.states' verifier, read backwards into a build order.

`try_off` is `kernel.states.verify`'s loop body for one part, with the parts already off (`left`) given, so a round
costs one verify step per candidate rather than re-verifying the prefix (`verify(order=prefix+[c])` would be O(n^3)).
`fixes=False` semantics: a failure is named, never searched. Run:

    uv run python "docs/superpowers/research/research_notes/Fab pack/f1_feasibility/greedy.py" [node ...] [--desk] [--tie name|rname|volume]

node: `root`, `y`, `x`, `x.z` (default: y x root). Prints per node the children, the verify calls, the time, the
order and the first stuck round with its blockers; then re-verifies the found order with the real `states.verify`.
"""
import sys
import time
from dataclasses import replace

import common
from aicad.checks import Reach
from aicad.kernel import states as S
from aicad.kernel.access import _cables, _reach
from aicad.kernel.connections import graph
from aicad.kernel.measure import _BandBroken
from aicad.kernel.units import rel, view


def is_cable(part):
    from aicad.kits.mech.checks import _is_cable
    return _is_cable(part)


class Ctx:
    def __init__(self, node, profile, desk, at=None):
        self.node, self.profile = node, profile
        self.decl = Reach(targets=(), desk=desk, at=at, name="build_order(prototype)")
        self.flat = view(node)
        t = time.perf_counter()
        self.g = graph(self.flat)  # kernel.connections.graph: the run's store when set (--stores), else fresh
        self.graph_s = time.perf_counter() - t
        self.positions = S._positions(self.decl)
        self.cables = _cables(node, self.decl)


def try_off(ctx, part, left, keys=None):
    """(ok, gone, why, blockers): `part` taken off with the units in `left` already off (verify's step, fixes=False);
    `keys` the movers' unit keys instead of a part's (a probe of a part below a child)."""
    node, decl, g = ctx.node, ctx.decl, ctx.g
    movers = S._keys(node, part, decl) if keys is None else frozenset(keys)
    if movers and movers <= left:
        return True, movers, "already off", ()
    comps = S._companions(node, g, movers, left)
    gone = movers | comps
    screws = S._holding(g, gone, left)
    if screws:
        heads, count = S._screw_heads(node, ctx.flat, screws)
        blocked = None
        for at in ctx.positions:
            one = _reach(node, replace(decl, at=at, tool=None, room=None), ctx.profile, brief=True,
                         left=left | ctx.cables, heads=heads)
            if one.blocked is None:
                continue
            blocked = dict(one.keys) if blocked is None else {k: v for k, v in blocked.items() if k in one.keys}
            if not blocked:
                break
        if blocked:
            label, key = next(iter(blocked.items()))
            by = "the desk" if key is None else key
            return False, gone, f"tool-blocked: its screw {label} blocked by {by} ({len(blocked)} blocked)", \
                tuple(sorted({k for k in blocked.values() if k is not None}))
    tried, clear = [], None
    for at in ctx.positions:
        try:
            moves, bodies = S._scene_bodies(node, decl, at, left)
        except _BandBroken as err:
            return False, gone, f"band broken {err}", ()
        mine = [b for b in bodies if b.key in gone]
        others = [b for b in bodies if b.key not in gone]
        if not mine:
            return True, gone, "no body", ()
        remaining = [k for k in g.kids if k not in gone and k not in left]
        for d in S._candidates(node, g, gone, remaining, screws, None):
            length = S._extent(mine, d) + S.CLEAR
            hit = S._sweep(mine, others, d, length)
            if hit is None:
                clear = d
                break
            tried.append((d, hit))
        if clear is not None:
            break
    if clear is None:
        said, keys = [], []
        for d, (w, m, o) in tried:
            past = "desk" if o.unit is S.DESK else o.key
            said.append(f"{S._local_way(node, d)} past {past} after {w:.1f}mm")
            if o.key is not None and o.key not in keys:
                keys.append(o.key)
        return False, gone, "no-straight-escape: " + "; ".join(dict.fromkeys(said)), tuple(keys)
    return True, gone, f"along {S._local_way(node, clear)}", ()


def volume(built):
    from aicad.kernel.faces import volume_props
    total = 0.0
    for b in [built, *_walk(built)]:
        if b.body is not None and not b.children:
            try:
                total += volume_props(b.body.shape).Mass()
            except Exception as err:  # noqa: BLE001 - a prototype: say so
                print(f"   (volume of {b.part.path} unread: {err})")
    return total


def _walk(b):
    for c in b.children.values():
        yield c
        yield from _walk(c)


def plan(node, profile, desk=False, tie="name", memo=True, lazy=False, at=None, log=print):
    """Greedy disassembly of `node`'s direct children. Returns a dict of the record. `memo`: a part that passed once
    is not re-tested until picked (monotone removability). `lazy`: a part that failed is re-tested only after one of
    the units its failure named (the tool's or the sweep's blockers) came off, or its companions changed (the
    directional blocking graph; sound for a tool blocked by a unit still there, a heuristic for a sweep whose
    candidate directions shrink as contacts go)."""
    ctx = Ctx(node, profile, desk, at)
    kids = {k: c for k, c in node.children.items()}
    cand = {k: c.part for k, c in kids.items() if not is_cable(c.part)}
    vols = {k: volume(c) for k, c in kids.items()}
    left = frozenset(ctx.cables)  # cables go on last: off first (verify leaves them out of every sweep)
    off, calls, call_s, rounds, stuck = [], 0, [], [], None
    passed = {}  # monotone: a part that came off once may come off later (memo)
    first_fail = {}
    log_calls = []  # (round, key, seconds, ok)
    blocked_by = {}  # lazy: key -> (blockers, gone) of its last failure
    t0 = time.perf_counter()
    while cand:
        ok_now, fails = [], {}
        for k in sorted(cand):
            if memo and k in passed:
                ok_now.append(k)
                continue
            if lazy and k in blocked_by:
                blk0, why0 = blocked_by[k]
                if blk0 and not (set(blk0) & left):
                    fails[k] = (why0 + " (not re-tested: its blockers remain)", blk0)
                    continue
            t = time.perf_counter()
            ok, gone, why, blk = try_off(ctx, cand[k], left)
            call_s.append(time.perf_counter() - t)
            log_calls.append((len(rounds) + 1, k, call_s[-1], ok))
            calls += 1
            if not ok:
                blocked_by[k] = (blk, why)
            if ok:
                passed[k] = why
                ok_now.append(k)
            else:
                fails[k] = (why, blk)
                first_fail.setdefault(k, (len(rounds), why))
        rounds.append({"remaining": len(cand), "removable": list(ok_now), "fails": fails})
        if not ok_now:
            stuck = {"round": len(rounds), "left": sorted(cand), "fails": fails}
            break
        key = {"name": lambda k: k, "rname": lambda k: tuple(-ord(ch) for ch in k),
               "volume": lambda k: (vols[k], k)}[tie]
        pick = min(ok_now, key=key)
        t = time.perf_counter()
        ok, gone, why, _ = try_off(ctx, cand[pick], left)  # its step as taken (its companions now)
        log_calls.append((len(rounds), pick + " (pick)", time.perf_counter() - t, ok))
        calls += 1
        if not ok:  # monotonicity broken: it passed earlier and not now
            log(f"  !! {pick} passed earlier ({passed[pick]}) and fails now: {why}")
            passed.pop(pick)
            continue
        comps = sorted(k for k in cand if k != pick and S._keys(node, cand[k], ctx.decl) <= gone)
        off.append((pick, why, comps))
        left = left | gone
        for k in [pick, *comps]:
            cand.pop(k)
            passed.pop(k, None)
    total = time.perf_counter() - t0
    return {"node": node.part.path, "children": len(kids), "candidates": len(kids) - len(ctx.cables & set(kids)),
            "cables": sorted(ctx.cables & set(kids)), "calls": calls, "total_s": total, "graph_s": ctx.graph_s,
            "per_call_s": (sum(call_s) / len(call_s)) if call_s else 0.0, "max_call_s": max(call_s, default=0.0),
            "off": off, "rounds": rounds, "log_calls": log_calls, "vols": vols, "stuck": stuck, "first_fail": first_fail, "ctx": ctx}


def reverify(rec, profile):
    """The found order verified by the real `states.verify` (one call, the whole order)."""
    ctx = rec["ctx"]
    parts = [ctx.node.children[k].part for k, _, _ in rec["off"]]
    decl = replace(ctx.decl, without=tuple(parts))
    t = time.perf_counter()
    v = S.verify(ctx.node, decl, profile, fixes=False)
    return v, time.perf_counter() - t


def report(rec, log=print):
    log(f"\n== {rec['node']}: {rec['children']} children ({rec['candidates']} not cables; cables off first: "
        f"{', '.join(rec['cables']) or 'none'})")
    log(f"   verify steps: {rec['calls']}, total {rec['total_s']:.1f}s, per call {rec['per_call_s']:.2f}s "
        f"(max {rec['max_call_s']:.1f}s), graph {rec['graph_s']:.1f}s; {common.load()}")
    for i, r in enumerate(rec["rounds"]):
        log(f"   round {i + 1}: {r['remaining']} left, removable: {', '.join(r['removable']) or 'NONE'}")
    log("   disassembly: " + "; ".join(f"{k} ({w}{', with ' + ', '.join(c) if c else ''})" for k, w, c in rec["off"]))
    log("   BUILD ORDER: " + " -> ".join(k for k, _, _ in reversed(rec["off"])))
    if rec["stuck"]:
        s = rec["stuck"]
        log(f"   STUCK at round {s['round']}: nothing of {', '.join(s['left'])} comes off")
        for k, (why, blk) in s["fails"].items():
            log(f"     {k}: {why} [blockers {', '.join(blk) or '-'}]")
    slow = sorted(rec["log_calls"], key=lambda x: -x[2])[:8]
    log("   slowest steps: " + "; ".join(f"r{r} {k} {t:.1f}s {'ok' if ok else 'fail'}" for r, k, t, ok in slow))
    by = {}
    for r, k, t, ok in rec["log_calls"]:
        by[k.split(" ")[0]] = by.get(k.split(" ")[0], 0.0) + t
    log("   seconds by part: " + ", ".join(f"{k} {t:.1f}" for k, t in sorted(by.items(), key=lambda x: -x[1])))
    log("   first failure of each part that failed at least once:")
    for k, (r, why) in sorted(rec["first_fail"].items(), key=lambda x: x[1][0]):
        log(f"     {k}: round {r + 1}: {why}")


if __name__ == "__main__":
    args = sys.argv[1:]
    desk = "--desk" in args
    tie = args[args.index("--tie") + 1] if "--tie" in args else "name"
    nomemo = "--nomemo" in args
    lazy = "--lazy" in args
    at_y = "--at-y" in args  # the root's own reach(y.bed.mount_taps) positions: Y at -150 and +150
    names = [a for a in args if not a.startswith("--") and a not in ("name", "rname", "volume")] or ["y", "x", "root"]
    res = common.router()
    stores = "--stores" in args
    if stores:  # as run_checks runs a check: one flat view, one graph, one unit reading per node per run
        from aicad.kernel.connections import _GRAPHS
        from aicad.kernel.measure import _UNITS
        from aicad.kernel.units import _VIEWS
        _GRAPHS.set({})
        _VIEWS.set({})
        _UNITS.set({})
    print(f"desk={desk} tie={tie} memo={not nomemo} lazy={lazy} stores={stores}")
    for n in names:
        node = res.built
        if n != "root":
            for part in n.split("."):
                node = node.children[part]
        at = None
        if at_y and n == "root":
            from aicad.access import any_of
            from aicad.core.units import mm
            y = res.built.part.y
            at = any_of([y.travel.to(-150 * mm), y.travel.to(150 * mm)])
        print(f"at={'any_of(y.travel.to(-150mm), y.travel.to(150mm))' if at is not None else None}")
        rec = plan(node, res.profile, desk=desk, tie=tie, memo=not nomemo, lazy=lazy, at=at)
        report(rec)
        if not rec["stuck"]:
            v, dt = reverify(rec, res.profile)
            print(f"   states.verify of the whole order: {'PASS' if v.ok else 'FAIL'} in {dt:.1f}s; {common.load()}"
                  + ("" if v.ok else f": index {v.index} {v.result.message[:400]}"))
        sys.stdout.flush()
