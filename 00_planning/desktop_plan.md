# Stadium Evacuation Desktop Port Plan

## Original implementation map

- **Floor-plan editor and preset:** `web_reference/index.html` lays out the SVG canvas and tool strip. `editor.js` owns tool selection, point snapping, drawing/movement, undo/redo, zoom/pan, item rendering, reset, and input validation.
- **Preset:** `initialItems` loads four 6-ft bowl-to-hall portals at the north/east/south/west 139-unit boundary and three 6-ft exterior exits at north/south/west at the 184-unit boundary. It is editable and reset to those items.
- **Crowd placement:** `createPeople()` uses a seeded LCG. Random placement fills radii 58–174 units; region placement uses the last crowd-region rectangle. Rejected points must be inside the walkable annulus and not blocked.
- **Routing:** `buildRouteGrid()` creates an 8-unit walkability grid; `findShortestRoute()` uses A* across it. `assignRoutes()` assigns each person to the shortest route to a reachable exterior door.
- **Congestion:** `localCrowdDensity()` samples a 16-unit radius and returns people/area. Walking speed is linearly reduced toward zero at 0.20 people/unit2. The movement loop pauses at an exact 0.1-unit collision threshold.
- **Door flow:** `runEvacuationModel()` maintains one FIFO queue per exterior door and carries fractional capacity in 0.25-second steps. Flow is 24 people/min/ft times door width.
- **Animation and timing:** The model runs 0.25-second steps for at most 3600 seconds. It records one-second frames and remaining-person history, while `startAnimation()` scales playback by the animation-speed control. Milestones are counted in the model loop.
- **Original dependencies:** The app has no package manifest or external libraries. It uses browser DOM/SVG APIs, native JavaScript, `URL.createObjectURL`, `performance.now()`, and `window.setInterval`.

## MSG preset geometry

The SVG in `index.html` is the visual preset. `index.html` declares a viewBox of 560x460 and centers the layout at 280,225. Its circles are 184, 175, 151, 139, and 53 units. Pie-shaped seating wedges extend inside the 139-unit circle; wedge and central circles are visual seating details unless editor validation or routing treats them as occupied.

The model treats the radius 53–174 unit annulus as walkable, with obstacles/walls blocked separately. The 139-unit circle is the bowl-to-hall boundary and portal positions match the preset. The 184-unit circle is the exterior boundary and exit positions match the preset. Stair aisles are walkable route modifiers, reducing speed to 75%; the 83-unit and 117-unit SVG arcs are visual concourse details and are not directly defined as physics objects in `editor.js`.

The original SVG/JS contains no conversion from SVG units to feet for the 425x425 floor-plan inputs. The route grid, boundary radii, crowd radius, and collision thresholds are not supplied in feet. They must be specified or derived in the desktop spec rather than measured from the screenshot.

Missing/flagged dimensions:
- Seat-row geometry and tiering are not physical editor objects in the preset.
- Stair aisle widths and exact walkable/physical boundaries are not stated.
- The 53, 139, 151, 175, and 184 radii are SVG dimensions, not documented feet.
- The 40-ft concourse is a spec assumption, but the physical mapping to a 53–139 or 139–184 SVG band is not precise.
- The stated 425-ft exterior diameter and 404-ft structural roof diameter have no explicit SVG-to-feet mapping.
- Wall thickness, obstacle clearance, person radius, and foot-scale crowd density are implementation details not specified beyond the code.

## Missing files and references

No external assets or imported modules are referenced by `index.html` besides `./editor.js`. There is no package manifest, test runner, stylesheet file, image asset, font file, or build configuration. `spec.md` and the reference prompt files are documentation, not runtime dependencies. No Save/Open implementation or floor-plan file format exists. `exportResults()` exports only the seconds/people-remaining history as `evacuation-results.csv`.

## Desktop build sequence

1. **Desktop specification:** Document the editable MSG preset, unit mapping, defaults, preset JSON, wall/door/obstacle semantics, validation, shared engine API, status values, CSV format, and missing dimensions as assumptions. Planning only.
2. **Tkinter mockup:** Create the static window, floor-plan canvas/editor, controls, results cards, chart area, reset/run actions, and disclaimer. No simulation logic.
3. **Working port:** Load the preset by default and port the editor plus scenario inputs. Implement the shared Python simulation engine and connect both Tkinter and automated validation to it.
4. **Validation:** Add deterministic tests for seed repeatability, 500 people through one 6-ft door, obstacles, crowd regions, stair travel, multiple exits, unreachable layouts, and 50/90/total milestones.
5. **Responsive polish:** Tkinter window-resize and usability review; verify controls, plot, status, and high-DPI behavior.

## Feature stages

Make separate implementation stages after validation:

1. **Feature 1: 2× evacuation mode** - normal/2× selection; double walking and door rates while preserving the seed and layout.
2. **Feature 2: Party mode** - dark neon theme across the canvas, toolbar, controls, status, chart, and results without changing scenario results.

Before the spec is finalized, choose replacements for any requested desktop additions:

- **Save/Open:** The original has no floor-plan file loading or saving. JSON floor-plan Save/Open can be retained as a proposed desktop feature, but requires format decisions.
- **CSV export:** This already exists in the original. Keep CSV-compatible export rather than presenting it as new. As a replacement feature, choose **floor-plan PNG export** or **JSON run-summary export**.
