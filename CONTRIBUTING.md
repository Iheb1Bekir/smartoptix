# Contributing

Thanks for your interest in SmartOptix. This was a student competition project (IEEE TSYP 13,
RAS/VTS Challenge), and it is kept as a working, documented showcase. Fixes, tests and the
"next steps" listed in [docs/TECHNICAL_ASSESSMENT.md](docs/TECHNICAL_ASSESSMENT.md#6-recommended-next-steps)
are welcome.

## Set up

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    Linux/macOS: source .venv/bin/activate
pip install -r simulation/requirements-dev.txt   # includes SUMO 1.29 as a pip package
pytest                                           # 43 tests, about 20 s
```

For the firmware, install PlatformIO (`pip install platformio`) and run
`pio run -d firmware/vehicle_node`. See [docs/HARDWARE.md](docs/HARDWARE.md).

## Before you open a pull request

1. **Tests pass:** `pytest`. Add a test for any bug you fix. Algorithm tests do not need SUMO,
   because positions can be passed in (see `simulation/tests/test_algorithms.py`).
2. **Firmware still builds**, if you touched it: `pio run -d firmware/vehicle_node -e vehicle1 -e vehicle2 -e vehicle3`.
3. **Results stay honest.** Numbers in the docs must come from a run you can repeat. Give the
   command and the seed. Figures from the technical report are always labelled *reported*.
4. **Keep the original behaviour** unless the change is a documented fix. The interactive menu
   and console messages are part of the original project.
5. **No large binaries.** Images should stay well under 1 MB each, and videos are linked, not
   committed. `simulation/results/latest/` is ignored on purpose.
6. **Line endings are LF** (enforced by `.gitattributes`).

## Regenerating the figures

```bash
for a in none greedy genetic hungarian dynamic; do
  python simulation/dynamic_simulation.py -a $a --nogui --seed 42 --no-show --output-dir simulation/results/fixed-seed42
done
python simulation/tools/make_figures.py   # writes docs/images/results/*.png
```

The "original code" CSVs in `simulation/results/original-code-sumo-1.29/` came from the code as
submitted (commit `c35dc46`), so they cannot be regenerated with the current script.

## Reporting a problem

Open an issue with what you ran, what you expected, and the console output. For the simulation,
include the `summary_<algorithm>.json` file written next to the CSV.
