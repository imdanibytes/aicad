# Cut list

## Bought by length

| id | designation | length | end a | end b | stock | note |
|--|--|--|--|--|--|--|
| C01 | MGN12 rail 500mm | 500 | E 12.5mm (HIWIN 5 to 20) | E 12.5mm (HIWIN 5 to 20) | gap: see GAPS.md | x 2 |
| C02 | SFU1204 ball screw 428mm | 428 | BF10: K, Ø8 h7 x 10, snap-ring groove Ø7.6 x 0.9 at 7.9; mates BF10 | BK10: J, Ø10 h7 x 39, M10x1 x 16, Ø8 h7 x 15; mates BK10 | gap: see GAPS.md |   |
| C03 | MGN12 rail 450mm | 450 | E 12.5mm (HIWIN 5 to 20) | E 12.5mm (HIWIN 5 to 20) | gap: see GAPS.md | x 2 |
| C04 | SFU1204 ball screw 410mm | 410 | BF10: K, Ø8 h7 x 10, snap-ring groove Ø7.6 x 0.9 at 7.9; mates BF10 | BK10: J, Ø10 h7 x 39, M10x1 x 16, Ø8 h7 x 15; mates BK10 | gap: see GAPS.md |   |
| C05 | MGN12 rail 240mm | 240 | E 7.5mm (HIWIN 5 to 20) | E 7.5mm (HIWIN 5 to 20) | gap: see GAPS.md | x 2 |
| C06 | SFU1204 ball screw 198mm | 198 | BF10: K, Ø8 h7 x 10, snap-ring groove Ø7.6 x 0.9 at 7.9; mates BF10 | BK10: J, Ø10 h7 x 39, M10x1 x 16, Ø8 h7 x 15; mates BK10 | gap: see GAPS.md |   |
| C07 | IGUS_08_30_R48 drag chain 360mm | 18 links (360mm) |   |   | links of its spec |   |

## Cables

W1's cut list, as `aicad export --format cables` writes it, with the BOM ids added.

```
# router: cut list: lengths from cables_ok's records; bands IPC/WHMA-A-620 (+, all -0)
# warnings: chain-separator at router (allowed: igus series 08's separators are unpublished; this chain's 12mm bound holds any of them): cables_ok(x.chain): width
id	cable	spec	cores	mm2	od mm	free mm	worst pose	bound mm	shortest pose	slack	chain mm	in-chain band	clamps mm	end a	end a mm	end b	end b mm	loop mm	cut mm	band mm	clamp marks from end a	clips from end a	g/m	weight g	taut mm	clips mm	lanes mm
C10	router.sp_cable	CF10_4G15C	4	1.5	9 (sourced)	1095.8	-o z_pos=-40mm	0.5	-o z_pos=40mm	0.05 (typical)	360	±9.4mm	0		0 (none: its lead starts there)	FERRULE_15	15 (sourced)	0	1640	102	x.chain.moving 442.9mm; x.chain.fixed 802.9mm	x.sp_clip 267.8mm; x.beam_clip 907.1mm; drop 1098.1mm; foot 1427.2mm	144	236.2	684.8	112	34.1
C11	router.x_cable	CF9_4X05	4	0.5	5.5 (sourced)	891.5	as built	0	as built	0.05 (typical)	0		0	JST_XH	10 (typical)	FERRULE_05	11 (sourced)	0	1040	51		x_drop 196.1mm; x_corner 427.1mm; x_cable_c1 653.9mm; x_left 880.4mm	36	37.4	600.2	112	0
C08	router.x_lead	LEAD_23HS22	4		4 (typical)	161.2	as built	0	as built		0		0		0 (none: its lead starts there)	JST_XH	10 (typical)	0	300 (stock: not cut)						0	0	0
C11	router.y_cable	CF9_4X05	4	0.5	5.5 (sourced)	331.3	as built	0	as built	0.05 (typical)	0		0	JST_XH	10 (typical)	FERRULE_05	11 (sourced)	0	430	51		y_back 57.3mm; foot 212.2mm	36	15.5	126.1	47	10.5
C08	router.y_lead	LEAD_23HS22	4		4 (typical)	113.6	as built	0	as built		0		0		0 (none: its lead starts there)	JST_XH	10 (typical)	0	300 (stock: not cut)						0	0	0
C09	router.z_cable	CF10_4X05C	4	0.5	7 (sourced)	752.8	as built	0	as built	0.05 (typical)	360	±12.6mm	0	JST_XH	10 (typical)	FERRULE_05	11 (sourced)	0	1280	51	x.chain.moving 73mm; x.chain.fixed 433mm	x.beam_clip 538.3mm; drop 733.4mm; foot 1066.2mm	68	87	523.8	84	43.9
C08	router.z_lead	LEAD_23HS22	4		4 (typical)	162.8	as built	0	as built		0		0		0 (none: its lead starts there)	JST_XH	10 (typical)	0	300 (stock: not cut)						0	0	0

# cut mm = (free mm - taut mm) x (1 + slack) + taut mm + chain mm + clamps mm + clips mm + lanes mm + end a mm + end b mm + loop mm, rounded up to 10mm (never down); free mm the free spans at their worst, the bound in, less the bracket-to-clamp spans (clamps mm); taut mm the part of it on still spans between supports, which takes no slack; a stock lead or a length= cable is not cut

# to buy
item	quantity	unit
CF10_4G15C	1.74	m
CF10_4X05C	1.33	m
CF9_4X05	1.57	m
FERRULE_05	12	ferrules
FERRULE_15	4	ferrules
JST_XH	6	terminals
HT_MB3A	1	clips
HT_MB4A	8	clips
HT_T18R	1	ties
HT_T50R	8	ties
M3, length to suit (HT_MB4A's base + 3 to 6mm)	8	screws
# not bought by the metre: router.x_lead (LEAD_23HS22, 300mm stock lead); router.y_lead (LEAD_23HS22, 300mm stock lead); router.z_lead (LEAD_23HS22, 300mm stock lead)
# metres: each cut plus its A-620 band (a cut may come out that much long, never short); terminals one per cable end, their crimp contacts not listed; ferrules one on each conductor
# clips: one per catalogue clip, by row (a printed TIE_SLOT is its host's own feature: none bought); ties: one per tie-based clip, by row; screws: one per screwed mount, by size and length under the head (ISO 4762): MxL where the hole goes through, the clip's base (unpublished at its hole) taken at the clip's full height, so its tip may stand that much proud; length to suit where a blind tapped hole, a T-nut's slot floor or an insert's hole stops it: the clip's base at its hole plus the range given (each mount line says why); nuts (ISO 4032), T-nuts and heat-set inserts one per screw that takes one

# chains
chain	spec	layout	slots	separator	fill
router.x.chain	IGUS_08_30_R48	| CF10_4G15C | sep | CF10_4X05C |	CF10_4G15C 10mm, CF10_4X05C 8mm	unpublished	23%
```
