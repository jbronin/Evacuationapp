import json
import unittest

from engine import FloorPlan, PlanItem
from plan_io import (
    FILE_FORMAT,
    PlanFileError,
    PlanSettings,
    deserialize_plan,
    serialize_plan,
)


class PlanFileTests(unittest.TestCase):
    def test_round_trip_preserves_msg_door_types_items_and_settings(self):
        preset = FloorPlan.msg_preset()
        items = tuple(
            PlanItem(item.id, item.type, item.x1, item.y1, item.x2, item.y2,
                     9 if item.id == "portal-e" else 4 if item.id == "exit-w" else item.width)
            for item in preset.items
        ) + (
            PlanItem("wall-1", "wall", -20, -40, 20, -40, 5),
            PlanItem("obstacle-1", "obstacle", -12, -6, 12, 6),
            PlanItem("stair-1", "stair", 40, 10, 70, 10, 8),
            PlanItem("crowd-1", "crowd", -80, -20, -40, 20),
        )
        plan = preset.with_items(items)
        settings = PlanSettings(
            population=720,
            walking_speed_ft_s=3.5,
            placement="Draw a region",
            doorway_width_ft=9,
            plan_width_ft=425,
            plan_length_ft=425,
            seed=22,
            animation_speed=2,
        )

        restored = deserialize_plan(
            serialize_plan(plan, settings, display_units_per_foot=368 / 425)
        )

        self.assertEqual(restored.plan, plan)
        self.assertEqual(restored.settings, settings)
        self.assertEqual(restored.display_units_per_foot, 368 / 425)
        self.assertEqual(len(restored.plan.portals), 4)
        self.assertEqual(len(restored.plan.exits), 3)
        self.assertEqual(
            next(item for item in restored.plan.portals if item.id == "portal-e").width,
            9,
        )
        self.assertEqual(
            next(item for item in restored.plan.exits if item.id == "exit-w").width,
            4,
        )
        self.assertIn("crowd", {item.type for item in restored.plan.items})

    def test_invalid_json_and_unsupported_version_are_rejected(self):
        with self.assertRaises(PlanFileError):
            deserialize_plan("{not json")

        payload = {
            "format": FILE_FORMAT,
            "version": 999,
            "plan": {},
            "settings": {},
            "display_units_per_foot": 1,
        }
        with self.assertRaises(PlanFileError):
            deserialize_plan(json.dumps(payload))


if __name__ == "__main__":
    unittest.main()
