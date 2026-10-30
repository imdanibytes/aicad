"""The design chain (a probe: docs/superpowers/specs/2026-10-30-aicad-design-chains-design.md): which of the
products' made parts the machines in the set can make, then which of those machines' own parts they can, and what
nothing in the set makes.

    uv run python examples/chain/chain.py                          the chain, checked against supply.lock.json
    uv run python examples/chain/chain.py -o router.y.stroke=200mm  an edit to the router: its offer moves, its own
                                                                    parts are built again, every consumer re-matched
    uv run python examples/chain/chain.py --write-lock             record the offers as they stand

The set: the router (a machine: `examples/router/lib/capability.py` offers its cnc, read off its recorded model), the
COPV and the vise (products). Each design's needs come from a build without checks (`aicad.kernel.supply_needs`),
kept under `.aicad/chain/` by the design's source digest and overrides, so a design that did not change is not built
again: the router about 60s in a 4-CPU cloud box, the vise 90s, the COPV 6s.

A design here is a project directory, not yet a package: the probe's doc says how each becomes one (a namespaced
import package, a version, entry points for its offers) and what the loader and the build cache need first."""
import argparse
import importlib.util
import json
import sys
from pathlib import Path

from aicad.supply import Design, Need, chain, diff, digest, lock, read_lock, report

HERE = Path(__file__).resolve().parent
EXAMPLES = HERE.parent
LOCK = HERE / "supply.lock.json"
CACHE = HERE / ".aicad" / "chain"
# name -> (root, target, the module and function that offer its capabilities, None: a product)
DESIGNS = {
    "router": (EXAMPLES / "router", "parts/router.py", "lib/capability.py:capability"),
    "copv": (EXAMPLES / "copv", "parts/copv.py", None),
    "vise": (EXAMPLES / "vise", "parts/vise.py", None),
}


def _offers(root: Path, hook: str | None, overrides: dict) -> list:
    if hook is None:
        return []
    file, _, fn = hook.partition(":")
    spec = importlib.util.spec_from_file_location(f"aicad_chain_{root.name}_offer", root / file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return [getattr(module, fn)(overrides or None)]


def _needs(name: str, root: Path, target: str, overrides: dict) -> list[Need]:
    key = digest(root, overrides)
    path = CACHE / f"{name}-{key}.json"
    if path.is_file():
        return [Need(**{**d, "size": tuple(d["size"])}) for d in json.loads(path.read_text())]
    from aicad.kernel.supply_needs import needs_of
    from aicad.project import build_file

    print(f"building {name} ({key}) for its needs...", file=sys.stderr, flush=True)
    result = build_file(target, root=root, overrides=overrides or None, checks=False)
    if result.built is None:
        raise SystemExit(f"{name} did not build:\n{result}")
    needs = needs_of(result, name)
    CACHE.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps([n.__dict__ for n in needs], indent=1))
    return needs


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("-o", dest="overrides", action="append", default=[], metavar="KEY=VALUE",
                    help="an override of a design's param, by its root's name (router.y.stroke=200mm)")
    ap.add_argument("--start", action="append", help="the products to walk from (default: every design)")
    ap.add_argument("--write-lock", action="store_true", help="record the offers in supply.lock.json")
    args = ap.parse_args(argv)
    edits: dict[str, dict] = {}
    for item in args.overrides:
        key, _, value = item.partition("=")
        edits.setdefault(key.split(".")[0], {})[key] = value
    designs = []
    for name, (root, target, hook) in DESIGNS.items():
        o = edits.get(name, {})
        designs.append(Design(name, _needs(name, root, target, o), _offers(root, hook, o)))
    offers = [c for d in designs for c in d.offers]
    for start in args.start or list(DESIGNS):
        print(report(chain(designs, start)), end="\n\n")
    if args.write_lock:
        LOCK.write_text(lock(offers))
        print(f"wrote {LOCK.relative_to(EXAMPLES.parent)}")
        return 0
    changed = diff(read_lock(LOCK.read_text()), offers) if LOCK.is_file() else ["no lock yet: --write-lock"]
    print("offers against supply.lock.json:" + "".join(f"\n  {line}" for line in changed) if changed else
          "offers as locked")
    return 1 if changed else 0


if __name__ == "__main__":
    sys.exit(main())
