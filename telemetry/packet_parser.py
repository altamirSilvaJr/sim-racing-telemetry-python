"""Packet processing boundary between UDP transport and game adapters."""

from __future__ import annotations

import logging
import struct

from events import EventBus
from telemetry.adapters.f1_25 import F1PacketParser
from telemetry.models import TelemetryData, TelemetryDiagnostic
from telemetry.preview_provider import TELEMETRY_UPDATED_EVENT


TELEMETRY_DIAGNOSTIC_EVENT = "telemetry.diagnostic"
LOGGER = logging.getLogger(__name__)


class PacketParser:
    """Parse incoming game packets and publish normalized telemetry events."""

    def __init__(
        self,
        event_bus: EventBus,
        adapter: F1PacketParser | None = None,
    ) -> None:
        self._event_bus = event_bus
        self._adapter = adapter or F1PacketParser()
        self._fuel_restricted = False

    def process(self, packet: bytes) -> TelemetryData | None:
        try:
            telemetry = self._adapter.parse(packet)
        except (IndexError, struct.error, ValueError):
            LOGGER.exception("Unable to parse telemetry packet")
            return None

        if telemetry is not None:
            self._event_bus.publish(TELEMETRY_UPDATED_EVENT, telemetry)
            self._publish_diagnostics()
        return telemetry

    def _publish_diagnostics(self) -> None:
        restricted = self._adapter.fuel_data_restricted
        if restricted == self._fuel_restricted:
            return

        self._fuel_restricted = restricted
        message = (
            "Fuel telemetry is restricted. Set 'Your Telemetry' to Public in F1 25."
            if restricted
            else "Fuel telemetry is available."
        )
        self._event_bus.publish(
            TELEMETRY_DIAGNOSTIC_EVENT,
            TelemetryDiagnostic(
                code="restricted_fuel_telemetry",
                active=restricted,
                message=message,
            ),
        )
