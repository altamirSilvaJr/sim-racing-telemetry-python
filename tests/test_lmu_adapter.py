from __future__ import annotations

import ctypes
import threading
import time
import unittest

from telemetry.adapters.lmu import (
    LmuScoringEntrySnapshot,
    LmuSharedMemoryReader,
    LmuSharedMemorySnapshot,
    LmuTelemetryAdapter,
    LmuTelemetrySource,
)
from telemetry.adapters.lmu.structures import (
    SharedMemoryGeneric,
    SharedMemoryLayout,
    SharedMemoryObjectOut,
    TelemInfoV01,
    TelemWheelV01,
    VehicleScoringInfoV01,
)


def snapshot(**overrides) -> LmuSharedMemorySnapshot:
    values = {
        "throttle": 0.72,
        "brake": 0.18,
        "steering": 0.65,
        "fuel_litres": 70.0,
        "fuel_capacity_litres": 120.0,
        "lap_number": 3,
        "speed_metres_per_second": 50.0,
        "gear": 4,
        "engine_rpm": 6800.0,
        "engine_max_rpm": 8000.0,
        "player_name": "Test Driver",
        "elapsed_time": 530.0,
        "lap_start_time": 500.0,
        "current_sector": 1,
        "delta_to_best": -0.125,
        "last_lap_time": 84.0,
        "best_lap_time": 83.5,
        "last_sector_one": 25.0,
        "last_sector_two_cumulative": 53.0,
        "current_sector_one": 25.2,
        "current_sector_two_cumulative": 0.0,
        "best_lap_sector_one": 24.8,
        "best_lap_sector_two_cumulative": 52.5,
        "personal_best_sector_one": 24.7,
        "personal_best_sector_two_cumulative": 52.3,
        "session_best_sector_times": (24.7, 27.6, 30.8),
        "player_has_vehicle": True,
        "in_realtime": True,
        "game_phase": 5,
        "session_id": 10,
        "tyre_temperatures_c": (81.0, 82.0, 83.0, 84.0),
        "tyre_optimal_temperatures_c": (60.0, 60.0, 60.0, 60.0),
        "tyre_wear_percent": (10.0, 11.0, 12.0, 13.0),
        "tyre_flat": (False, True, False, False),
        "tyre_detached": (False, False, False, True),
        "body_damage_zones": (0, 1, 2, 0, 0, 0, 0, 0),
        "vehicle_detached": False,
        "scoring_entries": (
            scoring_entry(
                "Prototype Leader",
                "Hypercars",
                1,
                total_laps=5,
                lap_distance=3200.0,
                best_lap_time=80.0,
                time_behind_leader=0.0,
            ),
            scoring_entry(
                "Class Rival",
                "GT3",
                2,
                total_laps=4,
                lap_distance=4100.0,
                best_lap_time=91.0,
                last_lap_time=92.0,
                time_behind_leader=12.0,
            ),
            scoring_entry(
                "Test Driver",
                "GT3",
                3,
                total_laps=4,
                lap_distance=3900.0,
                best_lap_time=90.5,
                last_lap_time=90.5,
                time_behind_leader=14.4,
                is_player=True,
            ),
            scoring_entry(
                "GT Backmarker",
                "GT3",
                4,
                total_laps=3,
                lap_distance=4800.0,
                best_lap_time=93.0,
                last_lap_time=94.0,
                time_behind_leader=88.0,
            ),
        ),
        "session_elapsed": 530.0,
        "session_end": 3600.0,
        "session_max_laps": 0,
        "session_time_remaining": 480.0,
    }
    values.update(overrides)
    return LmuSharedMemorySnapshot(**values)


def scoring_entry(
    driver_name: str,
    vehicle_class: str,
    overall_position: int,
    *,
    vehicle_id: int = 0,
    vehicle_name: str = "LMGT3",
    total_laps: int = 0,
    lap_distance: float = 0.0,
    best_lap_time: float = 0.0,
    last_lap_time: float = 0.0,
    time_behind_leader: float = 0.0,
    laps_behind_leader: int = 0,
    time_behind_next: float = 0.0,
    laps_behind_next: int = 0,
    pit_stops: int = 0,
    penalties: int = 0,
    tyre_compound: str = "M",
    is_player: bool = False,
) -> LmuScoringEntrySnapshot:
    return LmuScoringEntrySnapshot(
        vehicle_id=vehicle_id,
        driver_name=driver_name,
        vehicle_name=vehicle_name,
        vehicle_class=vehicle_class,
        overall_position=overall_position,
        total_laps=total_laps,
        lap_distance=lap_distance,
        best_lap_time=best_lap_time,
        last_lap_time=last_lap_time,
        time_behind_leader=time_behind_leader,
        laps_behind_leader=laps_behind_leader,
        time_behind_next=time_behind_next,
        laps_behind_next=laps_behind_next,
        pit_stops=pit_stops,
        penalties=penalties,
        tyre_compound=tyre_compound,
        is_player=is_player,
    )


class FakeReader:
    def __init__(self) -> None:
        self.closed = False
        self.snapshots = [snapshot()]

    def open(self) -> None:
        pass

    def read_snapshot(self):
        return self.snapshots.pop(0)

    def wait_for_snapshot(self, timeout_ms: int = 250):
        time.sleep(0.01)
        return None

    def close(self) -> None:
        self.closed = True


class FakeStrategyClient:
    def fuel_per_lap(
        self,
        player_name: str,
        fuel_capacity_litres: float,
    ) -> float:
        return 3.6


class FakeTimingHistoryClient:
    def sector_bests(self, player_name: str):
        from telemetry.adapters.lmu.timing_history import LmuSectorBests

        return LmuSectorBests(
            personal=(24.6, 27.5, 30.7),
            session=(24.5, 27.4, 30.6),
        )


class OneShotTimingHistoryClient:
    def __init__(self) -> None:
        self.calls = 0

    def sector_bests(self, player_name: str):
        self.calls += 1
        if self.calls > 1:
            return None

        from telemetry.adapters.lmu.timing_history import LmuSectorBests

        return LmuSectorBests(
            personal=(24.6, 27.5, 30.7),
            session=(24.5, 27.4, 30.6),
            recent_lap_times={
                "Class Rival": ((5, 92.0),),
                "Test Driver": ((5, 90.0),),
            },
        )


class LmuAdapterTest(unittest.TestCase):
    def test_official_layout_sizes_remain_stable(self) -> None:
        self.assertEqual(ctypes.sizeof(TelemWheelV01), 260)
        self.assertEqual(ctypes.sizeof(TelemInfoV01), 1888)
        self.assertEqual(len(TelemInfoV01().mWheel), 4)
        self.assertEqual(ctypes.sizeof(VehicleScoringInfoV01), 584)
        self.assertEqual(ctypes.sizeof(SharedMemoryGeneric), 332)
        self.assertEqual(SharedMemoryObjectOut.telemetry.offset, 128464)
        self.assertEqual(ctypes.sizeof(SharedMemoryLayout), 324824)

    def test_reader_uses_lmu_hud_tyre_channels(self) -> None:
        wheel = TelemWheelV01()
        wheel.mTemperature[0] = 353.15
        wheel.mTemperature[1] = 358.15
        wheel.mTemperature[2] = 363.15
        wheel.mTireCarcassTemperature = 333.15
        wheel.mWear = 0.96

        self.assertAlmostEqual(
            LmuSharedMemoryReader._wheel_temperature_c(wheel),
            60.0,
        )
        self.assertAlmostEqual(
            LmuSharedMemoryReader._wheel_wear_percent(wheel),
            96.0,
        )

    def test_reader_normalizes_lmu_tyre_compound_names(self) -> None:
        self.assertEqual(
            LmuSharedMemoryReader._normalize_tyre_compound("Hard"),
            "H",
        )
        self.assertEqual(
            LmuSharedMemoryReader._normalize_tyre_compound("Medium"),
            "M",
        )
        self.assertEqual(
            LmuSharedMemoryReader._normalize_tyre_compound("Soft"),
            "S",
        )
        self.assertEqual(
            LmuSharedMemoryReader._normalize_tyre_compound("Intermediate"),
            "I",
        )
        self.assertEqual(
            LmuSharedMemoryReader._normalize_tyre_compound("Wet"),
            "W",
        )

    def test_adapter_normalizes_pedals_and_session_state(self) -> None:
        adapter = LmuTelemetryAdapter()
        telemetry = adapter.convert(snapshot(throttle=1.5, brake=-0.1))

        self.assertEqual(telemetry.throttle, 1.0)
        self.assertEqual(telemetry.brake, 0.0)
        self.assertEqual(telemetry.steering, -0.65)
        self.assertEqual(telemetry.steering_angle_degrees, -117.0)
        self.assertEqual(telemetry.fuel_remaining, 70.0)
        self.assertEqual(telemetry.fuel_capacity, 120.0)
        self.assertEqual(telemetry.fuel_unit, "L")
        self.assertEqual(telemetry.speed_kph, 180)
        self.assertEqual(telemetry.gear, 4)
        self.assertEqual(telemetry.engine_rpm, 6800)
        self.assertEqual(telemetry.rpm_warning_percent, 85)
        self.assertEqual(telemetry.suggested_gear, 0)
        self.assertEqual(telemetry.current_lap_time, 30.0)
        self.assertEqual(telemetry.previous_lap_time, 84.0)
        self.assertEqual(telemetry.best_lap_time, 83.5)
        self.assertEqual(telemetry.previous_lap_delta_to_best, -0.125)
        self.assertEqual(telemetry.current_sector_times[0], 25.2)
        self.assertAlmostEqual(telemetry.current_sector_times[1], 4.8)
        self.assertEqual(telemetry.current_sector_times[2], 0.0)
        self.assertEqual(telemetry.completed_sectors, (True, False, False))
        for actual, expected in zip(
            telemetry.personal_best_sector_times,
            (24.7, 27.6, 31.0),
        ):
            self.assertAlmostEqual(actual, expected)
        self.assertEqual(
            telemetry.session_best_sector_times,
            (24.7, 27.6, 30.8),
        )
        self.assertTrue(telemetry.session_active)
        self.assertFalse(telemetry.game_paused)
        self.assertEqual(telemetry.car_condition.vehicle_style, "touring")
        self.assertEqual(
            tuple(tyre.temperature_c for tyre in telemetry.car_condition.tyres),
            (81.0, 82.0, 83.0, 84.0),
        )
        self.assertEqual(
            tuple(tyre.wear_percent for tyre in telemetry.car_condition.tyres),
            (10.0, 11.0, 12.0, 13.0),
        )
        self.assertEqual(
            tuple(
                tyre.optimal_temperature_c
                for tyre in telemetry.car_condition.tyres
            ),
            (60.0, 60.0, 60.0, 60.0),
        )
        self.assertTrue(telemetry.car_condition.tyres[1].is_flat)
        self.assertTrue(telemetry.car_condition.tyres[3].is_detached)
        self.assertEqual(
            telemetry.car_condition.body_damage_zones,
            (0, 35, 75, 0, 0, 0, 0, 0),
        )
        standings = telemetry.standings
        self.assertEqual(standings.category, "GT3")
        self.assertEqual(standings.session_name, "RACE")
        self.assertEqual(standings.car_count, 3)
        self.assertTrue(standings.timed_race)
        self.assertEqual(standings.current_lap, 5)
        self.assertEqual(standings.elapsed_seconds, 530)
        self.assertEqual(standings.total_seconds, 3600)
        self.assertEqual(standings.remaining_seconds, 480)
        self.assertEqual(standings.estimated_laps_remaining, 6)
        self.assertEqual(
            [entry.driver_name for entry in standings.entries],
            ["Class Rival", "Test Driver", "GT Backmarker"],
        )
        self.assertEqual(
            [entry.position for entry in standings.entries],
            [1, 2, 3],
        )
        self.assertTrue(standings.entries[1].is_player)
        self.assertAlmostEqual(standings.entries[1].gap_to_ahead, 2.4)
        self.assertEqual(standings.entries[1].tyre_compound, "M")
        self.assertEqual(standings.entries[0].lap_deltas_to_player[0], 1.5)
        self.assertEqual(standings.entries[1].lap_deltas_to_player[0], 0.0)
        self.assertEqual(standings.entries[2].laps_to_ahead, 1)
        self.assertTrue(standings.entries[1].has_session_fastest_lap)
        self.assertTrue(standings.entries[1].last_lap_is_personal_best)

    def test_lmu_damage_order_is_mapped_to_touring_widget_regions(self) -> None:
        telemetry = LmuTelemetryAdapter().convert(
            snapshot(
                body_damage_zones=(1, 1, 0, 0, 0, 0, 0, 2),
                vehicle_detached=True,
            )
        )

        self.assertEqual(
            telemetry.car_condition.body_damage_zones,
            (35, 35, 0, 0, 0, 0, 0, 75),
        )
        self.assertEqual(telemetry.car_condition.rear_wing_damage, 75)

    def test_lmu_dent_severity_maps_to_bodywork_only(self) -> None:
        telemetry = LmuTelemetryAdapter().convert(
            snapshot(
                body_damage_zones=(0, 0, 1, 2, 1, 2, 1, 2),
            )
        )

        self.assertEqual(
            telemetry.car_condition.body_damage_zones,
            (0, 0, 35, 75, 35, 75, 35, 75),
        )
        self.assertEqual(telemetry.car_condition.rear_wing_damage, 0)

    def test_lap_race_standings_use_completed_laps_plus_current_lap(self) -> None:
        telemetry = LmuTelemetryAdapter().convert(
            snapshot(
                lap_number=99,
                session_max_laps=44,
                scoring_entries=(
                    scoring_entry(
                        "Test Driver",
                        "GT3",
                        1,
                        total_laps=7,
                        lap_distance=1200.0,
                        is_player=True,
                    ),
                ),
            )
        )

        self.assertFalse(telemetry.standings.timed_race)
        self.assertEqual(telemetry.standings.current_lap, 8)
        self.assertEqual(telemetry.standings.total_laps, 44)

    def test_lmu_unlimited_lap_sentinel_is_treated_as_timed_race(self) -> None:
        telemetry = LmuTelemetryAdapter().convert(
            snapshot(
                lap_number=3,
                session_max_laps=2_147_483_647,
                session_time_remaining=842.0,
                scoring_entries=(
                    scoring_entry(
                        "Test Driver",
                        "GT3",
                        1,
                        total_laps=3,
                        last_lap_time=91.0,
                        is_player=True,
                    ),
                ),
            )
        )

        self.assertTrue(telemetry.standings.timed_race)
        self.assertEqual(telemetry.standings.current_lap, 4)
        self.assertEqual(telemetry.standings.total_laps, 0)
        self.assertEqual(telemetry.standings.remaining_seconds, 842)
        self.assertEqual(telemetry.standings.estimated_laps_remaining, 10)

    def test_paused_phase_is_not_an_active_session(self) -> None:
        telemetry = LmuTelemetryAdapter().convert(
            snapshot(throttle=0.0, brake=0.0, game_phase=9)
        )

        self.assertFalse(telemetry.session_active)
        self.assertTrue(telemetry.game_paused)

    def test_fuel_consumption_is_learned_when_lap_advances(self) -> None:
        adapter = LmuTelemetryAdapter()
        first = adapter.convert(snapshot(lap_number=3, fuel_litres=70.0))
        partial = adapter.convert(snapshot(lap_number=4, fuel_litres=68.0))
        completed = adapter.convert(snapshot(lap_number=5, fuel_litres=64.5))

        self.assertEqual(first.fuel_per_lap, 0.0)
        self.assertEqual(partial.fuel_per_lap, 0.0)
        self.assertAlmostEqual(completed.fuel_per_lap, 3.5)
        self.assertAlmostEqual(completed.estimated_laps, 64.5 / 3.5)

    def test_strategy_history_takes_priority_over_local_estimate(self) -> None:
        telemetry = LmuTelemetryAdapter().convert(
            snapshot(
                fuel_litres=64.2,
                strategy_fuel_per_lap_litres=3.6,
            )
        )

        self.assertAlmostEqual(telemetry.fuel_per_lap, 3.6)
        self.assertAlmostEqual(telemetry.estimated_laps, 64.2 / 3.6)

    def test_lap_deltas_wait_until_rival_finishes_same_lap(self) -> None:
        adapter = LmuTelemetryAdapter()
        adapter.convert(
            snapshot(
                lap_number=5,
                scoring_entries=(
                    scoring_entry(
                        "Class Rival",
                        "GT3",
                        1,
                        total_laps=4,
                        last_lap_time=92.0,
                    ),
                    scoring_entry(
                        "Test Driver",
                        "GT3",
                        2,
                        total_laps=4,
                        last_lap_time=90.5,
                        is_player=True,
                    ),
                ),
            )
        )
        waiting = adapter.convert(
            snapshot(
                lap_number=6,
                scoring_entries=(
                    scoring_entry(
                        "Class Rival",
                        "GT3",
                        1,
                        total_laps=4,
                        last_lap_time=92.0,
                    ),
                    scoring_entry(
                        "Test Driver",
                        "GT3",
                        2,
                        total_laps=5,
                        last_lap_time=91.0,
                        is_player=True,
                    ),
                ),
            )
        )
        completed = adapter.convert(
            snapshot(
                lap_number=6,
                scoring_entries=(
                    scoring_entry(
                        "Class Rival",
                        "GT3",
                        1,
                        total_laps=5,
                        last_lap_time=93.2,
                    ),
                    scoring_entry(
                        "Test Driver",
                        "GT3",
                        2,
                        total_laps=5,
                        last_lap_time=91.0,
                        is_player=True,
                    ),
                ),
            )
        )

        waiting_rival = next(
            entry
            for entry in waiting.standings.entries
            if entry.driver_name == "Class Rival"
        )
        completed_rival = next(
            entry
            for entry in completed.standings.entries
            if entry.driver_name == "Class Rival"
        )

        self.assertIsNone(waiting_rival.lap_deltas_to_player[0])
        self.assertAlmostEqual(
            waiting_rival.lap_deltas_to_player[1],
            1.5,
        )
        self.assertAlmostEqual(
            completed_rival.lap_deltas_to_player[0],
            2.2,
        )

    def test_lap_deltas_merge_delayed_api_history_with_live_scoring(self) -> None:
        adapter = LmuTelemetryAdapter()
        telemetry = adapter.convert(
            snapshot(
                lap_number=9,
                history_lap_times={
                    "Class Rival": ((7, 112.7), (6, 112.8)),
                    "Test Driver": ((7, 108.0), (6, 107.0)),
                },
                scoring_entries=(
                    scoring_entry(
                        "Class Rival",
                        "GT3",
                        1,
                        total_laps=8,
                        last_lap_time=110.201,
                    ),
                    scoring_entry(
                        "Test Driver",
                        "GT3",
                        2,
                        total_laps=8,
                        last_lap_time=114.036,
                        is_player=True,
                    ),
                ),
            )
        )

        rival = next(
            entry
            for entry in telemetry.standings.entries
            if entry.driver_name == "Class Rival"
        )

        self.assertAlmostEqual(rival.lap_deltas_to_player[0], -3.835)
        self.assertAlmostEqual(rival.lap_deltas_to_player[1], 4.7)
        self.assertAlmostEqual(rival.lap_deltas_to_player[2], 5.8)

    def test_session_restart_resets_adapter_cached_values(self) -> None:
        adapter = LmuTelemetryAdapter()
        adapter.convert(
            snapshot(lap_number=3, session_elapsed=500.0, fuel_litres=70.0)
        )
        adapter.convert(
            snapshot(lap_number=4, session_elapsed=600.0, fuel_litres=68.0)
        )
        primed = adapter.convert(
            snapshot(lap_number=5, session_elapsed=700.0, fuel_litres=64.5)
        )

        self.assertGreater(primed.fuel_per_lap, 0.0)
        self.assertEqual(primed.standings.entries[0].lap_deltas_to_player[0], 1.5)

        restarted = adapter.convert(
            snapshot(
                lap_number=1,
                session_elapsed=20.0,
                elapsed_time=20.0,
                lap_start_time=15.0,
                fuel_litres=70.0,
                scoring_entries=(
                    scoring_entry("Class Rival", "GT3", 1),
                    scoring_entry("Test Driver", "GT3", 2, is_player=True),
                ),
            )
        )

        self.assertEqual(restarted.fuel_per_lap, 0.0)
        self.assertEqual(restarted.current_lap_time, 5.0)
        self.assertIsNone(
            restarted.standings.entries[0].lap_deltas_to_player[0]
        )

    def test_session_id_change_resets_cached_values(self) -> None:
        adapter = LmuTelemetryAdapter()
        qualifying = adapter.convert(
            snapshot(session_id=6, lap_number=5, session_elapsed=700.0)
        )
        self.assertEqual(qualifying.standings.session_name, "QUALIFY")
        self.assertEqual(
            qualifying.standings.entries[0].lap_deltas_to_player[0],
            1.5,
        )

        race = adapter.convert(
            snapshot(
                session_id=10,
                lap_number=5,
                session_elapsed=701.0,
                scoring_entries=(
                    scoring_entry("Class Rival", "GT3", 1),
                    scoring_entry("Test Driver", "GT3", 2, is_player=True),
                ),
            )
        )

        self.assertEqual(race.standings.session_name, "RACE")
        self.assertIsNone(race.standings.entries[0].lap_deltas_to_player[0])

    def test_timing_holds_completed_sectors_for_ten_seconds(self) -> None:
        adapter = LmuTelemetryAdapter()
        adapter.convert(
            snapshot(
                lap_number=3,
                elapsed_time=584.0,
                lap_start_time=500.0,
                current_sector=2,
            )
        )
        held = adapter.convert(
            snapshot(
                lap_number=4,
                elapsed_time=588.0,
                lap_start_time=584.0,
                last_lap_time=84.0,
                last_sector_one=25.0,
                last_sector_two_cumulative=53.0,
                current_sector=0,
                current_sector_one=0.0,
                current_sector_two_cumulative=0.0,
            )
        )
        released = adapter.convert(
            snapshot(
                lap_number=4,
                elapsed_time=595.0,
                lap_start_time=584.0,
                current_sector=0,
                current_sector_one=0.0,
                current_sector_two_cumulative=0.0,
            )
        )

        self.assertEqual(held.current_sector_times, (25.0, 28.0, 31.0))
        self.assertEqual(held.completed_sectors, (True, True, True))
        self.assertEqual(released.current_sector_times, (11.0, 0.0, 0.0))
        self.assertEqual(released.completed_sectors, (False, False, False))

    def test_third_sector_uses_non_cumulative_time(self) -> None:
        telemetry = LmuTelemetryAdapter().convert(
            snapshot(
                elapsed_time=570.0,
                lap_start_time=500.0,
                current_sector=2,
                current_sector_one=24.8,
                current_sector_two_cumulative=52.9,
            )
        )

        self.assertAlmostEqual(telemetry.current_sector_times[0], 24.8)
        self.assertAlmostEqual(telemetry.current_sector_times[1], 28.1)
        self.assertAlmostEqual(telemetry.current_sector_times[2], 17.1)
        self.assertEqual(telemetry.completed_sectors, (True, True, False))

    def test_completed_sector_uses_reference_from_before_crossing(self) -> None:
        adapter = LmuTelemetryAdapter()
        adapter.convert(
            snapshot(
                current_sector=0,
                current_sector_one=0.0,
                personal_best_sector_one=25.0,
                personal_best_sector_two_cumulative=53.0,
                session_best_sector_times=(24.8, 27.8, 30.8),
            )
        )
        completed = adapter.convert(
            snapshot(
                current_sector=1,
                current_sector_one=25.2,
                personal_best_sector_one=25.0,
                personal_best_sector_two_cumulative=53.0,
                session_best_sector_times=(24.8, 27.8, 30.8),
            )
        )

        self.assertEqual(completed.current_sector_times[0], 25.2)
        self.assertEqual(completed.personal_best_sector_times[0], 25.0)
        self.assertEqual(completed.session_best_sector_times[0], 24.8)

    def test_held_lap_keeps_yellow_purple_yellow_sector_order(self) -> None:
        adapter = LmuTelemetryAdapter()
        history = {
            "history_personal_best_sectors": (48.106, 33.670, 44.600),
            "history_session_best_sectors": (48.106, 33.670, 44.600),
        }
        adapter.convert(
            snapshot(
                lap_number=12,
                current_sector=0,
                elapsed_time=1040.0,
                lap_start_time=1000.0,
                current_sector_one=0.0,
                current_sector_two_cumulative=0.0,
                **history,
            )
        )
        sector_one = adapter.convert(
            snapshot(
                lap_number=12,
                current_sector=1,
                elapsed_time=1051.0,
                lap_start_time=1000.0,
                current_sector_one=50.988,
                current_sector_two_cumulative=0.0,
                **history,
            )
        )
        sector_two = adapter.convert(
            snapshot(
                lap_number=12,
                current_sector=2,
                elapsed_time=1085.0,
                lap_start_time=1000.0,
                current_sector_one=50.988,
                current_sector_two_cumulative=84.437,
                **history,
            )
        )
        held = adapter.convert(
            snapshot(
                lap_number=13,
                current_sector=0,
                elapsed_time=1133.0,
                lap_start_time=1129.340,
                last_lap_time=129.340,
                last_sector_one=50.988,
                last_sector_two_cumulative=84.437,
                current_sector_one=0.0,
                current_sector_two_cumulative=0.0,
                **history,
            )
        )

        self.assertGreater(
            sector_one.current_sector_times[0],
            sector_one.personal_best_sector_times[0],
        )
        self.assertLess(
            sector_two.current_sector_times[1],
            sector_two.session_best_sector_times[1],
        )
        self.assertEqual(
            tuple(round(value, 3) for value in held.current_sector_times),
            (50.988, 33.449, 44.903),
        )
        self.assertGreater(
            held.current_sector_times[0],
            held.personal_best_sector_times[0],
        )
        self.assertLess(
            held.current_sector_times[1],
            held.session_best_sector_times[1],
        )
        self.assertGreater(
            held.current_sector_times[2],
            held.personal_best_sector_times[2],
        )

    def test_held_sectors_refresh_when_lmu_scoring_catches_up(self) -> None:
        adapter = LmuTelemetryAdapter()
        adapter.convert(
            snapshot(
                lap_number=12,
                current_sector=2,
                elapsed_time=1129.340,
                lap_start_time=1000.0,
            )
        )
        stale = adapter.convert(
            snapshot(
                lap_number=13,
                current_sector=0,
                elapsed_time=1133.0,
                lap_start_time=1129.340,
                last_lap_time=129.340,
                last_sector_one=50.988,
                last_sector_two_cumulative=84.437,
            )
        )
        corrected = adapter.convert(
            snapshot(
                lap_number=13,
                current_sector=0,
                elapsed_time=1134.0,
                lap_start_time=1129.340,
                last_lap_time=127.980,
                last_sector_one=49.869,
                last_sector_two_cumulative=83.685,
            )
        )

        self.assertEqual(
            tuple(round(value, 3) for value in stale.current_sector_times),
            (50.988, 33.449, 44.903),
        )
        self.assertEqual(
            tuple(round(value, 3) for value in corrected.current_sector_times),
            (49.869, 33.816, 44.295),
        )
        self.assertAlmostEqual(
            sum(corrected.current_sector_times),
            corrected.previous_lap_time,
        )

    def test_source_publishes_normalized_snapshots(self) -> None:
        received = []
        published = threading.Event()

        def callback(telemetry) -> None:
            received.append(telemetry)
            published.set()

        source = LmuTelemetrySource(
            callback,
            reader_factory=FakeReader,
            strategy_client=FakeStrategyClient(),
            timing_history_client=FakeTimingHistoryClient(),
        )
        source.start()
        self.assertTrue(published.wait(1.0))
        source.stop()

        self.assertEqual(received[0].throttle, 0.72)
        self.assertEqual(received[0].brake, 0.18)
        self.assertEqual(received[0].fuel_per_lap, 3.6)
        self.assertTrue(received[0].session_active)
        self.assertFalse(source.is_running)

    def test_source_resets_cached_history_between_sessions(self) -> None:
        received = []
        timing_client = OneShotTimingHistoryClient()
        source = LmuTelemetrySource(
            received.append,
            reader_factory=FakeReader,
            strategy_client=FakeStrategyClient(),
            timing_history_client=timing_client,
        )

        source._publish(snapshot(lap_number=5, session_elapsed=700.0))
        source._publish(
            snapshot(
                lap_number=1,
                session_elapsed=20.0,
                scoring_entries=(
                    scoring_entry("Class Rival", "GT3", 1),
                    scoring_entry("Test Driver", "GT3", 2, is_player=True),
                ),
            )
        )

        self.assertEqual(received[0].standings.entries[0].lap_deltas_to_player[0], 2.0)
        self.assertIsNone(received[1].standings.entries[0].lap_deltas_to_player[0])
        self.assertEqual(timing_client.calls, 2)

    def test_source_does_not_reuse_http_history_after_session_change(self) -> None:
        received = []
        timing_client = OneShotTimingHistoryClient()
        source = LmuTelemetrySource(
            received.append,
            reader_factory=FakeReader,
            strategy_client=FakeStrategyClient(),
            timing_history_client=timing_client,
        )

        source._publish(
            snapshot(session_id=6, lap_number=5, session_elapsed=700.0)
        )
        source._publish(
            snapshot(
                session_id=6,
                player_has_vehicle=False,
                lap_number=0,
                session_elapsed=0.0,
            )
        )
        source._publish(
            snapshot(
                session_id=10,
                lap_number=1,
                session_elapsed=701.0,
                scoring_entries=(
                    scoring_entry("Class Rival", "GT3", 1),
                    scoring_entry("Test Driver", "GT3", 2, is_player=True),
                ),
            )
        )

        self.assertEqual(timing_client.calls, 1)
        self.assertEqual(received[2].standings.session_name, "RACE")
        self.assertIsNone(received[2].standings.entries[0].lap_deltas_to_player[0])


if __name__ == "__main__":
    unittest.main()
