"""Evaluate examples/router once and dump every machined (process cnc) part's local body, as modelled, to
router_parts/<class>__<n>.brep, one per distinct body (deduplicated by class and volume), with a JSON sidecar
listing each face's feature tags (the feature class names: Holes faces are the spec-driven ones the B-rep lints
leave to the hole lints).

Run (one heavy process, about 90s cold):
  cd /Users/danibytes/workspace/aicad/.claude/worktrees/r2-feas && \
  uv run python "<probes>/pocket_width/dump_router_parts.py"
"""
import importlib.util
import json
import sys
import time
from pathlib import Path

ROOT = Path("/Users/danibytes/workspace/aicad/.claude/worktrees/r2-feas")
ROUTER = ROOT / "examples/router"
OUT = Path(__file__).parent / "router_parts"
OUT.mkdir(exist_ok=True)
sys.path.insert(0, str(ROUTER))

from OCP.BRepTools import BRepTools  # noqa: E402
from OCP.BRepGProp import BRepGProp  # noqa: E402
from OCP.GProp import GProp_GProps  # noqa: E402

from aicad.kernel.evaluate import evaluate  # noqa: E402
from aicad.kernel.faces import FaceKey, faces_of, centroid, area  # noqa: E402
from aicad.process import process_of  # noqa: E402
from aicad.profile import Profile  # noqa: E402


def load_router():
    spec = importlib.util.spec_from_file_location("router_main", ROUTER / "parts/router.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.__main_part__


def walk(b, path=""):
    yield path, b
    for name, child in b.children.items():
        yield from walk(child, f"{path}.{name}" if path else name)


def volume(shape):
    g = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, g)
    return g.Mass()


def main():
    t0 = time.time()
    Router = load_router()
    built = evaluate(Router())
    print(f"evaluated in {time.time() - t0:.1f}s", flush=True)
    seen = {}
    index = []
    for path, node in walk(built):
        part = node.part
        if node.local_body is None or getattr(part, "kind", None) == "tool":
            continue
        proc = getattr(part, "process", None)
        if proc != "cnc":
            continue
        shape = node.local_body.shape
        v = round(volume(shape), 1)
        key = (type(part).__name__, v)
        if key in seen:
            seen[key]["paths"].append(path)
            continue
        name = f"{type(part).__name__}__{len([k for k in seen if k[0] == type(part).__name__])}"
        BRepTools.Write_s(shape, str(OUT / f"{name}.brep"))
        table = node.local_body.table.faces
        faces = []
        for f in faces_of(shape):
            tags = table.get(FaceKey(f), ())
            faces.append({
                "centroid": [round(c, 4) for c in centroid(f)],
                "area": round(area(f), 4),
                "features": sorted({type(t.feature).__name__ for t in tags}),
                "roles": sorted({f"{getattr(t.feature, '_name', '') or ''}:{t.role}" for t in tags}),
            })
        rec = {"name": name, "class": type(part).__name__, "volume": v, "paths": [path],
               "material": str(getattr(part, "material", "")), "faces": faces}
        seen[key] = rec
        index.append(rec)
        print(f"{name}: {path} volume {v} faces {len(faces)}", flush=True)
    (OUT / "index.json").write_text(json.dumps(index, indent=1))
    print(f"done in {time.time() - t0:.1f}s, {len(index)} distinct cnc bodies")


if __name__ == "__main__":
    main()
