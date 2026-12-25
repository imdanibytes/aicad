### Added

- `aicad canary FILE --out SHEET.toml` lists what to read on the first machine made from a design, in the order of what a mistake costs: parts on the bench, put together, moved by hand, loaded, running. Each reading comes with how to take it and the design's own number. The made parts' weights and fits are on it, and what the checks work out: gaps, a sweep's closest pair, deflections, limits in sims, temperatures, first modes and propellers.
- `aicad canary SHEET.toml` reads the sheet back as it is filled in. It says whether each reading is as designed, off the model, a failure or too coarse to tell, whether a wrong one points at the making or the model, and what to read next. A reading not taken is never a pass, and nothing after a wrong one is asked for. `aicad help canary`.
- `reading("shaft run-out", how=..., stage="by hand", at_most=0.01 * mm)` in `checks()` asks for a reading of the design's own.
