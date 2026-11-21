# Sounds like

What a user says about a machine that moves a tool, and what it points to.

| the user says | in aicad |
|---|---|
| "a CNC router", "a mill", "an engraver" | one ball-screw stage placed three times, turns(..., allow=), covers_ok, drives with a stated cut, tip_ok |
| "a pen plotter", "a drawing machine" | one belt axis class placed twice, a servo pen lift (mech.Swing + mech.Follower, mech.lifts_ok) |
| "how hard can it cut?", "what feed?" | cutting_force(material, cutter, fz=, ap=, ae=, spindle=) (aicad help cutting) |
| "will it chatter", "is the router stiff enough", "how far does the tip move?" | cnc.tip_ok(cutter.tip, spoil, load=, within=, by=[x, y, z]): the band, its top terms and their fixes (aicad help tip) |
| "I measured it with a dial", "my machine deflects 0.1mm at 50N" | tip_ok(..., measured=[cnc.Dial(along=, moved=, force=, resolution=, at=)]); calibration-out-of-range: the model misses a term (aicad help tip) |
| "will it resonate?" | tip_ok's first mode line: the lumped model's, between Dunkerley and Rayleigh on the same model; low-first-mode under 30Hz |
| "homing", "limit switches", "pull-off" | LimitSwitch (aicad.kits.devices) and mech.trips_ok against the controller's homing (grbl's $27 by default; homing=cnc.Homing("Marlin", seek=25*mm/s, pull_off=2*mm)) |
| "grbl settings", "FluidNC config", "steps per mm" | controller_ok(self); aicad export --format fab writes controller/ (aicad help controller) |
| "the spindle's nose", "stickout" | Spindle(..., nose=) measured; EndMill(..., collet=, insert=): the tip from the stickout |
