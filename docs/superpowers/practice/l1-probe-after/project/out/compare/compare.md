# Comparison

![the options side by side](compare.png)

| option | status | size | mass | parts | checks | lints |
|---|---|---|---|---|---|---|
| gap05 | ok | 67 x 36.2 x 27.4mm | 63.5879g | 6 | 25/25 | allowed ×1 |
| gap03 | ok | 66.6 x 35.8 x 27.4mm | 63.2648g | 6 | 25/25 | port-obstructed ×1, allowed ×1 |

## Options

- gap05: `parts/gadget.py -o side_gap=0.5mm`
- gap03: `parts/gadget.py -o side_gap=0.3mm`

## Differences

- size: 67 x 36.2 x 27.4mm (gap05) vs 66.6 x 35.8 x 27.4mm (gap03)
- side_gap: 0.5mm (gap05) vs 0.3mm (gap03)
- door.length: 67mm (gap05) vs 66.6mm (gap03)
- door.width: 36.2mm (gap05) vs 35.8mm (gap03)
- shell.length: 67mm (gap05) vs 66.6mm (gap03)
- shell.width: 36.2mm (gap05) vs 35.8mm (gap03)
