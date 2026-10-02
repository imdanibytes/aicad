"""Comparing options (M2d §4, Task 7): the pure half of `aicad compare`.

An **option** is one design to compare: a name, a part file (`:Class`
allowed) and its overrides (`"KEY=VALUE"` strings), so one file may be
several options. `parse_option` reads the CLI's `--option "NAME FILE [-o
K=V ...]"` (shell-quoted); `named` names the options given without one
after their file's stem (a second of the same stem gets `-2`, then `-3`);
`options_from` checks a request's list (`[{"name", "file", "overrides"}]`)
and needs two or more options. Each mistake is an `OptionError`
(`bad-request`).

The action (`aicad.actions`, `compare`) builds each option, measures its
box and mass and renders it; then, here:

- `numbers(reply)`: the key numbers of one option, from `{"result":
  BuildResult.to_dict(), "size": [3 quantities, mm] | None, "mass":
  quantity (g) | None}`: `size`, `mass`, `parts` (the nodes of kind
  `"part"` that are pieces: assemblies and tools left out), `checks`
  (`{"passed", "total", "failed": [names]}`) and `lints` (code -> count of
  the unsuppressed diagnostics whose code is a lint, `aicad.lints.LINTS`).
- `differences(trees, numbers=None)`: what differs between the options'
  trees, one line each, in this order: parts present in only some options
  (by path relative to the root, so two files with different root classes
  still compare part by part); a part's process or material; params
  (`front.length: 120mm (a, c) vs 111mm (b)`; the root's by name alone);
  per part, the count of each feature type; kit calls (`fl:
  wood.finger_joint (kit_box) vs wood.rebate (rebated)`, `none` where an
  option has no such call); and, from `numbers`, the size or mass when
  they differ by more than 1%. Values are grouped by option in the order
  given. An option whose file did not load (no tree) is left out. At most
  `MAX_DIFFERENCES` lines, then `… N more`.
- `sheet_text(rows, differences)`: the table (option, status, size, mass,
  parts, checks, lints), then the errors and failed checks of each option,
  then the differences: the text reply of the CLI and the MCP tool.
  `sheet_markdown` is the same as `compare.md`, under the picture.

A row is one option's entry in the reply: `name`, `file`, `overrides`,
`target`, `status` (`"ok"` or `"FAILED"`), the `numbers`, `errors`
(`[{"code", "path", "message"}]`, the unsuppressed errors) and `render`
(the path of its picture, or None).

Pure Python: it never imports OCP or the kernel (the meta-test checks)."""
import shlex
from collections import Counter
from pathlib import PurePath
from typing import NamedTuple

from aicad.errors import AicadError
from aicad.lints import LINTS
from aicad.replies import _num, fmt

__all__ = ["MAX_DIFFERENCES", "Option", "OptionError", "differences", "named", "numbers", "options_from",
           "overrides_of", "parse_option", "sheet_markdown", "sheet_text"]

MAX_DIFFERENCES = 20
TOLERANCE = 0.01  # size and mass differ when the largest is more than 1% above the smallest
ROOT = "(root)"  # how a difference names the root part, whatever its class


class OptionError(AicadError):
    """An option that cannot be read, or too few of them."""

    code = "bad-request"


class Option(NamedTuple):
    """One design to compare: `name` (None until `named`), `file` (a part
    file, `:Class` allowed) and `overrides` (`"KEY=VALUE"` strings)."""

    name: str | None
    file: str
    overrides: tuple[str, ...] = ()


_USAGE = "expected a name and a file, then -o KEY=VALUE pairs (e.g. --option \"thick parts/box.py -o wall=3mm\")"
_OVERRIDE = "-o needs KEY=VALUE (e.g. -o wall=3mm)"


def _pair(text: str) -> tuple[str, str] | None:
    key, sep, value = text.partition("=")
    key, value = key.strip(), value.strip()
    return (key, value) if sep and key and value else None


def parse_option(text: str) -> Option:
    """`"thick parts/box.py -o wall=3mm"` -> `Option("thick",
    "parts/box.py", ("wall=3mm",))`. The text is split as a shell would
    (quotes group words); each override is `-o K=V`, `-oK=V`, `--override
    K=V` or `--override=K=V`."""
    where = f"--option {text!r}"
    try:
        words = shlex.split(text)
    except ValueError as err:
        raise OptionError(f"{err} ({_USAGE})", path=where) from None
    if len(words) < 2 or any(w.startswith("-") for w in words[:2]):
        raise OptionError(_USAGE, path=where)
    name, file, rest = words[0], words[1], words[2:]
    overrides, i = [], 0
    while i < len(rest):
        word = rest[i]
        if word in ("-o", "--override"):
            value = rest[i + 1] if i + 1 < len(rest) else ""
            i += 2
        elif word.startswith("--override="):
            value, i = word[len("--override="):], i + 1
        elif word.startswith("-o") and len(word) > 2:
            value, i = word[2:], i + 1
        else:
            raise OptionError(f"unexpected {word!r}: after the name and the file, only -o KEY=VALUE pairs",
                              path=where)
        if _pair(value) is None:
            raise OptionError(f"{_OVERRIDE}, got {value!r}" if value else _OVERRIDE, path=where)
        overrides.append(value)
    return Option(name, file, tuple(overrides))


def overrides_of(option: Option) -> dict[str, str]:
    """An option's overrides as the build takes them: `{"wall": "3mm"}`."""
    out = {}
    for text in option.overrides:
        pair = _pair(text)
        if pair is None:
            raise OptionError(f"an override must be KEY=VALUE (e.g. wall=3mm), got {text!r}",
                              path=option.name or option.file)
        out[pair[0]] = pair[1]
    return out


def stem(file: str) -> str:
    """`parts/kit_box.py:KitBox` -> `kit_box`."""
    path, sep, name = file.rpartition(":")
    return PurePath(path if sep and name.isidentifier() else file).stem or file


def named(options: list[Option]) -> list[Option]:
    """Each option without a name named after its file's stem; a stem
    already taken gets `-2` (then `-3`, ...). Two options given the same
    name are refused."""
    given = [o.name for o in options if o.name is not None]
    for name in given:
        if given.count(name) > 1:
            raise OptionError(f"the name {name!r} is given twice: name each option once", path="options")
    taken, out = set(given), []
    for option in options:
        if option.name is None:
            base = stem(option.file)
            name, n = base, 1
            while name in taken:
                n += 1
                name = f"{base}-{n}"
            taken.add(name)
            option = option._replace(name=name)
        out.append(option)
    return out


_KEYS = {"name", "file", "overrides"}


def options_from(items) -> list[Option]:
    """The options of a request (`[{"name"?, "file", "overrides"?}]`),
    checked and named: two or more, each with a file, a name that is a
    non-empty string or null, and overrides that are `KEY=VALUE` strings."""
    if not isinstance(items, (list, tuple)):
        raise OptionError("must be a list of options ({\"name\", \"file\", \"overrides\"})", path="options")
    options = []
    for i, item in enumerate(items):
        where = f"options[{i}]"
        if not isinstance(item, dict):
            raise OptionError("an option is {\"name\", \"file\", \"overrides\"}", path=where)
        extra = sorted(set(item) - _KEYS)
        if extra:
            raise OptionError(f"an option takes no {extra[0]!r} (it takes: name, file, overrides)", path=where)
        name, file, overrides = item.get("name"), item.get("file"), item.get("overrides") or []
        if not isinstance(file, str) or not file.strip():
            raise OptionError("needs a 'file' string (a part file, e.g. parts/box.py)", path=where)
        if name is not None and (not isinstance(name, str) or not name.strip()):
            raise OptionError("'name' must be a non-empty string or null", path=where)
        if not isinstance(overrides, (list, tuple)) or not all(isinstance(o, str) for o in overrides):
            raise OptionError("'overrides' must be a list of KEY=VALUE strings", path=where)
        option = Option(name, file, tuple(overrides))
        overrides_of(option._replace(name=where))
        options.append(option)
    if len(options) < 2:
        raise OptionError(f"compare needs two or more options, got {len(options)}: give two files, or one file "
                          "twice with different -o overrides (--option \"thick FILE -o wall=3mm\")", path="options")
    return named(options)


# --- numbers -----------------------------------------------------------------------------------------


def _nodes(tree: dict):
    yield tree
    for child in tree.get("children", ()):
        yield from _nodes(child)


def _is_piece(node: dict) -> bool:
    """A part that is a physical piece: kind `"part"` with a body of its own
    (features), or with nothing under it."""
    return node.get("kind") == "part" and bool(node.get("features") or not node.get("children"))


def numbers(reply: dict) -> dict:
    """The key numbers of one option (see the module docstring)."""
    result = reply["result"]
    tree = result.get("tree")
    checks = result.get("checks") or []
    lints = Counter(d["code"] for d in result.get("diagnostics") or ()
                    if d["code"] in LINTS and d.get("suppressed_reason") is None)
    return {
        "size": reply.get("size"),
        "mass": reply.get("mass"),
        "parts": None if tree is None else sum(1 for n in _nodes(tree) if _is_piece(n)),
        "checks": {"passed": sum(1 for c in checks if c["status"] == "pass"), "total": len(checks),
                   "failed": [c["name"] for c in checks if c["status"] != "pass"]},
        "lints": dict(sorted(lints.items())),
    }


# --- differences -------------------------------------------------------------------------------------


def _relative(path: str, root: str) -> str:
    return "" if path == root else path[len(root) + 1:] if path.startswith(root + ".") else path


def _index(tree: dict) -> dict[str, dict]:
    """Relative path -> node, in tree order."""
    root = tree["path"]
    return {_relative(n["path"], root): n for n in _nodes(tree)}


def _shown(rel: str) -> str:
    return rel or ROOT


def _grouped(values: dict[str, str]) -> str | None:
    """`{"a": "120mm", "b": "111mm", "c": "120mm"}` -> `"120mm (a, c) vs
    111mm (b)"`, or None when they are all the same."""
    groups: dict[str, list[str]] = {}
    for name, value in values.items():
        groups.setdefault(value, []).append(name)
    if len(groups) < 2:
        return None
    return " vs ".join(f"{value} ({', '.join(names)})" for value, names in groups.items())


def size_text(size) -> str:
    """`120 x 80 x 60mm`, or `-`."""
    if not size:
        return "-"
    return " x ".join(_num(s["value"]) for s in size) + size[0]["unit"]


def _spread(values: list[float]) -> bool:
    low, high = min(values), max(values)
    return high > low * (1 + TOLERANCE) + 1e-12 if low >= 0 else high != low


def differences(trees: dict[str, dict | None], numbers: dict[str, dict] | None = None) -> list[str]:
    """What differs between the options (see the module docstring)."""
    indexes = {name: _index(tree) for name, tree in trees.items() if tree is not None}
    lines: list[str] = []
    if len(indexes) >= 2:
        paths: list[str] = []
        for index in indexes.values():
            paths += [p for p in index if p not in paths]

        def present(rel):
            return {name: index[rel] for name, index in indexes.items() if rel in index}

        for rel in paths:  # parts present in only some options
            nodes = present(rel)
            if len(nodes) < len(indexes):
                kind = next(iter(nodes.values())).get("kind") or "part"
                lines.append(f"{kind} {rel}: only in {', '.join(nodes)}")
        for rel in paths:  # a part's process or material
            nodes = {k: n for k, n in present(rel).items() if n.get("kind") == "part"}
            for key in ("process", "material"):
                text = _grouped({k: (n.get(key) or {}).get("value") or "-" for k, n in nodes.items()})
                if len(nodes) > 1 and text:
                    lines.append(f"{_shown(rel)}: {key} {text}")
        for rel in paths:  # params
            nodes = present(rel)
            names: list[str] = []
            for n in nodes.values():
                names += [p for p in n.get("params", {}) if p not in names]
            for param in names:
                text = _grouped({k: fmt(n.get("params", {}).get(param)) for k, n in nodes.items()})
                if len(nodes) > 1 and text:
                    lines.append(f"{rel + '.' if rel else ''}{param}: {text}")
        for rel in paths:  # feature counts per type
            nodes = present(rel)
            counts = {k: Counter(f["type"] for f in n.get("features", ())) for k, n in nodes.items()}
            types: list[str] = []
            for c in counts.values():
                types += [t for t in c if t not in types]
            for kind in types:
                text = _grouped({k: str(c[kind]) for k, c in counts.items()})
                if len(nodes) > 1 and text:
                    lines.append(f"{_shown(rel)} features: {kind} {text}")
        calls: dict[str, dict[str, str]] = {}  # kit calls, keyed by path relative to the root
        for name, index in indexes.items():
            for rel, n in index.items():
                for call in n.get("kit_calls") or ():
                    calls.setdefault(f"{rel + '.' if rel else ''}{call['name']}", {})[name] = call["call"]
        for key, made in calls.items():
            text = _grouped({name: made.get(name, "none") for name in indexes})
            if text:
                lines.append(f"{key}: {text}")
    figures = {k: v for k, v in (numbers or {}).items() if v}
    sizes = {k: v["size"] for k, v in figures.items() if v.get("size")}
    if len(sizes) >= 2 and any(_spread([s[axis]["value"] for s in sizes.values()]) for axis in range(3)):
        lines.append(f"size: {' vs '.join(f'{size_text(s)} ({k})' for k, s in sizes.items())}")
    masses = {k: v["mass"] for k, v in figures.items() if v.get("mass")}
    if len(masses) >= 2 and _spread([m["value"] for m in masses.values()]):
        lines.append(f"mass: {' vs '.join(f'{fmt(m)} ({k})' for k, m in masses.items())}")
    if len(lines) > MAX_DIFFERENCES:
        lines = lines[:MAX_DIFFERENCES] + [f"… {len(lines) - MAX_DIFFERENCES} more"]
    return lines


# --- the sheet ---------------------------------------------------------------------------------------

HEADER = ("option", "status", "size", "mass", "parts", "checks", "lints")


def _cells(row: dict) -> tuple[str, ...]:
    checks = row.get("checks") or {}
    loaded = row.get("parts") is not None
    lints = row.get("lints") or {}
    return (
        row["name"],
        row["status"],
        size_text(row.get("size")),
        fmt(row.get("mass")),
        str(row["parts"]) if loaded else "-",
        f"{checks['passed']}/{checks['total']}" if checks.get("total") else "-",
        (", ".join(f"{code} ×{n}" for code, n in lints.items()) or "none") if loaded else "-",
    )


def _first_line(text: str) -> str:
    return (text or "").splitlines()[0] if text else ""


def sheet_text(rows: list[dict], differences: list[str]) -> str:
    """The comparison as text (see the module docstring)."""
    table = [HEADER, *(_cells(r) for r in rows)]
    widths = [max(len(line[i]) for line in table) for i in range(len(HEADER))]
    lines = ["  ".join(cell.ljust(w) for cell, w in zip(line, widths)).rstrip() for line in table]
    errors = [f"  {r['name']}  {e['code']}  {e['path'] + ': ' if e.get('path') else ''}{_first_line(e['message'])}"
              for r in rows for e in r.get("errors") or ()]
    if errors:
        lines += ["errors:", *errors]
    failed = [f"  {r['name']}  {name}" for r in rows for name in (r.get("checks") or {}).get("failed", ())]
    if failed:
        lines += ["failed checks:", *failed]
    lines += ["differences:", *(f"  {d}" for d in differences)] if differences else ["differences: none"]
    return "\n".join(lines)


def _command(row: dict) -> str:
    return " ".join([row.get("file") or "", *(f"-o {o}" for o in row.get("overrides") or ())]).strip()


def sheet_markdown(rows: list[dict], differences: list[str], image: str) -> str:
    """`compare.md`: the picture (`image`, relative to the file), the
    table, each option's file and overrides, errors, failed checks and the
    differences."""
    out = ["# Comparison", "", f"![the options side by side]({image})", "",
           "| " + " | ".join(HEADER) + " |", "|" + "---|" * len(HEADER)]
    out += ["| " + " | ".join(c.replace("|", "\\|") for c in _cells(r)) + " |" for r in rows]
    out += ["", "## Options", ""] + [f"- {r['name']}: `{_command(r)}`" for r in rows]
    errors = [f"- {r['name']}: `{e['code']}` {e['path'] + ': ' if e.get('path') else ''}{_first_line(e['message'])}"
              for r in rows for e in r.get("errors") or ()]
    if errors:
        out += ["", "## Errors", "", *errors]
    failed = [f"- {r['name']}: {name}" for r in rows for name in (r.get("checks") or {}).get("failed", ())]
    if failed:
        out += ["", "## Failed checks", "", *failed]
    out += ["", "## Differences", ""] + ([f"- {d}" for d in differences] if differences else ["None."])
    return "\n".join(out) + "\n"
