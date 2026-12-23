"""python -m aicad.kit manifest MODULE...   write each kit's manifest from its declaration (`aicad.kit.manifest`)
python -m aicad.kit check MODULE...      what each kit imports that this aicad lacks, or a release may change (`aicad.kit.contract`)"""
import sys

from aicad.errors import AicadError
from aicad.kit.contract import beyond, gone, sources
from aicad.kit.manifest import write


def _check(module: str) -> int:
    files = sources(module)
    lost, found = gone(files), beyond(files)
    for name, places in lost.items():
        print(f"{module}: {name} is not in this aicad ({', '.join(places)}): its changelog says what replaced it")
    for name, places in found.items():
        print(f"{module}: {name} is not aicad's to keep ({', '.join(places)})")
    if not found and not lost:
        print(f"{module}: imports only what aicad keeps")
    return 1 if found or lost else 0


def _manifest(module: str) -> int:
    print(write(module))
    return 0


def main(args: list) -> int:
    run = {"manifest": _manifest, "check": _check}.get(args[0]) if len(args) > 1 else None
    if run is None:
        print(__doc__, file=sys.stderr)
        return 2
    code = 0
    for module in args[1:]:
        try:
            code = max(code, run(module))
        except (AicadError, ImportError) as err:
            print(f"{module}: {err}", file=sys.stderr)
            code = 1
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
