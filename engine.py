from __future__ import annotations

from array import array
from collections import deque
from dataclasses import dataclass, field
import heapq
import math
import random
from typing import Callable, Literal, Sequence


Point = tuple[float, float]
Bounds = tuple[float, float, float, float]
PlacementMode = Literal["random", "region"]

MODEL_RADIUS = 184.0
WALKABLE_INNER_RADIUS = 53.0
WALKABLE_OUTER_RADIUS = 174.0
BOWL_BOUNDARY_RADIUS = 139.0
GRID_STEP = 8.0
MODEL_UNITS_PER_FOOT = 368.0 / 425.0
MIN_CROWD_SPEED_FACTOR = 0.2


@dataclass(frozen=True)
class PlanItem:
    id: str
    type: str
    x1: float
    y1: float
    x2: float
    y2: float
    width: float = 6.0

    @property
    def center(self) -> Point:
        return (self.x1 + self.x2) / 2, (self.y1 + self.y2) / 2


@dataclass(frozen=True)
class FloorPlan:
    items: tuple[PlanItem, ...]
    shape: Literal["circular", "rectangular"] = "circular"
    width_units: float = 368.0
    height_units: float = 368.0
    inner_radius: float = WALKABLE_INNER_RADIUS
    outer_radius: float = WALKABLE_OUTER_RADIUS
    bowl_radius: float = BOWL_BOUNDARY_RADIUS

    @classmethod
    def msg_preset(cls) -> FloorPlan:
        return cls(items=(
            PlanItem("portal-n", "portal", 0, -139, 0, -139),
            PlanItem("portal-e", "portal", 139, 0, 139, 0),
            PlanItem("portal-s", "portal", 0, 139, 0, 139),
            PlanItem("portal-w", "portal", -139, 0, -139, 0),
            PlanItem("exit-n", "exit", 0, -184, 0, -184),
            PlanItem("exit-s", "exit", 0, 184, 0, 184),
            PlanItem("exit-w", "exit", -184, 0, -184, 0),
        ))

    @classmethod
    def rectangle(
        cls,
        width_ft: float,
        height_ft: float,
        items: Sequence[PlanItem],
        units_per_foot: float = MODEL_UNITS_PER_FOOT,
    ) -> FloorPlan:
        return cls(
            items=tuple(items),
            shape="rectangular",
            width_units=width_ft * units_per_foot,
            height_units=height_ft * units_per_foot,
            inner_radius=0,
            outer_radius=0,
            bowl_radius=0,
        )

    def with_items(self, items: Sequence[PlanItem]) -> FloorPlan:
        return FloorPlan(
            items=tuple(items),
            shape=self.shape,
            width_units=self.width_units,
            height_units=self.height_units,
            inner_radius=self.inner_radius,
            outer_radius=self.outer_radius,
            bowl_radius=self.bowl_radius,
        )

    @property
    def portals(self) -> tuple[PlanItem, ...]:
        return tuple(item for item in self.items if item.type == "portal")

    @property
    def exits(self) -> tuple[PlanItem, ...]:
        return tuple(item for item in self.items if item.type == "exit")


@dataclass(frozen=True)
class SimulationConfig:
    population: int = 500
    walking_speed_ft_s: float = 4.0
    seed: int = 1
    dt: float = 0.25
    max_time_s: float = 3600.0
    animation_interval_s: float = 1.0
    units_per_foot: float = MODEL_UNITS_PER_FOOT
    run_multiplier: float = 1.0
    density_radius: float = 16.0
    density_limit: float = 0.20


@dataclass(frozen=True)
class SimulationEvent:
    time_s: float
    kind: Literal["portal", "exit"]
    person_id: int
    item_id: str
    evacuated: int


@dataclass(frozen=True)
class SimulationFrame:
    time_s: float
    people: array


@dataclass(frozen=True)
class SimulationResult:
    status: Literal["complete", "invalid", "timeout"]
    elapsed_s: float
    evacuated: int
    total_people: int
    t50_s: float | None
    t90_s: float | None
    exit_usage: dict[str, int]
    largest_queue: int
    bottleneck_exit_id: str | None
    remaining_history: tuple[tuple[float, int], ...]
    frames: tuple[SimulationFrame, ...]
    events: tuple[SimulationEvent, ...]
    initial_positions: tuple[Point, ...]
    routes: tuple[tuple[Point, ...], ...]
    unrouted_people: tuple[int, ...] = ()
    error: str | None = None


@dataclass
class _Person:
    id: int
    x: float
    y: float
    exit: PlanItem
    route: tuple[Point, ...]
    route_index: int = 0
    exited: bool = False
    queued: bool = False


def _distance_to_segment(point: Point, start: Point, end: Point) -> float:
    dx = end[0] - start[0]
    dy = end[1] - start[1]
    length_squared = dx * dx + dy * dy
    if length_squared == 0:
        return math.hypot(point[0] - start[0], point[1] - start[1])
    fraction = max(
        0.0,
        min(
            1.0,
            ((point[0] - start[0]) * dx + (point[1] - start[1]) * dy)
            / length_squared,
        ),
    )
    return math.hypot(
        point[0] - (start[0] + fraction * dx),
        point[1] - (start[1] + fraction * dy),
    )


def _angle_distance(first: float, second: float) -> float:
    return abs((first - second + math.pi) % (2 * math.pi) - math.pi)


def _circle_crossing(first: Point, second: Point, radius: float) -> Point:
    low, high = 0.0, 1.0
    start_inside = math.hypot(*first) < radius
    for _ in range(24):
        middle = (low + high) / 2
        point = (
            first[0] + (second[0] - first[0]) * middle,
            first[1] + (second[1] - first[1]) * middle,
        )
        inside = math.hypot(*point) < radius
        if inside == start_inside:
            low = middle
        else:
            high = middle
    fraction = (low + high) / 2
    return (
        first[0] + (second[0] - first[0]) * fraction,
        first[1] + (second[1] - first[1]) * fraction,
    )


class _WalkGrid:
    def __init__(self, plan: FloorPlan, step: float = GRID_STEP):
        self.plan = plan
        self.step = step
        self.portals = plan.portals
        self.exits = plan.exits
        self.walls = tuple(item for item in plan.items if item.type == "wall")
        self.obstacles = tuple(item for item in plan.items if item.type == "obstacle")
        self.stairs = tuple(item for item in plan.items if item.type == "stair")
        self.cells: dict[tuple[int, int], Point] = {}
        self.neighbors: dict[tuple[int, int], tuple[tuple[tuple[int, int], float], ...]] = {}
        self._build()

    def _build(self) -> None:
        if self.plan.shape == "circular":
            bound_x = bound_y = int(self.plan.outer_radius // self.step) * self.step
        else:
            bound_x = (self.plan.width_units / 2 // self.step) * self.step
            bound_y = (self.plan.height_units / 2 // self.step) * self.step
        step = int(self.step)
        xs = range(-int(bound_x), int(bound_x) + step, step)
        ys = range(-int(bound_y), int(bound_y) + step, step)
        for x in xs:
            for y in ys:
                point = (float(x), float(y))
                if self.is_walkable(point):
                    self.cells[(x, y)] = point

        offsets = (
            (-1, 0), (1, 0), (0, -1), (0, 1),
            (-1, -1), (-1, 1), (1, -1), (1, 1),
        )
        for key, point in self.cells.items():
            adjacent: list[tuple[tuple[int, int], float]] = []
            for dx, dy in offsets:
                next_key = (
                    key[0] + int(dx * self.step),
                    key[1] + int(dy * self.step),
                )
                next_point = self.cells.get(next_key)
                if next_point is None:
                    continue
                if dx and dy:
                    if not self.is_walkable((point[0] + dx * self.step, point[1])) or not self.is_walkable(
                        (point[0], point[1] + dy * self.step)
                    ):
                        continue
                if not self._portal_boundary_open(point, next_point):
                    continue
                distance = math.hypot(next_point[0] - point[0], next_point[1] - point[1])
                midpoint = (
                    (point[0] + next_point[0]) / 2,
                    (point[1] + next_point[1]) / 2,
                )
                cost = distance / (0.75 if self.near_stairs(midpoint) else 1.0)
                adjacent.append((next_key, cost))
            self.neighbors[key] = tuple(adjacent)

    def is_walkable(self, point: Point) -> bool:
        x, y = point
        if self.plan.shape == "circular":
            radius = math.hypot(x, y)
            if radius < self.plan.inner_radius or radius > self.plan.outer_radius:
                return False
        elif (
            abs(x) > self.plan.width_units / 2
            or abs(y) > self.plan.height_units / 2
        ):
            return False

        for obstacle in self.obstacles:
            if (
                min(obstacle.x1, obstacle.x2) - 5 <= x <= max(obstacle.x1, obstacle.x2) + 5
                and min(obstacle.y1, obstacle.y2) - 5 <= y <= max(obstacle.y1, obstacle.y2) + 5
            ):
                return False
        for wall in self.walls:
            if _distance_to_segment(point, (wall.x1, wall.y1), (wall.x2, wall.y2)) < max(
                2.0, wall.width / 2
            ):
                return False
        return True

    def _portal_boundary_open(self, first: Point, second: Point) -> bool:
        if self.plan.shape != "circular":
            return True
        first_radius = math.hypot(*first)
        second_radius = math.hypot(*second)
        boundary = self.plan.bowl_radius
        if (first_radius - boundary) * (second_radius - boundary) >= 0:
            return True
        crossing = _circle_crossing(first, second, boundary)
        crossing_angle = math.atan2(crossing[1], crossing[0])
        for portal in self.portals:
            portal_angle = math.atan2(portal.y1, portal.x1)
            opening_half_angle = (portal.width * MODEL_UNITS_PER_FOOT / 2) / boundary
            if _angle_distance(crossing_angle, portal_angle) <= opening_half_angle:
                return True
        return False

    def near_stairs(self, point: Point) -> bool:
        return any(
            _distance_to_segment(point, (stair.x1, stair.y1), (stair.x2, stair.y2)) < 10
            for stair in self.stairs
        )

    def nearest_cell(self, point: Point) -> tuple[int, int] | None:
        candidates: list[tuple[float, tuple[int, int]]] = []
        x0 = round(point[0] / self.step) * self.step
        y0 = round(point[1] / self.step) * self.step
        reach = int(math.ceil(24 / self.step))
        for ix in range(-reach, reach + 1):
            for iy in range(-reach, reach + 1):
                key = (int(x0 + ix * self.step), int(y0 + iy * self.step))
                candidate = self.cells.get(key)
                if candidate is None:
                    continue
                distance_squared = (candidate[0] - point[0]) ** 2 + (candidate[1] - point[1]) ** 2
                if distance_squared <= 24**2:
                    candidates.append((distance_squared, key))
        return min(candidates)[1] if candidates else None

    def _distances_from(self, goal: tuple[int, int]) -> tuple[
        dict[tuple[int, int], float],
        dict[tuple[int, int], tuple[int, int]],
    ]:
        distances = {goal: 0.0}
        next_cell: dict[tuple[int, int], tuple[int, int]] = {}
        pending: list[tuple[float, tuple[int, int]]] = [(0.0, goal)]
        while pending:
            distance, key = heapq.heappop(pending)
            if distance != distances.get(key):
                continue
            for neighbor, cost in self.neighbors[key]:
                candidate = distance + cost
                if candidate >= distances.get(neighbor, math.inf):
                    continue
                distances[neighbor] = candidate
                next_cell[neighbor] = key
                heapq.heappush(pending, (candidate, neighbor))
        return distances, next_cell

    def routes_to_exits(self) -> dict[str, tuple[
        dict[tuple[int, int], float],
        dict[tuple[int, int], tuple[int, int]],
        tuple[int, int],
    ]]:
        routes = {}
        for exit_item in self.exits:
            if self.plan.shape == "circular":
                angle = math.atan2(exit_item.y1, exit_item.x1)
                target = (math.cos(angle) * 168, math.sin(angle) * 168)
            elif abs(exit_item.x1) >= abs(exit_item.y1):
                target = (
                    exit_item.x1 - math.copysign(self.step, exit_item.x1),
                    exit_item.y1,
                )
            else:
                target = (
                    exit_item.x1,
                    exit_item.y1 - math.copysign(self.step, exit_item.y1),
                )
            goal = self.nearest_cell(target)
            if goal is None:
                continue
            distances, next_cell = self._distances_from(goal)
            routes[exit_item.id] = (distances, next_cell, goal)
        return routes

    def route_for(
        self,
        point: Point,
        routes: dict[str, tuple[
            dict[tuple[int, int], float],
            dict[tuple[int, int], tuple[int, int]],
            tuple[int, int],
        ]],
    ) -> tuple[PlanItem, tuple[Point, ...]] | None:
        source = self.nearest_cell(point)
        if source is None:
            return None
        best: tuple[float, PlanItem, tuple[Point, ...]] | None = None
        for exit_item in self.exits:
            route_data = routes.get(exit_item.id)
            if route_data is None:
                continue
            distances, next_cell, goal = route_data
            route_distance = distances.get(source)
            if route_distance is None:
                continue
            keys = [source]
            cursor = source
            while cursor != goal:
                cursor = next_cell[cursor]
                keys.append(cursor)
            points = [point]
            points.extend(self.cells[key] for key in keys)
            angle = math.atan2(exit_item.y1, exit_item.x1)
            if self.plan.shape == "circular":
                exit_anchor = (
                    math.cos(angle) * self.plan.outer_radius,
                    math.sin(angle) * self.plan.outer_radius,
                )
            elif abs(exit_item.x1) >= abs(exit_item.y1):
                exit_anchor = (exit_item.x1, exit_item.y1)
            else:
                exit_anchor = (exit_item.x1, exit_item.y1)
            points.append(exit_anchor)
            distance = math.hypot(self.cells[source][0] - point[0], self.cells[source][1] - point[1]) + route_distance
            if best is None or distance < best[0]:
                best = (distance, exit_item, tuple(points))
        return (best[1], best[2]) if best else None


def _random_position(
    generator: random.Random,
    grid: _WalkGrid,
    mode: PlacementMode,
    region: Bounds | None,
) -> Point | None:
    for _ in range(1000):
        if mode == "region":
            if region is None:
                return None
            x1, y1, x2, y2 = region
            point = (generator.uniform(min(x1, x2), max(x1, x2)),
                     generator.uniform(min(y1, y2), max(y1, y2)))
        elif grid.plan.shape == "circular":
            angle = generator.uniform(0, 2 * math.pi)
            radius = math.sqrt(generator.uniform(
                grid.plan.inner_radius**2,
                grid.plan.outer_radius**2,
            ))
            point = (math.cos(angle) * radius, math.sin(angle) * radius)
        else:
            point = (
                generator.uniform(-grid.plan.width_units / 2, grid.plan.width_units / 2),
                generator.uniform(-grid.plan.height_units / 2, grid.plan.height_units / 2),
            )
        if grid.is_walkable(point):
            return point
    return None


def _frame(time_s: float, people: Sequence[_Person]) -> SimulationFrame:
    values = array("f")
    for person in people:
        values.extend((person.x, person.y, 1.0 if person.exited else 0.0))
    return SimulationFrame(time_s, values)


def _spatial_bins(
    people: Sequence[_Person],
    bin_size: float,
) -> dict[tuple[int, int], list[int]]:
    bins: dict[tuple[int, int], list[int]] = {}
    for person in people:
        if person.exited:
            continue
        key = (math.floor(person.x / bin_size), math.floor(person.y / bin_size))
        bins.setdefault(key, []).append(person.id)
    return bins


def simulate(
    plan: FloorPlan,
    config: SimulationConfig = SimulationConfig(),
    placement: PlacementMode = "random",
    region: Bounds | None = None,
    starting_positions: Sequence[Point] | None = None,
    progress: Callable[[float, int, int], None] | None = None,
) -> SimulationResult:
    """Run a deterministic evacuation without importing or depending on Tkinter."""
    if config.population < 1:
        raise ValueError("Population must be positive.")
    if config.dt <= 0 or config.animation_interval_s <= 0:
        raise ValueError("Time step and animation interval must be positive.")
    if not plan.exits:
        return SimulationResult(
            "invalid", 0, 0, config.population, None, None, {}, 0, None,
            ((0, config.population),), (), (), (), (), tuple(range(config.population)),
            "Add at least one exterior exit.",
        )

    grid = _WalkGrid(plan)
    exit_routes = grid.routes_to_exits()
    generator = random.Random(config.seed)
    if starting_positions is not None:
        if len(starting_positions) != config.population:
            raise ValueError("Starting position count must match population.")
        initial = tuple((float(x), float(y)) for x, y in starting_positions)
        invalid_positions = [
            index for index, point in enumerate(initial)
            if not grid.is_walkable(point) or grid.nearest_cell(point) is None
        ]
        if invalid_positions:
            return SimulationResult(
                "invalid", 0, 0, config.population, None, None,
                {item.id: 0 for item in plan.exits}, 0, None,
                ((0, config.population),), (), (), initial, (),
                tuple(invalid_positions), "One or more starting positions are outside valid floor space.",
            )
    else:
        initial_positions: list[Point] = []
        for _ in range(config.population):
            point = _random_position(generator, grid, placement, region)
            if point is None:
                return SimulationResult(
                    "invalid", 0, 0, config.population, None, None,
                    {item.id: 0 for item in plan.exits}, 0, None,
                    ((0, config.population),), (), (), tuple(initial_positions), (),
                    tuple(range(len(initial_positions), config.population)),
                    "Could not place every person in valid floor space. Enlarge the crowd region or remove obstacles.",
                )
            initial_positions.append(point)
        initial = tuple(initial_positions)

    route_assignments = [grid.route_for(point, exit_routes) for point in initial]
    unrouted = tuple(index for index, route in enumerate(route_assignments) if route is None)
    if unrouted:
        return SimulationResult(
            "invalid", 0, 0, config.population, None, None,
            {item.id: 0 for item in plan.exits}, 0, None,
            ((0, config.population),), (), (), initial, (),
            unrouted, "One or more people cannot reach an exterior exit.",
        )

    people = [
        _Person(index, point[0], point[1], route[0], route[1])
        for index, (point, route) in enumerate(zip(initial, route_assignments))
        if route is not None
    ]
    routes = tuple(person.route for person in people)
    queues = {exit_item.id: deque() for exit_item in plan.exits}
    door_budgets = {exit_item.id: 0.0 for exit_item in plan.exits}
    exit_usage = {exit_item.id: 0 for exit_item in plan.exits}
    peak_queue_by_exit = {exit_item.id: 0 for exit_item in plan.exits}
    largest_queue = 0
    evacuated = 0
    t50 = None
    t90 = None
    elapsed = 0.0
    last_frame_time = 0.0
    next_history_time = config.animation_interval_s
    history: list[tuple[float, int]] = [(0.0, config.population)]
    frames: list[SimulationFrame] = [_frame(0, people)]
    events: list[SimulationEvent] = []
    bin_size = config.density_radius
    density_area = math.pi * config.density_radius**2
    density_radius_squared = config.density_radius**2
    tick_count = 0
    max_ticks = math.ceil(config.max_time_s / config.dt)

    while elapsed < config.max_time_s and evacuated < config.population:
        tick_count += 1
        for exit_item in plan.exits:
            queue = queues[exit_item.id]
            if not queue:
                door_budgets[exit_item.id] = 0.0
                continue
            service_rate = (
                24 * exit_item.width * config.run_multiplier / 60
            )
            budget = door_budgets[exit_item.id] + service_rate * config.dt
            capacity = int(budget)
            while capacity and queue:
                person_id = queue.popleft()
                person = people[person_id]
                if person.exited:
                    continue
                person.exited = True
                person.queued = False
                evacuated += 1
                exit_usage[exit_item.id] += 1
                capacity -= 1
                events.append(SimulationEvent(
                    elapsed + config.dt, "exit", person.id, exit_item.id, evacuated
                ))
            door_budgets[exit_item.id] = budget - int(budget)

        bins = _spatial_bins(people, bin_size)
        for person in people:
            if person.exited:
                continue
            if plan.shape == "circular":
                angle = math.atan2(person.exit.y1, person.exit.x1)
                boundary = (
                    math.cos(angle) * plan.outer_radius,
                    math.sin(angle) * plan.outer_radius,
                )
            else:
                boundary = (person.exit.x1, person.exit.y1)
            if math.hypot(person.x - boundary[0], person.y - boundary[1]) <= 4:
                if not person.queued:
                    person.queued = True
                    queues[person.exit.id].append(person.id)
                continue
            if person.queued:
                continue

            while person.route_index < len(person.route):
                target = person.route[person.route_index]
                if math.hypot(target[0] - person.x, target[1] - person.y) >= 1.5:
                    break
                person.route_index += 1
            if person.route_index >= len(person.route):
                person.queued = True
                queues[person.exit.id].append(person.id)
                continue

            target = person.route[person.route_index]
            dx = target[0] - person.x
            dy = target[1] - person.y
            distance = math.hypot(dx, dy)
            if distance <= 1e-9:
                person.route_index += 1
                continue

            bx, by = math.floor(person.x / bin_size), math.floor(person.y / bin_size)
            nearby = 0
            for nx in range(bx - 1, bx + 2):
                for ny in range(by - 1, by + 2):
                    for other_id in bins.get((nx, ny), ()):
                        if other_id == person.id:
                            continue
                        other = people[other_id]
                        if (
                            (other.x - person.x) ** 2 + (other.y - person.y) ** 2
                            <= density_radius_squared
                        ):
                            nearby += 1
            local_density = nearby / density_area
            crowd_factor = max(
                MIN_CROWD_SPEED_FACTOR,
                1.0 - local_density / config.density_limit,
            )
            speed = config.walking_speed_ft_s * config.run_multiplier
            speed *= crowd_factor
            if grid.near_stairs(((person.x + target[0]) / 2, (person.y + target[1]) / 2)):
                speed *= 0.75
            step_distance = min(speed * config.units_per_foot * config.dt, distance)
            next_position = (
                person.x + dx / distance * step_distance,
                person.y + dy / distance * step_distance,
            )

            new_bin = (
                math.floor(next_position[0] / bin_size),
                math.floor(next_position[1] / bin_size),
            )
            blocked_by_person = False
            for nx in range(new_bin[0] - 1, new_bin[0] + 2):
                for ny in range(new_bin[1] - 1, new_bin[1] + 2):
                    for other_id in bins.get((nx, ny), ()):
                        if other_id == person.id:
                            continue
                        other = people[other_id]
                        if (
                            (other.x - next_position[0]) ** 2
                            + (other.y - next_position[1]) ** 2
                            < 0.1**2
                        ):
                            blocked_by_person = True
                            break
                    if blocked_by_person:
                        break
                if blocked_by_person:
                    break
            if blocked_by_person:
                continue

            previous_position = (person.x, person.y)
            old_bin = (math.floor(person.x / bin_size), math.floor(person.y / bin_size))
            person.x, person.y = next_position
            if old_bin != new_bin:
                bins[old_bin].remove(person.id)
                bins.setdefault(new_bin, []).append(person.id)

            if plan.shape == "circular" and (
                math.hypot(*previous_position) - plan.bowl_radius
            ) * (math.hypot(*next_position) - plan.bowl_radius) < 0:
                crossing = _circle_crossing(previous_position, next_position, plan.bowl_radius)
                crossing_angle = math.atan2(crossing[1], crossing[0])
                for portal in plan.portals:
                    if _angle_distance(
                        crossing_angle, math.atan2(portal.y1, portal.x1)
                    ) <= (portal.width * config.units_per_foot / 2) / plan.bowl_radius:
                        events.append(SimulationEvent(
                            elapsed + config.dt, "portal", person.id, portal.id, evacuated
                        ))
                        break

        elapsed = min(elapsed + config.dt, config.max_time_s)
        if t50 is None and evacuated >= math.ceil(config.population * 0.5):
            t50 = elapsed
        if t90 is None and evacuated >= math.ceil(config.population * 0.9):
            t90 = elapsed
        for exit_id, queue in queues.items():
            peak_queue_by_exit[exit_id] = max(peak_queue_by_exit[exit_id], len(queue))
            largest_queue = max(largest_queue, len(queue))

        if progress is not None:
            progress(elapsed, evacuated, config.population)
        if elapsed + 1e-9 >= next_history_time:
            history.append((elapsed, config.population - evacuated))
            frames.append(_frame(elapsed, people))
            last_frame_time = elapsed
            next_history_time += config.animation_interval_s

        if tick_count >= max_ticks:
            break

    status: Literal["complete", "invalid", "timeout"] = (
        "complete" if evacuated == config.population else "timeout"
    )
    if status == "complete" and elapsed != last_frame_time:
        history.append((elapsed, 0))
        frames.append(_frame(elapsed, people))
    elif status != "complete" and elapsed != last_frame_time:
        history.append((elapsed, config.population - evacuated))
        frames.append(_frame(elapsed, people))

    bottleneck = max(peak_queue_by_exit, key=peak_queue_by_exit.get, default=None)
    return SimulationResult(
        status=status,
        elapsed_s=elapsed,
        evacuated=evacuated,
        total_people=config.population,
        t50_s=t50,
        t90_s=t90,
        exit_usage=exit_usage,
        largest_queue=largest_queue,
        bottleneck_exit_id=bottleneck,
        remaining_history=tuple(history),
        frames=tuple(frames),
        events=tuple(events),
        initial_positions=initial,
        routes=routes,
    )
