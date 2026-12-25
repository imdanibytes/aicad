### Fixed

- `Extrude(taper=)` of a lobed outline (`Sketch.fourier`, a knob's) no longer fails as `invalid-solid`: its far edge is fitted as closely as a `Draft`'s is (#257).
- A tapered or drafted straight or round side is a true plane or cone, no longer a freeform face, where the outline has a curve in it.
