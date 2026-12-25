### Fixed

- A grown casting keeps its draft right up to a machined face. A rounding or a fillet that ran on from a face named by `machined(...)` was blended into it and had no draft where they met; the machined face now stands a step proud of it.
- The engine example's castings all draw from their moulds: the head's side walls lean the same way as the cam cover's lugs on them, the block's mount bosses are drafted both ways from the parting line, and the cam caps and mount brackets have their draft everywhere.
- The engine example's water jacket has no sealed pocket: the end head bolts' bosses hang from the deck, and the core runs on under them. Fixes #322
- The engine example's main bearing oil feeds can be drilled: from outside, through the gallery, each mouth plugged. Fixes #324
