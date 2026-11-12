import importlib.util
import unittest
from pathlib import Path

MODULE_PATH = Path(__file__).parents[1] / "paneweave.py"
SPEC = importlib.util.spec_from_file_location("paneweave", MODULE_PATH)
paneweave = importlib.util.module_from_spec(SPEC)
assert SPEC.loader
SPEC.loader.exec_module(paneweave)


class GeometryTests(unittest.TestCase):
    def test_split_span_fills_area_and_keeps_gap(self):
        spans = paneweave.split_span(10, 100, 3, 4)
        self.assertEqual(spans[0][0], 10)
        self.assertEqual(spans[-1][0] + spans[-1][1], 110)
        self.assertEqual(spans[1][0] - (spans[0][0] + spans[0][1]), 4)
        self.assertLessEqual(max(width for _, width in spans) - min(width for _, width in spans), 1)

    def test_grid_has_one_rectangle_per_window(self):
        rectangles = paneweave.preset_rectangles("grid", 5, (0, 0, 1200, 800), 8)
        self.assertEqual(len(rectangles), 5)
        for x, y, width, height in rectangles:
            self.assertGreaterEqual(x, 0)
            self.assertGreaterEqual(y, 0)
            self.assertGreater(width, 0)
            self.assertGreater(height, 0)
            self.assertLessEqual(x + width, 1200)
            self.assertLessEqual(y + height, 800)

    def test_custom_grid_uses_selected_rows_and_columns(self):
        rectangles = paneweave.grid_rectangles(2, 3, 6, (0, 0, 1200, 800), 8)
        self.assertEqual(len(rectangles), 6)
        self.assertEqual(len({x for x, _, _, _ in rectangles}), 3)
        self.assertEqual(len({y for _, y, _, _ in rectangles}), 2)

    def test_extra_windows_share_selected_zones(self):
        rectangles = paneweave.grid_rectangles(1, 2, 3, (0, 0, 1000, 500), 8)
        self.assertEqual(len(rectangles), 3)
        self.assertEqual(rectangles[0], rectangles[2])

    def test_editor_zones_are_clamped_to_canvas(self):
        zones = paneweave.normalize_editor_zones([{"x": -1, "y": 0.9, "w": 2, "h": 2}])
        self.assertEqual(zones[0]["x"], 0)
        self.assertLessEqual(zones[0]["y"] + zones[0]["h"], 1)
        self.assertLessEqual(zones[0]["x"] + zones[0]["w"], 1)

    def test_monitor_names_are_human_readable(self):
        self.assertEqual(paneweave.display_name({"name": "eDP-1", "model": "0x004D"}), "Built-in display")
        self.assertEqual(paneweave.display_name({"name": "HDMI-A-1", "model": "DELL U2723QE"}), "DELL U2723QE")
        self.assertEqual(paneweave.display_name({"name": "DP-2", "model": "0x1234"}), "DisplayPort display")

    def test_main_layout_gives_primary_two_thirds(self):
        left = paneweave.preset_rectangles("main-left", 3, (20, 30, 900, 600), 9)
        right = paneweave.preset_rectangles("main-right", 3, (20, 30, 900, 600), 9)
        self.assertGreater(left[0][2], left[1][2])
        self.assertEqual(left[0][0], 20)
        self.assertGreater(right[0][0], right[1][0])

    def test_empty_workspace_has_no_rectangles(self):
        for layout in paneweave.LAYOUTS:
            self.assertEqual(paneweave.preset_rectangles(layout, 0, (0, 0, 100, 100)), [])


if __name__ == "__main__":
    unittest.main()
