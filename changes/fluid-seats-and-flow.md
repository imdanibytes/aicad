### Fixed

- The fluid kit refuses a flow, pressure, roughness or limit below 0, a pipe rougher than its bore, a groove that does not fit and a seal with no thickness. It read some of them as no loss at all (#77, #134).
- `Line.flow_at` refuses a line in which nothing resists the flow; it gave a flow (#78).
- `Regulator.checks` judges the glands' dead band at the inlet pressure that makes it widest, not at the lowest, and takes one inlet pressure given twice (#133).
