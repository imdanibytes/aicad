# Gaps and allowed warnings

Every value the pack could not fill is a line here with what would fill it, and every warning the model allowed is listed with the reason it was allowed. Nothing is left blank silently.

## Gaps (15)

| where | what is missing | what would fill it |
|---|---|---|
| JST_XH | JST_XH: its crimp contact's part number is not in aicad's catalogue (6 housings used) | Terminal(..., contact="<part number>", contact_source=Source(...)) from the housing's maker, or read it from its catalogue page |
| drop | M3 screw of drop (HT_MB4A): length to suit, HT_MB4A's base thickness at its hole is unpublished; reach and build_order do not see clip screws yet, so it is reached by hand | ClipSpec(base=<its thickness at the hole>) on HT_MB4A gives it a stock length by rule C |
| foot | M3 screw of foot (HT_MB4A): length to suit, HT_MB4A's base thickness at its hole is unpublished; reach and build_order do not see clip screws yet, so it is reached by hand | ClipSpec(base=<its thickness at the hole>) on HT_MB4A gives it a stock length by rule C |
| x.beam_clip | M3 screw of x.beam_clip (HT_MB4A): length to suit, HT_MB4A's base thickness at its hole is unpublished; reach and build_order do not see clip screws yet, so it is reached by hand | ClipSpec(base=<its thickness at the hole>) on HT_MB4A gives it a stock length by rule C |
| x.rails[0] | MGN12 rail 450mm: the stock length it is cut from is not in its spec | order it from a stated stock length and say so with buy(...)'s why=, or give the spec a stock length from its catalogue |
| x.screw | SFU1204 ball screw 410mm: the stock length it is cut from is not in its spec | order it from a stated stock length and say so with buy(...)'s why=, or give the spec a stock length from its catalogue |
| x.sp_clip | M3 screw of x.sp_clip (HT_MB4A): length to suit, HT_MB4A's base thickness at its hole is unpublished; reach and build_order do not see clip screws yet, so it is reached by hand | ClipSpec(base=<its thickness at the hole>) on HT_MB4A gives it a stock length by rule C |
| x.z.rails[0] | MGN12 rail 240mm: the stock length it is cut from is not in its spec | order it from a stated stock length and say so with buy(...)'s why=, or give the spec a stock length from its catalogue |
| x.z.screw | SFU1204 ball screw 198mm: the stock length it is cut from is not in its spec | order it from a stated stock length and say so with buy(...)'s why=, or give the spec a stock length from its catalogue |
| x_cable_c1 | M3 screw of x_cable_c1 (HT_MB4A): length to suit, HT_MB4A's base thickness at its hole is unpublished; reach and build_order do not see clip screws yet, so it is reached by hand | ClipSpec(base=<its thickness at the hole>) on HT_MB4A gives it a stock length by rule C |
| x_corner | M3 screw of x_corner (HT_MB4A): length to suit, HT_MB4A's base thickness at its hole is unpublished; reach and build_order do not see clip screws yet, so it is reached by hand | ClipSpec(base=<its thickness at the hole>) on HT_MB4A gives it a stock length by rule C |
| x_drop | M3 screw of x_drop (HT_MB4A): length to suit, HT_MB4A's base thickness at its hole is unpublished; reach and build_order do not see clip screws yet, so it is reached by hand | ClipSpec(base=<its thickness at the hole>) on HT_MB4A gives it a stock length by rule C |
| x_left | M3 screw of x_left (HT_MB4A): length to suit, HT_MB4A's base thickness at its hole is unpublished; reach and build_order do not see clip screws yet, so it is reached by hand | ClipSpec(base=<its thickness at the hole>) on HT_MB4A gives it a stock length by rule C |
| y.rails[0] | MGN12 rail 500mm: the stock length it is cut from is not in its spec | order it from a stated stock length and say so with buy(...)'s why=, or give the spec a stock length from its catalogue |
| y.screw | SFU1204 ball screw 428mm: the stock length it is cut from is not in its spec | order it from a stated stock length and say so with buy(...)'s why=, or give the spec a stock length from its catalogue |

## Allowed warnings (5)

| code | where | reason |
|---|---|---|
| chain-separator | router | igus series 08's separators are unpublished; this chain's 12mm bound holds any of them |
| short-engagement | router | Y's bed's eight M5x16 engage 9.5mm (1.9·d) under its 6.5mm of floor, and each foot bracket's two M5x12 engage 9.2mm (1.84·d) under its 8mm foot, in the 12mm base, the most a stock length gives: an M5x20 or an M5x16 would come 1.5mm or 1.2mm out of its underside, standing out unguarded, a knock burrs its thread, which then has to come back out through the tap |
| short-engagement | x | Z's bed's four M5x16 engage 9.5mm (1.9·d) in the 12mm plate, the most a stock length gives under the bed's 6.5mm of floor: an M5x20 would come 1.5mm out of the plate's back face (one of them 6mm short of the chain's riser), standing out unguarded, a knock burrs its thread, which then has to come back out through the tap |
| short-engagement | y | the spoilboard's four M5x20 countersunk engage 8.2mm (1.64·d) in the 12mm table, the most a stock length gives: an M5x25 would come 1.2mm out of its underside, standing out unguarded, a knock burrs its thread, which then has to come back out through the tap |
| stiffness-straddles | router | wood: X straddles until the left upright's plate band and the cutter's (its one flute's 0.6·D soft end, assumed) are at their stiff ends together; Z's soft end is 101µm against 100, on a band edge within the foot brackets' approximate plate band and their joints' EC3 limit, the base settling it: a dial at the tip under a known side load says where each sits; aluminium: no three terms settle X, the cutter settles Y and the base Z, and the 56µm of play (the nut's 50, the guides' 3 + 3) is over the 25µm: the cut reverses its force on the nut (climb milling, a slot's cross-feed), which firmware backlash compensation, acting on commanded reversals only, never takes out; a preloaded (double-nut) SFU1204 does |
