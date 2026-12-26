"""The making kit's checks measured (`aicad.kits.making.route_ok`), each off one run of the route (`run_of`)."""
import math

import numpy as np

from aicad.analysis.kernel.backbone_reader import part_modulus
from aicad.checks import FAIL, PASS
from aicad.kernel.common import find_node
from aicad.kernel.measure.base import check_result
from aicad.kits.making.clamping import MOST, Clamping
from aicad.kits.making.kernel.carried_out import CLEAR, LEFT, UNREAD, Run
from aicad.kits.making.kernel.inside_corners import left_round
from aicad.kits.making.kernel.piece import Workpiece
from aicad.kits.making.removal import MAYBE, SURE, dilate, erode
from aicad.kits.making.setup_case import SetupCase, setup_case
from aicad.kits.making.bricks import Bricks, lines
from aicad.run_context import active_case

SHOWN = 3  # faces a message tells apart
LIFT = 0.3  # x the cutting force across: along the spindle, either way (a milling cutter's axial share, typical)
AROUND = 8  # directions across the spindle a cut may push
SPOTS = 24  # points of a setup's cuts the part's give is read at
BRICKS = 6000  # at most, in a give's model
POISSON = 0.33
PATCH = 0.25  # x a mill's diameter: the radius of the patch it presses on. A push on one point has no give to read: it
# grows without end as the bricks get smaller
CORE = 0.8  # x: the solid rod a fluted cutter bends as, over its diameter (Mitsubishi Materials' rule)


def piece_of(node, decl, profile) -> Workpiece:
    """The piece the route makes, read once per build."""
    built = find_node(node, decl.part)
    if "_making_piece" not in built.__dict__:
        built.__dict__["_making_piece"] = Workpiece(built, profile)
    return built.__dict__["_making_piece"]


def run_of(node, decl, call, sense: str = SURE) -> Run:
    """The route's run on its part, made once per build and `sense`."""
    built = find_node(node, decl.part)
    memo = built.__dict__.setdefault("_making_runs", {})
    key = (id(decl.route), sense)
    if key not in memo:
        memo[key] = Run(piece_of(node, decl, call.profile), decl.route, call.profile, sense)
    return memo[key]


# --- every face is made ---------------------------------------------------------------------------------------------


def _why(run, bad) -> str:
    """What stops each setup's mills at the points `bad` of a face: the nearest to reaching it, in words."""
    p, n = run.p[bad], run.pn[bad]
    pick = np.linspace(0, len(p) - 1, min(len(p), 40)).astype(int)
    p, n = p[pick], n[pick]
    best = None
    for stage in run.stages:
        if int(run.pf[bad[0]]) not in stage.mine:
            continue
        facing = n @ stage.turn[2]
        g = stage.grid
        level = facing > 0.95
        off = (p + np.where(level[:, None], 0.0, run.slack) * n) @ stage.turn.T
        ci, cj, _ = g.cells(off)
        over = stage.part[cj, ci] > off[:, 2] + 2 * run.h
        if (facing < -0.05).all() or over.all():
            say = (3, 0.0, f"{stage.setup.name} ({stage.setup.way}): the part itself is over it")
            best = say if best is None or say[:2] < best[:2] else best
            continue
        for t, cut, _ in stage.cuts:
            tool, r = t.tool, t.tool.d / 2 - run.spread
            k = int(math.ceil(max(r, 0) / g.h)) + 1
            need_out, no_fit, on = 0.0, 0, "the part"
            body = {w: np.max([dilate(m, rr + run.spread + (CLEAR if w == "a clamp" else 0.0), g.h) - z
                               for rr, z, _ in tool.body()] or [g.empty()], axis=0)
                    for w, m in (("the part", stage.left), ("a clamp", stage.fixed))}
            for m in np.flatnonzero(~over):
                j0, j1, i0, i1 = max(cj[m] - k, 0), cj[m] + k + 1, max(ci[m] - k, 0), ci[m] + k + 1
                yy, xx = np.mgrid[j0:min(j1, g.ny), i0:min(i1, g.nx)]
                near = np.hypot(yy - cj[m], xx - ci[m]) * g.h <= max(r, 0.0)
                win = (slice(j0, min(j1, g.ny)), slice(i0, min(i1, g.nx)))
                ok = near & (cut.free[win] <= off[m, 2] + 0.05)
                if not ok.any():
                    no_fit += 1
                    continue
                short = {w: np.where(ok, b[win] - off[m, 2], np.inf).min() for w, b in body.items()}
                worst = max(short, key=short.get)
                if short[worst] > need_out:
                    need_out, on = float(short[worst]), worst
            who = f"{stage.setup.name}: the {tool.name}"
            if no_fit:
                say = (2, tool.d, f"{who} doesn't fit there (Ø{tool.d:g}mm)")
            elif need_out > 0:
                longer = math.ceil(need_out)
                say = (1, need_out, f"{who}'s holder meets {on}: it needs {longer}mm more out of its holder "
                                    f"({tool.out + longer:g}mm)")
            else:
                say = (0, 0.0, f"{who} gets there only with less stock left round it: another pass or tool order")
            best = say if best is None or say[:2] < best[:2] else best
    return best[2] if best is not None else "no setup that makes it has a milling cutter"


def _finer(run) -> str:
    return f"making.route(..., fine={run.h / 2:g}*mm)"


def run_made(node, decl, call):
    run = run_of(node, decl, call)
    said, unread = [], []
    for i in run.stock.unsaid:
        said.append(f"what stands on {run.piece.name(i)} before it is cut isn't said: self.machined(..., allowance=, varies=)")
    for i in run.unread_blank:
        said.append(f"{run.piece.name(i)} is marked machined and is neither flat nor round, so its stock isn't modelled")
    left = [(i, bad) for i, (v, bad) in run.state.items() if v in (LEFT, UNREAD)]
    maybe = run_of(node, decl, call, MAYBE) if left else None
    bores = _bores_left(run)
    in_bores = {i for i, _ in left if _on_left_bore(run, i, bores)}
    place = None
    for i, bad in left:
        if i in in_bores:
            continue
        could = maybe.state[i][0] not in (LEFT, UNREAD)
        if could and run.state[i][0] == UNREAD:
            unread.append(run.piece.name(i))
            continue
        place = run.p[bad[0]] if place is None else place
        said.append(f"whether {run.piece.name(i)} is made is too close to tell at fine={run.h:g}mm: {_finer(run)} reads it closer"
                    if could else f"{run.piece.name(i)} isn't made: {_why(run, bad)}")
    for b in bores:
        place = b.at if place is None else place
        said.append(f"{b.name} isn't {'tapped' if b.drilled else 'drilled'}: "
                    + _why_bore(run, b))
    for c, leaves, setup, tool in left_round(run):
        place = c.at if place is None else place
        said.append(_corner_said(run, c, leaves, setup, tool))
    scrap = _scrap(run)
    if scrap is not None and not said:
        place = scrap[1]
        said.append(f"{scrap[0]:.0f}mm³ of the blank is left standing off the part")
    made = f"{len(run.needed)} faces and {len(run.bores)} holes in {len(run.stages)} setups"
    if said:
        more = f"; and {len(said) - SHOWN} more" if len(said) > SHOWN else ""
        return check_result(node, decl, FAIL, f"{decl.label}: {'; '.join(said[:SHOWN])}{more}", measured=f"{len(said)} not made",
                       expected="every face made", code="route-not-made",
                       location=None if place is None else run.piece.node.to_world(tuple(place)))
    text = f"{decl.label}: {made}, to within {run.slack:g}mm of each wall"
    if unread:
        text += (f"; not decided at fine={run.h:g}mm: {', '.join(unread[:SHOWN])}"
                 + (f" and {len(unread) - SHOWN} more" if len(unread) > SHOWN else "") + f" ({_finer(run)})")
    return check_result(node, decl, PASS, text, warns="route-unread" if unread else None)


def _corner_said(run, c, leaves, setup: str, tool) -> str:
    where = (f"the r{c.r:g}mm corner {run.piece.name(c.a)}" if c.r else
             f"the sharp inside corner of {run.piece.name(c.a)} and {run.piece.name(c.b)}")
    if leaves is None:
        return f"{where} isn't made: no setup looks along it or down on it"
    return (f"{where} isn't made: {setup}'s {tool.name} leaves r{leaves:g}mm there"
            + (", and no turning cutter leaves it sharp: round it" if not c.r and leaves == tool.d / 2 else
               f", so a cutter that leaves r{c.r:g}mm or less"))


def _bores_left(run) -> list:
    """The holes neither drilled nor swept by a mill, and those that want a tap and got none."""
    out = []
    for b in run.bores:
        rel = run.p - b.at
        t = rel @ b.way
        off = np.linalg.norm(rel - t[:, None] * b.way, axis=1)
        wall = (np.abs(off - b.d / 2) <= 0.1) & (t >= -0.1) & (t <= b.depth + 0.1)
        milled = b.drilled is None and wall.any() and run.done[wall].mean() > 0.5
        if (b.drilled is None and not milled) or (b.thread is not None and b.tapped is None):
            out.append(b)
    return out


def _why_bore(run, b) -> str:
    """What stops the hole's drill, or its tap once it is drilled; with no drill of its size, what stops the mills."""
    kind = "tap" if b.drilled else "drill"
    if b.why[kind]:
        return b.why[kind][-1]
    none = f"no setup has a Ø{(b.thread if b.drilled else b.d):g}mm {kind} along its axis"
    bad = np.flatnonzero(_on_bore(run.p, b) & ~run.done)
    return f"{none}, and to mill it, {_why(run, bad)}" if len(bad) and not b.drilled else none


def _on_bore(p, b):
    """Which of the points `p` lie on or in the hole `b`."""
    rel = p - b.at
    return np.linalg.norm(rel - (rel @ b.way)[:, None] * b.way, axis=1) <= b.d / 2 + 0.1


def _on_left_bore(run, i: int, bores) -> bool:
    p = run.p[run.pf == i]
    return any(_on_bore(p, b).all() for b in bores)


def _scrap(run) -> tuple | None:
    """`(volume, where)` of blank left further than the slack from the finished part, None: none worth naming."""
    from scipy.ndimage import distance_transform_edt

    far = distance_transform_edt(~run.solid, sampling=run.h) > run.slack + 2 * run.h
    left = run.blocks.full & run.raw & far
    volume = float(left.sum()) * run.h ** 3
    if volume < 1.0:
        return None
    return volume, run.blocks.origin + run.h * np.argwhere(left)[0]


# --- a setup holds the part -----------------------------------------------------------------------------------------


def _stage(run, name: str) -> tuple:
    return next((k, s) for k, s in enumerate(run.stages) if s.setup.name == name)


def _case(node, decl, run, k: int, stage) -> SetupCase:
    part = find_node(node, decl.part).part
    return setup_case(stage.setup, part, stage, _loads(run, k, stage), standing(run, k))


def _loads(run, k: int, stage) -> list:
    """`[(force, point, tool)]`: each cut this setup makes, at the furthest points it makes it."""
    out, up = [], stage.turn[2]
    for t, _, swept in stage.cuts:
        p = run.p[run.swept(stage, slice(None), run.slack, swept) & (run.by == k)]
        if not len(p):
            continue
        ends = sorted({int(np.argmax(p @ d)) for d in _directions(stage.turn)})
        for at in p[ends]:
            for a in range(AROUND):
                turn = 2 * math.pi * a / AROUND
                across = math.cos(turn) * stage.turn[0] + math.sin(turn) * stage.turn[1]
                out += [(t.force * (across + s * LIFT * up), at, t) for s in (-1, 1)]
    for t in stage.setup.tools:
        if t.tool.kind == "drill":
            out += [(-t.force * up, b.at, t) for b in run.bores
                    if b.drilled == stage.setup.name and abs(b.d - t.tool.d) < 0.06]
    return out


def _directions(turn) -> list:
    return [np.array([x, y, z]) @ turn for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-0.5, 1) if x or y]


def run_held(node, decl, call):
    run = run_of(node, decl, call)
    k, stage = _stage(run, decl.setup)
    if stage.wrong:
        return check_result(node, decl, FAIL, f"{decl.label}: {'; '.join(stage.wrong)}", code="route-not-held")
    rough = [said for said, way in stage.rough if k > 0 and run.makes_along(k, way)]
    warns = "rough-datum" if rough else None
    case = _case(node, decl, run, k, stage)
    if not case.cuts:
        return check_result(node, decl, PASS, f"{decl.label}: it cuts nothing in this setup, so there is no force to hold",
                       warns=warns)
    ends = np.array(run.box).mean(axis=0)
    hold = Clamping(case.contacts, case.clamps, centre=tuple(ends))
    margin, at, tool = min(((hold.margin(f, p), tuple(p), t) for f, p, t in case.cuts), key=lambda r: r[0])
    shown = "over 100 x" if margin >= MOST / 100 else f"{margin:.1f} x"
    text = (f"{decl.label}: {shown} the {tool.tool.name}'s {tool.force:g}N at its worst point, friction "
            f"{stage.setup.hold.friction:g}")
    if warns:
        text += (f"; {' and '.join(rough)}, which places the part here, is still as the blank had it after an earlier "
                 f"setup had already cut: what this setup makes is off the earlier faces by as much as the blank varies")
    ok = margin >= decl.safety
    if not ok:
        need = decl.safety / margin if margin > 0 else None
        text += f", under the {decl.safety:g} x asked: " + (
            f"about {need:.1f} x the clamp force, or a lighter cut" if need else
            "the clamps can't balance this push at any force it takes: add a stop or another clamp")
    return check_result(node, decl, PASS if ok else FAIL, text, measured=shown, expected=f">= {decl.safety:g} x",
                   code=None if ok else "route-not-held", location=None if ok else run.piece.node.to_world(at), warns=warns)


# --- it is stiff enough ---------------------------------------------------------------------------------------------


def standing(run, k: int):
    """`points -> bool`: where there is material at the end of setup `k`, a skin the maps can't tell from a face left
    out."""
    tops = [(s.turn, s.grid, erode(np.where(np.isfinite(s.left), s.left, -1e9), run.slack, run.h))
            for s in run.stages[:k + 1]]

    def inside(points):
        at = np.rint((points - run.blocks.origin) / run.h).astype(int)
        ok = ((at >= 0) & (at < run.solid.shape)).all(axis=1)
        at = np.where(ok[:, None], at, 0)
        solid, raw = run.solid[tuple(at.T)] & ok, run.raw[tuple(at.T)] & ok
        for turn, grid, low in tops:
            q = points @ turn.T
            i, j, on = grid.cells(q)
            raw &= ~(on & (q[:, 2] > low[np.clip(j, 0, grid.ny - 1), np.clip(i, 0, grid.nx - 1)]))
        return solid | raw

    return inside


def model_of(run, k: int, inside, young: float) -> Bricks:
    """The part at the end of setup `k` as bricks where there is material (`inside`: points -> bool), held where the
    setup holds it."""
    lo, hi = run.box
    flat = np.abs(run.tri_n) > 1 - 1e-9
    marks = [np.unique(run.tris[flat[:, a], 0, a].round(4)) for a in range(3)]
    size = max(float((hi - lo).max()) / 40, 1.0)
    while True:
        axes = [lines(marks[a], lo[a], hi[a], size, max(size / 4, 0.8)) for a in range(3)]
        steps = [a[:-1, None] + np.diff(a)[:, None] * np.array([1 / 6, 0.5, 5 / 6]) for a in axes]
        n = [len(s) for s in steps]
        x, y, z = np.meshgrid(*(s.ravel() for s in steps), indexing="ij")
        got = inside(np.column_stack([x.ravel(), y.ravel(), z.ravel()])).reshape(n[0], 3, n[1], 3, n[2], 3)
        full = got.mean(axis=(1, 3, 5)) >= 0.5
        if full.sum() <= BRICKS:
            break
        size *= 1.15
    stage = run.stages[k]
    along = int(np.argmax(np.abs(stage.turn[2])))
    fixed = [(p[:: max(len(p) // 400, 1)], (0, 1, 2) if every else (along,)) for p, every in stage.patches]
    return Bricks(*axes, full, young, POISSON, fixed)


def bend(t, force: float, up: float = 0.0) -> float:
    """How far the tip of the route's tool `t` gives (mm) under a push of `force` (N) square to it, `up` mm above its tip: a rod
    held at the holder's face, its flutes and its neck."""
    tool = t.tool
    flutes, neck = (math.pi * d ** 4 / 64 for d in (CORE * tool.d, tool.shank or tool.d))
    far = max(tool.out - up, 0.0)  # from the holder to the push
    past = max(far - (tool.out - tool.flute), 0.0)  # of that, along the flutes
    sag = past ** 3 / (3 * flutes) + (far ** 3 - past ** 3) / (3 * neck)
    lean = past ** 2 / (2 * flutes) + (far ** 2 - past ** 2) / (2 * neck)
    return force / t.young * (sag + lean * up)


def _apart(p, n: int) -> np.ndarray:
    """`n` of the points, each the furthest from those before it."""
    pick = [0]
    d = np.linalg.norm(p - p[0], axis=1)
    while len(pick) < min(n, len(p)) and d.max() > 1e-6:
        pick.append(int(d.argmax()))
        d = np.minimum(d, np.linalg.norm(p - p[pick[-1]], axis=1))
    return np.array(pick)


def gives(run, k: int, inside, young: float) -> list:
    """`[(total, part's, tool's, point index, tool)]` over the setup's milled faces: the most the
    part gives along the face's normal, whichever way the force points, under the mill that cuts it to size, the first to get there, and that mill's own."""
    stage = run.stages[k]
    mine = np.flatnonzero((run.by == k) & ~run.bored)
    by = np.full(len(mine), -1)
    for m, (_, _, swept) in reversed(list(enumerate(stage.cuts))):
        by[run.swept(stage, mine, run.slack, swept)] = m
    mine, by = mine[by >= 0], by[by >= 0]
    if not len(mine):
        return []
    model, out = model_of(run, k, inside, young), []
    for i in _apart(run.p[mine], SPOTS):
        t = stage.cuts[by[i]][0]
        p, n = run.p[mine[i]], run.pn[mine[i]]
        # by reciprocity, how far a push any way moves this point along n is how far a push along n moves it that way:
        # so one solve gives the worst way for the cut's force to point
        d = stage.turn @ model.pushed(model.around(p, PATCH * t.tool.d), n)
        u = t.force * float(math.hypot(d[0], d[1]) + LIFT * abs(d[2]))
        tip = bend(t, t.force) if abs(n @ stage.turn[2]) < 0.95 else 0.0  # a face square to the spindle: pushed along it
        out.append((u + tip, u, tip, int(mine[i]), t))
    return out


def run_stiff(node, decl, call):
    run = run_of(node, decl, call)
    k, stage = _stage(run, decl.setup)
    if stage.wrong:
        return check_result(node, decl, FAIL, f"{decl.label}: not read, as the setup doesn't hold the part", code="route-not-held")
    case = _case(node, decl, run, k, stage)
    token = active_case.set(case)
    try:
        young = part_modulus(run.piece.bodies[0].node.part, call.profile)
    finally:
        active_case.reset(token)
    if young is None:
        return check_result(node, decl, FAIL, f"{decl.label}: its material has no modulus here, so its give can't be read",
                       code="missing-input")
    rows = gives(run, k, case.stands, float(young[0]))
    limit = stage.setup.gives
    if not rows:
        return check_result(node, decl, PASS, f"{decl.label}: no mill makes a face in this setup")
    total, part, tip, i, t = max(rows, key=lambda r: r[0])
    text = (f"{decl.label}: {run.piece.name(int(run.pf[i]))} and the {t.tool.name} give {total:.3f}mm under its {t.force:g}N "
            f"(the part {part:.3f}, the tool {tip:.3f})")
    ok = total <= limit
    if not ok:
        text += (f", over {limit:g}mm: " + ("hold the part nearer this face, leave more stock behind it until later, or "
                                           "cut lighter" if part > tip else "a stouter or shorter tool, or a lighter cut"))
    return check_result(node, decl, PASS if ok else FAIL, text, measured=f"{total:.3f}mm", expected=f"<= {limit:g}mm",
                   code=None if ok else "route-gives", location=None if ok else run.piece.node.to_world(tuple(run.p[i])))
