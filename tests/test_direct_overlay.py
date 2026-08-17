from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, QSize, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication, QGroupBox, QLabel

from layout import LayoutFile, LayoutManager, WidgetLayout
from telemetry import DrsData, RaceFlagData, TelemetryData
from ui.main_window import MainWindow
from ui.overlay_window import OverlayWindow
from widgets import (
    BrakeThrottleWidget,
    ErsWidget,
    LapsComparisonWidget,
    RaceFlagWidget,
    SystemClockWidget,
    TrackMapWidget,
    WeatherWidget,
)


class DirectOverlayTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_unlocked_widget_can_be_dragged_directly(self) -> None:
        overlay = OverlayWindow(QRect(0, 0, 1920, 1080))
        self.addCleanup(overlay.close)
        overlay.add_widget("sample", QLabel("sample"), QRect(100, 80, 300, 180))
        item = overlay._windows["sample"]

        press = QMouseEvent(
            QEvent.Type.MouseButtonPress,
            QPointF(50, 50),
            QPointF(150, 130),
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
        )
        move = QMouseEvent(
            QEvent.Type.MouseMove,
            QPointF(90, 80),
            QPointF(190, 160),
            Qt.MouseButton.NoButton,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
        )
        release = QMouseEvent(
            QEvent.Type.MouseButtonRelease,
            QPointF(90, 80),
            QPointF(190, 160),
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
        )

        item.mousePressEvent(press)
        item.mouseMoveEvent(move)
        item.mouseReleaseEvent(release)

        self.assertEqual(
            overlay.widget_geometry("sample"),
            QRect(140, 110, 300, 180),
        )

    def test_locked_widget_does_not_move(self) -> None:
        overlay = OverlayWindow(QRect(0, 0, 1920, 1080))
        self.addCleanup(overlay.close)
        expected = QRect(100, 80, 300, 180)
        overlay.add_widget("sample", QLabel("sample"), expected)
        overlay.set_widget_locked("sample", True)
        item = overlay._windows["sample"]

        press = QMouseEvent(
            QEvent.Type.MouseButtonPress,
            QPointF(50, 50),
            QPointF(150, 130),
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
        )
        move = QMouseEvent(
            QEvent.Type.MouseMove,
            QPointF(90, 80),
            QPointF(190, 160),
            Qt.MouseButton.NoButton,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
        )
        item.mousePressEvent(press)
        item.mouseMoveEvent(move)

        self.assertTrue(overlay.is_widget_locked("sample"))
        self.assertEqual(overlay.widget_geometry("sample"), expected)

    def test_widget_resizes_proportionally_from_bottom_right_corner(self) -> None:
        overlay = OverlayWindow(QRect(0, 0, 1920, 1080))
        self.addCleanup(overlay.close)
        overlay.add_widget("sample", QLabel("sample"), QRect(100, 80, 300, 180))
        item = overlay._windows["sample"]

        press = QMouseEvent(
            QEvent.Type.MouseButtonPress,
            QPointF(295, 175),
            QPointF(395, 255),
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
        )
        move = QMouseEvent(
            QEvent.Type.MouseMove,
            QPointF(445, 185),
            QPointF(545, 265),
            Qt.MouseButton.NoButton,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
        )
        release = QMouseEvent(
            QEvent.Type.MouseButtonRelease,
            QPointF(445, 185),
            QPointF(545, 265),
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
        )

        item.mousePressEvent(press)
        item.mouseMoveEvent(move)
        item.mouseReleaseEvent(release)

        geometry = overlay.widget_geometry("sample")
        self.assertEqual(geometry, QRect(100, 80, 450, 270))
        self.assertAlmostEqual(
            geometry.width() / geometry.height(),
            300 / 180,
            places=2,
        )

    def test_proportional_resize_stays_inside_screen(self) -> None:
        overlay = OverlayWindow(QRect(0, 0, 800, 600))
        self.addCleanup(overlay.close)
        overlay.add_widget("sample", QLabel("sample"), QRect(500, 400, 200, 100))
        item = overlay._windows["sample"]

        start = QRect(500, 400, 200, 100)
        resized = item._proportional_resize_geometry(start, QPoint(500, 500))

        self.assertEqual(resized, QRect(500, 400, 300, 150))
        self.assertEqual(resized.width() / resized.height(), 2)

    def test_main_window_has_lock_controls_without_screen_preview(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            manager = LayoutManager(Path(temporary_directory) / "layout.json")
            window = MainWindow(manager, start_udp_listener=False)
            self.addCleanup(window.close)

            group_titles = {
                group.title() for group in window.findChildren(QGroupBox)
            }
            self.assertNotIn("Screen Preview", group_titles)
            self.assertEqual(window.brake_lock_button.text(), "Lock")
            self.assertEqual(window.preview_button.text(), "Enable Preview")
            self.assertEqual(window.live_button.text(), "Enable Live Overlay")
            self.assertEqual(
                window.overlay_window.widget_geometry("main_preview").height(),
                150,
            )
            self.assertEqual(
                window.overlay_window.widget_geometry("fuel_preview").height(),
                140,
            )
            self.assertEqual(
                window.overlay_window.widget_geometry("timing_preview").size(),
                QSize(760, 150),
            )
            self.assertEqual(
                window.overlay_window.widget_geometry(
                    "gear_rpm_preview"
                ).size(),
                QSize(430, 150),
            )
            self.assertEqual(
                window.overlay_window.widget_geometry(
                    "standings_preview"
                ).size(),
                QSize(590, 360),
            )
            self.assertEqual(
                window.overlay_window.widget_geometry(
                    "relatives_preview"
                ).size(),
                QSize(260, 260),
            )
            self.assertEqual(
                window.overlay_window.widget_geometry(
                    "tyres_damage_preview"
                ).size(),
                QSize(500, 420),
            )
            self.assertEqual(
                window.overlay_window.widget_geometry(
                    "race_flag_preview"
                ).size(),
                QSize(430, 110),
            )
            self.assertIsInstance(
                window.widget_manager.get("race_flag_preview"),
                RaceFlagWidget,
            )
            self.assertEqual(
                window.overlay_window.widget_geometry(
                    "system_clock_preview"
                ).size(),
                QSize(240, 72),
            )
            self.assertIsInstance(
                window.widget_manager.get("system_clock_preview"),
                SystemClockWidget,
            )
            self.assertEqual(
                window.overlay_window.widget_geometry("ers_preview").size(),
                QSize(150, 300),
            )
            self.assertIsInstance(
                window.widget_manager.get("ers_preview"),
                ErsWidget,
            )
            self.assertEqual(
                window.overlay_window.widget_geometry(
                    "track_map_preview"
                ).size(),
                QSize(300, 300),
            )
            self.assertIsInstance(
                window.widget_manager.get("track_map_preview"),
                TrackMapWidget,
            )
            self.assertEqual(
                window.overlay_window.widget_geometry("weather_preview").size(),
                QSize(300, 190),
            )
            self.assertIsInstance(
                window.widget_manager.get("weather_preview"),
                WeatherWidget,
            )
            self.assertEqual(
                window.overlay_window.widget_geometry(
                    "laps_comparison_preview"
                ).size(),
                QSize(520, 240),
            )
            self.assertIsInstance(
                window.widget_manager.get("laps_comparison_preview"),
                LapsComparisonWidget,
            )

    def test_legacy_timing_geometry_is_migrated_to_horizontal_format(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            manager = LayoutManager(Path(temporary_directory) / "layout.json")
            manager.save(
                LayoutFile(
                    widgets=[
                        WidgetLayout(
                            widget_id="time_widget",
                            x=200,
                            y=100,
                            width=300,
                            height=160,
                        )
                    ]
                )
            )
            window = MainWindow(manager, start_udp_listener=False)
            self.addCleanup(window.close)

            geometry = window.overlay_window.widget_geometry("timing_preview")
            self.assertEqual(geometry.size(), QSize(760, 150))
            self.assertEqual(geometry.y(), 100)
            item = window.overlay_window._windows["timing_preview"]
            self.assertTrue(item._is_resize_position(QPoint(745, 135)))
            self.assertTrue(item._is_resize_position(QPoint(745, 105)))

    def test_preview_and_live_overlay_modes_are_mutually_exclusive(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            manager = LayoutManager(Path(temporary_directory) / "layout.json")
            window = MainWindow(manager, start_udp_listener=False)
            self.addCleanup(window.close)

            self.assertEqual(window.telemetry_timeout_timer.interval(), 10_000)
            window.preview_button.setChecked(True)
            self.assertTrue(window.preview_button.isChecked())
            self.assertFalse(window.live_button.isChecked())
            self.assertTrue(window.preview_provider.is_running)

            window.live_button.setChecked(True)
            self.assertFalse(window.preview_button.isChecked())
            self.assertTrue(window.live_button.isChecked())
            self.assertFalse(window.preview_provider.is_running)
            self.assertEqual(window.telemetry_state, "WAITING_FOR_DATA")
            self.assertFalse(window.overlay_window.isVisible())

    def test_live_flag_widget_only_appears_for_active_flag(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            manager = LayoutManager(Path(temporary_directory) / "layout.json")
            window = MainWindow(manager, start_udp_listener=False)
            self.addCleanup(window.close)
            window.live_overlay_enabled = True

            base = dict(
                timestamp=0.0,
                throttle=0.0,
                brake=0.0,
                fuel_remaining=0.0,
                fuel_remaining_laps=0.0,
                fuel_per_lap=0.0,
                estimated_laps=0.0,
                current_lap_time=0.0,
                best_lap_time=0.0,
                ideal_lap_time=0.0,
                delta_to_ideal=0.0,
                session_active=True,
            )
            window._handle_real_telemetry(TelemetryData(**base))
            self.assertFalse(
                window.overlay_window._widget_visibility["race_flag_preview"]
            )

            window._handle_real_telemetry(
                TelemetryData(
                    **base,
                    race_flag=RaceFlagData("yellow"),
                )
            )
            self.assertTrue(
                window.overlay_window._widget_visibility["race_flag_preview"]
            )

            window._handle_real_telemetry(
                TelemetryData(
                    **base,
                    drs=DrsData("unavailable", supported=False),
                )
            )
            self.assertFalse(
                window.overlay_window._widget_visibility["drs_preview"]
            )

            window._handle_real_telemetry(
                TelemetryData(
                    **base,
                    drs=DrsData("available", supported=True),
                )
            )
            self.assertTrue(
                window.overlay_window._widget_visibility["drs_preview"]
            )

    def test_paused_or_inactive_packets_do_not_restore_live_overlay(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            manager = LayoutManager(Path(temporary_directory) / "layout.json")
            window = MainWindow(manager, start_udp_listener=False)
            self.addCleanup(window.close)
            window.live_overlay_enabled = True

            base = dict(
                timestamp=0.0,
                throttle=0.0,
                brake=0.0,
                fuel_remaining=0.0,
                fuel_remaining_laps=0.0,
                fuel_per_lap=0.0,
                estimated_laps=0.0,
                current_lap_time=0.0,
                best_lap_time=0.0,
                ideal_lap_time=0.0,
                delta_to_ideal=0.0,
            )
            window._handle_real_telemetry(
                TelemetryData(**base, session_active=True)
            )
            self.assertTrue(window.overlay_window.isVisible())

            window._handle_real_telemetry(
                TelemetryData(
                    **base,
                    session_active=True,
                    game_paused=True,
                )
            )
            self.assertFalse(window.overlay_window.isVisible())
            self.assertEqual(window.telemetry_state, "PAUSED")

            window._handle_real_telemetry(
                TelemetryData(
                    **base,
                    session_active=True,
                    game_paused=True,
                    speed_kph=1,
                )
            )
            self.assertFalse(window.overlay_window.isVisible())

            window._handle_real_telemetry(TelemetryData(**base))
            self.assertFalse(window.overlay_window.isVisible())
            self.assertEqual(window.telemetry_state, "WAITING_FOR_SESSION")

            window._handle_real_telemetry(
                TelemetryData(**base, session_active=True)
            )
            self.assertTrue(window.overlay_window.isVisible())
            self.assertEqual(window.telemetry_state, "LIVE")

    def test_geometry_and_lock_scale_and_persist(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            manager = LayoutManager(Path(temporary_directory) / "layout.json")
            manager.save(
                LayoutFile(
                    screen_width=960,
                    screen_height=540,
                    widgets=[
                        WidgetLayout(
                            widget_id=BrakeThrottleWidget.widget_id,
                            x=100,
                            y=50,
                            width=200,
                            height=100,
                            locked=True,
                        )
                    ],
                )
            )
            window = MainWindow(manager, start_udp_listener=False)
            self.addCleanup(window.close)

            scale_x = window.screen_geometry.width() / 960
            scale_y = window.screen_geometry.height() / 540
            expected = QRect(
                round(100 * scale_x),
                round(50 * scale_y),
                round(200 * scale_x),
                round(100 * scale_y),
            )
            self.assertEqual(
                window.overlay_window.widget_geometry("main_preview"),
                expected,
            )
            self.assertTrue(window.overlay_window.is_widget_locked("main_preview"))

            updated = QRect(200, 160, 440, 260)
            window.overlay_window.set_widget_geometry("main_preview", updated)
            window._save_layout()
            persisted = manager.load()

            self.assertEqual(
                persisted.widgets[0],
                WidgetLayout(
                    widget_id=BrakeThrottleWidget.widget_id,
                    x=updated.x(),
                    y=updated.y(),
                    width=updated.width(),
                    height=updated.height(),
                    locked=True,
                    customization=window.widget_manager.get(
                        "main_preview"
                    ).customization(),
                ),
            )


if __name__ == "__main__":
    unittest.main()
