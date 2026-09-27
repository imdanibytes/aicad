"""The recorded part tree as plain, JSON-ready data (plan 1d Task 2): what
the IDE shows as the outline of a build, and what `BuildResult.tree` holds.

It reads what recording registered and never records anything itself, so it
also works on the *partial* tree a failed `build()` leaves: a part whose
`build()` raised shows what it had registered before the error (see
`Part._partial`) and carries `"incomplete": true`. That is the part that
failed and each ancestor whose own `build()` was interrupted by it. A child
registered but never recorded shows no features, ports or children.

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.core.graph import Feature
from aicad.core.part import Part, Port
from aicad.errors import _plain
from aicad.process import material_of, process_of
from aicad.profile import Profile


def part_state(part: Part) -> tuple[list[Feature], dict[str, Part], dict[str, Port], bool]:
    """`(features, children, ports, incomplete)` of `part` as recorded: its
    live state when recorded, what a failed record had registered (and
    `incomplete`), or nothing when it was never recorded."""
    if part.__dict__.get("_recorded"):
        return list(part._features), dict(part._children), dict(part._ports), False
    partial = part.__dict__.get("_partial")
    if partial is not None:
        features, children, ports = partial
        return list(features), dict(children), dict(ports), True
    return [], {}, {}, False


def _port(port: Port) -> dict:
    out = {"name": port.name, "path": str(port), "face": str(port.ref)}
    if port.via is not None:
        out["via"] = str(port.via)
    if port.hardware is not None:
        out["hardware"] = str(port.hardware)
    out["source"] = port.__dict__.get("_source")
    return out


def _feature(feature: Feature) -> dict:
    return {
        "name": feature.name,
        "path": feature.path,
        "type": type(feature).__name__,
        "source": feature._source,
        "roles": list(type(feature).ROLES),
    }


def part_tree(part: Part, profile: Profile | None = None) -> dict:
    """`{path, class, source, params, process, material, ports, features,
    children}` for `part` and its descendants, in registration order, plus
    `"incomplete": true` on a part whose `build()` raised. `process` and
    `material` are the part's effective ones under `profile` (default
    `Profile()`): `{"value", "inherited", "from"}`, `from` being `"own"`,
    the ancestor's path or `"project"`, and a material's also has its
    `density` (None when the name is unknown). `params` maps each name to its structured
    value (`{"value": 2.0, "unit": "mm"}`, or a catalog item's name); a port
    is `{name, path, face, via?, hardware?, source}` (`via`: the child port
    a forwarded port re-exposes); a feature `{name, path, type, source,
    roles}`. Sources are absolute `file.py:LINE`: the class statement for a
    part, the creating line for a feature or port."""
    profile = profile if profile is not None else Profile()
    features, children, ports, incomplete = part_state(part)
    out = {
        "path": part.path,
        "class": type(part).__name__,
        "source": part._source,
        "params": {name: _plain(value) for name, value in part.params().items()},
        "process": process_of(part, profile, strict=False).to_dict(),
        "material": material_of(part, profile, strict=False).to_dict(),
        "ports": [_port(p) for p in ports.values()],
        "features": [_feature(f) for f in features],
        "children": [part_tree(c, profile) for c in children.values()],
    }
    if incomplete:
        out["incomplete"] = True
    return out
