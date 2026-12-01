from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
import json
import math
from typing import Literal

from engine import FloorPlan, PlanItem


FILE_FORMAT = "stadium-evacuation-plan"
FILE_VERSION = 1
ITEM_TYPES = {"wall", "portal", "exit", "stair", "obstacle", "crowd"}
PLACEMENT_MODES = {"Random", "Draw a region"}


class PlanFileError(ValueError):
    pass


@dataclass(frozen=True)
class PlanSettings:
    population: int
    walking_speed_ft_s: float
    placement: Literal["Random", "Draw a region"]
    doorway_width_ft: float
    plan_width_ft: float
    plan_length_ft: float
    seed: int
    animation_speed: float


@dataclass(frozen=True)
class PlanDocument:
    plan: FloorPlan
    settings: PlanSettings
    display_units_per_foot: float


def _object(value: object, field: str) -> Mapping[str, object]:
    if not isinstance(value, dict):
        raise PlanFileError(f"{field} must be an object.")
    return value


def _number(value: object, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise PlanFileError(f"{field} must be a finite number.")
    number = float(value)
    if not math.isfinite(number):
        raise PlanFileError(f"{field} must be a finite number.")
    return number


def _integer(value: object, field: str) -> int:
    if type(value) is not int:
        raise PlanFileError(f"{field} must be an integer.")
    return value


def _read_settings(value: object) -> PlanSettings:
    data = _object(value, "settings")
    population = _integer(data.get("population"), "settings.population")
    if not 100 <= population <= 2000:
        raise PlanFileError("settings.population must be from 100 to 2,000.")

    walking_speed = _number(
        data.get("walking_speed_ft_s"), "settings.walking_speed_ft_s"
    )
    if not 1 <= walking_speed <= 8:
        raise PlanFileError("settings.walking_speed_ft_s must be from 1 to 8.")

    placement = data.get("placement")
    if placement == "Random":
        placement_mode: Literal["Random", "Draw a region"] = "Random"
    elif placement == "Draw a region":
        placement_mode = "Draw a region"
    else:
        raise PlanFileError("settings.placement must be Random or Draw a region.")

    doorway_width = _number(data.get("doorway_width_ft"), "settings.doorway_width_ft")
    if not 1 <= doorway_width <= 20:
        raise PlanFileError("settings.doorway_width_ft must be from 1 to 20.")

    plan_width = _number(data.get("plan_width_ft"), "settings.plan_width_ft")
    plan_length = _number(data.get("plan_length_ft"), "settings.plan_length_ft")
    if not 20 <= plan_width <= 500 or not 20 <= plan_length <= 500:
        raise PlanFileError("Plan dimensions must be from 20 to 500 ft.")

    seed = _integer(data.get("seed"), "settings.seed")
    if not 0 <= seed <= 2_147_483_647:
        raise PlanFileError("settings.seed must be from 0 to 2,147,483,647.")

    animation_speed = _number(data.get("animation_speed"), "settings.animation_speed")
    if not 0.25 <= animation_speed <= 8:
        raise PlanFileError("settings.animation_speed must be from 0.25 to 8.")

    return PlanSettings(
        population=population,
        walking_speed_ft_s=walking_speed,
        placement=placement_mode,
        doorway_width_ft=doorway_width,
        plan_width_ft=plan_width,
        plan_length_ft=plan_length,
        seed=seed,
        animation_speed=animation_speed,
    )


def _read_plan(value: object) -> FloorPlan:
    data = _object(value, "plan")
    shape = data.get("shape")
    if shape == "circular":
        plan_shape: Literal["circular", "rectangular"] = "circular"
    elif shape == "rectangular":
        plan_shape = "rectangular"
    else:
        raise PlanFileError("plan.shape must be circular or rectangular.")

    width_units = _number(data.get("width_units"), "plan.width_units")
    height_units = _number(data.get("height_units"), "plan.height_units")
    inner_radius = _number(data.get("inner_radius"), "plan.inner_radius")
    outer_radius = _number(data.get("outer_radius"), "plan.outer_radius")
    bowl_radius = _number(data.get("bowl_radius"), "plan.bowl_radius")
    if width_units <= 0 or height_units <= 0:
        raise PlanFileError("Plan dimensions must be greater than zero.")
    if min(inner_radius, outer_radius, bowl_radius) < 0:
        raise PlanFileError("Plan radii cannot be negative.")

    raw_items = data.get("items")
    if not isinstance(raw_items, list) or len(raw_items) > 10_000:
        raise PlanFileError("plan.items must be a list of at most 10,000 items.")

    items: list[PlanItem] = []
    item_ids: set[str] = set()
    for index, raw_item in enumerate(raw_items):
        field = f"plan.items[{index}]"
        item = _object(raw_item, field)
        item_id = item.get("id")
        item_type = item.get("type")
        if not isinstance(item_id, str) or not item_id or len(item_id) > 100:
            raise PlanFileError(f"{field}.id must be a non-empty string of at most 100 characters.")
        if item_id in item_ids:
            raise PlanFileError(f"Duplicate plan item id: {item_id}.")
        item_ids.add(item_id)
        if not isinstance(item_type, str) or item_type not in ITEM_TYPES:
            raise PlanFileError(f"{field}.type is not a supported plan item type.")

        width = _number(item.get("width"), f"{field}.width")
        if width <= 0 or (item_type in ("portal", "exit") and width > 20):
            raise PlanFileError(f"{field}.width must be greater than zero and at most 20 ft for doors.")
        items.append(
            PlanItem(
                id=item_id,
                type=item_type,
                x1=_number(item.get("x1"), f"{field}.x1"),
                y1=_number(item.get("y1"), f"{field}.y1"),
                x2=_number(item.get("x2"), f"{field}.x2"),
                y2=_number(item.get("y2"), f"{field}.y2"),
                width=width,
            )
        )

    return FloorPlan(
        items=tuple(items),
        shape=plan_shape,
        width_units=width_units,
        height_units=height_units,
        inner_radius=inner_radius,
        outer_radius=outer_radius,
        bowl_radius=bowl_radius,
    )


def serialize_plan(
    plan: FloorPlan,
    settings: PlanSettings,
    display_units_per_foot: float,
) -> str:
    _read_settings({
        "population": settings.population,
        "walking_speed_ft_s": settings.walking_speed_ft_s,
        "placement": settings.placement,
        "doorway_width_ft": settings.doorway_width_ft,
        "plan_width_ft": settings.plan_width_ft,
        "plan_length_ft": settings.plan_length_ft,
        "seed": settings.seed,
        "animation_speed": settings.animation_speed,
    })
    display_scale = _number(display_units_per_foot, "display_units_per_foot")
    if display_scale <= 0:
        raise PlanFileError("display_units_per_foot must be greater than zero.")

    plan_data = {
        "shape": plan.shape,
        "width_units": plan.width_units,
        "height_units": plan.height_units,
        "inner_radius": plan.inner_radius,
        "outer_radius": plan.outer_radius,
        "bowl_radius": plan.bowl_radius,
        "items": [
            {
                "id": item.id,
                "type": item.type,
                "x1": item.x1,
                "y1": item.y1,
                "x2": item.x2,
                "y2": item.y2,
                "width": item.width,
            }
            for item in plan.items
        ],
    }
    checked_plan = _read_plan(plan_data)
    document = {
        "format": FILE_FORMAT,
        "version": FILE_VERSION,
        "plan": plan_data,
        "settings": {
            "population": settings.population,
            "walking_speed_ft_s": settings.walking_speed_ft_s,
            "placement": settings.placement,
            "doorway_width_ft": settings.doorway_width_ft,
            "plan_width_ft": settings.plan_width_ft,
            "plan_length_ft": settings.plan_length_ft,
            "seed": settings.seed,
            "animation_speed": settings.animation_speed,
        },
        "display_units_per_foot": display_scale,
    }
    if checked_plan != plan:
        raise PlanFileError("The floor plan could not be represented safely.")
    return json.dumps(document, indent=2, allow_nan=False) + "\n"


def deserialize_plan(contents: str) -> PlanDocument:
    try:
        raw: object = json.loads(contents)
    except json.JSONDecodeError as exc:
        raise PlanFileError(f"Invalid JSON: {exc.msg}.") from exc

    document = _object(raw, "file")
    if document.get("format") != FILE_FORMAT:
        raise PlanFileError("This is not a Stadium Evacuation plan file.")
    version = document.get("version")
    if type(version) is not int or version != FILE_VERSION:
        raise PlanFileError(f"Unsupported plan file version: {version!r}.")

    plan = _read_plan(document.get("plan"))
    settings = _read_settings(document.get("settings"))
    display_scale = _number(
        document.get("display_units_per_foot"), "display_units_per_foot"
    )
    if display_scale <= 0:
        raise PlanFileError("display_units_per_foot must be greater than zero.")
    return PlanDocument(plan, settings, display_scale)
