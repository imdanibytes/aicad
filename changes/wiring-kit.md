### Added

- `Kit(diagrams=(("name", "module:function"),))`: a kit's own drawing of a whole model, as `aicad drawing --wiring` is.
- `Kit(pack_warnings=("code",))`: those of a kit's `warnings` only the fab pack raises.
- An import of a name `aicad` lacks and a kit has says which kit: `it is the wiring kit's: from aicad.kits.wiring import Cable`.

### Changed

- Cables, clips, sheaths, sockets, terminals and the circuits' checks are a kit, `aicad.kits.wiring`: `from aicad.kits.wiring import Cable, Clip, cables_ok`. Everything `aicad.parts` gave of them is there under its own name: `Cable`, `CableSpec`, `Clip`, `ClipSpec`, `TieSpec`, `Sheath`, `Socket`, `Terminal`, their errors and rules, `cable()`, `clip()`, `tie()`, `socket()`, `terminal()`, `awg_mm2()` and every catalogue row (`JST_VH`, `CF10_4X05C`, `HT_MB4A`, ...). `aicad.parts` no longer gives them.
- `cable_catalogue`, `clip_catalogue` and `device_sockets` in `aicad.kits.wiring` were `cable_data`, `clip_data` and `socket_data` in `aicad.parts`.
- The modules under `aicad.cables` and `aicad.electrics` are under `aicad.kits.wiring`, of the same names but for `cables` (was `cable`), `cable_catalogue` (`catalogue`), `cable_checks` (`ok`), `electrics_checks` (`electrics_ok`) and `wiring_checks` (`wiring_ok`).

### Removed

- `aicad.cables_ok`, `aicad.electrics_ok`, `aicad.estop_ok` and `aicad.wiring_ok`: import them from `aicad.kits.wiring`.
- `aicad.kernel.measure.base.circuits_for`, `aicad.kernel.measure.base.landings_for` and `aicad.kernel.measure.base.nets_for`: they are in the wiring kit's `circuits`, `landing` and `nets`.
