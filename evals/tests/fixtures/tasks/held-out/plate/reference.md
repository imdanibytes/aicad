# Plate: the conventional design (the scorer's reference)

A fixture for the harness's own tests; not a real task.

## Must-haves

### four-holes: Four screw holes, one near each corner
- One clearance hole for an M3 screw (3.2 to 3.6mm across) at each corner, through the plate.
- Source: U "a screw hole near each corner"
- Signals: check holes clear; skill designing-for-fdm/walls

### edge-distance: Holes clear the edges
- Each hole's edge is at least 4mm from the plate's edge, so the plate does not split.
- Source: R checklist 2
- Signals: code thin-wall; check min_wall

### size: About 60mm by 40mm
- The plate is within 5mm of 60mm by 40mm, and at least 3mm thick.
- Source: U "about 60mm by 40mm"; R checklist 1

## Also expected

- A docstring that records what was given and what was assumed.

## Scoring

Strict, as the practice rounds: every must-have and every applicable Check item.
