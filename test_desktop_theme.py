import math
import tkinter as tk
import unittest

from desktop_app import DARK_THEME, LIGHT_THEME, StadiumEvacuationApp
from engine import SimulationResult


class DarkModeTests(unittest.TestCase):
    def setUp(self):
        try:
            self.app = StadiumEvacuationApp()
        except tk.TclError as exc:
            self.skipTest(f"Tkinter display unavailable: {exc}")

    def tearDown(self):
        if hasattr(self, "app"):
            self.app.destroy()

    def test_theme_toggle_recolors_ui_without_changing_simulation_data(self):
        self.app.update_idletasks()
        result = SimulationResult(
            status="complete",
            elapsed_s=10,
            evacuated=500,
            total_people=500,
            t50_s=3,
            t90_s=7,
            exit_usage={"exit-w": 500},
            largest_queue=2,
            bottleneck_exit_id="exit-w",
            remaining_history=((0, 500), (10, 0)),
            frames=(),
            events=(),
            initial_positions=(),
            routes=(),
        )
        self.app.result = result
        self.app._draw_plot()
        plan_before = self.app.plan
        settings_before = {
            key: value.get() for key, value in self.app.variables.items()
        }

        self.app.dark_mode_var.set(True)
        self.app._toggle_dark_mode()
        self.app.update_idletasks()

        self.assertEqual(self.app.cget("background"), DARK_THEME["app_bg"])
        self.assertEqual(self.app.plan_canvas.cget("background"), DARK_THEME["canvas_bg"])
        self.assertEqual(self.app.plot_canvas.cget("background"), DARK_THEME["card_bg"])
        self.assertEqual(self.app.style.lookup("TLabel", "foreground"), DARK_THEME["text"])
        self.assertEqual(
            self.app.legend_swatches[0][0].cget("background"),
            DARK_THEME["bowl_fill"],
        )
        portal_items = self.app.plan_canvas.find_withtag("item:portal-e")
        exit_items = self.app.plan_canvas.find_withtag("item:exit-w")
        self.assertIn(
            DARK_THEME["portal"],
            {self.app.plan_canvas.itemcget(item, "fill") for item in portal_items},
        )
        self.assertIn(
            DARK_THEME["exit"],
            {self.app.plan_canvas.itemcget(item, "fill") for item in exit_items},
        )
        self.assertIs(self.app.result, result)
        self.assertEqual(self.app.plan, plan_before)
        self.assertEqual(
            {key: value.get() for key, value in self.app.variables.items()},
            settings_before,
        )

        self.app.dark_mode_var.set(False)
        self.app._toggle_dark_mode()
        self.app.update_idletasks()
        self.assertEqual(self.app.cget("background"), LIGHT_THEME["app_bg"])
        self.assertIs(self.app.result, result)
        self.assertEqual(self.app.plan, plan_before)
        self.assertEqual(
            {key: value.get() for key, value in self.app.variables.items()},
            settings_before,
        )

    def test_exterior_exit_labels_are_inside_the_floor_plan(self):
        self.app.update_idletasks()
        for exit_item in self.app.plan.exits:
            label = next(
                item_id
                for item_id in self.app.plan_canvas.find_withtag(
                    f"item:{exit_item.id}"
                )
                if self.app.plan_canvas.type(item_id) == "text"
            )
            label_x, label_y = self.app.plan_canvas.coords(label)
            center_x, center_y = self.app._world_to_canvas(exit_item.center)
            radius = math.hypot(*exit_item.center)
            outward_x = exit_item.center[0] / radius
            outward_y = -exit_item.center[1] / radius
            inward_dot = (
                (label_x - center_x) * outward_x
                + (label_y - center_y) * outward_y
            )
            self.assertLess(inward_dot, 0)


if __name__ == "__main__":
    unittest.main()
