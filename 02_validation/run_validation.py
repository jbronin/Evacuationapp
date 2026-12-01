from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import simulate
from validation_cases import (
    ValidationCase,
    all_validation_cases,
    fixture_data,
)


OUTPUT_PATH = Path(__file__).with_name("results.json")


def _position_hash(positions: tuple[tuple[float, float], ...]) -> str:
    payload = json.dumps(positions, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(payload.encode("ascii")).hexdigest()


def _run_case(case: ValidationCase) -> Any:
    print(f"Running {case.case_id} ({case.config.population} people)...", flush=True)
    last_reported = [-30]

    def report(time_s: float, evacuated: int, total: int) -> None:
        elapsed_bucket = int(time_s // 30) * 30
        if elapsed_bucket >= last_reported[0] + 30:
            last_reported[0] = elapsed_bucket
            print(
                f"  {case.case_id}: {time_s:.0f} simulated seconds, "
                f"{evacuated}/{total} evacuated",
                flush=True,
            )

    return simulate(
        case.plan,
        case.config,
        starting_positions=case.starting_positions,
        progress=report,
    )


def _result_record(case: ValidationCase, result: Any) -> dict[str, Any]:
    return {
        "inputs": {
            "population": case.config.population,
            "walking_speed_ft_s": case.config.walking_speed_ft_s,
            "seed": case.config.seed,
            "time_step_s": case.config.dt,
            "max_time_s": case.config.max_time_s,
            "units_per_foot": case.config.units_per_foot,
            "room_width_ft": case.plan.width_units / case.config.units_per_foot,
            "room_length_ft": case.plan.height_units / case.config.units_per_foot,
            "exits": [
                {
                    "id": item.id,
                    "center_x_model_units": item.x1,
                    "center_y_model_units": item.y1,
                    "width_ft": item.width,
                }
                for item in case.plan.exits
            ],
            "obstacles": [
                {
                    "id": item.id,
                    "bounds_model_units": [item.x1, item.y1, item.x2, item.y2],
                }
                for item in case.plan.items
                if item.type == "obstacle"
            ],
        },
        "status": result.status,
        "elapsed_s": result.elapsed_s,
        "evacuated": result.evacuated,
        "total_people": result.total_people,
        "t50_s": result.t50_s,
        "t90_s": result.t90_s,
        "exit_usage": result.exit_usage,
        "largest_queue": result.largest_queue,
        "unrouted_people": result.unrouted_people,
        "error": result.error,
        "starting_positions_ft": case.starting_positions_ft,
        "starting_positions_sha256": _position_hash(case.starting_positions_ft),
    }


def _exit_counts_by_direction(case: ValidationCase, result: Any) -> dict[str, int]:
    directions = {}
    for item in case.plan.exits:
        direction = "west" if item.center[0] < 0 else "east"
        directions[direction] = result.exit_usage[item.id]
    return directions


def _hand_evidence(
    case: ValidationCase,
    result: Any,
    definition: dict[str, Any],
) -> dict[str, Any]:
    benchmark = (
        case.config.population
        / (
            float(definition["benchmark"]["flow_people_min_ft"])
            * float(definition["exit_width_ft"])
        )
        * 60
    )
    lower = float(definition["benchmark"]["pass_lower_exclusive_s"])
    upper = float(definition["benchmark"]["pass_upper_exclusive_s"])
    passed = result.status == "complete" and lower < result.elapsed_s < upper
    return {
        "benchmark_s": benchmark,
        "pass_range_s": {
            "lower_exclusive": lower,
            "upper_exclusive": upper,
        },
        "difference_from_benchmark_s": result.elapsed_s - benchmark,
        "total_pass": passed,
        "t50_expected": "Report only; spec defines no independent hand target.",
        "t90_expected": "Report only; spec defines no independent hand target.",
    }


def main() -> int:
    definitions = fixture_data()
    cases = all_validation_cases()
    results = {case.case_id: _run_case(case) for case in cases}
    records = {
        case.case_id: _result_record(case, results[case.case_id])
        for case in cases
    }

    for case_id in ("hand-6ft", "hand-3ft"):
        case = next(case for case in cases if case.case_id == case_id)
        records[case_id]["benchmark_check"] = _hand_evidence(
            case, results[case_id], definitions["hand_cases"][case_id]
        )

    original = next(case for case in cases if case.case_id == "mirror-original")
    reflected = next(case for case in cases if case.case_id == "mirror-reflected")
    original_result = results[original.case_id]
    reflected_result = results[reflected.case_id]
    tolerance = float(definitions["mirror_case"]["tolerance_s"])
    metric_differences = {}
    for key in ("elapsed_s", "t50_s", "t90_s"):
        original_value = getattr(original_result, key)
        reflected_value = getattr(reflected_result, key)
        metric_differences[key] = (
            abs(original_value - reflected_value)
            if original_value is not None and reflected_value is not None
            else None
        )
    original_exits = _exit_counts_by_direction(original, original_result)
    reflected_exits = _exit_counts_by_direction(reflected, reflected_result)
    mirror_definition = definitions["mirror_case"]
    grid = mirror_definition["left_grid_ft"]
    requested_left_positions = {
        (
            grid["first_x"] + column * grid["step_x"],
            grid["first_y"] + row * grid["step_y"],
        )
        for row in range(grid["rows"])
        for column in range(grid["columns"])
    }
    actual_left_positions = set(original.starting_positions_ft[:150])
    adjusted_position_count = len(requested_left_positions - actual_left_positions)
    exit_swap_pass = (
        original_exits["west"] == reflected_exits["east"]
        and original_exits["east"] == reflected_exits["west"]
        and sum(original_exits.values()) == definitions["mirror_case"]["population"]
        and sum(reflected_exits.values()) == definitions["mirror_case"]["population"]
    )
    mirror_pass = (
        original_result.status == "complete"
        and reflected_result.status == "complete"
        and all(
            value is not None and value <= tolerance
            for value in metric_differences.values()
        )
        and exit_swap_pass
    )
    mirror_evidence = {
        "tolerance_s": tolerance,
        "absolute_differences_s": metric_differences,
        "original_exit_counts_by_direction": original_exits,
        "reflected_exit_counts_by_direction": reflected_exits,
        "exit_counts_swap_exactly": exit_swap_pass,
        "pass": mirror_pass,
        "starting_grid_adjustment": (
            f"{adjusted_position_count} points from the requested 15x10 left grid "
            "were blocked by the central obstacle or tied between exits. Each was "
            "replaced with the nearest unused valid point from the deterministic "
            "x=-32,-34,-36,-38,-40 ft overflow columns; the 150 left positions "
            "and all 150 reflections are fixed."
        ),
    }

    passed = (
        all(records[key]["benchmark_check"]["total_pass"]
            for key in ("hand-6ft", "hand-3ft"))
        and mirror_pass
        and all(record["status"] == "complete" for record in records.values())
    )
    evidence = {
        "engine": "engine.py simulate()",
        "time_step_s": 0.25,
        "crowd_speed_floor_factor": 0.20,
        "fixture_definitions_file": "fixtures.json",
        "cases": records,
        "mirror_comparison": mirror_evidence,
        "overall_pass": passed,
    }
    OUTPUT_PATH.write_text(
        json.dumps(evidence, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )

    for case_id, result in results.items():
        print(
            f"{case_id}: status={result.status}, total={result.elapsed_s:.2f}s, "
            f"T50={result.t50_s}, T90={result.t90_s}, "
            f"exits={result.exit_usage}",
            flush=True,
        )
    print(f"Overall validation: {'PASS' if passed else 'FAIL'}", flush=True)
    print(f"Evidence written to {OUTPUT_PATH.relative_to(ROOT)}", flush=True)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
