"""`python -m aicad.kit manifest MODULE...`: write each kit's manifest (`aicad.kit.manifest`) from its declaration."""
import sys

from aicad.errors import AicadError
from aicad.kit.manifest import write


def main(args: list) -> int:
    if len(args) < 2 or args[0] != "manifest":
        print(__doc__, file=sys.stderr)
        return 2
    for module in args[1:]:
        try:
            print(write(module))
        except (AicadError, ImportError) as err:
            print(f"{module}: {err}", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
