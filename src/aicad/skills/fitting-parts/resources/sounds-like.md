# Sounds like

What a user says about parts that go together, and the fit it points to
(research, appendix rows for §6, plus the fit rules of §7 and §10).

| the user says | the convention to apply |
|---|---|
| "cable won't plug in all the way", "port hole too small" | socket flush with the outside, the opening sized to the plug's overmold |
| "the screw hole is too tight", "the screw won't go through" | a clearance hole from hole.clearance() ([fits] hole calibrated) |
| "the screw strips the plastic" | a heat-set insert in a boss (`hole.insert`), or a pilot (`hole.pilot`) in a thicker boss |
| "the bearing falls out" | a printed press seat, hole.bore(bearing, fit="press"): the fit's own allowance, fixed (press 0.1mm, snug 0.25mm, slide 0.4mm over the ring; no [fits] key changes it); tighter or looser, choose another fit or give the bore's diameter, hole.bore(21.95*mm, fit="press"); a machined seat is fit(bearing, "press") with [fits] press |
| "the bearing won't go all the way in" | the seat's corner smaller than its chamfer; the shoulder's size |
| "the lid is too tight", "the board won't drop in" | clearance: 0.2 to 0.3mm round a lip, 0.5mm round a board |
| "the clip snapped" | a snap beam along the layers, tapered, with a root fillet |
