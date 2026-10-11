# Comparison

![the options side by side](compare.png)

| option | status | size | mass | parts | checks | lints |
|---|---|---|---|---|---|---|
| plotter | ok | 434 x 534.15 x 130mm | 2458.17g | 60 | 119/119 | allowed ×6 |
| moving_bed | ok | 338 x 672 x 80mm | 1368.52g | 9 | - | exceeds-build-volume ×1 |

## Options

- plotter: `docs/superpowers/practice/plotter-probe/project/parts/plotter.py`
- moving_bed: `docs/superpowers/practice/plotter-probe/project/options/moving_bed.py`

## Differences

- size: 434 x 534.15 x 130mm (plotter) vs 338 x 672 x 80mm (moving_bed)
- mass: 2458.17g (plotter) vs 1368.52g (moving_bed)
- part fl: only in plotter
- part fr: only in plotter
- part rl: only in plotter
- part rr: only in plotter
- part feet[0]: only in plotter
- part feet[1]: only in plotter
- part feet[2]: only in plotter
- part feet[3]: only in plotter
- … 61 more part differences
- x: 0mm (plotter) vs - (moving_bed)
- y: 0mm (plotter) vs - (moving_bed)
- lift: 0mm (plotter) vs - (moving_bed)
- horn: -25deg (plotter) vs - (moving_bed)
- tx: 0mm (plotter) vs - (moving_bed)
- ty: 0mm (plotter) vs - (moving_bed)
- cover_z: 0.1mm (plotter) vs - (moving_bed)
- (root) features: Datum 20 (plotter) vs 2 (moving_bed)
