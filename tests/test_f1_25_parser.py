from __future__ import annotations

import struct
import unittest

from events import EventBus
from telemetry.adapters.f1_25.parser import (
    HEADER_SIZE,
    HEADER_STRUCT,
    F1PacketParser,
)
from telemetry.packet_parser import PacketParser
from telemetry.packet_parser import TELEMETRY_DIAGNOSTIC_EVENT
from telemetry.preview_provider import TELEMETRY_UPDATED_EVENT


PLAYER_INDEX = 1


def build_header(packet_id: int) -> bytes:
    return HEADER_STRUCT.pack(
        2025,
        25,
        1,
        0,
        1,
        packet_id,
        1234,
        10.0,
        100,
        100,
        PLAYER_INDEX,
        255,
    )


def build_car_telemetry(
    throttle: float,
    brake: float,
    *,
    steering: float = 0.0,
    speed: int = 0,
    gear: int = 0,
    rpm: int = 0,
    drs: int = 0,
    rev_lights_percent: int = 0,
    tyre_temperatures: tuple[int, int, int, int] = (0, 0, 0, 0),
    tyre_surface_temperatures: tuple[int, int, int, int] = (0, 0, 0, 0),
    suggested_gear: int = 0,
) -> bytes:
    packet = bytearray(1352)
    packet[:HEADER_SIZE] = build_header(6)
    offset = HEADER_SIZE + PLAYER_INDEX * 60
    struct.pack_into("<H", packet, offset, speed)
    struct.pack_into("<f", packet, offset + 2, throttle)
    struct.pack_into("<f", packet, offset + 6, steering)
    struct.pack_into("<f", packet, offset + 10, brake)
    struct.pack_into("<b", packet, offset + 15, gear)
    struct.pack_into("<H", packet, offset + 16, rpm)
    packet[offset + 18] = drs
    packet[offset + 19] = rev_lights_percent
    surface_front_left, surface_front_right, surface_rear_left, surface_rear_right = (
        tyre_surface_temperatures
    )
    struct.pack_into(
        "<4B",
        packet,
        offset + 30,
        surface_rear_left,
        surface_rear_right,
        surface_front_left,
        surface_front_right,
    )
    front_left, front_right, rear_left, rear_right = tyre_temperatures
    struct.pack_into(
        "<4B",
        packet,
        offset + 34,
        rear_left,
        rear_right,
        front_left,
        front_right,
    )
    struct.pack_into(
        "<b",
        packet,
        HEADER_SIZE + 22 * 60 + 2,
        suggested_gear,
    )
    return bytes(packet)


def build_car_damage(
    tyre_wear: tuple[float, float, float, float],
    *,
    front_left_wing: int,
    front_right_wing: int,
    rear_wing: int,
) -> bytes:
    packet = bytearray(HEADER_SIZE + 22 * 46)
    packet[:HEADER_SIZE] = build_header(10)
    offset = HEADER_SIZE + PLAYER_INDEX * 46
    front_left, front_right, rear_left, rear_right = tyre_wear
    struct.pack_into(
        "<4f",
        packet,
        offset,
        rear_left,
        rear_right,
        front_left,
        front_right,
    )
    packet[offset + 28] = front_left_wing
    packet[offset + 29] = front_right_wing
    packet[offset + 30] = rear_wing
    return bytes(packet)


def build_car_status(
    fuel: float,
    remaining_laps: float,
    *,
    visual_tyre_compound: int = 0,
    drs_allowed: int = 0,
    vehicle_fia_flag: int = 0,
    ers_store_energy: float = 0.0,
    ers_deploy_mode: int = 0,
    ers_harvested_mguk: float = 0.0,
    ers_harvested_mguh: float = 0.0,
) -> bytes:
    packet = bytearray(1239)
    packet[:HEADER_SIZE] = build_header(7)
    offset = HEADER_SIZE + PLAYER_INDEX * 55
    struct.pack_into("<fff", packet, offset + 5, fuel, 35.0, remaining_laps)
    packet[offset + 22] = drs_allowed
    packet[offset + 26] = visual_tyre_compound
    struct.pack_into("<b", packet, offset + 28, vehicle_fia_flag)
    struct.pack_into("<f", packet, offset + 37, ers_store_energy)
    packet[offset + 41] = ers_deploy_mode
    struct.pack_into(
        "<ff",
        packet,
        offset + 42,
        ers_harvested_mguk,
        ers_harvested_mguh,
    )
    return bytes(packet)


def build_event(
    event_code: bytes,
    *,
    safety_car_type: int = 0,
    event_type: int = 0,
) -> bytes:
    packet = bytearray(45)
    packet[:HEADER_SIZE] = build_header(3)
    packet[HEADER_SIZE : HEADER_SIZE + 4] = event_code
    packet[HEADER_SIZE + 4] = safety_car_type
    packet[HEADER_SIZE + 5] = event_type
    return bytes(packet)


def build_lap_data(
    current_lap_number: int,
    current_lap_ms: int,
    last_lap_ms: int = 0,
    *,
    pit_stop_timer_ms: int = 0,
    time_penalty_seconds: int = 0,
    unserved_drive_through: int = 0,
    unserved_stop_go: int = 0,
    sector: int = 0,
    sector_one_ms: int = 0,
    sector_two_ms: int = 0,
) -> bytes:
    packet = bytearray(1285)
    packet[:HEADER_SIZE] = build_header(2)
    offset = HEADER_SIZE + PLAYER_INDEX * 57
    struct.pack_into("<II", packet, offset, last_lap_ms, current_lap_ms)
    struct.pack_into("<H", packet, offset + 8, sector_one_ms)
    struct.pack_into("<H", packet, offset + 11, sector_two_ms)
    packet[offset + 33] = current_lap_number
    packet[offset + 38] = time_penalty_seconds
    packet[offset + 41] = unserved_drive_through
    packet[offset + 42] = unserved_stop_go
    packet[offset + 36] = sector
    struct.pack_into("<H", packet, offset + 49, pit_stop_timer_ms)
    return bytes(packet)


def build_session_history() -> bytes:
    packet = bytearray(1460)
    packet[:HEADER_SIZE] = build_header(11)
    packet[HEADER_SIZE : HEADER_SIZE + 7] = bytes(
        [PLAYER_INDEX, 1, 1, 1, 1, 1, 1]
    )

    history_offset = HEADER_SIZE + 7
    struct.pack_into("<I", packet, history_offset, 84_368)
    struct.pack_into("<H", packet, history_offset + 4, 25_123)
    packet[history_offset + 6] = 0
    struct.pack_into("<H", packet, history_offset + 7, 28_456)
    packet[history_offset + 9] = 0
    struct.pack_into("<H", packet, history_offset + 10, 30_789)
    packet[history_offset + 12] = 0
    packet[history_offset + 13] = 0x0F
    return bytes(packet)


def build_car_session_history(
    car_index: int,
    lap_times_ms: tuple[int, ...],
    sector_times_ms: tuple[int, int, int] = (0, 0, 0),
) -> bytes:
    packet = bytearray(1460)
    packet[:HEADER_SIZE] = build_header(11)
    best_lap_number = min(
        range(1, len(lap_times_ms) + 1),
        key=lambda lap_number: lap_times_ms[lap_number - 1],
    )
    packet[HEADER_SIZE : HEADER_SIZE + 7] = bytes(
        [
            car_index,
            len(lap_times_ms),
            1,
            best_lap_number,
            best_lap_number,
            best_lap_number,
            best_lap_number,
        ]
    )
    history_offset = HEADER_SIZE + 7
    for index, lap_time_ms in enumerate(lap_times_ms):
        lap_offset = history_offset + index * 14
        struct.pack_into("<I", packet, lap_offset, lap_time_ms)
        if index == best_lap_number - 1:
            struct.pack_into("<H", packet, lap_offset + 4, sector_times_ms[0])
            struct.pack_into("<H", packet, lap_offset + 7, sector_times_ms[1])
            struct.pack_into("<H", packet, lap_offset + 10, sector_times_ms[2])
        packet[lap_offset + 13] = 0x0F
    return bytes(packet)


def build_session(
    total_laps: int,
    time_left: int,
    duration: int,
    *,
    session_type: int = 10,
    track_id: int = 11,
    game_paused: bool = False,
    weather: int = 3,
    air_temp: int = 21,
    track_temp: int = 31,
) -> bytes:
    packet = bytearray(753)
    packet[:HEADER_SIZE] = build_header(1)
    packet[HEADER_SIZE] = weather
    struct.pack_into("<b", packet, HEADER_SIZE + 1, track_temp)
    struct.pack_into("<b", packet, HEADER_SIZE + 2, air_temp)
    packet[HEADER_SIZE + 3] = total_laps
    struct.pack_into("<H", packet, HEADER_SIZE + 4, 5_000)
    packet[HEADER_SIZE + 6] = session_type
    struct.pack_into("<b", packet, HEADER_SIZE + 7, track_id)
    struct.pack_into("<H", packet, HEADER_SIZE + 9, time_left)
    struct.pack_into("<H", packet, HEADER_SIZE + 11, duration)
    packet[HEADER_SIZE + 14] = int(game_paused)
    packet[HEADER_SIZE + 126] = 2
    packet[HEADER_SIZE + 127 : HEADER_SIZE + 135] = bytes(
        (session_type, 10, 2, 29, 1, 20, 1, 25)
    )
    packet[HEADER_SIZE + 135 : HEADER_SIZE + 143] = bytes(
        (session_type, 20, 4, 26, 1, 19, 1, 70)
    )
    return bytes(packet)


def build_motion() -> bytes:
    packet = bytearray(HEADER_SIZE + 22 * 60)
    packet[:HEADER_SIZE] = build_header(0)
    for index, (x, z) in enumerate(
        (
            (100.0, 200.0),
            (140.0, 240.0),
            (180.0, 280.0),
            (220.0, 320.0),
        )
    ):
        offset = HEADER_SIZE + index * 60
        struct.pack_into("<fff", packet, offset, x, 0.0, z)
    return bytes(packet)


def build_session_with_safety_car(status: int) -> bytes:
    packet = bytearray(build_session(57, 2_700, 5_400))
    packet[HEADER_SIZE + 124] = status
    return bytes(packet)


def build_relative_lap_data() -> bytes:
    packet = bytearray(HEADER_SIZE + 22 * 57)
    packet[:HEADER_SIZE] = build_header(2)
    values = (
        (1, 13, 4_900.0, 64_900.0),
        (8, 12, 100.0, 60_100.0),
        (3, 12, 220.0, 60_220.0),
        (15, 11, 4_980.0, 54_980.0),
    )
    for index, (position, lap, lap_distance, total_distance) in enumerate(values):
        offset = HEADER_SIZE + index * 57
        struct.pack_into("<f", packet, offset + 20, lap_distance)
        struct.pack_into("<f", packet, offset + 24, total_distance)
        packet[offset + 32] = position
        packet[offset + 33] = lap
    return bytes(packet)


def build_participants() -> bytes:
    participant_size = 60
    packet = bytearray(HEADER_SIZE + 1 + 22 * participant_size)
    packet[:HEADER_SIZE] = build_header(4)
    packet[HEADER_SIZE] = 3
    for index, (name, team_id) in enumerate(
        (("Leader", 8), ("Player", 1), ("Third", 250))
    ):
        offset = HEADER_SIZE + 1 + index * participant_size
        packet[offset + 3] = team_id
        encoded = name.encode("utf-8")
        packet[offset + 7 : offset + 7 + len(encoded)] = encoded
    return bytes(packet)


def build_standings_lap_data() -> bytes:
    packet = bytearray(HEADER_SIZE + 22 * 57)
    packet[:HEADER_SIZE] = build_header(2)
    values = (
        (1, 12, 80_000, 0),
        (2, 12, 81_200, 1_200),
        (3, 12, 82_500, 1_300),
    )
    for index, (position, lap, last_lap_ms, gap_ms) in enumerate(values):
        offset = HEADER_SIZE + index * 57
        struct.pack_into("<II", packet, offset, last_lap_ms, 25_000)
        struct.pack_into("<H", packet, offset + 14, gap_ms)
        packet[offset + 32] = position
        packet[offset + 33] = lap
    return bytes(packet)


class F1PacketParserTest(unittest.TestCase):
    def test_parses_and_consolidates_supported_packets(self) -> None:
        parser = F1PacketParser()

        telemetry = parser.parse(
            build_car_telemetry(
                0.75,
                0.2,
                steering=-0.45,
                speed=287,
                gear=7,
                rpm=11_850,
                rev_lights_percent=93,
                suggested_gear=8,
                tyre_temperatures=(82, 94, 105, 116),
                tyre_surface_temperatures=(50, 48, 53, 51),
            )
        )
        self.assertIsNotNone(telemetry)
        self.assertAlmostEqual(telemetry.throttle, 0.75)
        self.assertAlmostEqual(telemetry.brake, 0.2)
        self.assertAlmostEqual(telemetry.steering, 0.45)
        self.assertAlmostEqual(telemetry.steering_angle_degrees, 81.0, places=5)
        self.assertEqual(telemetry.speed_kph, 287)
        self.assertEqual(telemetry.gear, 7)
        self.assertEqual(telemetry.suggested_gear, 8)
        self.assertEqual(telemetry.engine_rpm, 11_850)
        self.assertEqual(telemetry.rpm_warning_percent, 93)
        self.assertEqual(
            tuple(
                tyre.temperature_c
                for tyre in telemetry.car_condition.tyres
            ),
            (82, 94, 105, 116),
        )

    def test_drs_state_uses_car_telemetry_and_status(self) -> None:
        parser = F1PacketParser()

        unavailable = parser.parse(build_car_status(30.0, 5.0, drs_allowed=0))
        available = parser.parse(build_car_status(30.0, 5.0, drs_allowed=1))
        active = parser.parse(build_car_telemetry(0.7, 0.0, drs=1))
        inactive = parser.parse(build_car_telemetry(0.7, 0.0, drs=0))

        self.assertEqual(unavailable.drs.state, "unavailable")
        self.assertEqual(available.drs.state, "available")
        self.assertEqual(active.drs.state, "active")
        self.assertEqual(inactive.drs.state, "available")

        parser.parse(build_car_status(30.0, -1.0))
        parser.parse(build_lap_data(1, 20_000))
        parser.parse(build_car_status(28.0, -1.0))
        telemetry = parser.parse(build_lap_data(2, 5_000, 84_900))

        self.assertIsNotNone(telemetry)
        self.assertAlmostEqual(telemetry.fuel_per_lap, 2.0)
        self.assertAlmostEqual(telemetry.estimated_laps, 14.0)
        self.assertAlmostEqual(telemetry.current_lap_time, 5.0)
        self.assertAlmostEqual(telemetry.best_lap_time, 84.9)
        self.assertAlmostEqual(telemetry.previous_lap_time, 84.9)
        self.assertAlmostEqual(telemetry.previous_lap_delta_to_best, 0.0)

        telemetry = parser.parse(build_session_history())
        self.assertIsNotNone(telemetry)
        self.assertAlmostEqual(telemetry.best_lap_time, 84.368)
        self.assertAlmostEqual(telemetry.ideal_lap_time, 84.368)
        self.assertAlmostEqual(telemetry.delta_to_ideal, -79.368)

    def test_parses_tyre_wear_and_individual_wing_damage(self) -> None:
        parser = F1PacketParser()
        telemetry = parser.parse(
            build_car_damage(
                (12.5, 18.0, 24.5, 30.0),
                front_left_wing=10,
                front_right_wing=38,
                rear_wing=72,
            )
        )

        self.assertEqual(
            tuple(
                round(tyre.wear_percent, 1)
                for tyre in telemetry.car_condition.tyres
            ),
            (12.5, 18.0, 24.5, 30.0),
        )
        self.assertEqual(telemetry.car_condition.front_left_wing_damage, 10)
        self.assertEqual(telemetry.car_condition.front_right_wing_damage, 38)
        self.assertEqual(telemetry.car_condition.rear_wing_damage, 72)

    def test_exposes_vehicle_fia_flags(self) -> None:
        parser = F1PacketParser()

        yellow = parser.parse(
            build_car_status(
                30.0,
                12.0,
                vehicle_fia_flag=3,
            )
        )
        self.assertEqual(yellow.race_flag.kind, "yellow")

        blue = parser.parse(
            build_car_status(
                30.0,
                12.0,
                vehicle_fia_flag=2,
            )
        )
        self.assertEqual(blue.race_flag.kind, "blue")

    def test_exposes_ers_charge_deploy_and_recovery_modes(self) -> None:
        parser = F1PacketParser()

        overtake = parser.parse(
            build_car_status(
                30.0,
                12.0,
                ers_store_energy=3_000_000.0,
                ers_deploy_mode=3,
            )
        )
        self.assertAlmostEqual(overtake.ers_charge_percent, 75.0)
        self.assertEqual(overtake.ers_mode, "OVERTAKE")

        parser.parse(
            build_car_status(
                30.0,
                12.0,
                ers_store_energy=1_000_000.0,
                ers_harvested_mguk=10_000.0,
            )
        )
        recovering = parser.parse(
            build_car_status(
                30.0,
                12.0,
                ers_store_energy=1_100_000.0,
                ers_harvested_mguk=12_000.0,
            )
        )
        self.assertAlmostEqual(recovering.ers_charge_percent, 27.5)
        self.assertEqual(recovering.ers_mode, "RECOVERING")

    def test_exposes_event_and_safety_car_flags(self) -> None:
        parser = F1PacketParser()

        self.assertEqual(
            parser.parse(build_event(b"RDFL")).race_flag.kind,
            "red",
        )
        self.assertEqual(
            parser.parse(build_event(b"SSTA")).race_flag.kind,
            "",
        )
        self.assertEqual(
            parser.parse(
                build_event(
                    b"SCAR",
                    safety_car_type=2,
                    event_type=0,
                )
            ).race_flag.kind,
            "virtual_safety_car",
        )
        self.assertEqual(
            parser.parse(
                build_event(
                    b"SCAR",
                    safety_car_type=2,
                    event_type=2,
                )
            ).race_flag.kind,
            "",
        )
        self.assertEqual(
            parser.parse(build_event(b"CHQF")).race_flag.kind,
            "chequered",
        )

    def test_exposes_safety_car_from_session_packet(self) -> None:
        parser = F1PacketParser()

        telemetry = parser.parse(build_session_with_safety_car(1))

        self.assertEqual(telemetry.race_flag.kind, "safety_car")
        formation_lap = parser.parse(build_session_with_safety_car(3))
        self.assertEqual(formation_lap.race_flag.kind, "safety_car")

    def test_exposes_active_and_paused_session_state(self) -> None:
        parser = F1PacketParser()

        active = parser.parse(build_session(57, 2_700, 5_400))
        self.assertTrue(active.session_active)
        self.assertFalse(active.game_paused)

        paused = parser.parse(
            build_session(
                57,
                2_700,
                5_400,
                game_paused=True,
            )
        )
        self.assertTrue(paused.session_active)
        self.assertTrue(paused.game_paused)

        menu = parser.parse(
            build_session(
                0,
                0,
                0,
                session_type=0,
            )
        )
        self.assertFalse(menu.session_active)

    def test_builds_weather_from_session_packet(self) -> None:
        parser = F1PacketParser()

        telemetry = parser.parse(
            build_session(
                57,
                2_700,
                5_400,
                weather=4,
                air_temp=20,
                track_temp=32,
            )
        )

        self.assertEqual(telemetry.weather.condition, "heavy_rain")
        self.assertEqual(telemetry.weather.air_temp_c, 20.0)
        self.assertEqual(telemetry.weather.track_temp_c, 32.0)
        self.assertEqual(telemetry.weather.rain_intensity_percent, 75.0)
        self.assertEqual(len(telemetry.weather.forecast), 2)
        self.assertEqual(telemetry.weather.forecast[1].rain_chance_percent, 70.0)

    def test_session_type_change_resets_accumulated_state(self) -> None:
        parser = F1PacketParser()
        qualifying = parser.parse(
            build_session(0, 900, 900, session_type=5)
        )
        self.assertEqual(qualifying.standings.session_name, "QUALIFY")
        parser.parse(build_lap_data(2, 2_000, 85_000))

        race = parser.parse(
            build_session(57, 5_400, 5_400, session_type=10)
        )

        self.assertEqual(race.standings.session_name, "RACE")
        self.assertEqual(race.best_lap_time, 0.0)
        self.assertEqual(race.previous_lap_time, 0.0)
        self.assertEqual(race.standings.entries, ())

    def test_completed_lap_is_compared_with_previous_best(self) -> None:
        parser = F1PacketParser()
        parser.parse(build_lap_data(1, 20_000))
        parser.parse(build_lap_data(2, 2_000, 85_000))

        slower = parser.parse(build_lap_data(3, 1_000, 86_250))
        self.assertAlmostEqual(slower.previous_lap_time, 86.25)
        self.assertAlmostEqual(slower.best_lap_time, 85.0)
        self.assertAlmostEqual(slower.previous_lap_delta_to_best, 1.25)

        faster = parser.parse(build_lap_data(4, 500, 84_500))
        self.assertAlmostEqual(faster.previous_lap_time, 84.5)
        self.assertAlmostEqual(faster.best_lap_time, 84.5)
        self.assertAlmostEqual(faster.previous_lap_delta_to_best, -0.5)

    def test_exposes_current_personal_and_session_best_sectors(self) -> None:
        parser = F1PacketParser()
        parser.parse(
            build_car_session_history(
                PLAYER_INDEX,
                (84_000,),
                (25_000, 28_000, 31_000),
            )
        )
        parser.parse(
            build_car_session_history(
                0,
                (83_500,),
                (24_800, 27_900, 30_800),
            )
        )

        sector_one = parser.parse(
            build_lap_data(
                2,
                30_000,
                sector=1,
                sector_one_ms=25_100,
            )
        )
        self.assertEqual(sector_one.completed_sectors, (True, False, False))
        self.assertEqual(
            tuple(round(value, 3) for value in sector_one.current_sector_times),
            (25.1, 4.9, 0.0),
        )

        sector_two = parser.parse(
            build_lap_data(
                2,
                60_000,
                sector=2,
                sector_one_ms=25_100,
                sector_two_ms=28_200,
            )
        )
        self.assertEqual(sector_two.completed_sectors, (True, True, False))
        self.assertEqual(
            tuple(round(value, 3) for value in sector_two.current_sector_times),
            (25.1, 28.2, 6.7),
        )
        self.assertEqual(
            sector_two.personal_best_sector_times,
            (25.0, 28.0, 31.0),
        )
        self.assertEqual(
            sector_two.session_best_sector_times,
            (24.8, 27.9, 30.8),
        )

    def test_holds_completed_sectors_for_ten_seconds(self) -> None:
        parser = F1PacketParser()
        parser.parse(
            build_lap_data(
                1,
                80_000,
                sector=2,
                sector_one_ms=24_000,
                sector_two_ms=27_000,
            )
        )

        completed = parser.parse(
            build_lap_data(2, 1_000, 82_000, sector=0)
        )
        self.assertEqual(
            completed.current_sector_times,
            (24.0, 27.0, 31.0),
        )
        self.assertEqual(completed.completed_sectors, (True, True, True))

        held = parser.parse(build_lap_data(2, 10_000, sector=0))
        self.assertEqual(held.current_sector_times, (24.0, 27.0, 31.0))

        released = parser.parse(build_lap_data(2, 10_001, sector=0))
        self.assertEqual(released.current_sector_times, (10.001, 0.0, 0.0))
        self.assertEqual(released.completed_sectors, (False, False, False))

    def test_packet_parser_publishes_normalized_event(self) -> None:
        event_bus = EventBus()
        received = []
        event_bus.subscribe(TELEMETRY_UPDATED_EVENT, received.append)
        parser = PacketParser(event_bus)

        telemetry = parser.process(build_car_telemetry(0.4, 0.6))

        self.assertEqual(received, [telemetry])

    def test_builds_generic_race_standings(self) -> None:
        parser = F1PacketParser()
        parser.parse(build_session(57, 2_700, 5_400))
        parser.parse(build_participants())
        parser.parse(
            build_car_status(
                25.0,
                12.0,
                visual_tyre_compound=17,
            )
        )
        telemetry = parser.parse(build_standings_lap_data())

        standings = telemetry.standings
        self.assertEqual(standings.category, "F1")
        self.assertEqual(standings.car_count, 3)
        self.assertEqual(standings.current_lap, 12)
        self.assertEqual(standings.total_laps, 57)
        self.assertFalse(standings.timed_race)
        self.assertEqual(
            [entry.driver_name for entry in standings.entries],
            ["Leader", "Player", "Third"],
        )
        self.assertTrue(standings.entries[1].is_player)
        self.assertEqual(standings.entries[1].tyre_compound, "M")
        self.assertAlmostEqual(standings.entries[1].gap_to_ahead, 1.2)
        self.assertTrue(standings.entries[0].has_session_fastest_lap)
        self.assertEqual(standings.entries[2].team_name, "Formula 1")

    def test_non_race_standings_are_sorted_by_best_lap(self) -> None:
        parser = F1PacketParser()
        parser.parse(build_session(0, 1_200, 1_800, session_type=1))
        parser.parse(build_participants())
        parser.parse(build_standings_lap_data())
        parser.parse(build_car_session_history(0, (92_000,)))
        parser.parse(build_car_session_history(PLAYER_INDEX, (90_000,)))
        telemetry = parser.parse(build_car_session_history(2, (94_000,)))

        self.assertEqual(telemetry.standings.session_name, "PRACTICE")
        self.assertEqual(
            [entry.driver_name for entry in telemetry.standings.entries],
            ["Player", "Leader", "Third"],
        )
        self.assertEqual(
            [entry.position for entry in telemetry.standings.entries],
            [1, 2, 3],
        )

    def test_compares_last_three_player_laps_by_lap_number(self) -> None:
        parser = F1PacketParser()
        parser.parse(build_participants())
        parser.parse(build_standings_lap_data())
        parser.parse(
            build_car_session_history(
                PLAYER_INDEX,
                (81_000, 80_500, 80_250, 80_000),
            )
        )
        telemetry = parser.parse(
            build_car_session_history(
                0,
                (80_900, 80_700, 80_100, 80_400),
            )
        )

        by_name = {
            entry.driver_name: entry for entry in telemetry.standings.entries
        }
        leader = by_name["Leader"]
        player = by_name["Player"]
        self.assertEqual(
            tuple(round(delta, 3) for delta in leader.lap_deltas_to_player),
            (0.4, -0.15, 0.2),
        )
        self.assertEqual(player.lap_deltas_to_player, (0.0, 0.0, 0.0))

    def test_keeps_latest_pit_stop_lap_and_peak_duration(self) -> None:
        parser = F1PacketParser()
        parser.parse(build_participants())
        parser.parse(build_standings_lap_data())
        parser.parse(
            build_lap_data(
                39,
                30_000,
                pit_stop_timer_ms=4_200,
            )
        )
        telemetry = parser.parse(
            build_lap_data(
                39,
                31_000,
                pit_stop_timer_ms=5_500,
            )
        )

        player = next(
            entry for entry in telemetry.standings.entries if entry.is_player
        )
        self.assertEqual(player.last_pit_stop_lap, 39)
        self.assertAlmostEqual(player.last_pit_stop_duration, 5.5)

    def test_exposes_pending_penalties_from_lap_data(self) -> None:
        parser = F1PacketParser()
        parser.parse(build_participants())
        parser.parse(build_standings_lap_data())

        telemetry = parser.parse(
            build_lap_data(
                39,
                31_000,
                time_penalty_seconds=10,
                unserved_drive_through=1,
                unserved_stop_go=2,
            )
        )

        player = next(
            entry for entry in telemetry.standings.entries if entry.is_player
        )
        self.assertEqual(player.time_penalty_seconds, 10)
        self.assertEqual(player.unserved_drive_through_penalties, 1)
        self.assertEqual(player.unserved_stop_go_penalties, 2)

    def test_builds_relatives_from_circular_track_distance(self) -> None:
        parser = F1PacketParser()
        parser.parse(build_session(57, 2_700, 5_400))
        parser.parse(build_participants())
        parser.parse(build_car_telemetry(0.5, 0.0, speed=180))
        telemetry = parser.parse(build_relative_lap_data())

        relatives = telemetry.relatives.entries
        self.assertEqual(
            [round(entry.distance_to_player) for entry in relatives],
            [-200, -120, 0, 120],
        )
        by_position = {entry.position: entry for entry in relatives}
        self.assertEqual(by_position[1].lap_difference, 1)
        self.assertEqual(by_position[15].lap_difference, -1)
        self.assertTrue(by_position[8].is_player)
        self.assertAlmostEqual(by_position[3].time_to_player, 2.4)
        self.assertAlmostEqual(by_position[15].time_to_player, -2.4)

    def test_builds_track_map_from_lap_data_and_motion_packets(self) -> None:
        parser = F1PacketParser()
        parser.parse(build_session(57, 2_700, 5_400, track_id=11))
        parser.parse(build_participants())
        parser.parse(build_motion())
        telemetry = parser.parse(build_relative_lap_data())

        track_map = telemetry.track_map

        self.assertEqual(track_map.game, "f1_25")
        self.assertEqual(track_map.track_name, "Monza")
        self.assertEqual(track_map.session_id, 1234)
        self.assertEqual(track_map.track_length, 5_000.0)
        self.assertEqual(len(track_map.vehicles), 4)
        player = next(vehicle for vehicle in track_map.vehicles if vehicle.is_player)
        self.assertEqual(player.driver_name, "Player")
        self.assertEqual(player.lap_distance, 100.0)
        self.assertEqual(player.world_x, 140.0)
        self.assertEqual(player.world_y, 240.0)

    def test_publishes_restricted_fuel_diagnostic_and_recovery(self) -> None:
        event_bus = EventBus()
        diagnostics = []
        event_bus.subscribe(TELEMETRY_DIAGNOSTIC_EVENT, diagnostics.append)
        parser = PacketParser(event_bus)

        for _ in range(3):
            parser.process(build_car_status(0.0, 0.0))

        self.assertEqual(len(diagnostics), 1)
        self.assertTrue(diagnostics[0].active)
        self.assertEqual(diagnostics[0].code, "restricted_fuel_telemetry")

        parser.process(build_car_status(12.0, 5.0))
        self.assertEqual(len(diagnostics), 2)
        self.assertFalse(diagnostics[1].active)

    def test_rejects_other_packet_formats_and_short_packets(self) -> None:
        parser = F1PacketParser()
        self.assertIsNone(parser.parse(b"short"))

        packet = bytearray(build_car_telemetry(0.5, 0.5))
        struct.pack_into("<H", packet, 0, 2024)
        self.assertIsNone(parser.parse(bytes(packet)))

    def test_new_session_resets_consolidated_state(self) -> None:
        parser = F1PacketParser()
        parser.parse(build_car_telemetry(0.8, 0.3))
        parser.parse(build_car_status(20.0, 8.0))

        next_session_packet = bytearray(build_car_telemetry(0.4, 0.1))
        struct.pack_into("<Q", next_session_packet, 7, 9876)
        telemetry = parser.parse(bytes(next_session_packet))

        self.assertAlmostEqual(telemetry.throttle, 0.4)
        self.assertAlmostEqual(telemetry.brake, 0.1)
        self.assertEqual(telemetry.fuel_remaining, 0.0)
        self.assertEqual(telemetry.best_lap_time, 0.0)
        self.assertEqual(telemetry.previous_lap_time, 0.0)
        self.assertEqual(telemetry.speed_kph, 0)
        self.assertEqual(telemetry.engine_rpm, 0)


if __name__ == "__main__":
    unittest.main()
