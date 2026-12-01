import unittest

from engine import (
    FloorPlan,
    PlanItem,
    SimulationConfig,
    simulate,
)


class SimulationEngineTests(unittest.TestCase):
    def test_bowl_to_east_portal_then_north_exit(self):
        preset = FloorPlan.msg_preset()
        walls = (
            PlanItem("block-north-portal", "wall", -20, -139, 20, -139, 10),
            PlanItem("block-south-portal", "wall", -20, 139, 20, 139, 10),
            PlanItem("block-west-portal", "wall", -139, -20, -139, 20, 10),
        )
        plan = preset.with_items((*preset.items, *walls))
        result = simulate(
            plan,
            SimulationConfig(population=1, seed=4, max_time_s=600),
            starting_positions=((100, -20),),
        )

        self.assertEqual(result.status, "complete")
        portal_events = [event for event in result.events if event.kind == "portal"]
        exit_events = [event for event in result.events if event.kind == "exit"]
        self.assertTrue(portal_events)
        self.assertEqual(portal_events[0].item_id, "portal-e")
        self.assertEqual(portal_events[0].evacuated, 0)
        self.assertEqual(exit_events[0].item_id, "exit-n")
        self.assertEqual(exit_events[0].evacuated, 1)
        self.assertEqual(result.exit_usage["exit-n"], 1)

    def test_random_and_region_crowd_placement(self):
        plan = FloorPlan.msg_preset()
        config = SimulationConfig(population=20, seed=17, max_time_s=600)
        random_a = simulate(plan, config, placement="random")
        random_b = simulate(plan, config, placement="random")
        region = (80, -12, 100, 12)
        region_result = simulate(plan, config, placement="region", region=region)

        self.assertEqual(random_a.initial_positions, random_b.initial_positions)
        self.assertEqual(random_a.status, "complete")
        self.assertEqual(region_result.status, "complete")
        self.assertTrue(all(80 <= x <= 100 and -12 <= y <= 12
                            for x, y in region_result.initial_positions))
        self.assertIsNotNone(random_a.t50_s)
        self.assertIsNotNone(random_a.t90_s)
        t50_event = next(event for event in random_a.events if event.evacuated >= 10)
        t90_event = next(event for event in random_a.events if event.evacuated >= 18)
        self.assertEqual(random_a.t50_s, t50_event.time_s)
        self.assertEqual(random_a.t90_s, t90_event.time_s)

    def test_route_avoids_interior_obstacle(self):
        half_width = 80 * (368 / 425) / 2
        plan = FloorPlan.rectangle(
            80,
            60,
            (
                PlanItem("exit-east", "exit", half_width, 0, half_width, 0, 6),
                PlanItem("seat-row", "obstacle", -8, -12, 8, 12),
            ),
        )
        result = simulate(
            plan,
            SimulationConfig(population=1, seed=3, max_time_s=600),
            starting_positions=((-25, 0),),
        )

        self.assertEqual(result.status, "complete")
        self.assertTrue(any(abs(y) > 17 for x, y in result.routes[0] if -15 <= x <= 15))
        self.assertFalse(any(-13 <= x <= 13 and -17 <= y <= 17
                             for x, y in result.routes[0][1:]))

    def test_exit_flow_respects_width_limited_service(self):
        half_width = 80 * (368 / 425) / 2
        positions = tuple((16, y) for y in (-10, -6, -2, 2, 6, 10))
        departure_times = {}
        for width in (6, 3):
            plan = FloorPlan.rectangle(
                80,
                40,
                (PlanItem("exit-east", "exit", half_width, 0, half_width, 0, width),),
            )
            result = simulate(
                plan,
                SimulationConfig(population=len(positions), seed=2, max_time_s=600),
                starting_positions=positions,
            )
            self.assertEqual(result.status, "complete")
            departures = [
                event.time_s for event in result.events if event.kind == "exit"
            ]
            self.assertEqual(len(departures), len(positions))
            service_rate = 24 * width / 60
            for first in range(len(departures)):
                for last in range(first + 1, len(departures)):
                    crossing_count = last - first
                    available_capacity = (
                        service_rate * (departures[last] - departures[first]) + 1
                    )
                    self.assertLessEqual(crossing_count, available_capacity + 1e-9)
            departure_times[width] = departures
        self.assertGreater(
            departure_times[3][-1] - departure_times[3][0],
            departure_times[6][-1] - departure_times[6][0],
        )

    def test_two_thousand_person_run_completes(self):
        result = simulate(
            FloorPlan.msg_preset(),
            SimulationConfig(population=2000, seed=1, max_time_s=3600),
        )
        self.assertEqual(result.status, "complete")
        self.assertEqual(result.evacuated, 2000)
        self.assertEqual(sum(result.exit_usage.values()), 2000)
        self.assertEqual(result.remaining_history[0], (0.0, 2000))
        self.assertEqual(result.remaining_history[-1][1], 0)

    def test_crossing_portal_does_not_reduce_remaining_count(self):
        preset = FloorPlan.msg_preset()
        walls = (
            PlanItem("block-north-portal", "wall", -20, -139, 20, -139, 10),
            PlanItem("block-south-portal", "wall", -20, 139, 20, 139, 10),
            PlanItem("block-west-portal", "wall", -139, -20, -139, 20, 10),
        )
        result = simulate(
            preset.with_items((*preset.items, *walls)),
            SimulationConfig(population=1, seed=4, max_time_s=600),
            starting_positions=((100, -20),),
        )
        portal = next(event for event in result.events if event.kind == "portal")
        self.assertEqual(portal.evacuated, 0)
        self.assertEqual(result.remaining_history[0][1], 1)
        self.assertEqual(result.remaining_history[-1][1], 0)


if __name__ == "__main__":
    unittest.main()
