### Added

- `resin.PryNotch(face_on_the_plate, flat_side)` cuts a notch into the edge a resin part prints on, so a scraper gets under it. The lint `sla-way-under` warns of a part flat on the plate over more than `[sla] max_stuck_area` (1000mm²) with nowhere for a scraper. Its limits are provisional, and it does not work out how hard the print holds ([Resin printing](docs/guide/resin.md)).
