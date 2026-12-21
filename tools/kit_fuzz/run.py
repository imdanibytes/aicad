"""Run independent kit checks, retaining failures for the final summary."""
import argparse
import importlib
from pathlib import Path
import traceback


def main():
    if not __debug__:
        raise SystemExit("Run without -O so assertions are enabled")
    kits = sorted(p.stem for p in Path(__file__).parent.glob("*.py") if p.stem != "run")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kits", nargs="*", help="kit names (default: all)")
    parser.add_argument("--seed", type=int, help="override each kit's fixed seed")
    parser.add_argument("--cases", type=int, help="override each kit's case count")
    args = parser.parse_args()
    if args.cases is not None and args.cases < 1:
        parser.error("--cases must be positive")
    selected = args.kits or kits
    unknown = set(selected) - set(kits)
    if unknown:
        parser.error(f"unknown kits {sorted(unknown)}; choose from {kits}")
    kwargs = {k: v for k, v in vars(args).items() if k != "kits" and v is not None}
    failures = []
    for kit in selected:
        try:
            importlib.import_module(kit).main(**kwargs)
        except Exception:
            failures.append(kit)
            print(f"FAIL {kit}", flush=True)
            traceback.print_exc()
        else:
            print(f"PASS {kit}", flush=True)
    print(f"{len(selected)} kits, {len(failures)} failed", *failures)
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
