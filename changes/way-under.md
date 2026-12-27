### Added

- `resin.PryNotch(face_on_the_plate, flat_side, count=)` cuts notches into the edge a resin part prints on, near the corners, so a flat screwdriver gets under it. The lint `sla-way-under` warns of a part flat on the plate that is too low to lever off by hand (`[sla] max_hand_hold`, set from the first real prints) and has no notch, and the fab pack's `resin.md` says how each part comes off. Its limits stand on one real plate ([Resin printing](docs/guide/resin.md)).
