# Comparison

![the options side by side](compare.png)

| option | status | size | mass | parts | checks | lints |
|---|---|---|---|---|---|---|
| windowed | ok | 548 x 463 x 218.1mm | 6019.4g | 67 | 179/179 | unused-port ×2, allowed ×84 |
| solid | ok | 548 x 463 x 218.1mm | 6800.76g | 67 | 179/179 | unused-port ×2, allowed ×84 |

## Options

- windowed: `parts/plotter.py`
- solid: `parts/plotter.py -o rim=0mm`

## Differences

- mass: 6019.4g (windowed) vs 6800.76g (solid)
- rim: 24mm (windowed) vs 0mm (solid)
- base_0_0.rim: 24mm (windowed) vs 0mm (solid)
- base_0_1.rim: 24mm (windowed) vs 0mm (solid)
- base_0_2.rim: 24mm (windowed) vs 0mm (solid)
- base_1_0.rim: 24mm (windowed) vs 0mm (solid)
- base_1_1.rim: 24mm (windowed) vs 0mm (solid)
- base_1_2.rim: 24mm (windowed) vs 0mm (solid)
- base_2_0.rim: 24mm (windowed) vs 0mm (solid)
- … 2 more param differences
- base_0_0 features: Extrude 5 (windowed) vs 4 (solid)
- base_1_1 features: Extrude 11 (windowed) vs 10 (solid)
- base_2_0 features: Extrude 5 (windowed) vs 4 (solid)
- base_2_2 features: Extrude 6 (windowed) vs 5 (solid)
