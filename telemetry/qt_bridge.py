"""Qt bridge for moving telemetry from worker threads to the GUI thread."""

from __future__ import annotations

from PySide6.QtCore import QObject, Signal

from telemetry.models import TelemetryData, TelemetryDiagnostic


class TelemetryQtBridge(QObject):
    """Forward normalized telemetry through a thread-safe queued Qt signal."""

    telemetry_received = Signal(object)
    diagnostic_received = Signal(object)

    def forward(self, telemetry: TelemetryData) -> None:
        self.telemetry_received.emit(telemetry)

    def forward_diagnostic(self, diagnostic: TelemetryDiagnostic) -> None:
        self.diagnostic_received.emit(diagnostic)
