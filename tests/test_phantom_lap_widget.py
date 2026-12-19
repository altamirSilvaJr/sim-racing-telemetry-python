from __future__ import annotations

from pathlib import Path
import json
from tempfile import TemporaryDirectory
import unittest

from PySide6.QtWidgets import QApplication

from telemetry import TelemetryData, TrackMapData, TrackMapVehicle
from widgets.phantom_lap_widget import PhantomLapWidget


def telemetry(
    *,
    lap: int,
    progress: float,
    valid: bool = True,
    game: str = "lmu",
    track: str = "Sebring International",
) -> TelemetryData:
    return TelemetryData(
        timestamp=progress * 90.0,
        throttle=progress,
        brake=1.0 - progress,
        fuel_remaining=0.0,
        fuel_remaining_laps=0.0,
        fuel_per_lap=0.0,
        estimated_laps=0.0,
        current_lap_time=progress * 90.0,
        best_lap_time=0.0,
        ideal_lap_time=0.0,
        delta_to_ideal=0.0,
        speed_kph=round(120 + progress * 180),
        steering_angle_degrees=(progress - 0.5) * 180.0,
        gear=max(1, min(6, round(1 + progress * 5))),
        track_map=TrackMapData(
            game=game,
            track_name=track,
            session_id=3,
            lap_number=lap,
            lap_valid=valid,
            track_length=5_000.0,
            vehicles=(
                TrackMapVehicle(
                    position=1,
                    driver_name="Player",
                    vehicle_class="GT3",
                    lap_distance=progress * 5_000.0,
                    total_laps=lap,
                    is_player=True,
                ),
            ),
        ),
    )


class PhantomLapWidgetTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_saves_and_loads_valid_lmu_reference_lap(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            widget = PhantomLapWidget(storage_root=root)
            self.addCleanup(widget.close)

            for index in range(35):
                widget.update_data(telemetry(lap=1, progress=index / 35))
            widget.update_data(telemetry(lap=2, progress=0.01))

            reference_file = root / "lmu" / "sebring-international.json"
            self.assertTrue(reference_file.exists())
            self.assertGreaterEqual(len(widget._reference_samples), 30)
            payload = json.loads(reference_file.read_text(encoding="utf-8"))
            self.assertIn("sample_time", payload["samples"][0])

            loaded = PhantomLapWidget(storage_root=root)
            self.addCleanup(loaded.close)
            loaded.update_data(telemetry(lap=3, progress=0.02))

            self.assertGreaterEqual(len(loaded._reference_samples), 30)

    def test_renders_before_any_samples_are_recorded(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            widget = PhantomLapWidget(storage_root=Path(temporary_directory))
            self.addCleanup(widget.close)
            widget.resize(640, 260)
            widget.show()
            self.app.processEvents()

            image = widget.grab()

            self.assertFalse(image.isNull())

    def test_accumulates_current_samples_from_lmu_progress(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            widget = PhantomLapWidget(storage_root=Path(temporary_directory))
            self.addCleanup(widget.close)

            widget.update_data(telemetry(lap=1, progress=0.10))
            widget.update_data(telemetry(lap=1, progress=0.20))
            widget.update_data(telemetry(lap=1, progress=0.35))

            self.assertEqual(
                [round(sample.progress, 2) for sample in widget._current_samples],
                [0.10, 0.20, 0.35],
            )

    def test_ignores_transient_neutral_above_first_gear(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            widget = PhantomLapWidget(storage_root=Path(temporary_directory))
            self.addCleanup(widget.close)

            first = telemetry(lap=1, progress=0.10)
            first.gear = 4
            neutral = telemetry(lap=1, progress=0.20)
            neutral.gear = 0
            widget.update_data(first)
            widget.update_data(neutral)

            self.assertEqual(widget._current_samples[-1].gear, 4)

    def test_does_not_save_invalid_lap_or_preview_data(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            invalid = PhantomLapWidget(storage_root=root)
            self.addCleanup(invalid.close)
            for index in range(35):
                invalid.update_data(
                    telemetry(lap=1, progress=index / 35, valid=index < 10)
                )
            invalid.update_data(telemetry(lap=2, progress=0.01))

            preview = PhantomLapWidget(storage_root=root)
            self.addCleanup(preview.close)
            for index in range(35):
                preview.update_data(
                    telemetry(lap=1, progress=index / 35, game="preview")
                )
            preview.update_data(telemetry(lap=2, progress=0.01, game="preview"))

            self.assertFalse((root / "lmu").exists())


if __name__ == "__main__":
    unittest.main()
