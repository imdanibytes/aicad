"""The built-in analysis kits (analysis layer spec §2.8): found, not listed. `CORE` (the core's own facets, the
`declared` kit) comes first, then each kit named by a file in `aicad/analysis/builtin/` (`<kit>.kit`, holding its
module's name on one line), in the files' name order. A new built-in kit adds its own file there, so two kits built
in parallel touch no file in common; `aicad.analysis.kits.load_builtin` imports each, and each registers its
`AnalysisKit` on import.

Pure Python: reads the folder's file names and lines, never imports a kit."""
from pathlib import Path

CORE = "aicad.analysis.fallbacks"  # the core's: temperature and modulus, their declared fallbacks and readers
FOLDER = Path(__file__).parent / "builtin"
SUFFIX = ".kit"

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


