from __future__ import annotations

from dataclasses import dataclass
import json
import math
from pathlib import Path
from typing import Any

from engine import (
    MODEL_RADIUS,
    FloorPlan,
    PlanItem,
    Point,
    SimulationConfig,
    _WalkGrid,
)


FIXTURE_PATH = Path(__file__).parent / "02_validation" / "fixtures.json"


@dataclass(frozen=True)
class ValidationCase:
    case_id: str
    plan: FloorPlan
    config: SimulationConfig
    starting_positions_ft: tuple[Point, ...]
    starting_positions: tuple[Point, ...]


def fixture_data() -> dict[str, Any]:
    with FIXTURE_PATH.open(encoding="utf-8") as fixture_file:
        return json.load(fixture_file)


def _to_model(
    point_ft: Point,
    units_per_foot: float,
    origin: Point = (0, 0),
) -> Point:
    return (
        (point_ft[0] - origin[0]) * units_per_foot,
        (point_ft[1] - origin[1]) * units_per_foot,
    )


def _hand_positions(grid: dict[str, Any]) -> tuple[Point, ...]:
    return tuple(
        (grid["first_x"] + column * grid["step_x"],
         grid["first_y"] + row * grid["step_y"])
        for row in range(grid["rows"])
        for column in range(grid["columns"])
    )


def hand_case(case_id: str) -> ValidationCase:
    definition = fixture_data()["hand_cases"][case_id]
    width_ft = float(definition["room_width_ft"])
    length_ft = float(definition["room_length_ft"])
    scale = MODEL_RADIUS * 2 / width_ft
    half_width = width_ft * scale / 2
    exit_width = float(definition["exit_width_ft"])
    plan = FloorPlan.rectangle(
        width_ft,
        length_ft,
        (PlanItem("exit-east", "exit", half_width, 0, half_width, 0, exit_width),),
        units_per_foot=scale,
    )
    positions_ft = _hand_positions(definition["starting_grid_ft"])
    positions = tuple(
        _to_model(point, scale, (width_ft / 2, length_ft / 2))
        for point in positions_ft
    )
    config = SimulationConfig(
        population=int(definition["population"]),
        walking_speed_ft_s=float(definition["walking_speed_ft_s"]),
        seed=int(definition["seed"]),
        max_time_s=float(definition["max_time_s"]),
        units_per_foot=scale,
    )
    return ValidationCase(case_id, plan, config, positions_ft, positions)


def _has_route_tie(
    grid: _WalkGrid,
    point: Point,
    route_trees: dict[str, tuple[dict[tuple[int, int], float], object, tuple[int, int]]],
) -> bool:
    source = grid.nearest_cell(point)
    if source is None:
        return True
    distances = [
        route_trees[exit_item.id][0].get(source)
        for exit_item in grid.exits
        if exit_item.id in route_trees
    ]
    return len(distances) != len(grid.exits) or (
        len(distances) == 2 and math.isclose(distances[0], distances[1], abs_tol=1e-9)
    )


def _mirror_left_positions(
    grid: _WalkGrid,
    definition: dict[str, Any],
    units_per_foot: float,
) -> tuple[Point, ...]:
    pattern = definition["left_grid_ft"]
    route_trees = grid.routes_to_exits()
    requested = tuple(
        (pattern["first_x"] + column * pattern["step_x"],
         pattern["first_y"] + row * pattern["step_y"])
        for row in range(pattern["rows"])
        for column in range(pattern["columns"])
    )
    chosen: list[Point] = []
    replacements: list[Point] = []
    for point_ft in requested:
        point = _to_model(point_ft, units_per_foot)
        if grid.is_walkable(point) and not _has_route_tie(grid, point, route_trees):
            chosen.append(point_ft)
        else:
            replacements.append(point_ft)

    overflow_x = definition["overflow_columns_ft"]
    overflow_candidates = [
        (float(x), float(y))
        for y in range(
            pattern["first_y"],
            pattern["first_y"] + pattern["rows"] * pattern["step_y"],
            pattern["step_y"],
        )
        for x in overflow_x
    ]
    available = [
        point_ft
        for point_ft in overflow_candidates
        if grid.is_walkable(_to_model(point_ft, units_per_foot))
        and not _has_route_tie(
            grid, _to_model(point_ft, units_per_foot), route_trees
        )
    ]
    for blocked in replacements:
        if not available:
            raise ValueError("Not enough valid mirrored replacement positions.")
        replacement = min(
            available,
            key=lambda point: (
                (point[0] - blocked[0]) ** 2 + (point[1] - blocked[1]) ** 2,
                point[1],
                point[0],
            ),
        )
        chosen.append(replacement)
        available.remove(replacement)

    if len(chosen) != 150 or len(set(chosen)) != 150:
        raise ValueError("Mirror fixture must contain 150 unique valid left-side positions.")
    return tuple(chosen)


def mirror_cases() -> tuple[ValidationCase, ValidationCase]:
    definition = fixture_data()["mirror_case"]
    width_ft = float(definition["room_width_ft"])
    length_ft = float(definition["room_length_ft"])
    scale = MODEL_RADIUS * 2 / width_ft
    obstacle = definition["central_obstacle_ft"]
    obstacle_half_width = float(obstacle["width"]) / 2
    obstacle_half_length = float(obstacle["length"]) / 2
    items = (
        PlanItem("exit-west", "exit", -width_ft * scale / 2, 0,
                 -width_ft * scale / 2, 0, float(definition["exit_width_ft"])),
        PlanItem("exit-east", "exit", width_ft * scale / 2, 0,
                 width_ft * scale / 2, 0, float(definition["exit_width_ft"])),
        PlanItem("center-obstacle", "obstacle",
                 -obstacle_half_width * scale, -obstacle_half_length * scale,
                 obstacle_half_width * scale, obstacle_half_length * scale),
    )
    plan = FloorPlan.rectangle(
        width_ft, length_ft, items, units_per_foot=scale
    )
    grid = _WalkGrid(plan)
    left_positions_ft = _mirror_left_positions(grid, definition, scale)
    positions_ft = left_positions_ft + tuple(
        (-x, y) for x, y in left_positions_ft
    )
    positions = tuple(_to_model(point, scale) for point in positions_ft)
    if len(positions) != int(definition["population"]):
        raise ValueError("Mirror fixture population does not match its fixed positions.")

    mirrored_items = tuple(
        PlanItem(item.id, item.type, -item.x1, item.y1, -item.x2, item.y2, item.width)
        for item in plan.items
    )
    mirrored_plan = plan.with_items(mirrored_items)
    mirrored_positions_ft = tuple((-x, y) for x, y in positions_ft)
    mirrored_positions = tuple(
        _to_model(point, scale) for point in mirrored_positions_ft
    )
    config = SimulationConfig(
        population=int(definition["population"]),
        walking_speed_ft_s=float(definition["walking_speed_ft_s"]),
        seed=int(definition["seed"]),
        max_time_s=float(definition["max_time_s"]),
        units_per_foot=scale,
    )
    return (
        ValidationCase("mirror-original", plan, config, positions_ft, positions),
        ValidationCase(
            "mirror-reflected",
            mirrored_plan,
            config,
            mirrored_positions_ft,
            mirrored_positions,
        ),
    )


def all_validation_cases() -> tuple[ValidationCase, ...]:
    mirror_original, mirror_reflected = mirror_cases()
    return (
        hand_case("hand-6ft"),
        hand_case("hand-3ft"),
        mirror_original,
        mirror_reflected,
    )
