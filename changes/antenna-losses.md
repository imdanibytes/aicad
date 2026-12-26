### Added

- `rf.PatchArray.feed`: an antenna's losses, worked out from its printed lines (`rf.printed_feed`) stated (`rf.feed_loss`), or both (`beyond=`), with the facets `directivity` and `loss` beside `gain`, and the material property `loss_tangent` (#383).
- `rf.between`: a taper known only to lie between two, with every figure of the beam banded over it (#386).

### Changed

- `rf.pattern`'s `gain` is its directivity less its feed's loss. `rf.beam_ok(gain=)` on an antenna whose `feed` isn't stated warns `rf-loss-unknown`: it used to pass on a gain with no losses in it (#383).

### Fixed

- `rf.PatchArray.margin` takes `(along x, along y)`, so a board with uneven spacings is drawn at its size (#385).
- An antenna whose board has no `permittivity` is refused for that, not as "no antenna".
