### Fixed

- `sla-first-layers` counts the transition layers too (`[sla] transition_layers`, 8 by default): they still get extra exposure and swell. Before, a 0.5mm bevel passed where the swelling went 0.65mm up, and a sliding fit jammed on a real print.
