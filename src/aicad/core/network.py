"""A curve network's surface: the rings of a `Skin.network` (freeform round two, 2026-10-28).

A designer draws a freeform body as a few cross-section rings and a few guide curves running across them (a mouse's
foot and two levels, and its profile seen from the side and from the front), not as a formula. The surface through
such a network is the Gordon surface (Gordon, 1969, "Spline-blended surface interpolation through curve networks"):

    G = S_rings + S_guides - T

`S_rings` interpolates the rings along the guides' direction, `S_guides` the guides round the rings', and `T` the
points where they cross, by the same two interpolations: so G runs through every ring and every guide exactly. Here:

- each ring is a closed periodic cubic spline through its points (chord-length parameters), each guide an open one
  (not-a-knot; two points: a line); a ring of one point is a tip, every guide's end there, and a guide ending at a
  tip arrives square to its axis (the next ring's normal), so the skin closes smooth there;
- the crossings: for each ring and guide the nearest pair of points, refined; they must meet within `MEET` (else
  refused, naming the pair and how far apart), the guides cross every ring in the same order round it, and each
  guide crosses the rings in order;
- both families are re-parametrised to shared parameters (the mean of each crossing's fraction round or along), each
  curve stretched piecewise linearly between its crossings, so `S_rings` and `S_guides` meet the same grid;
- the interpolations: round the rings a periodic cubic spline through the guides' shared parameters, along the
  guides a not-a-knot cubic spline through the rings';
- the result is sampled as rings for `Skin` (`around` points each, `along` rings in all at least, every given ring
  among them at its own station, a tip as one point): the kernel skins them as any Skin's rings, with their caps,
  wall and cut.

Pure numpy and scipy (both imported here, when a network is built)."""
MEET = 0.05  # mm: a ring and a guide that cross must pass this close
SAMPLE = 240  # points along each curve for the nearest-pair search


class NetworkError(ValueError):
    """A network that cannot be skinned; the message says why (`Skin.network` rewords it as bad-feature-args)."""


def _ring_curve(points):
    import numpy as np
    from scipy.interpolate import CubicSpline

    p = np.asarray(points, float)
    if len(p) == 1:
        return lambda t: np.broadcast_to(p[0], (*np.shape(t), 3)).copy()
    closed = np.vstack([p, p[:1]])
    steps = np.linalg.norm(np.diff(closed, axis=0), axis=1)
    t = np.concatenate([[0.0], np.cumsum(steps)]) / steps.sum()
    spline = CubicSpline(t, closed, bc_type="periodic")
    return lambda s: spline(np.mod(s, 1.0))


def _guide_curve(points, ends=(None, None)):
    """The guide's spline; `ends` (start, end): at a tip the axis it closes round, along which the guide may not run
    as it arrives (its end tangent the last chord's, square to the axis: every guide arrives in the tip's tangent
    plane, so the skin closes smooth, not to a cone's point)."""
    import numpy as np
    from scipy.interpolate import CubicSpline

    p = np.asarray(points, float)
    steps = np.linalg.norm(np.diff(p, axis=0), axis=1)
    if (steps <= 1e-9).any():
        raise NetworkError("has two points in a row at the same place")
    t = np.concatenate([[0.0], np.cumsum(steps)]) / steps.sum()
    if len(p) == 2:
        return lambda s: p[0] + np.multiply.outer(np.asarray(s, float), p[1] - p[0])
    bc = []
    for k, axis in enumerate(ends):
        if axis is None:
            bc.append("not-a-knot")
            continue
        chord = (p[1] - p[0]) / (t[1] - t[0]) if k == 0 else (p[-1] - p[-2]) / (t[-1] - t[-2])
        flat = chord - np.dot(chord, axis) * np.asarray(axis)
        if np.linalg.norm(flat) < 1e-9:
            raise NetworkError("arrives at a tip along its axis: draw it reaching the tip across the axis")
        bc.append((1, flat * np.linalg.norm(chord) / np.linalg.norm(flat)))
    if "not-a-knot" in bc and len(p) == 3 and bc != ["not-a-knot", "not-a-knot"]:
        bc = [b if b != "not-a-knot" else (2, np.zeros(3)) for b in bc]  # three points: one clamped end, one free
    spline = CubicSpline(t, p, bc_type=tuple(bc) if bc != ["not-a-knot", "not-a-knot"] else "not-a-knot")
    return lambda s: spline(np.clip(s, 0.0, 1.0))


def _nearest(ring, guide, tip) -> tuple[float, float, float, object]:
    """(u, v, distance, point): where `ring` and `guide` come nearest (a tip ring: the guide's nearest point)."""
    import numpy as np
    from scipy.optimize import minimize

    vs = np.linspace(0.0, 1.0, SAMPLE)
    gp = guide(vs)
    if tip:
        p = ring(0.0)
        d = np.linalg.norm(gp - p, axis=1)
        k = int(np.argmin(d))
        res = minimize(lambda x: float(np.sum((guide(np.clip(x[0], 0, 1)) - p) ** 2)), [vs[k]], method="Nelder-Mead",
                       options={"xatol": 1e-10, "fatol": 1e-14})
        v = float(np.clip(res.x[0], 0, 1))
        return 0.0, v, float(np.linalg.norm(guide(v) - p)), p
    us = np.linspace(0.0, 1.0, SAMPLE, endpoint=False)
    rp = ring(us)
    d = np.linalg.norm(rp[:, None, :] - gp[None, :, :], axis=2)
    i, k = np.unravel_index(int(np.argmin(d)), d.shape)
    res = minimize(lambda x: float(np.sum((ring(x[0]) - guide(np.clip(x[1], 0, 1))) ** 2)), [us[i], vs[k]],
                   method="Nelder-Mead", options={"xatol": 1e-10, "fatol": 1e-14, "maxiter": 2000})
    u, v = float(np.mod(res.x[0], 1.0)), float(np.clip(res.x[1], 0, 1))
    a, b = ring(u), guide(v)
    return u, v, float(np.linalg.norm(a - b)), (a + b) / 2


def _piecewise(xs, ys):
    """The piecewise linear map through (xs, ys), both rising."""
    import numpy as np

    return lambda x: np.interp(x, xs, ys)


def gordon(rings: tuple, guides: tuple, around: int, along: int) -> list:
    """The network's rings for a `Skin` (the module's docstring): a list of rings, each `around` points (x, y, z) in
    mm, or one point (a tip)."""
    import numpy as np
    from scipy.interpolate import CubicSpline

    tips = [len(r) == 1 for r in rings]
    if all(tips):
        raise NetworkError("needs at least one ring that is not a tip")
    ring_c = [_ring_curve(r) for r in rings]

    def axis(k, nxt):  # a tip's axis: the next ring's normal (Newell's), out of the body toward the tip
        if not tips[k]:
            return None
        ring = np.asarray(rings[nxt], float)
        d = np.sum(np.cross(ring, np.roll(ring, -1, axis=0)), axis=0)
        if np.linalg.norm(d) < 1e-12:
            d = np.asarray(rings[k][0], float) - ring.mean(axis=0)
        d = d / np.linalg.norm(d)
        return d if np.dot(d, np.asarray(rings[k][0], float) - ring.mean(axis=0)) > 0 else -d

    first, last = axis(0, 1), axis(len(rings) - 1, len(rings) - 2)
    guide_c = []
    for j, g in enumerate(guides):
        ends = tuple(a if a is not None and np.linalg.norm(np.asarray(end, float) - np.asarray(rings[k][0], float))
                     <= MEET else None for a, end, k in ((first, g[0], 0), (last, g[-1], len(rings) - 1)))
        try:
            guide_c.append(_guide_curve(g, ends))
        except NetworkError as err:
            raise NetworkError(f"guide {j} {err}") from None
    m, n = len(rings), len(guides)
    u = np.zeros((m, n))
    v = np.zeros((m, n))
    x = np.zeros((m, n, 3))
    for i in range(m):
        for j in range(n):
            u[i, j], v[i, j], gap, x[i, j] = _nearest(ring_c[i], guide_c[j], tips[i])
            if gap > MEET:
                raise NetworkError(f"guide {j} passes {gap:.3g}mm from ring {i}: every guide crosses every ring (to "
                                   f"{MEET:g}mm); run the guide through a point of the ring")
    for j in range(n):
        if not all(b > a + 1e-9 for a, b in zip(v[:, j], v[1:, j])):
            raise NetworkError(f"guide {j} does not cross the rings in order (ring 0 first): draw it from the first "
                               "ring to the last")
    full = [i for i in range(m) if not tips[i]]
    frac = np.zeros((m, n))
    for i in full:
        frac[i] = np.mod(u[i] - u[i, 0], 1.0)
        if not all(b > a + 1e-9 for a, b in zip(frac[i], frac[i, 1:])):
            raise NetworkError(f"the guides cross ring {i} out of order: list them in the order they cross every "
                               "ring, the way round the rings run")
    ubar = np.append(frac[full].mean(axis=0), 1.0)
    vbar = v.mean(axis=1)
    vbar = (vbar - vbar[0]) / (vbar[-1] - vbar[0])

    def ring_at(i, s):  # ring i at shared parameters s (0 to 1 round)
        if tips[i]:
            return ring_c[i](s)
        phi = _piecewise(ubar, np.append(frac[i], 1.0))
        return ring_c[i](u[i, 0] + phi(s))

    def guide_at(j, t):  # guide j at shared parameters t (0 to 1 along)
        return guide_c[j](_piecewise(vbar, v[:, j])(t))

    # the samples: `around` round; along, every ring's station and the steps between them shared out by length
    us = np.arange(around) / around
    counts = [max(1, round(along * (b - a))) for a, b in zip(vbar, vbar[1:])]
    ts = [vbar[0]]
    for a, b, k in zip(vbar, vbar[1:], counts):
        ts += [a + (b - a) * q / k for q in range(1, k + 1)]
    ts = np.array(ts)
    rings_grid = np.array([ring_at(i, us) for i in range(m)])  # (m, around, 3)
    guides_grid = np.array([guide_at(j, ts) for j in range(n)])  # (n, len(ts), 3)
    along_v = CubicSpline(vbar, rings_grid, axis=0, bc_type="not-a-knot" if m > 2 else "natural")
    s_rings = along_v(ts)  # (len(ts), around, 3)
    round_u = CubicSpline(ubar, np.concatenate([guides_grid, guides_grid[:1]], axis=0), axis=0, bc_type="periodic")
    s_guides = np.transpose(round_u(us), (1, 0, 2))  # (len(ts), around, 3)
    cross = CubicSpline(vbar, x, axis=0, bc_type="not-a-knot" if m > 2 else "natural")(ts)  # (len(ts), n, 3)
    t_both = CubicSpline(ubar, np.concatenate([cross, cross[:, :1]], axis=1), axis=1, bc_type="periodic")(us)
    surface = s_rings + s_guides - t_both
    out = []
    station = {int(np.argmin(np.abs(ts - vb))): i for i, vb in enumerate(vbar)}
    for k, ring in enumerate(surface):
        i = station.get(k)
        if i is not None and tips[i]:
            out.append(tuple(float(c) for c in rings[i][0]))
        elif i is not None:
            out.append([tuple(float(c) for c in p) for p in rings_grid[i]])  # a given ring exactly
        else:
            out.append([tuple(float(c) for c in p) for p in ring])
    return out

