"""Several bodies inside one part, and surfaces: how a shape no single run of adds and cuts can make is said.

A part's build works on its body. A feature marked `.apart()` starts a body of its own beside it, solid or surface, and
every later feature acts on the body whose faces it names (`.within(feature)` says so for one that names none). A
`Combine` brings a body back: added, cut away, or only what both share. A `Trim` cuts a body by a surface and keeps one
side; `Thicken` and `Knit` make a solid of surfaces. The part still ends as one solid: a body left apart is an error."""
from aicad.core.graph import Feature, ModelError, Ref, bad_feature_args
from aicad.core.units import Quantity, to_mm, value_text


def _bodies(feature: Feature, value: object, what: str) -> tuple:
    items = tuple(value) if isinstance(value, (list, tuple)) else (value,)
    for item in items:
        if not isinstance(item, Feature):
            raise bad_feature_args(f"{what} takes a feature made .apart() (or a Surface), got {value_text(item)}",
                                   feature._source)
    return items


class Surface(Feature):
    """A surface: a body of no thickness, always apart. `surface` is its one face (its `+` side is the side its normal
    points to). It trims a body (`Trim`), is made solid (`Thicken`), or is one face of a solid (`Knit`)."""

    ROLES = ("surface",)
    _apart = True

    def __init__(self, points: list):
        """The smooth surface through a grid of points, `points[i][j]` = (x, y, z) in the part's axes. Its + side is
        i x j."""
        super().__init__()
        rows = [list(row) for row in points] if isinstance(points, (list, tuple)) else []
        if len(rows) < 2 or len({len(r) for r in rows}) != 1 or len(rows[0]) < 2:
            raise bad_feature_args("Surface takes a grid of points, at least 2 x 2, every row as long", self._source)
        self.grid = tuple(tuple(tuple(to_mm(c, f"Surface point [{i}][{j}]", self._source) for c in p)
                                for j, p in enumerate(row)) for i, row in enumerate(rows))

    @classmethod
    def height(cls, z, x: tuple, y: tuple, *, n: int = 9) -> "Surface":
        """The surface z(x, y) over the rectangle `x` = (x0, x1), `y` = (y0, y1), read at n x n points; + is up."""
        (x0, x1), (y0, y1) = x, y
        xs, ys = ([a + (b - a) * (i / (n - 1)) for i in range(n)] for a, b in ((x0, x1), (y0, y1)))
        return cls([[(u, v, z(u, v)) for v in ys] for u in xs])


class Offset(Feature):
    """The surface lying `d` off a face of a body (out of it, d > 0), always apart: `surface`."""

    ROLES = ("surface",)
    _apart = True

    def __init__(self, ref: Ref, d: Quantity):
        super().__init__()
        if not isinstance(ref, Ref):
            raise bad_feature_args(f"Offset takes a face, got {value_text(ref)}", self._source)
        self.ref, self.d = ref, to_mm(d, "Offset d", self._source)

    def inputs(self) -> list:
        return self.ref.refs()


class Combine(Feature):
    """Bring the body of `tool` (made `.apart()`) into the part's body, or into `into`'s: `how="add"`, `"cut"` (the
    tool taken away) or `"common"` (only what both hold). Every face keeps its own name, the tool's too: after a cut,
    `core.side` names the walls the core left."""

    HOWS = ("add", "cut", "common")

    def __init__(self, tool: Feature, how: str = "add", *, into: Feature | None = None):
        super().__init__()
        if how not in self.HOWS:
            raise bad_feature_args(f"Combine how= is one of {', '.join(self.HOWS)}, got {value_text(how)}", self._source)
        (self.tool,) = _bodies(self, tool, "Combine")
        self.how = how
        if into is not None:
            self.within(into)

    def taken(self) -> tuple:
        """The bodies it uses up."""
        return (self.tool,)


class Trim(Feature):
    """Cut the part's body (or `into`'s) by a surface right across it and keep one side: `keep="below"`, the side the
    surface's normal points away from, or `"above"`. The new face keeps the surface's name."""

    def __init__(self, by: Feature, keep: str = "below", *, into: Feature | None = None):
        super().__init__()
        if keep not in ("below", "above"):
            raise bad_feature_args(f'Trim keep= is "below" or "above" the surface, got {value_text(keep)}', self._source)
        (self.by,) = _bodies(self, by, "Trim")
        self.keep = keep
        if into is not None:
            self.within(into)

    def taken(self) -> tuple:
        return (self.by,)


class Thicken(Feature):
    """A solid of a surface: `t` thick on its + side (its - side for t < 0). Faces: the surface's own, `offset` and
    `side`."""

    ROLES = ("offset", "side")

    def __init__(self, surface: Feature, t: Quantity):
        super().__init__()
        (self.surface,) = _bodies(self, surface, "Thicken")
        self.t = to_mm(t, "Thicken t", self._source)
        if self.t == 0:
            raise bad_feature_args("Thicken t is not 0", self._source)

    def taken(self) -> tuple:
        return (self.surface,)


class Knit(Feature):
    """The solid that surfaces enclose, sewn along the edges they share. Every face keeps its surface's name."""

    def __init__(self, surfaces: list, *, gap: Quantity | None = None):
        super().__init__()
        self.surfaces = _bodies(self, surfaces, "Knit")
        self.gap = 1e-3 if gap is None else to_mm(gap, "Knit gap", self._source)

    def taken(self) -> tuple:
        return self.surfaces


def home_of(feature: Feature, homes: dict, main: object = None) -> object:
    """The body `feature` acts on: itself when it starts one, else the one `.within()` names, else the one whose faces
    it names (`homes`: feature -> the body it went into), else the part's (`main`)."""
    if feature._apart:
        return feature
    if feature._within is not None:
        return homes.get(feature._within, main)
    named = {homes.get(ref.node, main) for ref in feature.inputs()
             if isinstance(ref, Ref) and isinstance(ref.node, Feature)}
    apart = {h for h in named if h is not main}
    if len(apart) > 1 or (apart and main in named):
        names = " and ".join(sorted("the part's body" if h is main else str(h) for h in named))
        raise ModelError(f"names faces of two bodies, {names}: say which it works on with .within(<feature>), or "
                         "Combine them first", path=feature.path, code="two-bodies", source=feature._source)
    return next(iter(apart), main)
