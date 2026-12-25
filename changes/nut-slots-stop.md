### Changed

- `hole.nut_trap(slot=)`: the slot stops where it first comes out of the material, with an info note when the part has more material that way. It cut through everything, the far wall of a hollow part included. `Holes(..., until="all")` asks for that (#282).
