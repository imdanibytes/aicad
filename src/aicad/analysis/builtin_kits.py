"""The built-in analysis kits (analysis layer spec §2.8): the modules `aicad.analysis.kits.load_builtin` imports, in
this order (the registry, `aicad help analyses` and `aicad analyse` list them so), each registering its
`AnalysisKit` on import. A new built-in kit adds one line here and nothing else outside its own files.

`TOP_LEVEL`: the spellings of kits older than the registry, kept as `aicad.<name>` (`from aicad import thermal`); a
new kit is spelled `from aicad.kits import <name>` and adds nothing to it.

The one core module that names the kits (tests/architecture/test_analysis_kits.py exempts it). Pure data."""

BUILTIN = (
    "aicad.analysis.fallbacks",  # the core's: temperature and modulus, their declared fallbacks and readers
    "aicad.kits.electrics_facets",
    "aicad.kits.thermal",
)

TOP_LEVEL = {"thermal": "aicad.kits.thermal"}
