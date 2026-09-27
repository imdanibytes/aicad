"""The `aicad` command line (spec §6): a thin, in-process front end over
`aicad.actions`, the same actions the build worker serves.

    aicad build   TARGET                      the build: a short part tree, then the text form
    aicad inspect TARGET [PATH]               the part tree, or the node at PATH
    aicad measure TARGET EXPR                 a value with units
    aicad query   TARGET SELECTOR [--render]  the matching faces
    aicad render  TARGET [--views iso,top]    PNGs written to <root>/out/
    aicad export  TARGET --format stl|3mf|step
    aicad catalog QUERY                       hardware dimensions and hole sizes
    aicad test    [DIR]                       every parts/*.py main part, a line each
    aicad mcp serve --stdio                   the MCP server (needs the `mcp` extra)

The commands that build take `--override k=v` (repeatable), `--root DIR`
(the project root; a relative TARGET is then relative to it, else to the
working directory), `--debug` (error rows carry the exception chain) and
`--json`. A project (a root holding `project.toml`) builds through its disk
cache, `<root>/.aicad/cache`, as the worker does.

Output: the text form is concise and deterministic, with sources relative
to the project root. `--json` prints the action's structured reply on one
line: `BuildResult.to_dict()` for `build`, the action's output (`"schema":
1`) for the others, with each PNG replaced by the `path` it was written to.
PNGs and exported files go to `<root>/out/` (or `--out DIR`), never a
temporary directory; their absolute paths are printed.

Exit codes: 0 ok; 1 when the build has errors or failed checks, or the
action reports an error (`action.error`: printed as `error: <code>:
<message>`); 2 for a usage error (argparse's own, or a missing `mcp`
extra).

Importing this module never loads the kernel or OCP: the building modules
are imported by the commands that need them, so `aicad mcp serve` stays
kernel-free."""
import argparse
import base64
import json
import os
import sys
from pathlib import Path

from aicad.actions import ACTIONS, run, validate
from aicad.client import WorkerError
from aicad.diagnostics import _display_source

_SYMBOL = {"mm2": "mm²", "mm3": "mm³", "g/cm3": "g/cm³"}

MCP_MISSING = "aicad mcp serve needs the mcp extra: uv add 'aicad[mcp]' (or pip install 'aicad[mcp]')"


# --- argument types ---------------------------------------------------------------------------------


def parse_override(text: str) -> tuple[str, str]:
    """`"wall=3mm"` -> `("wall", "3mm")`; the value may hold `=`."""
    key, sep, value = text.partition("=")
    key, value = key.strip(), value.strip()
    if not sep or not key or not value:
        raise argparse.ArgumentTypeError(f"expected KEY=VALUE (e.g. wall=3mm), got {text!r}")
    return key, value


def parse_size(text: str) -> list[int]:
    """`"800x600"` -> `[800, 600]`."""
    width, sep, height = text.lower().partition("x")
    if not (sep and width.isdigit() and height.isdigit() and int(width) > 0 and int(height) > 0):
        raise argparse.ArgumentTypeError(f"expected WIDTHxHEIGHT in pixels (e.g. 800x600), got {text!r}")
    return [int(width), int(height)]


def parse_section(text: str) -> dict:
    """`"xz"` or `"xz:1.5"` / `"xz:1.5mm"` -> `{"plane", "offset"}` (mm)."""
    plane, _, offset = text.partition(":")
    offset = offset.strip().removesuffix("mm").strip()
    try:
        value = float(offset) if offset else 0.0
    except ValueError:
        raise argparse.ArgumentTypeError(f"expected PLANE[:OFFSET] (e.g. xz or xz:5mm), got {text!r}") from None
    return {"plane": plane.strip(), "offset": value}


def _views(text: str) -> list[str]:
    views = [v.strip() for v in text.split(",") if v.strip()]
    if not views:
        raise argparse.ArgumentTypeError("expected view names, e.g. iso,front,top")
    return views


# --- the text form ----------------------------------------------------------------------------------


def _num(value) -> str:
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, float):
        return f"{value + 0.0:g}"  # + 0.0: -0.0 reads 0
    return str(value)


def _is_quantity(value) -> bool:
    return isinstance(value, dict) and set(value) == {"value", "unit"}


def fmt(value) -> str:
    """A structured value as text: a quantity `3mm`, a vector `(0, 0, 1)`, a
    dict `min (…)  max (…)`, None `-`."""
    if value is None:
        return "-"
    if _is_quantity(value):
        return f"{_num(value['value'])}{_SYMBOL.get(value['unit'], value['unit'])}"
    if isinstance(value, dict):
        return "  ".join(f"{k} {fmt(v)}" for k, v in value.items())
    if isinstance(value, (list, tuple)):
        return "(" + ", ".join(fmt(v) for v in value) + ")"
    return _num(value)


def _params(params: dict) -> str:
    return " ".join(f"{name}={fmt(value)}" for name, value in params.items())


def _count(n: int, noun: str) -> str:
    return f"{n} {noun}" if n == 1 else f"{n} {noun}s"


def short_tree(node: dict, depth: int = 0) -> list[str]:
    """The short part tree `build` starts with: a line per part, its path,
    params and port count, `[incomplete]` where its `build()` stopped."""
    cells = [node["path"]]
    if node["params"]:
        cells.append(_params(node["params"]))
    cells.append(_count(len(node["ports"]), "port"))
    if node.get("incomplete"):
        cells.append("[incomplete]")
    lines = ["  " * depth + "  ".join(cells)]
    for child in node["children"]:
        lines += short_tree(child, depth + 1)
    return lines


def _port_line(port: dict, root) -> str:
    line = f"port {port['path']} -> {port['face']}"
    if port.get("via"):
        line += f" via {port['via']}"
    if port.get("hardware"):
        line += f" hardware {port['hardware']}"
    return f"{line}  {_display_source(port.get('source'), root)}"


def _feature_line(feature: dict, root) -> str:
    return f"feature {feature['path']} ({feature['type']})  {_display_source(feature['source'], root)}"


def _part_lines(node: dict, root, depth: int = 0) -> list[str]:
    pad = "  " * depth
    head = f"{pad}part {node['path']} ({node['class']})  {_display_source(node['source'], root)}"
    lines = [head + ("  [incomplete]" if node.get("incomplete") else "")]
    if node["params"]:
        lines.append(f"{pad}  params  {_params(node['params'])}")
    lines += [f"{pad}  {_port_line(p, root)}" for p in node["ports"]]
    lines += [f"{pad}  {_feature_line(f, root)}" for f in node["features"]]
    for child in node["children"]:
        lines += _part_lines(child, root, depth + 1)
    return lines


def inspect_text(out: dict, root) -> list[str]:
    kind, node = out["kind"], out["node"]
    if kind == "part":
        return _part_lines(node, root)
    if kind == "feature":
        return [_feature_line(node, root), f"  roles  {', '.join(node['roles']) or '-'}"]
    if kind == "port":
        return [_port_line(node, root)]
    if "role" in node:
        return [f"ref {node['path']}  (role {node['role']} of {node['feature']})"]
    return [f"ref {node['path']}"]


def measure_text(out: dict) -> list[str]:
    line = f"{out['expr']} = {fmt(out['value'])}"
    if out.get("location") is not None:
        line += f"  at {fmt(out['location'])}"
    return [line]


_FACE_KEYS = ("type", "area", "center", "normal")


def query_text(out: dict) -> list[str]:
    faces = out["faces"]
    lines = [f"{out['selector']}: {_count(len(faces), 'face')}"]
    for face in faces:
        cells = [f"{face['part']} #{face['index']}"]
        cells += [face["type"]] if "type" in face else []
        cells += [f"{k} {fmt(face[k])}" for k in _FACE_KEYS[1:] if k in face]
        skip = {"part", "index", "tags", *_FACE_KEYS}
        cells += [f"{k} {fmt(v)}" for k, v in face.items() if k not in skip]
        cells.append(f"tags {', '.join(face.get('tags') or []) or '-'}")
        lines.append("  " + "  ".join(cells))
    return lines


def catalog_text(out: dict) -> list[str]:
    if not out["items"]:
        return [f"no catalog item matches {out['query']!r}"]
    lines = []
    for item in out["items"]:
        flat = {k: v for k, v in item.items() if k not in ("kind", "name") and not (
            isinstance(v, dict) and not _is_quantity(v))}
        nested = {k: v for k, v in item.items() if isinstance(v, dict) and not _is_quantity(v) and v}
        cells = [f"{item['kind']} {item['name']}"]
        if flat:
            cells.append(_params(flat))
        cells += [f"{k} {_params(v)}" for k, v in nested.items()]
        lines.append("  ".join(cells))
    return lines


def legend_text(legend: list[str]) -> list[str]:
    """A view's legend, indented: its numbered markers, then how many
    labelled faces are not visible in this view (`--json` lists them)."""
    hidden = [entry for entry in legend if entry.startswith("\u2013 ")]
    lines = [f"  {entry}" for entry in legend if entry not in hidden]
    if hidden:
        lines.append(f"  (+{_count(len(hidden), 'labelled face')} not visible in this view)")
    return lines


def export_text(out: dict) -> list[str]:
    lines = [f"wrote {f['path']}  {f['bytes']} bytes" for f in out["files"]]
    notes = []
    if "triangles" in out:
        notes.append(_count(out["triangles"], "triangle"))
    if out.get("warnings"):
        notes.append(_count(out["warnings"], "warning"))
    if out.get("failed_checks"):
        notes.append("failed checks: " + ", ".join(out["failed_checks"]))
    if out.get("note"):
        notes.append(out["note"])
    if notes:
        lines.append(", ".join(notes))
    return lines


def error_text(error: dict, text: str | None = None) -> list[str]:
    """`error: <code>: <message>`, and a caret under `text` at the error's
    1-based `column` when it has one."""
    lines = [f"error: {error['code']}: {error['message']}"]
    column = error.get("column")
    if text is not None and isinstance(column, int) and column >= 1:
        lines += [f"  {text}", "  " + " " * (column - 1) + "^"]
    return lines


# --- running ----------------------------------------------------------------------------------------


def _print(lines) -> None:
    for line in lines:
        print(line)


def _print_json(value) -> None:
    print(json.dumps(value, ensure_ascii=False))


def _cache(root: Path):
    from aicad.cache import BuildCache
    from aicad.profile import PROJECT_FILE

    return BuildCache.for_root(root) if (root / PROJECT_FILE).is_file() else None


def _build(args, name: str, **extra):
    """Validate the request, build its target and run the action on the
    result: `(result, output, root, params)`, or an exit code for a request
    `validate` refuses."""
    from aicad.project import _resolve, build_file

    _, cls, path, root = _resolve(args.target, args.root)
    target = str(path) + (f":{cls}" if cls else "")
    request = {"target": target, "overrides": dict(args.override) or None, "root": str(root),
               "debug": args.debug, **extra}
    action = ACTIONS[name]
    try:
        params = validate(name, action, request)
    except WorkerError as err:
        print(f"aicad {name}: {err}", file=sys.stderr)
        return 2
    result = build_file(target, overrides=params["overrides"], root=root, cache=_cache(root), debug=args.debug)
    out = run(action, result, params)
    return result, out, root, params


def _finish(args, result, out: dict, root, lines) -> int:
    """Print an action's text (or its JSON) and, when the build is not ok,
    the build's own text form after it."""
    from aicad.diagnostics import format_result

    if args.json:
        _print_json(out)
    else:
        _print(lines)
        if not result.ok:
            print(format_result(result, root=root))
    return 1 if ("error" in out or not result.ok) else 0


def _write_png(data: str, path: Path) -> str | None:
    """Write a base64 PNG to `path`: None, or why it could not be written."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(base64.b64decode(data))
    except OSError as err:
        return f"cannot write {path}: {err.strerror or err}"
    return None


def _out_dir(args, root: Path) -> Path:
    return Path(args.out).resolve() if args.out else root / "out"


def _part_path(result, part: str | None) -> str:
    root_path = result.tree["path"] if result.tree else "part"
    if not part or part == root_path or part.startswith(root_path + "."):
        return part or root_path
    return f"{root_path}.{part}"


def cmd_build(args) -> int:
    from aicad.diagnostics import format_result

    built = _build(args, "build")
    if isinstance(built, int):
        return built
    result, _, root, _ = built
    if args.json:
        _print_json(result.to_dict())
    else:
        _print(short_tree(result.tree) if result.tree else [])
        print(format_result(result, root=root))
    return 0 if result.ok else 1


def cmd_inspect(args) -> int:
    built = _build(args, "inspect", path=args.path)
    if isinstance(built, int):
        return built
    result, out, root, _ = built
    lines = error_text(out["error"]) if "error" in out else inspect_text(out, root)
    return _finish(args, result, out, root, lines)


def cmd_measure(args) -> int:
    built = _build(args, "measure", expr=args.expr)
    if isinstance(built, int):
        return built
    result, out, root, _ = built
    lines = error_text(out["error"], args.expr) if "error" in out else measure_text(out)
    return _finish(args, result, out, root, lines)


def cmd_query(args) -> int:
    extra = {"selector": args.selector, "render": args.render, "view": args.view}
    if args.size:
        extra["size"] = args.size
    built = _build(args, "query", **extra)
    if isinstance(built, int):
        return built
    result, out, root, _ = built
    if "error" in out:
        return _finish(args, result, out, root, error_text(out["error"], args.selector))
    lines = query_text(out)
    if "png" in out:
        path = _out_dir(args, root) / f"{_part_path(result, None)}-query-{args.view}.png"
        failed = _write_png(out.pop("png"), path)
        if failed:
            out["error"] = {"code": "export-failed", "message": failed}
            return _finish(args, result, out, root, error_text(out["error"]))
        out["path"] = str(path)
        lines.append(f"wrote {path}")
    return _finish(args, result, out, root, lines)


def cmd_render(args) -> int:
    extra = {"part": args.part, "labels": args.labels}
    for key in ("views", "size", "highlight"):
        if getattr(args, key):
            extra[key] = getattr(args, key)
    if args.section:
        extra["section"] = {**args.section, **({"flip": True} if args.flip else {})}
    built = _build(args, "render", **extra)
    if isinstance(built, int):
        return built
    result, out, root, _ = built
    if "error" in out:
        return _finish(args, result, out, root, error_text(out["error"]))
    out_dir, name, lines = _out_dir(args, root), _part_path(result, args.part), []
    for view in out["views"]:
        path = out_dir / f"{name}-{view['view']}.png"
        failed = _write_png(view.pop("png"), path)
        if failed:
            out = {"schema": out["schema"], "error": {"code": "export-failed", "message": failed}}
            return _finish(args, result, out, root, error_text(out["error"]))
        view["path"] = str(path)
        lines.append(f"{view['view']}  {view['width']}x{view['height']}  {path}")
        lines += legend_text(view["legend"])
    return _finish(args, result, out, root, lines)


def cmd_export(args) -> int:
    built = _build(args, "export", format=args.format, part=args.part,
                   out_dir=str(Path(args.out).resolve()) if args.out else None)
    if isinstance(built, int):
        return built
    result, out, root, _ = built
    lines = error_text(out["error"]) if "error" in out else export_text(out)
    return _finish(args, result, out, root, lines)


def cmd_catalog(args) -> int:
    out = run(ACTIONS["catalog"], {"query": args.query, "root": args.root}, None)
    if args.json:
        _print_json(out)
    else:
        _print(error_text(out["error"]) if "error" in out else catalog_text(out))
    return 1 if "error" in out else 0


def _test_dir(directory: str | None) -> Path:
    """DIR itself when it holds `parts/`, else its project root."""
    from aicad.profile import find_root

    start = Path(directory or os.getcwd()).resolve()
    return start if (start / "parts").is_dir() else find_root(start)


def test_text(out: dict) -> list[str]:
    """A line per file (`parts/a.py  ok — 2 checks passed`, the rows of a
    failed one indented under it, `skipped (no part)` for a helper module),
    in name order, then the total."""
    root = out["root"]
    entries = [(e["target"], e) for e in out["parts"]] + [(t, None) for t in out["skipped"]]
    lines = []
    for target, entry in sorted(entries, key=lambda pair: pair[0]):
        if entry is None:
            lines.append(f"{target}  skipped (no part)")
            continue
        *rows, status = entry["text"].splitlines()
        counts = status.partition(" — ")[2]
        findings = entry.get("determinism")
        if findings is not None:
            counts += f", {_count(len(findings), 'determinism finding')}" if findings else ", deterministic"
        lines.append(f"{target}  {'ok' if entry['ok'] else 'FAILED'} — {counts}")
        if not entry["ok"]:
            lines += [f"  {row}" for row in rows]
            lines += [f"  {_display_source(d['source'], root)}  {d['path']}  {d['level']}  {d['code']}  "
                      f"{d['message']}" for d in findings or []]
    parts, failed = len(out["parts"]), sum(not e["ok"] for e in out["parts"])
    skipped = f", {len(out['skipped'])} skipped" if out["skipped"] else ""
    if failed:
        lines.append(f"FAILED — {failed} of {parts} parts failed{skipped}")
    else:
        lines.append(f"ok — {_count(parts, 'part')} passed{skipped}")
    return lines


def cmd_test(args) -> int:
    directory = _test_dir(args.dir)
    params = {"dir": str(directory), "debug": args.debug, "determinism": args.determinism}
    out = run(ACTIONS["test"], params, _cache(directory))
    if args.json:
        _print_json(out)
    else:
        _print(error_text(out["error"]) if "error" in out else test_text(out))
    return 0 if out.get("ok") else 1


def cmd_mcp_serve(args) -> int:
    try:
        import mcp  # noqa: F401
    except ImportError:
        print(MCP_MISSING, file=sys.stderr)
        return 2
    try:
        from aicad.mcp_server import serve_stdio
    except ImportError as err:
        print(f"aicad mcp serve: the MCP server is not available ({err})", file=sys.stderr)
        return 2
    return serve_stdio() or 0


# --- the parser -------------------------------------------------------------------------------------


def parser() -> argparse.ArgumentParser:
    top = argparse.ArgumentParser(prog="aicad", description="AI-native parametric CAD: build, inspect and test "
                                  "part files. Images and exports go to <root>/out/.")
    sub = top.add_subparsers(dest="command", required=True, metavar="COMMAND")

    output = argparse.ArgumentParser(add_help=False)
    output.add_argument("--json", action="store_true", help="print the structured reply (schema 1)")

    builds = argparse.ArgumentParser(add_help=False, parents=[output])
    builds.add_argument("target", help="a part file, relative to --root or the working directory "
                        "(parts/enclosure.py, or parts/enclosure.py:Lid)")
    builds.add_argument("-o", "--override", action="append", default=[], type=parse_override, metavar="KEY=VALUE",
                        help="override a parameter, e.g. wall=3mm or enclosure.lid.thickness=2mm (repeatable)")
    builds.add_argument("--root", help="the project root (default: the nearest directory holding project.toml)")
    builds.add_argument("--debug", action="store_true", help="show the exception chain under each error")

    writes = argparse.ArgumentParser(add_help=False)
    writes.add_argument("--out", metavar="DIR", help="where files are written (default: <root>/out)")

    def add(name, handler, help, parents):
        cmd = sub.add_parser(name, help=help, description=help, parents=parents)
        cmd.set_defaults(handler=handler)
        return cmd

    add("build", cmd_build, "build a part file: a short part tree, then diagnostics and checks", [builds])

    cmd = add("inspect", cmd_inspect, "the part tree, or the part, feature, port or face at PATH", [builds])
    cmd.add_argument("path", nargs="?", help="a dotted path, full or relative to the root part")

    cmd = add("measure", cmd_measure, "measure an expression, e.g. enclosure.lid.volume, "
              "distance(a.top, b.bottom), bbox(x), mass(x)", [builds])
    cmd.add_argument("expr")

    cmd = add("query", cmd_query, "the faces a selector matches, e.g. faces(enclosure.lid, normal=+z)",
              [builds, writes])
    cmd.add_argument("selector")
    cmd.add_argument("--render", action="store_true", help="also write a PNG with the faces highlighted")
    cmd.add_argument("--view", default="iso", help="the view of --render (default: iso)")
    cmd.add_argument("--size", type=parse_size, metavar="WxH", help="image size in pixels (default: 800x600)")

    cmd = add("render", cmd_render, "render PNGs (default views: iso, front, top)", [builds, writes])
    cmd.add_argument("--views", type=_views, metavar="V1,V2", help="iso, front, back, left, right, top, bottom")
    cmd.add_argument("--part", help="render this part's subtree only")
    cmd.add_argument("--size", type=parse_size, metavar="WxH", help="image size in pixels (default: 800x600)")
    cmd.add_argument("--highlight", action="append", metavar="PATH",
                     help="draw these faces red (repeatable; 'diagnostics' for the build's findings)")
    cmd.add_argument("--labels", action="store_true", help="number the faces and print the legend")
    cmd.add_argument("--section", type=parse_section, metavar="PLANE[:OFFSET]",
                     help="cut with a plane (xy, yz or xz) at OFFSET mm, e.g. xz:5")
    cmd.add_argument("--flip", action="store_true", help="with --section, remove the other side")

    cmd = add("export", cmd_export, "write STL, 3MF or STEP to <root>/out", [builds, writes])
    cmd.add_argument("--format", required=True, choices=("stl", "3mf", "step"))
    cmd.add_argument("--part", help="export this part's subtree only")

    cmd = add("catalog", cmd_catalog, "hardware dimensions and hole sizes, e.g. M3, 608", [output])
    cmd.add_argument("query")
    cmd.add_argument("--root", help="the project whose profile sets the fits (default: the working directory)")

    cmd = add("test", cmd_test, "build every parts/*.py main part (CI: exits 1 on any failure)", [output])
    cmd.add_argument("dir", nargs="?", help="the project root (default: the working directory's project)")
    cmd.add_argument("--determinism", action="store_true", help="also check that each part builds the same twice")
    cmd.add_argument("--debug", action="store_true", help="show the exception chain under each error")

    mcp = sub.add_parser("mcp", help="the MCP server", description="the MCP server")
    mcp_sub = mcp.add_subparsers(dest="mcp_command", required=True, metavar="COMMAND")
    serve = mcp_sub.add_parser("serve", help="serve MCP (needs the mcp extra)", description="serve MCP")
    serve.add_argument("--stdio", action="store_true", required=True, help="over stdin/stdout (the only transport)")
    serve.set_defaults(handler=cmd_mcp_serve)
    return top


def main(argv: list[str] | None = None) -> int:
    """Run one command: its exit code (argparse exits 2 itself on bad usage)."""
    args = parser().parse_args(argv)
    return args.handler(args)
