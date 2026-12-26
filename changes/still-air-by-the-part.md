### Changed

- `thermal.FREE_AIR` is no longer 5 W/m²K (2.5 to 10) for everything. `thermal.network` works out what still air takes from each part, from how its skin stands, its size and its rise, and its range is 0.67 to 1.33 times that. Tall parts read hotter than before and small ones cooler, and ranges are narrower. For the old figure write `thermal.convection(5, 2.5, 10)` (#377).
