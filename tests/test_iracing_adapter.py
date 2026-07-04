from __future__ import annotations

import threading
import unittest

from telemetry.adapters.iracing import (
    IRacingSnapshot,
    IRacingTelemetryAdapter,
    IRacingTelemetrySource,
)


class FakeIRSDK:
    instances: list["FakeIRSDK"] = []

    def __init__(self) -> None:
        self.is_initialized = False
        self.is_connected = True
        self.frozen = False
        self.shutdown_called = False
        self.values = {
            "Throttle": 0.72,
            "Brake": 0.18,
            "IsOnTrack": True,
        }
        self.instances.append(self)

    def startup(self) -> bool:
        self.is_initialized = True
        return True

    def shutdown(self) -> None:
        self.is_initialized = False
        self.shutdown_called = True

    def freeze_var_buffer_latest(self) -> None:
        self.frozen = True

    def unfreeze_var_buffer_latest(self) -> None:
        self.frozen = False

    def __getitem__(self, key: str):
        if not self.frozen:
            raise AssertionError("iRacing variables must use a frozen buffer")
        return self.values.get(key)


class IRacingAdapterTest(unittest.TestCase):
    def setUp(self) -> None:
        FakeIRSDK.instances.clear()

    def test_adapter_normalizes_pedals_and_track_state(self) -> None:
        telemetry = IRacingTelemetryAdapter().convert(
            IRacingSnapshot(
                throttle=1.4,
                brake=-0.2,
                session_active=True,
            )
        )

        self.assertEqual(telemetry.throttle, 1.0)
        self.assertEqual(telemetry.brake, 0.0)
        self.assertTrue(telemetry.session_active)

    def test_source_reads_frozen_sdk_buffer(self) -> None:
        sdk = FakeIRSDK()
        source = IRacingTelemetrySource(lambda telemetry: None)
        source._sdk = sdk

        snapshot = source._read_snapshot()

        self.assertEqual(snapshot.throttle, 0.72)
        self.assertEqual(snapshot.brake, 0.18)
        self.assertTrue(snapshot.session_active)
        self.assertFalse(sdk.frozen)

    def test_source_publishes_normalized_snapshots(self) -> None:
        received = []
        published = threading.Event()

        def callback(telemetry) -> None:
            received.append(telemetry)
            published.set()

        source = IRacingTelemetrySource(
            callback,
            sdk_factory=FakeIRSDK,
            poll_interval=0.01,
            reconnect_interval=0.01,
        )
        source.start()
        self.assertTrue(published.wait(1.0))
        source.stop()

        self.assertEqual(received[0].throttle, 0.72)
        self.assertEqual(received[0].brake, 0.18)
        self.assertTrue(received[0].session_active)
        self.assertFalse(source.is_running)
        self.assertTrue(FakeIRSDK.instances[0].shutdown_called)

    def test_source_builds_player_class_standings(self) -> None:
        sdk = FakeIRSDK()
        sdk.values.update(
            {
                "PlayerCarIdx": 1,
                "SessionNum": 0,
                "SessionTime": 320.0,
                "SessionTimeRemain": 880.0,
                "SessionTimeTotal": 1200.0,
                "SessionLapsTotal": 20,
                "Lap": 5,
                "LapCurrentLapTime": 42.5,
                "LapBestLapTime": 89.5,
                "LapLastLapTime": 90.0,
                "LapDeltaToSessionBestLap": -0.25,
                "LapDistPct": 0.45,
                "Gear": 4,
                "SteeringWheelAngle": 1.2,
                "SteeringWheelAngleMax": 2.4,
                "Speed": 50.0,
                "FuelLevel": 42.0,
                "FuelLevelPct": 0.60,
                "SplitTimeInfo": {
                    "Sectors": [
                        {"SectorNum": 0, "SectorStartPct": 0.0},
                        {"SectorNum": 1, "SectorStartPct": 0.30},
                        {"SectorNum": 2, "SectorStartPct": 0.70},
                    ]
                },
                "WeekendInfo": {"SubSessionID": 456},
                "SessionInfo": {
                    "Sessions": [
                        {
                            "SessionNum": 0,
                            "SessionType": "Race",
                            "SessionLaps": "20",
                            "ResultsPositions": [],
                        }
                    ]
                },
                "DriverInfo": {
                    "DriverCarIdx": 1,
                    "Drivers": [
                        {
                            "CarIdx": 0,
                            "UserName": "Leader Driver",
                            "TeamName": "Alpha",
                            "CarClassID": 10,
                            "CarClassShortName": "GT3",
                        },
                        {
                            "CarIdx": 1,
                            "UserName": "Player Driver",
                            "TeamName": "Beta",
                            "CarClassID": 10,
                            "CarClassShortName": "GT3",
                        },
                        {
                            "CarIdx": 2,
                            "UserName": "Prototype Driver",
                            "TeamName": "Gamma",
                            "CarClassID": 20,
                            "CarClassShortName": "GTP",
                        },
                    ],
                },
                "CarIdxPosition": [2, 4, 1],
                "CarIdxClassPosition": [1, 2, 1],
                "CarIdxLap": [5, 5, 6],
                "CarIdxLapCompleted": [4, 4, 5],
                "CarIdxLapDistPct": [0.50, 0.45, 0.44],
                "CarIdxEstTime": [45.0, 42.0, 40.0],
                "CarIdxF2Time": [0.0, 2.5, 0.0],
                "CarIdxBestLapTime": [89.5, 90.0, 82.0],
                "CarIdxLastLapTime": [90.0, 91.0, 83.0],
            }
        )
        source = IRacingTelemetrySource(lambda telemetry: None)
        source._sdk = sdk

        snapshot = source._read_snapshot()
        telemetry = IRacingTelemetryAdapter().convert(snapshot)

        standings = telemetry.standings
        self.assertEqual(standings.session_name, "RACE")
        self.assertEqual(standings.category, "GT3")
        self.assertEqual(standings.car_count, 2)
        self.assertEqual(standings.current_lap, 5)
        self.assertEqual(standings.total_laps, 20)
        self.assertEqual(
            [entry.driver_name for entry in standings.entries],
            ["Leader Driver", "Player Driver"],
        )
        self.assertAlmostEqual(standings.entries[1].gap_to_ahead, 2.5)
        self.assertTrue(standings.entries[1].is_player)
        self.assertEqual(telemetry.current_lap_time, 42.5)
        self.assertEqual(telemetry.best_lap_time, 89.5)
        self.assertEqual(telemetry.previous_lap_time, 90.0)
        self.assertEqual(telemetry.gear, 4)
        self.assertEqual(telemetry.steering, 0.5)
        self.assertAlmostEqual(telemetry.steering_angle_degrees, 68.7549, places=4)
        self.assertEqual(telemetry.speed_kph, 180)
        self.assertEqual(telemetry.fuel_remaining, 42.0)
        self.assertEqual(telemetry.fuel_capacity, 70.0)
        self.assertEqual(telemetry.fuel_unit, "L")
        self.assertEqual(snapshot.sector_boundaries, (0.30, 0.70))
        self.assertEqual(len(snapshot.relative_drivers), 3)
        relatives = telemetry.relatives.entries
        self.assertEqual(
            [entry.driver_name for entry in relatives],
            ["Prototype Driver", "Player Driver", "Leader Driver"],
        )
        self.assertEqual(relatives[1].time_to_player, 0.0)
        self.assertAlmostEqual(relatives[2].time_to_player, 4.5)

    def test_session_transition_accepts_null_yaml_collections(self) -> None:
        sdk = FakeIRSDK()
        sdk.values.update(
            {
                "SessionNum": 1,
                "SessionInfo": {"Sessions": None},
                "DriverInfo": {"DriverCarIdx": 0, "Drivers": None},
                "WeekendInfo": None,
            }
        )
        source = IRacingTelemetrySource(lambda telemetry: None)
        source._sdk = sdk

        snapshot = source._read_snapshot()

        self.assertEqual(snapshot.drivers, ())
        self.assertEqual(snapshot.session_identity, (0, 1))
        self.assertFalse(sdk.frozen)

    def test_source_reconnects_after_transient_session_read_failure(self) -> None:
        class FlakyIRSDK(FakeIRSDK):
            failures_remaining = 1

            def __getitem__(self, key: str):
                if key == "SessionInfo" and self.failures_remaining:
                    type(self).failures_remaining -= 1
                    raise RuntimeError("session data changed while loading")
                return super().__getitem__(key)

        published = threading.Event()
        source = IRacingTelemetrySource(
            lambda telemetry: published.set(),
            sdk_factory=FlakyIRSDK,
            poll_interval=0.01,
            reconnect_interval=0.01,
        )

        source.start()
        self.assertTrue(published.wait(1.0))
        self.assertTrue(source.is_running)
        source.stop()

        self.assertGreaterEqual(len(FakeIRSDK.instances), 2)
        self.assertIsNone(source.last_error)

    def test_lap_deltas_wait_for_matching_completed_laps(self) -> None:
        from telemetry.adapters.iracing import IRacingStandingDriverSnapshot

        adapter = IRacingTelemetryAdapter()

        def snapshot(leader_laps, leader_time, player_laps, player_time):
            return IRacingSnapshot(
                throttle=0.0,
                brake=0.0,
                session_active=True,
                session_identity=(99, 0),
                drivers=(
                    IRacingStandingDriverSnapshot(
                        0, "Leader", "A", 1, "GT3", 1, 1, 5,
                        leader_laps, 0.0, 89.0, leader_time,
                    ),
                    IRacingStandingDriverSnapshot(
                        1, "Player", "B", 1, "GT3", 2, 2, 5,
                        player_laps, 1.0, 90.0, player_time, True,
                    ),
                ),
            )

        first = adapter.convert(snapshot(4, 90.0, 4, 91.0))
        waiting = adapter.convert(snapshot(4, 90.0, 5, 89.0))
        completed = adapter.convert(snapshot(5, 90.0, 5, 89.0))

        self.assertEqual(first.standings.entries[0].lap_deltas_to_player[0], -1.0)
        self.assertIsNone(waiting.standings.entries[0].lap_deltas_to_player[0])
        self.assertEqual(completed.standings.entries[0].lap_deltas_to_player[0], 1.0)

    def test_fuel_consumption_is_learned_when_lap_advances(self) -> None:
        adapter = IRacingTelemetryAdapter()

        first = adapter.convert(
            IRacingSnapshot(
                throttle=0.0,
                brake=0.0,
                session_active=True,
                session_identity=(77, 0),
                current_lap=4,
                fuel_litres=40.0,
                fuel_capacity_litres=70.0,
            )
        )
        second = adapter.convert(
            IRacingSnapshot(
                throttle=0.0,
                brake=0.0,
                session_active=True,
                session_identity=(77, 0),
                current_lap=5,
                fuel_litres=37.6,
                fuel_capacity_litres=70.0,
            )
        )
        third = adapter.convert(
            IRacingSnapshot(
                throttle=0.0,
                brake=0.0,
                session_active=True,
                session_identity=(77, 0),
                current_lap=6,
                fuel_litres=35.0,
                fuel_capacity_litres=70.0,
            )
        )

        self.assertEqual(first.fuel_per_lap, 0.0)
        self.assertAlmostEqual(second.fuel_per_lap, 2.4)
        self.assertAlmostEqual(third.fuel_per_lap, 2.5)
        self.assertAlmostEqual(third.estimated_laps, 14.0)

    def test_relatives_wrap_around_start_finish_line(self) -> None:
        from telemetry.adapters.iracing import IRacingStandingDriverSnapshot

        telemetry = IRacingTelemetryAdapter().convert(
            IRacingSnapshot(
                throttle=0.0,
                brake=0.0,
                session_active=True,
                best_lap_time=100.0,
                relative_drivers=(
                    IRacingStandingDriverSnapshot(
                        car_idx=0,
                        driver_name="Just Ahead",
                        team_name="A",
                        car_class_id=1,
                        category="GT3",
                        position=1,
                        class_position=1,
                        current_lap=5,
                        completed_laps=5,
                        gap_to_leader=0.0,
                        best_lap_time=99.0,
                        last_lap_time=100.0,
                        lap_distance_percent=0.02,
                        estimated_lap_time=2.0,
                    ),
                    IRacingStandingDriverSnapshot(
                        car_idx=1,
                        driver_name="Player",
                        team_name="B",
                        car_class_id=1,
                        category="GT3",
                        position=2,
                        class_position=2,
                        current_lap=4,
                        completed_laps=4,
                        gap_to_leader=0.0,
                        best_lap_time=100.0,
                        last_lap_time=101.0,
                        is_player=True,
                        lap_distance_percent=0.98,
                        estimated_lap_time=98.0,
                    ),
                    IRacingStandingDriverSnapshot(
                        car_idx=2,
                        driver_name="Just Behind",
                        team_name="C",
                        car_class_id=1,
                        category="GT3",
                        position=3,
                        class_position=3,
                        current_lap=4,
                        completed_laps=4,
                        gap_to_leader=0.0,
                        best_lap_time=101.0,
                        last_lap_time=102.0,
                        lap_distance_percent=0.96,
                        estimated_lap_time=96.0,
                    ),
                ),
            )
        )

        by_name = {entry.driver_name: entry for entry in telemetry.relatives.entries}
        self.assertAlmostEqual(by_name["Just Ahead"].time_to_player, 4.0)
        self.assertAlmostEqual(by_name["Just Behind"].time_to_player, -2.0)
        self.assertGreater(by_name["Just Ahead"].distance_to_player, 0)
        self.assertLess(by_name["Just Behind"].distance_to_player, 0)

    def test_practice_relatives_fall_back_to_projected_lap_time(self) -> None:
        from telemetry.adapters.iracing import IRacingStandingDriverSnapshot

        telemetry = IRacingTelemetryAdapter().convert(
            IRacingSnapshot(
                throttle=0.0,
                brake=0.0,
                session_active=True,
                session_name="PRACTICE",
                current_lap_time=45.0,
                relative_drivers=(
                    IRacingStandingDriverSnapshot(
                        car_idx=0,
                        driver_name="Ahead",
                        team_name="A",
                        car_class_id=1,
                        category="GT3",
                        position=1,
                        class_position=1,
                        current_lap=1,
                        completed_laps=0,
                        gap_to_leader=125.175,
                        best_lap_time=0.0,
                        last_lap_time=0.0,
                        lap_distance_percent=0.55,
                        estimated_lap_time=0.0,
                    ),
                    IRacingStandingDriverSnapshot(
                        car_idx=1,
                        driver_name="Player",
                        team_name="B",
                        car_class_id=1,
                        category="GT3",
                        position=2,
                        class_position=2,
                        current_lap=1,
                        completed_laps=0,
                        gap_to_leader=0.0,
                        best_lap_time=0.0,
                        last_lap_time=0.0,
                        is_player=True,
                        lap_distance_percent=0.50,
                        estimated_lap_time=0.0,
                    ),
                ),
            )
        )

        ahead = next(
            entry
            for entry in telemetry.relatives.entries
            if entry.driver_name == "Ahead"
        )
        self.assertAlmostEqual(ahead.time_to_player, 4.5)

    def test_practice_relatives_use_f2_time_when_lap_distance_is_unavailable(self) -> None:
        from telemetry.adapters.iracing import IRacingStandingDriverSnapshot

        telemetry = IRacingTelemetryAdapter().convert(
            IRacingSnapshot(
                throttle=0.0,
                brake=0.0,
                session_active=True,
                session_name="PRACTICE",
                relative_drivers=(
                    IRacingStandingDriverSnapshot(
                        car_idx=0,
                        driver_name="Ahead",
                        team_name="A",
                        car_class_id=1,
                        category="GT3",
                        position=1,
                        class_position=1,
                        current_lap=1,
                        completed_laps=0,
                        gap_to_leader=1.75,
                        best_lap_time=0.0,
                        last_lap_time=0.0,
                        lap_distance_percent=0.0,
                        estimated_lap_time=0.0,
                    ),
                    IRacingStandingDriverSnapshot(
                        car_idx=1,
                        driver_name="Player",
                        team_name="B",
                        car_class_id=1,
                        category="GT3",
                        position=2,
                        class_position=2,
                        current_lap=1,
                        completed_laps=0,
                        gap_to_leader=0.0,
                        best_lap_time=0.0,
                        last_lap_time=0.0,
                        is_player=True,
                        lap_distance_percent=0.0,
                        estimated_lap_time=0.0,
                    ),
                    IRacingStandingDriverSnapshot(
                        car_idx=2,
                        driver_name="Behind",
                        team_name="C",
                        car_class_id=1,
                        category="GT3",
                        position=3,
                        class_position=3,
                        current_lap=1,
                        completed_laps=0,
                        gap_to_leader=-2.2,
                        best_lap_time=0.0,
                        last_lap_time=0.0,
                        lap_distance_percent=0.0,
                        estimated_lap_time=0.0,
                    ),
                ),
            )
        )

        by_name = {entry.driver_name: entry for entry in telemetry.relatives.entries}
        self.assertAlmostEqual(by_name["Ahead"].time_to_player, 1.75)
        self.assertAlmostEqual(by_name["Behind"].time_to_player, -2.2)

    def test_timing_tracks_sectors_and_holds_completed_lap(self) -> None:
        adapter = IRacingTelemetryAdapter()

        def timing_snapshot(
            lap,
            lap_time,
            distance,
            last=0.0,
            best=94.0,
            delta=0.25,
        ):
            return IRacingSnapshot(
                throttle=0.0,
                brake=0.0,
                session_active=True,
                session_identity=(101, 0),
                current_lap=lap,
                current_lap_time=lap_time,
                last_lap_time=last,
                best_lap_time=best,
                live_delta_to_session_best=delta,
                lap_distance_percent=distance,
                sector_boundaries=(0.3, 0.7),
            )

        sector_one_live = adapter.convert(timing_snapshot(5, 5.0, 0.1))
        sector_one_done = adapter.convert(timing_snapshot(5, 31.0, 0.31))
        sector_two_done = adapter.convert(timing_snapshot(5, 62.0, 0.71))
        held = adapter.convert(timing_snapshot(6, 1.0, 0.01, 95.0))
        released = adapter.convert(timing_snapshot(6, 11.0, 0.1, 95.0))

        self.assertEqual(sector_one_live.current_sector_times, (5.0, 0.0, 0.0))
        self.assertEqual(sector_one_done.current_sector_times, (31.0, 0.0, 0.0))
        self.assertEqual(sector_one_done.completed_sectors, (True, False, False))
        self.assertEqual(sector_two_done.current_sector_times, (31.0, 31.0, 0.0))
        self.assertEqual(sector_two_done.completed_sectors, (True, True, False))
        self.assertEqual(held.current_sector_times, (31.0, 31.0, 33.0))
        self.assertEqual(held.completed_sectors, (True, True, True))
        self.assertEqual(held.previous_lap_delta_to_best, 0.25)
        self.assertEqual(released.current_sector_times, (11.0, 0.0, 0.0))
        self.assertEqual(released.completed_sectors, (False, False, False))

    def test_timing_started_mid_lap_waits_for_next_lap(self) -> None:
        adapter = IRacingTelemetryAdapter()
        mid_lap = adapter.convert(
            IRacingSnapshot(
                throttle=0.0,
                brake=0.0,
                session_active=True,
                session_identity=(102, 0),
                current_lap=3,
                current_lap_time=48.0,
                lap_distance_percent=0.5,
                sector_boundaries=(0.3, 0.7),
            )
        )
        next_lap = adapter.convert(
            IRacingSnapshot(
                throttle=0.0,
                brake=0.0,
                session_active=True,
                session_identity=(102, 0),
                current_lap=4,
                current_lap_time=2.0,
                lap_distance_percent=0.02,
                sector_boundaries=(0.3, 0.7),
            )
        )

        self.assertEqual(mid_lap.current_sector_times, (0.0, 0.0, 0.0))
        self.assertEqual(next_lap.current_sector_times, (2.0, 0.0, 0.0))


if __name__ == "__main__":
    unittest.main()
