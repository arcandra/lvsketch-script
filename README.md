# Level Sketch Calculation Sheet

Calculates the LRV (4 mA) and URV (20 mA) of a DP level transmitter on a closed tank, and draws the level sketch.

## Use it

Download `level_sketch_calculator.html` and open it in a browser. It is one file and works offline.

1. Choose the transmitter type and pressure unit.
2. Enter the elevations (mm) and specific gravities.
3. Press **Calculate/Update**.
4. Press **Print** to print or save a one-page A4 PDF.

## Transmitter types

| No. | Type |
|---|---|
| 1 | Tubing, dry leg |
| 2 | Tubing, wet leg |
| 3 | Two remote seals |
| 4 | Flange on H, remote seal on L |
| 5 | Flange on H, dry leg on L |
| 6 | Flange on H, wet leg on L |

All elevations are vertical heights from the same reference. DP is the H side minus the L side: height in mm x SG = mmH2O. Results are in mmH2O, inH2O, kPa or mbar.

Check the results against your own calibration data before you use them on a real transmitter.

## Files

| File | What it is |
|---|---|
| `level_sketch_calculator.html` | The calculator. Built from `form/`, so don't edit it by hand. |
| `form/index.html` | Source of the calculator |
| `form/build_offline.py` | Builds the calculator, with the font, Print button and A4 layout |
| `closed_tank_level_sketch.py` | Python version that asks for the values in a terminal (Python 3.8 or newer, no extra packages) |
| `examples/` | Example sheets from the Python version |

To rebuild the calculator after a change to the source:

```
python form/build_offline.py
```

The IBM Plex Sans font is under the SIL Open Font License 1.1, see `form/fonts/ibm-plex-sans/LICENSE`.
