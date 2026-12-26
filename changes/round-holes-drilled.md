### Fixed

- A `making.route` from a block drills a plain round hole through the part however it was modelled, not only one made by `Holes`: the bore of a `mech.SpurGear`, or a circle cut with `Extrude`. `toolpath.gcode_ok` writes the drill's G-code for it, and `making.bolted` can hold the part by it. A hole that ends in a flat floor or a step isn't drilled unless `Holes` made it, since the drill's point would cut into that.
