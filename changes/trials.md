### Added

- `aicad mutate FILE` asks whether a design's checks would notice a mistake. It breaks the design one small way at a time, in a copy (a length 30% off, a screw a size smaller, a step left out), and says which breaks a check caught and which got only an info finding, and which changed the design and passed all the same.
- `aicad fuzz FILE` asks where a design stops working. It builds it at other values of its parameters (`--vary wall=2mm..4mm`), in a copy, and shows each kind of failure once, with the fewest changed parameters that still give it. `aicad help trials`.
