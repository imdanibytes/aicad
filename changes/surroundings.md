### Added

- `Surroundings`: the air and the gravity a design is worked out in, said once for a sim (`Sim("on Mars", surroundings=Surroundings(planet="mars"))`), for a run (`-o surroundings.altitude=3km`) or for a project (`[surroundings]`). A height, a temperature, a pressure, a gravity, any of seven gases, or Earth, Mars, Venus, Titan, the Moon or Kerbin. Left out, every result is as it was. Wings, propellers, air flow, still-air cooling and every check that weighs something read it, and say so where their sums do not hold there (`aicad help surroundings`).

### Changed

- `aero.flies_straight`, `propeller.flies_ok`, `propeller.blades_ok` and `propeller.shape` lose `altitude=` and `celsius=`: say them as `surroundings=` of a sim, and to `propeller.shape` as `air=Surroundings(altitude=...)`.
- The flow kit refuses air that would pass 0.3 of its speed of sound (`too-fast-to-solve`). It solved it as if air could not be squeezed.
