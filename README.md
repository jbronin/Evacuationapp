# Stadium Evacuation Desktop

This project is a Tkinter desktop evacuation model for a simplified Madison Square Garden layout. It includes an editable floor-plan preset, occupant placement, evacuation routing and animation, queue and milestone results, and a people-remaining plot.

## Run

```bash
python3 app.py
```

The app uses the same simulation engine for the Tkinter interface and automated validation.

## Install

Python 3.10 or newer with Tkinter is required. The app and engine use only the Python standard library; no `pip install` step is required. Confirm Python and Tkinter are available with:

```bash
python3 --version
python3 -c "import tkinter; print(tkinter.TkVersion)"
```

Run the automated engine checks with:

```bash
python3 -m unittest -v
```

Verified in this workspace with Python 3.15.2 and Tk 9.0.

## Startup preset

The app starts with:

- a 500-person random scenario,
- 4 ft/s walking speed,
- seed 1,
- a 425 ft by 425 ft simplified MSG layout,
- four 6 ft bowl-to-hall doors at north/east/south/west,
- three 6 ft exterior exits at north/west/south,
- em-dash placeholder results.

The preset is editable. Draw walls, bowl doors, exterior exits, stairs, seat rows/obstacles, and crowd-placement regions with the toolbar. Use select/move, delete, undo/redo, pan, zoom, and grid snapping to edit the plan. Choose "Draw a region" placement and draw a valid region before running to place the crowd there.

The simulation runs independently in `engine.py` and can be called without creating a Tkinter window. `python -m unittest -v` checks the routing transition through the east bowl door, counts exiting only at an exterior door, deterministic random placement, region placement, and a 2,000-person scenario.

Crowd slowdown is linear toward a 20% walking-speed floor. The floor is a model assumption to avoid a permanent zero-speed crowd deadlock.

## Documentation

- [spec.md](spec.md) defines the application behavior and validation cases.
- [00_planning/desktop_plan.md](00_planning/desktop_plan.md) records the implementation plan and original-reference findings.
- [web_reference/spec.md](web_reference/spec.md) is reference material and may differ where this desktop specification is more precise.

This application is a simplified model, not an approved life-safety plan.
