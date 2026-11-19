"""The pottery toy kit (open core spec §4.9): hand-formed clay fired in a kiln. O1 gives it its `Kit` and one catalog
part (`parts.KilnShelfPost`); its process, settings, material, property, trait and drawing note land in O2-O5
(`tests/test_toy_kit.py` skips each until then).

Not registered on import: a test registers it for a block (`aicad.kit.registered(KIT)`)."""
from aicad.kit import Kit

KIT = Kit(name="pottery", module=__name__, requires=(), parts="tests.kits_toy.pottery.parts",
          summary="hand-formed clay fired in a kiln: kiln furniture")
