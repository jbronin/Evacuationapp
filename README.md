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

The simulation runs independently in `engine.py` and can be called without creating a Tkinter window. `python3 -m unittest -v` checks the routing transition through the east bowl door, counts exiting only at an exterior door, deterministic random placement, region placement, and a 2,000-person scenario.

Crowd slowdown is linear toward a 20% walking-speed floor. The floor is a model assumption to avoid a permanent zero-speed crowd deadlock.

## Dark mode

Use the **Dark mode** checkbox in the window header to switch the interface, floor plan, controls, status indicators, and plot to the high-contrast dark palette. Toggle it off to return to the default light palette. Theme changes do not modify the plan, scenario settings, or simulation results.

## Save and open floor plans

Use **Save** and **Open** beside the floor-plan heading. The Tkinter file dialogs save and load versioned JSON plan files. Files preserve the layout geometry, walls, obstacles, stairs, bowl-to-hall doors, exterior exits and individual door widths, crowd-placement region, population, walking speed, placement mode, plan dimensions, selected/new doorway width, animation speed, and seed. Bowl doors and exterior exits retain distinct item types.

Canceling a file dialog leaves the current plan unchanged. Invalid or unreadable files show an error without replacing the open plan.

## Three-case validation

Run all fixed validation cases and regenerate their evidence with:

```bash
python3 02_validation/run_validation.py
```

The runner uses the same `engine.py` simulation as the Tkinter app. Fixture definitions are in `02_validation/fixtures.json`; exact resolved starting positions, actual metrics, differences, and pass/fail checks are written to `02_validation/results.json`.

To run the exact 500-person, 6-ft hand fixture in the GUI:

```bash
python3 app.py --validation-case hand-6ft
```

Then click **Run evacuation**. The GUI opens with the 100 ft x 20 ft room, 6-ft east exit, 4 ft/s speed, seed 1, and the same fixed 500 starting positions as the automated case. The fixture controls and editor are locked; use **Reset** to return to the editable MSG preset.

## Documentation

- [spec.md](spec.md) defines the application behavior and validation cases.
- [00_planning/desktop_plan.md](00_planning/desktop_plan.md) records the implementation plan and original-reference findings.
- [web_reference/spec.md](web_reference/spec.md) is reference material and may differ where this desktop specification is more precise.

This application is a simplified model, not an approved life-safety plan.
