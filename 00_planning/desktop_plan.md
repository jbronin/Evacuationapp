# Stadium Evacuation Desktop Port Plan

## Reference implementation map

- **Editor:** `web_reference/index.html` defines the SVG floor-plan canvas and editor toolbar. `web_reference/editor.js` provides pointer drawing, selection/movement, snapping, zoom/pan, undo/redo, item rendering, input validation, and reset behavior.
- **Exit routing:** `buildRouteGrid()`, `findShortestRoute()`, and `assignRoutes()` in `editor.js` build an 8-ft walkability grid and use A* with obstacles and stair terrain costs. Each person is assigned once to the nearest reachable exterior door.
- **Congestion:** `localCrowdDensity()` counts nearby people, and `runEvacuationModel()` linearly reduces walking speed toward zero as local density approaches 0.20 people/ft2. Movement pauses when the next point overlaps another person within a very small 0.1-ft threshold.
- **Door queues:** Each exterior door has a FIFO queue. People join it at the 184-ft boundary; door throughput is `24 * door_width / 60` people/second, with fractional crossing budget carried between 0.25-second steps.
- **Animation and timing:** `runEvacuationModel()` integrates 0.25-second steps for up to 3600 seconds. `startAnimation()`, replay, and `renderPeopleFrame()` display sampled positions; `renderChart()` draws remaining people and 50%/90% milestones.
- **Current desktop gap:** The web implementation is one coupled browser script. The desktop port needs a shared Python simulation module used by both Tkinter and validation; browser DOM, SVG, and CSS must not be imported into tests.

## Original dependencies and gaps

- The reference is a static browser app with no build manifest or third-party dependencies. It uses native DOM, SVG, Canvas-like SVG updates, `URL.createObjectURL`, `performance.now()`, and `window.setInterval`.
- No external routing library, chart library, or test framework is currently assumed. Tkinter and the standard library should be sufficient for the desktop UI; chart rendering should use Tkinter primitives or a separately justified dependency.
- The route grid is fixed to 8-ft cells and the SVG coordinates are not derived from the configurable 20–500-ft floor dimensions. Desktop units and canvas scaling should be explicit.
- Crowd density units and parameters are present in code but need to be included in the desktop spec and validation fixtures. The yielding threshold is only a near-exact point collision rule, not a general yielding policy.
- The 2× mode doubles movement speed and door service but also increases stair speed proportionally, preserving the stair fraction.
- Validation is mostly browser behavior, not a reusable assertion suite. The port must preserve the seed and layout while exposing deterministic results for tests.
- The original 3600-second timeout can return partial evacuation; timing definitions should distinguish timeout/incomplete state from complete results.
- Save/Open floor-plan files do **not** exist in the web app. CSV results export **does** exist through `exportResults()` and should not be presented as a new desktop-only feature.

### Replacement or follow-up choice

Before finalizing the spec, choose whether to replace CSV export with **PNG floor-plan/export plus a JSON run summary**, or keep CSV and replace another proposed desktop feature. Since CSV export already exists, it should be retained as a compatible desktop feature rather than counted as new.

## Build sequence

### 1. Desktop specification

Turn the reference specification into a desktop implementation spec: window layout, control ranges, Tkinter widgets, mouse/touch behavior, shared model units, save format, CSV behavior, status text, and validation thresholds. Planning edits only.

### 2. Tkinter page-layout mockup

Create the desktop shell and static mockup: left floor-plan canvas/editor, right controls/results, chart area, status, placeholder em-dash results, and approximate-model disclaimer. No physical model behavior yet.

### 3. Working port

Port the editor and scenario inputs to Tkinter. Add the shared simulation engine, then wire Run, Reset, Replay, Party mode, 2× mode, chart, metrics, assumptions, and CSV export to that engine. Tkinter and automated validation must call the same engine.

### 4. Validation

Add deterministic automated checks for the 500-person/one-6-ft-door case, obstacles, crowd regions, stair segments, unreachable layouts, and multi-exit repeatability. Run smoke checks before the runner exists.

## Feature commits

After the core stages are complete, make two separate commits:

1. **Feature 1: 2× evacuation mode** - normal/2× selection, doubled walking and door rates, assumptions/results label, and seed/layout equivalence checks.
2. **Feature 2: Party mode** - desktop dark neon theme across the canvas, toolbar, controls, status, chart, and results, with no scenario or result changes.
