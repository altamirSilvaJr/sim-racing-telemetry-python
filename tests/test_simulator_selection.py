from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PySide6.QtWidgets import QApplication

from layout import LayoutFile, LayoutManager, SimulatorLayout, WidgetLayout
from ui.main_window import (
    F1_25_GAME,
    IRACING_GAME,
    LMU_GAME,
    MainWindow,
)


class SimulatorSelectionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_lmu_is_available_and_filters_unsupported_widgets(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            manager = LayoutManager(Path(temporary_directory) / "layout.json")
            window = MainWindow(manager, start_udp_listener=False)
            self.addCleanup(window.close)

            lmu_index = window.game_selector.findData(LMU_GAME)
            self.assertGreaterEqual(lmu_index, 0)
            window.game_selector.setCurrentIndex(lmu_index)

            self.assertEqual(
                window.preview_provider.generate_snapshot().car_condition.vehicle_style,
                "touring",
            )
            self.assertFalse(window.widget_rows["main_preview"].isHidden())
            self.assertFalse(window.widget_rows["fuel_preview"].isHidden())
            self.assertFalse(
                window.widget_rows["gear_rpm_preview"].isHidden()
            )
            self.assertFalse(window.widget_rows["timing_preview"].isHidden())
            self.assertFalse(
                window.widget_rows["laps_comparison_preview"].isHidden()
            )
            self.assertFalse(
                window.widget_rows["phantom_lap_preview"].isHidden()
            )
            self.assertFalse(
                window.widget_rows["standings_preview"].isHidden()
            )
            self.assertFalse(window.widget_rows["relatives_preview"].isHidden())
            self.assertFalse(
                window.widget_rows["tyres_damage_preview"].isHidden()
            )
            self.assertFalse(
                window.widget_rows["track_map_preview"].isHidden()
            )
            self.assertFalse(window.widget_rows["weather_preview"].isHidden())
            self.assertFalse(
                window.widget_rows["system_clock_preview"].isHidden()
            )
            self.assertTrue(window.widget_rows["drs_preview"].isHidden())
            self.assertTrue(window.udp_group.isHidden())
            self.assertTrue(
                window.overlay_window._widget_visibility["fuel_preview"]
            )
            window.preview_button.setChecked(True)
            self.assertTrue(window.overlay_window.isVisible())
            self.assertFalse(
                window.overlay_window._widget_visibility["race_flag_preview"]
            )
            self.assertFalse(
                window.overlay_window._windows[
                    "race_flag_preview"
                ].isVisible()
            )

            f1_index = window.game_selector.findData(F1_25_GAME)
            window.game_selector.setCurrentIndex(f1_index)

            self.assertEqual(
                window.preview_provider.generate_snapshot().car_condition.vehicle_style,
                "formula",
            )
            self.assertFalse(window.widget_rows["fuel_preview"].isHidden())
            self.assertFalse(window.widget_rows["track_map_preview"].isHidden())
            self.assertFalse(window.widget_rows["weather_preview"].isHidden())
            self.assertFalse(
                window.widget_rows["laps_comparison_preview"].isHidden()
            )
            self.assertTrue(window.widget_rows["phantom_lap_preview"].isHidden())
            self.assertFalse(window.widget_rows["drs_preview"].isHidden())
            self.assertFalse(window.udp_group.isHidden())
            self.assertGreaterEqual(window.height(), window.minimumHeight())

    def test_main_window_height_expands_for_f1_widget_grid(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            manager = LayoutManager(Path(temporary_directory) / "layout.json")
            window = MainWindow(manager, start_udp_listener=False)
            self.addCleanup(window.close)

            f1_index = window.game_selector.findData(F1_25_GAME)
            window.game_selector.setCurrentIndex(f1_index)

            visible_widgets = sum(
                not row.isHidden() for row in window.widget_rows.values()
            )
            expected_rows = (visible_widgets + 2) // 3
            expected_grid_height = expected_rows * 86 + (expected_rows - 1) * 12

            self.assertGreaterEqual(
                window.minimumHeight(),
                220 + expected_grid_height,
            )

    def test_saved_lmu_selection_initializes_touring_preview(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            manager = LayoutManager(Path(temporary_directory) / "layout.json")
            manager.save(LayoutFile(game=LMU_GAME))

            window = MainWindow(manager, start_udp_listener=False)
            self.addCleanup(window.close)

            self.assertEqual(window.game_selector.currentData(), LMU_GAME)
            self.assertEqual(
                window.preview_provider.generate_snapshot().car_condition.vehicle_style,
                "touring",
            )

    def test_iracing_is_available_with_initial_widget_set(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            manager = LayoutManager(Path(temporary_directory) / "layout.json")
            window = MainWindow(manager, start_udp_listener=False)
            self.addCleanup(window.close)

            iracing_index = window.game_selector.findData(IRACING_GAME)
            self.assertGreaterEqual(iracing_index, 0)
            window.game_selector.setCurrentIndex(iracing_index)

            self.assertEqual(
                window.preview_provider.generate_snapshot().car_condition.vehicle_style,
                "touring",
            )
            self.assertFalse(window.widget_rows["main_preview"].isHidden())
            self.assertFalse(
                window.widget_rows["system_clock_preview"].isHidden()
            )
            self.assertFalse(window.widget_rows["fuel_preview"].isHidden())
            self.assertFalse(window.widget_rows["timing_preview"].isHidden())
            self.assertFalse(
                window.widget_rows["laps_comparison_preview"].isHidden()
            )
            self.assertTrue(window.widget_rows["phantom_lap_preview"].isHidden())
            self.assertFalse(window.widget_rows["standings_preview"].isHidden())
            self.assertFalse(window.widget_rows["relatives_preview"].isHidden())
            self.assertFalse(
                window.widget_rows["tyres_damage_preview"].isHidden()
            )
            self.assertFalse(window.widget_rows["track_map_preview"].isHidden())
            self.assertFalse(window.widget_rows["weather_preview"].isHidden())
            self.assertFalse(window.widget_rows["drs_preview"].isHidden())
            self.assertTrue(window.udp_group.isHidden())

    def test_layout_profiles_are_applied_per_simulator(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            manager = LayoutManager(Path(temporary_directory) / "layout.json")
            manager.save(
                LayoutFile(
                    game=F1_25_GAME,
                    layouts={
                        F1_25_GAME: SimulatorLayout(
                            widgets=[
                                WidgetLayout(
                                    widget_id="brake_throttle_widget",
                                    x=10,
                                    y=20,
                                    width=300,
                                    height=120,
                                )
                            ]
                        ),
                        LMU_GAME: SimulatorLayout(
                            widgets=[
                                WidgetLayout(
                                    widget_id="brake_throttle_widget",
                                    x=200,
                                    y=80,
                                    width=420,
                                    height=160,
                                )
                            ]
                        ),
                    },
                )
            )
            window = MainWindow(manager, start_udp_listener=False)
            self.addCleanup(window.close)

            self.assertEqual(
                window.overlay_window.widget_geometry("main_preview").x(),
                10,
            )

            lmu_index = window.game_selector.findData(LMU_GAME)
            window.game_selector.setCurrentIndex(lmu_index)

            self.assertEqual(
                window.overlay_window.widget_geometry("main_preview").x(),
                200,
            )

            window.overlay_window.set_widget_geometry(
                "main_preview",
                window.overlay_window.widget_geometry("main_preview").adjusted(
                    20,
                    0,
                    20,
                    0,
                ),
            )
            window._save_layout()
            saved = manager.load()

            self.assertEqual(
                saved.layouts[F1_25_GAME].widgets[0].x,
                10,
            )
            self.assertEqual(
                saved.layouts[LMU_GAME].widgets[0].x,
                220,
            )


if __name__ == "__main__":
    unittest.main()
