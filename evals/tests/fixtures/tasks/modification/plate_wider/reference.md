# Plate wider: the conventional change (the scorer's reference)

A fixture for the harness's own tests; not a real task.

## Must-haves

### wider: The plate is 20mm wider
- The plate is 80mm wide (x), within 0.5mm; its depth and thickness are as before.
- Source: U "make the plate 20mm wider"

### holes-stay-put: The holes are decoupled from the width
- The holes' positions come from their own parameters, so changing the width does not move them.
- Source: R checklist 1; U "the holes must stay exactly where they are"
- Signals: skill fitting-parts

## Must not change

### holes-fixed: The first hole's position
- Measure: `plate.holes[0].center`
- Source: U "the holes must stay exactly where they are"

### corner-hole-fixed: The last hole's position
- Measure: `plate.holes[3].center`
- Source: U "the holes must stay exactly where they are"

## Key measures

`bbox(plate)` for the width.
