# Purpose

Build a desktop evacuation planning app for students and safety or construction managers. The app models a simplified Madison Square Garden venue, lets users edit a representative floor plan, place occupants, run deterministic evacuation calculations, and inspect timing and exit use. The app is not an approved life-safety analysis or a substitute for professional fire-safety review.

# Inputs

The app launches with `python app.py` and opens a Tkinter desktop window.

- Floor-plan width: feet, 20–500, default 425.
- Floor-plan length: feet, 20–500, default 425.
- People: 100–2,000, default 500. Use a slider and editable number field.
- Average walking speed: feet/second, 1–8, default 4.
- Exit width: feet, 1–20, default 6.
- Random seed: integer, 0 or 1–2,147,483,647, default 1.
- Animation speed: 0.25–8 times real time, default 1.
- Crowd placement: random across valid floor space or a user-drawn rectangular region, default random.
- The floor-plan editor supports:
  - select/move,
  - draw walls,
  - add or move bowl-to-hall doors,
  - add or move exterior exits,
  - add stair aisles,
  - add interior obstacles and seat rows,
  - draw an occupant placement region,
  - delete,
  - undo,
  - redo,
  - pan,
  - zoom,
  - and grid snapping.

# Plan files

The floor-plan editor provides Save and Open actions using Tkinter file dialogs and a versioned JSON format. A plan file preserves the complete floor-plan geometry and all editable items, including separate `portal` bowl-to-hall doors and `exit` exterior doors with their widths, plus walls, stairs, obstacles, and crowd-placement regions. It also preserves population, walking speed, placement mode, selected/new doorway width, plan dimensions, animation speed, and random seed.

Canceling either dialog leaves the current plan unchanged. An unreadable or invalid file shows an error and does not replace the current plan.

# Calculations

Each occupant has a route to the nearest reachable exterior exit measured by shortest walkable distance around walls and obstacles. Routes may pass through bowl-to-hall doors and then cross the concourse. A person can cross a bowl door while it remains open and is routed through the concourse; crossing an exterior boundary counts that person as evacuated.

Crowd density reduces walking continuously. Define a local density radius of 16 model units and linearly scale speed by `max(0.20, 1 - local_density / 0.20)`. The 20% speed floor prevents a high-density group from becoming permanently immobilized in this simplified model. Within the stadium preset, a stair aisle scales level walking speed by 0.75. People should pause instead of penetrating other people or moving through blocked grid cells.

Exterior-door queues are FIFO. Service capacity is `24 people/min/ft * door width`. 2× evacuation mode, if enabled, doubles walking speed and exterior-door service rate but preserves routes and the random seed.

The simulation uses a fixed 0.25-second time step. The first departure convention is the first instant when a simulated person crosses the exterior boundary; no departure is assigned at time zero. Exit crossings consume accumulated fractional door capacity. A person with no route is marked unrouted and the run ends in `invalid` status rather than being moved through walls or assigned an exterior exit.

The 50% time is the first time at least `ceil(0.50 * N)` people have crossed an exterior exit. The 90% time is the first time at least `ceil(0.90 * N)` have crossed. Total time is the first time all `N` people have crossed.

# Outputs

- Main floor-plan canvas and editable preset.
- Current simulation time while running.
- Evacuated count and percentage.
- Status: ready, running, complete, or invalid.
- Total, 50%, and 90% evacuation times in seconds and minutes.
- Exit usage for every exterior exit.
- Largest queue or bottleneck exit.
- Assumed inputs for the run.
- Replay control and reset control.
- A people-remaining plot with elapsed seconds or minutes on the x-axis and occupants remaining on the y-axis.
- The plot starts at `N` remaining at time zero, ends at zero for a complete run, and marks 50% and 90%.

Before a run, time and result fields show em dashes. The plot may remain empty. Invalid runs show a clear unreachable-layout or unrouted-person message.

# Look and feel

Use a desktop-first Tkinter layout: floor plan and editor on the left, scenario controls and results on the right, and the people-remaining plot below or in the right panel. Use a toolbar for editor tools, a canvas for the floor plan, and labeled cards or frames for results.

A **Dark mode** toggle switches the application between the default light palette and a high-contrast dark palette across the window, floor-plan canvas, controls, statuses, and people-remaining plot. Changing the theme does not alter the plan, scenario inputs, or simulation results.

At startup, show:
- the editable simplified Madison Square Garden preset,
- 500 people,
- 4 ft/s,
- random placement,
- seed 1,
- normal mode,
- 1x animation speed,
- and the exact three-exit/north-west-south preset.

Display the disclaimer: “This is a simplified model, not an approved life-safety layout.”

The startup preset geometry is:
- exterior: approximately 425 ft across, circular, radius approximately 212.5 ft;
- structural roof: approximately 404 ft across, radius approximately 202 ft;
- one circular seating bowl with pie-shaped seating sections;
- a central open area;
- a walkable circular concourse around the seating bowl;
- four 6 ft bowl-to-hall doors at north/east/south/west;
- three 6 ft exterior exits at north/west/south;
- no separate seating tiers or towers.

Where the original files provide geometry, preserve these SVG model coordinates: exterior radius 184, outer dashed/roof radius 175, concourse boundary 151, bowl-to-hall portal radius 139, and central-open-area radius 53. The 53-to-174-radius annulus is the original walkable region; walls and interior obstacles block that region. The stairs and seat-row objects are editable walkable or obstacle items rather than visual-only details. The conversion from SVG coordinates to feet is not supplied by the original files, so the desktop preset uses the documented 425-ft exterior diameter and labels all remaining measurements, including concourse width and portal offsets, as modeling assumptions rather than measured dimensions.

# Validation

Validation uses the shared simulation engine for Tkinter and automated tests. Every test uses a fixed random seed or fixed starting positions.

## Fixed 500-person, 6-ft hand case

Fixed geometry:
- rectangular 100 ft x 20 ft room,
- one 6 ft exterior door centered on the east wall,
- no obstacles,
- 500 people at fixed coordinates `x = 5 + 0.5c`, `y = 1 + 2r`, for `c = 0..49` and `r = 0..9`,
- sustained demand, each person initially routed directly toward the door,
- average walking speed 4 ft/s.

Hand benchmark:
`500 / (24 people/min/ft * 6 ft) * 60 = 208.33 s`.

The first person adds a short approach to the capacity benchmark, so simulated total time must exceed 208.33 s. Before running, set pass range `208.33 s < total < 260 s`. T50 and T90 must be reported but have no independent hand benchmark for this fixture.

## Fixed 500-person, 3-ft hand case

Fixed geometry:
- rectangular 100 ft x 20 ft room,
- one 3 ft exterior door centered on the east wall,
- no obstacles,
- the same fixed 50-by-10 starting grid,
- sustained demand and 4 ft/s walking speed.

Hand benchmark:
`500 / (24 people/min/ft * 3 ft) * 60 = 416.67 s`.

Set pass range before running: `416.67 s < total < 470 s`. T50 and T90 are reported for comparison but are not hand benchmarks in these door-only fixtures.

## Deterministic mirrored two-exit fixture

Use an 80 ft x 40 ft room with a central 20 ft x 10 ft obstacle whose 20-ft side is perpendicular to the west/east exits. Place one 6 ft exit at each of the west and east boundaries. The requested 150 left-half starting points are `x = -30 + 2c`, `y = -18 + 4r`, for `c = 0..14` and `r = 0..9`; mirror each to `(x, y) -> (-x, y)` for 300 occupants total.

The central obstacle overlaps or creates equal-distance ties for 18 requested left-half points. To preserve the obstacle, population, symmetry, and no-tie criteria, replace each affected point with the nearest unused valid point from the deterministic overflow columns `x = -32, -34, -36, -38, -40 ft`, retaining the same y-grid. The exact resolved position list is recorded in `02_validation/results.json`.

The left and right fixtures must differ only by horizontal reflection. Obstacles and positions must be reflected exactly. Run the original and mirrored layouts with the same seed and 4 ft/s speed.

Pass criteria:
- total time agrees within 1.0 s,
- T50 and T90 agree within 1.0 s,
- the west/east exit counts swap exactly,
- and the sum of exit counts remains 300.

The fixture and starting-position list must be stored with the test runner. It is not part of the MSG startup preset.

## Timing convention

T50, T90, and total use the time of the first fixed 0.25-second tick after the crossing threshold is reached. A person does not count when merely adjacent to or queuing at an exit boundary. A person counts only after the exterior-door boundary is crossed.

# Out of scope

- Fire or smoke spread.
- Panic behavior.
- Multi-floor buildings.
- Approved life-safety engineering.
- Emergency signal integration.
- Networked or remote simulation.

# Platform

- Python desktop application using Tkinter.
- Launch command: `python3 app.py`.
- Standard-library dependencies preferred.
- The Tkinter app and automated validation call the same simulation engine.
- Store simulation logic outside the Tkinter widget module.

# Added features

After core validation, implement these approved desktop features as separate stages:

1. 2× evacuation mode - normal and 2× choices; 2× doubles occupant walking speed and exterior-door service rate without changing routes or scenario seed.
2. Dark mode - toggle between light and high-contrast dark palettes across the canvas, toolbar, controls, status, chart, and results without changing scenario data or results.

# Build stages

1. Documentation/specification.
2. Static Tkinter mockup with the floor plan, toolbar, controls, plot area, result placeholders, and disclaimer.
3. Working editor and scenario-input port, loading the editable MSG preset by default.
4. Shared evacuation model, animation, queueing, milestones, and people-remaining plot.
5. Validation and responsive desktop polish.
6. Feature 1: 2× evacuation mode.
7. Feature 2: Dark mode.

# Validation results

All cases use `engine.py:simulate`, a 0.25 s timestep, seed 1, and 4 ft/s walking speed. Rectangular coordinates use the GUI/reference scale of 368 model units per room-width, so `units_per_foot` is 3.68 for the 100-ft hand rooms and 4.60 for the 80-ft mirror room.

| Case / metric | Exact inputs | Expected result and source | Actual | Difference | Pass/fail |
|---|---|---|---:|---:|---|
| 6-ft hand: total | 100 ft x 20 ft; 500 people; one 6-ft east exit; no obstacles; SW-origin positions `x=5+0.5c`, `y=1+2r`, `c=0..49`, `r=0..9`, mapped to centered room coordinates | Assignment flow 24 people/min/ft: `500/(24*6)*60 = 208.3333 s`; spec range `208.33 < total < 260 s` | 230.75 s | +22.4167 s vs. benchmark | Pass |
| 6-ft hand: T50 | Same fixed fixture | Report only; no independent hand benchmark in spec | 126.50 s | N/A | Reported |
| 6-ft hand: T90 | Same fixed fixture | Report only; no independent hand benchmark in spec | 209.75 s | N/A | Reported |
| 3-ft hand: total | Same 100 ft x 20 ft room and 500 fixed positions; one 3-ft east exit | Assignment flow 24 people/min/ft: `500/(24*3)*60 = 416.6667 s`; spec range `416.67 < total < 470 s` | 440.00 s | +23.3333 s vs. benchmark | Pass |
| 3-ft hand: T50 | Same fixed fixture | Report only; no independent hand benchmark in spec | 231.75 s | N/A | Reported |
| 3-ft hand: T90 | Same fixed fixture | Report only; no independent hand benchmark in spec | 398.50 s | N/A | Reported |
| Mirror: total | 80 ft x 40 ft; 300 people; central 20 ft x 10 ft obstacle; 6-ft west/east exits; specified paired positions with 18 deterministic valid-point replacements; seed 1 | Original and horizontal reflection differ by at most 1.0 s; spec criterion | 88.00 s / 88.00 s | 0.00 s absolute | Pass |
| Mirror: T50 | Same fixed mirror fixtures | Original and reflection differ by at most 1.0 s; spec criterion | 34.50 s / 34.50 s | 0.00 s absolute | Pass |
| Mirror: T90 | Same fixed mirror fixtures | Original and reflection differ by at most 1.0 s; spec criterion | 70.75 s / 70.75 s | 0.00 s absolute | Pass |
| Mirror: exit counts | Same fixed mirror fixtures | West/east counts swap exactly and each run totals 300; spec criterion | 150/150 in both runs | Exact swap; 300 each | Pass |

The hand benchmark is door-processing capacity only, as if service began at time zero. Total simulated time also includes walking from the fixed starting positions, approach and queue formation, and the 0.25 s crossing ticks; therefore the measured totals exceed the benchmark by 22.4167 s and 23.3333 s. T50/T90 are engine outputs and have no separate hand-calculation target in these fixtures.

Reproduce the three validations with `python3 02_validation/run_validation.py`. The command runs both hand cases and the original/reflected mirror pair through the Tkinter app's shared engine, checks the original pass criteria, and writes full inputs, fixed positions, outputs, and comparisons to `02_validation/results.json`.

Run the exact 500-person, 6-ft hand fixture in the GUI with `python3 app.py --validation-case hand-6ft`, then click **Run evacuation**. This loads and locks the same room geometry, exit width, speed, seed, and 500 fixed starting positions used by automated validation.

- Automated validation: PASS; all three cases completed and met their criteria.
- Automated GUI fixture smoke: PASS; the exact 500-person, 6-ft case loaded with its fixed geometry and starting positions, and scenario/drawing controls were locked.
- Personal/manual confirmation: pending; record only after the user provides it.
