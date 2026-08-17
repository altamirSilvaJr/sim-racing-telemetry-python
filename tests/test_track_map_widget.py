from __future__ import annotations

import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PySide6.QtCore import QRectF
from PySide6.QtWidgets import QApplication

from telemetry import TelemetryData, TrackMapData, TrackMapVehicle
from widgets.track_map_widget import MIN_TRACK_POINTS, TrackMapWidget


def telemetry_with_map(
    track_map: TrackMapData,
    *,
    previous_lap_time: float = 0.0,
) -> TelemetryData:
    return TelemetryData(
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
        previous_lap_time=previous_lap_time,
        track_map=track_map,
    )


def map_snapshot(
    *,
    lap: int = 1,
    session_id: int = 7,
    track_name: str = "Fuji",
    lap_valid: bool = True,
    progress: float = 0.0,
    player_class: str = "GT3",
    rival_class: str = "GT3",
    rival_lap_delta: int = 0,
    game: str = "lmu",
) -> TrackMapData:
    angle = math.tau * progress
    player = TrackMapVehicle(
        position=1,
        driver_name="Player",
        vehicle_class=player_class,
        lap_distance=progress * 5_000.0,
        total_laps=lap,
        world_x=math.cos(angle) * 500.0,
        world_y=math.sin(angle) * 300.0,
        is_player=True,
    )
    rival = TrackMapVehicle(
        position=2,
        driver_name="Rival",
        vehicle_class=rival_class,
        lap_distance=((progress + 0.2) % 1.0) * 5_000.0,
        total_laps=lap + rival_lap_delta,
        world_x=math.cos(angle + 0.5) * 500.0,
        world_y=math.sin(angle + 0.5) * 300.0,
    )
    return TrackMapData(
        game=game,
        track_name=track_name,
        session_id=session_id,
        lap_number=lap,
        lap_valid=lap_valid,
        track_length=5_000.0,
        vehicles=(player, rival),
    )


class TrackMapWidgetTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_records_player_path_and_promotes_it_on_lap_change(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            widget = TrackMapWidget(storage_root=Path(temporary_directory))
            self.addCleanup(widget.close)

            for index in range(MIN_TRACK_POINTS):
                widget.update_data(
                    telemetry_with_map(
                        map_snapshot(progress=index / MIN_TRACK_POINTS)
                    )
                )

            self.assertGreaterEqual(len(widget._recording_points), MIN_TRACK_POINTS)
            self.assertFalse(widget._track_points)

            widget.update_data(telemetry_with_map(map_snapshot(lap=2, progress=0.0)))

            self.assertGreaterEqual(len(widget._track_points), MIN_TRACK_POINTS)
            self.assertEqual(widget._recording_lap, 2)
            widget.resize(300, 300)
            widget.show()
            self.app.processEvents()
            self.assertFalse(widget.grab().isNull())

    def test_session_change_resets_recorded_track(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            widget = TrackMapWidget(storage_root=Path(temporary_directory))
            self.addCleanup(widget.close)

            for index in range(MIN_TRACK_POINTS):
                widget.update_data(
                    telemetry_with_map(
                        map_snapshot(progress=index / MIN_TRACK_POINTS)
                    )
                )

            widget.update_data(telemetry_with_map(map_snapshot(lap=2, progress=0.0)))
            self.assertTrue(widget._track_points)

            widget.update_data(
                telemetry_with_map(
                    map_snapshot(
                        session_id=8,
                        track_name="Fuji School",
                        progress=0.0,
                    )
                )
            )

            self.assertFalse(widget._track_points)
            self.assertEqual(widget._session_key, ("lmu", "Fuji School", 8))

    def test_invalid_lap_does_not_promote_or_save_track(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            storage_root = Path(temporary_directory)
            widget = TrackMapWidget(storage_root=storage_root)
            self.addCleanup(widget.close)

            for index in range(MIN_TRACK_POINTS):
                widget.update_data(
                    telemetry_with_map(
                        map_snapshot(
                            track_name="Invalid Lap Track",
                            lap_valid=index < 4,
                            progress=index / MIN_TRACK_POINTS,
                        )
                    )
                )

            widget.update_data(
                telemetry_with_map(
                    map_snapshot(
                        lap=2,
                        track_name="Invalid Lap Track",
                        progress=0.0,
                    )
                )
            )

            self.assertFalse(widget._track_points)
            self.assertFalse(widget._track_file("Invalid Lap Track").exists())

    def test_saves_and_loads_recorded_track_by_track_name(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            storage_root = Path(temporary_directory)
            writer = TrackMapWidget(storage_root=storage_root)
            self.addCleanup(writer.close)

            for index in range(MIN_TRACK_POINTS):
                writer.update_data(
                    telemetry_with_map(
                        map_snapshot(
                            track_name="Sebring International Raceway",
                            progress=index / MIN_TRACK_POINTS,
                        )
                    )
                )
            writer.update_data(
                telemetry_with_map(
                    map_snapshot(
                        lap=2,
                        track_name="Sebring International Raceway",
                        progress=0.0,
                    )
                )
            )

            saved_path = writer._track_file("Sebring International Raceway")
            self.assertTrue(saved_path.exists())

            reader = TrackMapWidget(storage_root=storage_root)
            self.addCleanup(reader.close)
            reader.update_data(
                telemetry_with_map(
                    map_snapshot(
                        track_name="Sebring International Raceway",
                        session_id=99,
                        progress=0.0,
                    )
                )
            )

            self.assertGreaterEqual(len(reader._track_points), MIN_TRACK_POINTS)

            variant = TrackMapWidget(storage_root=storage_root)
            self.addCleanup(variant.close)
            variant.update_data(
                telemetry_with_map(
                    map_snapshot(
                        track_name="Sebring School",
                        session_id=99,
                        progress=0.0,
                    )
                )
            )

            self.assertNotEqual(
                writer._track_file("Sebring International Raceway"),
                variant._track_file("Sebring School"),
            )
            self.assertFalse(variant._track_points)

    def test_can_freeze_loaded_map_after_first_valid_lap(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            storage_root = Path(temporary_directory)
            widget = TrackMapWidget(storage_root=storage_root)
            self.addCleanup(widget.close)
            widget.apply_customization({"keep_updating_map": False})

            for index in range(MIN_TRACK_POINTS):
                widget.update_data(
                    telemetry_with_map(
                        map_snapshot(
                            track_name="Frozen Track",
                            progress=index / MIN_TRACK_POINTS,
                        )
                    )
                )
            widget.update_data(
                telemetry_with_map(
                    map_snapshot(lap=2, track_name="Frozen Track", progress=0.0)
                )
            )
            first_points = widget._track_points

            for index in range(MIN_TRACK_POINTS):
                widget.update_data(
                    telemetry_with_map(
                        map_snapshot(
                            lap=2,
                            track_name="Frozen Track",
                            progress=index / MIN_TRACK_POINTS,
                        )
                    )
                )
            widget.update_data(
                telemetry_with_map(
                    map_snapshot(lap=3, track_name="Frozen Track", progress=0.0)
                )
            )

            self.assertEqual(widget._track_points, first_points)

    def test_partial_out_lap_does_not_overwrite_saved_track(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            storage_root = Path(temporary_directory)
            writer = TrackMapWidget(storage_root=storage_root)
            self.addCleanup(writer.close)

            point_count = MIN_TRACK_POINTS * 3
            for index in range(point_count):
                writer.update_data(
                    telemetry_with_map(
                        map_snapshot(
                            track_name="Saved Track",
                            progress=index / point_count,
                        )
                    )
                )
            writer.update_data(
                telemetry_with_map(
                    map_snapshot(lap=2, track_name="Saved Track", progress=0.0)
                )
            )
            saved_path = writer._track_file("Saved Track")
            with saved_path.open("r", encoding="utf-8") as file:
                original_payload = json.load(file)

            reader = TrackMapWidget(storage_root=storage_root)
            self.addCleanup(reader.close)
            for index in range(point_count):
                reader.update_data(
                    telemetry_with_map(
                        map_snapshot(
                            track_name="Saved Track",
                            session_id=99,
                            progress=0.42 + index * 0.003,
                        )
                    )
                )
            reader.update_data(
                telemetry_with_map(
                    map_snapshot(
                        lap=2,
                        track_name="Saved Track",
                        session_id=99,
                        progress=0.0,
                    )
                )
            )

            with saved_path.open("r", encoding="utf-8") as file:
                current_payload = json.load(file)

            self.assertEqual(current_payload, original_payload)

    def test_can_update_saved_map_only_after_faster_valid_lap(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            storage_root = Path(temporary_directory)
            widget = TrackMapWidget(storage_root=storage_root)
            self.addCleanup(widget.close)
            widget.apply_customization(
                {
                    "keep_updating_map": True,
                    "update_map_only_with_faster_lap": True,
                }
            )
            track_name = "Faster Map Track"
            point_count = MIN_TRACK_POINTS * 3

            for index in range(point_count):
                widget.update_data(
                    telemetry_with_map(
                        map_snapshot(
                            track_name=track_name,
                            progress=index / point_count,
                        )
                    )
                )
            widget.update_data(
                telemetry_with_map(
                    map_snapshot(lap=2, track_name=track_name, progress=0.0),
                    previous_lap_time=90.0,
                )
            )
            saved_path = widget._track_file(track_name)
            with saved_path.open("r", encoding="utf-8") as file:
                first_payload = json.load(file)

            for index in range(point_count):
                widget.update_data(
                    telemetry_with_map(
                        map_snapshot(
                            lap=2,
                            track_name=track_name,
                            progress=index / point_count,
                        )
                    )
                )
            widget.update_data(
                telemetry_with_map(
                    map_snapshot(lap=3, track_name=track_name, progress=0.0),
                    previous_lap_time=91.0,
                )
            )
            with saved_path.open("r", encoding="utf-8") as file:
                slower_payload = json.load(file)
            self.assertEqual(slower_payload, first_payload)

            for index in range(point_count):
                widget.update_data(
                    telemetry_with_map(
                        map_snapshot(
                            lap=3,
                            track_name=track_name,
                            progress=(index / point_count + 0.02) % 1.0,
                        )
                    )
                )
            widget.update_data(
                telemetry_with_map(
                    map_snapshot(lap=4, track_name=track_name, progress=0.0),
                    previous_lap_time=89.0,
                )
            )
            with saved_path.open("r", encoding="utf-8") as file:
                faster_payload = json.load(file)

            self.assertEqual(faster_payload["lap_time"], 89.0)
            self.assertNotEqual(faster_payload["points"], first_payload["points"])

    def test_f1_launched_lap_waits_for_start_line_before_recording(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            storage_root = Path(temporary_directory)
            widget = TrackMapWidget(storage_root=storage_root)
            self.addCleanup(widget.close)

            for progress in (0.45, 0.60, 0.78, 0.91):
                widget.update_data(
                    telemetry_with_map(
                        map_snapshot(
                            game="f1_25",
                            track_name="Monza",
                            lap=1,
                            progress=progress,
                        )
                    )
                )

            self.assertFalse(widget._recording_points)

            start_progress = 0.02
            widget.update_data(
                telemetry_with_map(
                    map_snapshot(
                        game="f1_25",
                        track_name="Monza",
                        lap=2,
                        progress=start_progress,
                    )
                )
            )

            self.assertEqual(len(widget._recording_points), 1)
            expected_start_point = (
                math.cos(math.tau * start_progress) * 500.0,
                math.sin(math.tau * start_progress) * 300.0,
            )
            self.assertEqual(
                widget._recording_points[0],
                expected_start_point,
            )

            for progress in (
                0.10,
                0.18,
                0.26,
                0.34,
                0.42,
                0.50,
                0.58,
                0.66,
                0.74,
                0.82,
                0.90,
                0.98,
            ):
                widget.update_data(
                    telemetry_with_map(
                        map_snapshot(
                            game="f1_25",
                            track_name="Monza",
                            lap=2,
                            progress=progress,
                        )
                    )
                )
            widget.update_data(
                telemetry_with_map(
                    map_snapshot(
                        game="f1_25",
                        track_name="Monza",
                        lap=3,
                        progress=0.01,
                    )
                )
            )

            self.assertGreaterEqual(len(widget._track_points), MIN_TRACK_POINTS)
            self.assertEqual(widget._track_points[0], expected_start_point)

    def test_iracing_player_uses_saved_track_projection_after_map_is_recorded(self) -> None:
        widget = TrackMapWidget()
        self.addCleanup(widget.close)
        widget._track_points = tuple(
            (
                math.cos(math.tau * index / MIN_TRACK_POINTS) * 500.0,
                math.sin(math.tau * index / MIN_TRACK_POINTS) * 300.0,
            )
            for index in range(MIN_TRACK_POINTS)
        )
        widget.track_map = map_snapshot(
            game="iracing",
            progress=0.5,
        )
        player = widget.track_map.vehicles[0]

        self.assertTrue(player.has_world_position)
        self.assertTrue(widget._should_project_vehicle_on_recorded_map(player))

    def test_f1_track_transform_uses_game_screen_y_direction(self) -> None:
        lmu = TrackMapWidget()
        f1 = TrackMapWidget()
        self.addCleanup(lmu.close)
        self.addCleanup(f1.close)
        points = ((0.0, 0.0), (100.0, 0.0), (100.0, 100.0), (0.0, 100.0))
        content = QRectF(0.0, 0.0, 200.0, 200.0)
        lmu._track_points = points
        f1._track_points = points
        lmu.track_map = map_snapshot(game="lmu")
        f1.track_map = map_snapshot(game="f1_25")

        lmu_transform = lmu._track_transform(content)
        f1_transform = f1._track_transform(content)

        self.assertIsNotNone(lmu_transform)
        self.assertIsNotNone(f1_transform)
        self.assertLess(
            lmu_transform((0.0, 100.0)).y(),
            lmu_transform((0.0, 0.0)).y(),
        )
        self.assertGreater(
            f1_transform((0.0, 100.0)).y(),
            f1_transform((0.0, 0.0)).y(),
        )

    def test_f1_vehicle_projection_uses_reversed_track_progress(self) -> None:
        lmu = TrackMapWidget()
        f1 = TrackMapWidget()
        self.addCleanup(lmu.close)
        self.addCleanup(f1.close)
        lmu.track_map = map_snapshot(game="lmu")
        f1.track_map = map_snapshot(game="f1_25")
        vehicle = TrackMapVehicle(
            position=1,
            driver_name="Player",
            vehicle_class="F1",
            lap_distance=250.0,
            total_laps=1,
            is_player=True,
        )

        self.assertAlmostEqual(lmu._vehicle_track_progress(vehicle, 1000.0), 0.25)
        self.assertAlmostEqual(f1._vehicle_track_progress(vehicle, 1000.0), 0.75)

    def test_vehicle_fill_color_uses_class_and_player_override(self) -> None:
        widget = TrackMapWidget()
        self.addCleanup(widget.close)
        widget.update_data(
            telemetry_with_map(
                map_snapshot(
                    player_class="LMP2",
                    rival_class="GT3",
                )
            )
        )

        player, rival = widget.track_map.vehicles

        self.assertEqual(
            widget._vehicle_fill_color(player).name(),
            widget.customization()["player_color"],
        )
        self.assertEqual(
            widget._vehicle_fill_color(rival).name(),
            widget._class_color("GT3"),
        )

    def test_vehicle_border_color_marks_lap_difference(self) -> None:
        widget = TrackMapWidget()
        self.addCleanup(widget.close)

        widget.update_data(
            telemetry_with_map(map_snapshot(rival_lap_delta=1))
        )
        rival = widget.track_map.vehicles[1]
        self.assertEqual(
            widget._vehicle_border_color(rival).name(),
            widget.customization()["lap_ahead_color"],
        )

        widget.update_data(
            telemetry_with_map(map_snapshot(rival_lap_delta=-1))
        )
        rival = widget.track_map.vehicles[1]
        self.assertEqual(
            widget._vehicle_border_color(rival).name(),
            widget.customization()["lap_behind_color"],
        )

    def test_marker_size_and_title_reserve_space_for_map(self) -> None:
        widget = TrackMapWidget()
        self.addCleanup(widget.close)
        widget.resize(300, 300)
        widget.apply_customization({"marker_size": 22})
        widget.update_data(telemetry_with_map(map_snapshot(track_name="Sebring")))

        content = widget._content_rect()
        map_rect = widget._map_rect(content)

        self.assertEqual(widget._marker_size(widget.track_map.vehicles[1]), 22)
        self.assertGreater(map_rect.top(), content.top())
        self.assertLess(map_rect.height(), content.height())

        widget.apply_customization({"show_track_name": False})
        self.assertEqual(widget._map_rect(content), content)


if __name__ == "__main__":
    unittest.main()
