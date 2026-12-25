### Fixed

- `min_wall`, `thin-wall`, `mould-thin-wall`, `cast-thin-wall` and `forge-thin-wall` read a wall brought to a sharp edge under 30deg as 0mm there. A wedge ending in a 0.05mm face failed, and the same wedge ending in an edge passed (#330).
- `mould-draft`, `cast-draft` and `forge-draft` find a curved face's least draft wherever it is on the face, on a grid as fine as the face turns, and point at it. They read nine points a face, so a lobed side with no draft on its lobes passed (#329). A round face has no draft on the line it parts along, and a fillet none in a sliver beside an upright wall; neither is reported, only low draft over a quarter of the face's height and a twentieth of its area.

### Added

- `aicad.kernel.surfaces` is on the list of modules a kit may import: a face's curvature, how two faces meet, a part's sharp edges and a face's samples as fine as it turns.
