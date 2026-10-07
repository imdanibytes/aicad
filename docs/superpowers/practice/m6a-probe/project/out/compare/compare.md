# Comparison

![the options side by side](compare.png)

| option | status | size | mass | parts | checks | lints |
|---|---|---|---|---|---|---|
| enclosure | ok | 56 x 98 x 6mm | 21.9341g | 1 | 2/2 | none |
| counterbored | ok | 56 x 98 x 7.5mm | 31.9642g | 1 | 2/2 | potential-overhang ×4 |

## Options

- enclosure: `parts/enclosure.py:Lid`
- counterbored: `options/lid_cb.py`

## Differences

- size: 56 x 98 x 6mm (enclosure) vs 56 x 98 x 7.5mm (counterbored)
- mass: 21.9341g (enclosure) vs 31.9642g (counterbored)
- thickness: 3mm (enclosure) vs 4.5mm (counterbored)
- (root) features: Extrude 3 (enclosure) vs 4 (counterbored)
