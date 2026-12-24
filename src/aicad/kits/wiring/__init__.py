"""The wiring kit: the cables that join a machine's devices, the clips that hold them, the sheaths they share, and the
checks of what they carry, down to the pin.

    from aicad.kits.wiring import JST_VH, Cable, Clip, cables_ok, electrics_ok, wiring_ok

- Cable runs: `cables` (`Cable`), `cable_catalogue` (chain cables, leads, terminals), `path` (a cable's path
  arithmetic), `rules` (the numbers `cables_ok` checks against), `cable_checks` (`cables_ok` and its rules as
  declarations), `clips` (`Clip`), `clip_catalogue` (bought clips and ties), `clip_rules` (a clip's mount and fit
  numbers), `sheaths` (`Sheath`) and `crossing_path` (a crossing's hump).
- What they carry: the sockets a cable ends at (`device_sockets`) and the pins of a device whose maker names none
  (`device_pins`), the circuits a machine's cables make and the current at each link (`circuits`, `links`, `ampacity`,
  `pull_ups`), `electrics_ok` and `estop_ok` (`electrics_checks`), the wiring to the pin (`landing`, `nets`,
  `wiring_checks`), and what the fab pack and the drawings write of them (`wiring_tables`, `wiring_drawing`).
- In `kernel`, what reads the built model: `solve` (a cable solved and drawn), `clip_bodies`, `sheath_bodies`,
  `crossings`, the rules measured (`measured`, `clip_measured`, `sheath_measured`, `span_measured`, `clip_clear`,
  `electrics_measured`, `wiring_measured`), `shared` (what the cable and span rules both read), `fab_harness` and
  `fab_electrics` (the wiring in the fab pack), `harness` (`aicad export --format cables`) and `drawing_wiring`
  (`aicad drawing --wiring`).

It reads a device by its ports (`power=`, `pins=`), never by its class: the devices themselves are the devices kit's
(`aicad.kits.devices`), a controller's settings and its inputs' pull-up its kit's (`pull_ups`: the cnc kit's grbl 5mA).

Pure Python but for `aicad.kits.wiring.kernel`: never imports OCP or `aicad.kernel`."""
from aicad.analysis.facets import Reader
from aicad.kit import Kit, register
from aicad.kits.wiring import cable_catalogue, clip_catalogue, device_sockets, wiring_kinds
from aicad.kits.wiring.cable_catalogue import *  # noqa: F403
from aicad.kits.wiring.device_sockets import *  # noqa: F403
from aicad.kits.wiring.clip_catalogue import *  # noqa: F403
from aicad.kits.wiring.cables import Cable, CableError, WiringError
from aicad.kits.wiring.clips import Clip, ClipError
from aicad.kits.wiring.sheaths import Sheath
from aicad.kits.wiring.cable_checks import CableRule, ChainRule, ClipRule, SheathRule, cables_ok
from aicad.kits.wiring.electrics_checks import ElectricsRule, electrics_ok, estop_ok
from aicad.kits.wiring.wiring_checks import WiringRule, wiring_ok

__all__ = [
    "cable_catalogue", *cable_catalogue.__all__, "device_sockets", *device_sockets.__all__,
    "clip_catalogue", *clip_catalogue.__all__,
    "Cable", "CableError", "WiringError", "Clip", "ClipError", "Sheath",
    "CableRule", "ChainRule", "ClipRule", "SheathRule", "cables_ok",
    "ElectricsRule", "electrics_ok", "estop_ok", "WiringRule", "wiring_ok",
]

_KERNEL = "aicad.kits.wiring.kernel"

# the kit's declaration (`aicad.kit`): found by `aicad/builtin_kits/wiring.kit`
KIT = register(Kit(
    name="wiring", module=__name__,
    summary="cables, clips and sheaths, and a machine's circuits checked from the supply to the pin",
    rows=tuple(f"aicad.kits.wiring.{m}:ITEMS" for m in ("cable_catalogue", "clip_catalogue", "device_sockets")),
    rank="wiring", kinds=wiring_kinds.KINDS,
    packs=(f"{_KERNEL}.fab_harness",),
    exports=(("cables", f"{_KERNEL}.harness:export_cables"),),
    diagrams=(("wiring", f"{_KERNEL}.drawing_wiring:write_wiring"),),
    warnings=(
        # cables_ok: a stock lead that can't turn at its typical 10·d, a cable not rated for a moving chain, a clamp
        # past 30·d or the fixed end's removed, a terminal over its rating, separators unpublished, a compartment
        # over 60%, a narrow chain with a large radius
        "cable-turn", "cable-unrated", "cable-clamp", "cable-current", "chain-separator", "chain-fill", "chain-narrow",
        # its clips: a bundle near its clip's limit (or loose in a P-clip), an adhesive face not printed on the bed, an
        # adhesive mount past its temperature, surface, load or hanging a vertical run, a printed mount's untested
        # retention; its spans: a moving one over 300mm, one ending at a bare port, a first clip too near its
        # terminal, a bundle span over 305mm
        "clip-fit", "clip-face", "clip-adhesive", "clip-printed", "cable-moving-span", "cable-unfixed",
        "cable-lead-in", "cable-bundle-ties",
        # two bundle mates drawn through each other as they gather into the stop they share
        "cable-apart",
        # a cable in a cable's over= that it never crosses at any pose read
        "cable-over-unused",
        # electrics_ok: a limit switch wired normally open (grbl's wiring wiki), a motor over its driver's range
        "limit-no", "driver-current",
        # wiring_ok: a stepper winding landed reversed on its driver's phase (it turns the other way)
        "winding-reversed",
        # the fab pack's own: a cable core no crimp contact of its terminal takes
        "fab-contact-wire"),
    pack_warnings=("fab-contact-wire",),
    stops=(
        # a cable that cannot be declared or solved: an end or a clip with no direction, a via that is neither a port
        # nor a chain, a waypoint behind an unexported child, a stock lead through a chain, a junction two cables both
        # start or both end at
        "bad-cable",
        # a cable's cores on its pins that cannot be declared or landed (Cable(wiring=, spare=)): an unknown core or
        # pin, a core named twice, a pin two cores land on that do not share their other end, a core neither named nor
        # spare; a match left ambiguous or a needed pin left over, raised when a check reads the landing
        "bad-wiring",
        # a clip that cannot be declared or placed: a host that is not a direct child, no planar face under it, its run
        # out of the face's plane, a family the host's process refuses, a tie wider than it takes
        "bad-clip",
        # a terminal that does not hold its core, a socket that does not take the terminal or the section, more
        # conductors than a socket's poles take (a crimp that does not hold is not a judgement call: not allowable)
        "cable-fit"),
    scopable=("cable-current", "driver-current"),  # by the cable, and by the driver's port
    readers=(
        Reader("cables_ok: current", ("temperature[cable]",),
               "each conductor's, terminal's and socket's rating read at the cable's temperature (ambient= by "
               "default)", (f"{_KERNEL}.cable_lengths",)),
        Reader("electrics_ok: supply, volts", ("air[part]",),
               "a supply's derating curve and a contact's 40°C read at the air round it (ambient= by default)",
               (f"{_KERNEL}.electrics_measured",)),
        Reader("electrics_ok: rated", ("temperature[cable]",),
               "each link's rating read at its cable's temperature, as cables_ok reads it",
               (f"{_KERNEL}.electrics_measured",)),
        Reader("cables_ok: clip rules and span offers", ("temperature[part]",),
               "a clip's host's temperature against the clip's and its adhesive's range (a stepper's 50°C beside one)",
               (f"{_KERNEL}.clip_measured", f"{_KERNEL}.span_measured")),
    ),
))
