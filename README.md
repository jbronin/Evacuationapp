# Stadium Evacuation Desktop

This project is a Tkinter desktop evacuation model for a simplified Madison Square Garden layout. It includes an editable floor-plan preset, occupant placement, evacuation routing and animation, queue and milestone results, and a people-remaining plot.

## Run

```bash
python app.py
```

The app uses the same simulation engine for the Tkinter interface and automated validation.

## Startup preset

The app starts with:

- a 500-person random scenario,
- 4 ft/s walking speed,
- seed 1,
- a 425 ft by 425 ft simplified MSG layout,
- four 6 ft bowl-to-hall doors at north/east/south/west,
- three 6 ft exterior exits at north/west/south,
- em-dash placeholder results.

The preset is editable. Walls, bowl doors, exterior exits, stairs, seat rows, obstacles, and crowd-placement regions can be selected and modified.

## Documentation

- [spec.md](spec.md) defines the application behavior and validation cases.
- [00_planning/desktop_plan.md](00_planning/desktop_plan.md) records the implementation plan and original-reference findings.
- [web_reference/spec.md](web_reference/spec.md) is reference material and may differ where this desktop specification is more precise.

This application is a simplified model, not an approved life-safety plan.
