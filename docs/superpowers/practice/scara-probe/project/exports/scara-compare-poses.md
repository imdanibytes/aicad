# Comparison

![the options side by side](compare.png)

| option | status | size | mass | parts | checks | lints |
|---|---|---|---|---|---|---|
| scara | ok | 235.912 x 323.559 x 130.5mm | 1487.29g | 29 | 131/131 | unused-port ×17, allowed ×19 |
| far_left | ok | 225.978 x 418.814 x 130.5mm | 1487.29g | 29 | 80/80 | unused-port ×17, allowed ×19 |
| near_right | ok | 231.09 x 312.994 x 130.5mm | 1487.29g | 29 | 80/80 | unused-port ×17, allowed ×19 |

## Options

- scara: `parts/scara.py`
- far_left: `parts/scara.py -o q1=47.3deg -o q2=-43.2deg`
- near_right: `parts/scara.py -o q1=-0.47deg -o q2=-122.4deg`

## Differences

- size: 235.912 x 323.559 x 130.5mm (scara) vs 225.978 x 418.814 x 130.5mm (far_left) vs 231.09 x 312.994 x 130.5mm (near_right)
- q1: 54.77deg (scara) vs 47.3deg (far_left) vs -0.47deg (near_right)
- q2: -114.47deg (scara) vs -43.2deg (far_left) vs -122.4deg (near_right)
