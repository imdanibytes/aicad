"""The built-in analysis kits (analysis layer spec §2.8): found, not listed. `CORE` (the core's own facets, the
`declared` kit) comes first, then each kit named by a file in `aicad/analysis/builtin/` (`<kit>.kit`, holding its
module's name on one line), in the files' name order. A new built-in kit adds its own file there, so two kits built
in parallel touch no file in common; `aicad.analysis.kits.load_builtin` imports each, and each registers its
`AnalysisKit` on import.

`TOP_LEVEL`: the spellings of kits older than the registry, kept as `aicad.<name>` (`from aicad import thermal`); a
new kit is spelled `from aicad.kits import <name>` and adds nothing to it.

Pure Python: reads the folder's file names and lines, never imports a kit."""
from pathlib import Path

CORE = "aicad.analysis.fallbacks"  # the core's: temperature and modulus, their declared fallbacks and readers
FOLDER = Path(__file__).parent / "builtin"
SUFFIX = ".kit"

TOP_LEVEL = {"thermal": "aicad.kits.thermal"}

_FOUND: list = []


def builtin_modules() -> tuple:
    """`CORE`, then every module a `builtin/<kit>.kit` file names, in the files' name order (read once)."""
    if not _FOUND:
        named = []
        for path in sorted(FOLDER.glob(f"*{SUFFIX}")):
            module = path.read_text(encoding="utf-8").strip()
            if module and module not in named:
                named.append(module)
        _FOUND.append((CORE, *named))
    return _FOUND[0]


def __getattr__(name: str):
    if name == "BUILTIN":  # the old name of the list
        return builtin_modules()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")  # builtin-ok: the module protocol
