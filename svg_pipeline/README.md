# svg_pipeline: SVG to laser path (MXET 345 laser projector)

Deliverable 1: four letter SVGs (M, X, E, T), a converter that turns any single-line SVG into an
ordered laser path, the Arduino Nano headers it generates, and a demo sketch that draws the
letters at any projection distance. Full explanation, with figures: `docs/WRITEUP.pdf`.

```
svg/                         M.svg  X.svg  E.svg  T.svg   (single-line strokes)
svg_to_path.py               converter: CLI + importable module (standard library only)
generated/                   laser_path.h, laser_paths.h, path_M.h ... (PROGMEM), CSV, PNG previews
arduino/laser_letters_demo/  stand-alone PlatformIO sketch (Nano): D/H over serial, draws the letters
tests/                       unit tests + host simulation of the firmware
docs/                        WRITEUP.pdf and the scripts that build its figures
```

## Generate the paths

```
cd svg_pipeline
python svg_to_path.py svg/M.svg svg/X.svg svg/E.svg svg/T.svg --out generated --plot --csv
```

Options: `--spacing 0.05` (max point spacing, normalized), `--corner-angle 30`,
`--fit content|viewbox`, `--keep-order`, `--no-reverse`.

Output points are **normalized and distance independent**: the drawing is centered on (0, 0),
its larger dimension spans -1..1, +x is right and +y is up as seen facing the wall. Distance and
size are applied on the Nano, or with `LaserPath.scaled(height_mm)` in Python.

```python
from svg_to_path import svg_to_laser_path, LASER_ON
path = svg_to_laser_path("svg/M.svg")
for x_mm, y_mm, flags in path.scaled(height_mm=200):
    ...
```

## Draw on the Nano

Open `arduino/laser_letters_demo` in PlatformIO and upload it. It reads the headers from
`../../generated`. Then use the serial monitor at 9600 baud:

| Command | Effect |
|---|---|
| `D 610` | projection distance in mm |
| `H 200` | letter height in mm (if too big, reports the largest that fits) |
| `A` | auto-size: largest height at which all four letters fit |
| `L M` | select a letter (M, X, E, T) |
| `C` | dry run: report the angle range |
| `G` / `G 3` | draw once / three passes |
| `Z` / `O` | aim with the laser on / laser off |

`wallToAngles()` in the sketch is a **first-order placeholder** (ideal geometry: pan = atan(x·cos2θ/D),
mirror tilt θ = ½·atan(y/D)). Replace it with the forward-kinematics + Newton-Raphson solver.
Calibrate `PAN/TILT_ZERO_DEG`, `*_SIGN` and `PAN_LIMIT_DEG = atan(11.2 mm / L)` on the real build.

## Tests

```
python -m unittest discover -s tests -v
# firmware simulation (needs g++):
cd tests/host && g++ -std=c++17 -I. -I../../generated -o harness harness.cpp && python check_sim.py
```
