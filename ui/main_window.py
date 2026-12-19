"""Main configuration window for the telemetry hub."""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import QRect, QSize, Qt, QTimer, Slot
from PySide6.QtGui import QCloseEvent, QGuiApplication, QIcon
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QGraphicsOpacityEffect,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from events import EventBus
from layout import LayoutFile, LayoutManager, SimulatorLayout, WidgetLayout
from telemetry import (
    IRacingTelemetrySource,
    LmuTelemetrySource,
    PacketParser,
    PreviewProvider,
    TELEMETRY_DIAGNOSTIC_EVENT,
    TELEMETRY_UPDATED_EVENT,
    TelemetryData,
    TelemetryDiagnostic,
    TelemetryQtBridge,
    UdpListener,
)
from ui.overlay_window import OverlayWindow
from ui.widget_customization_dialog import WidgetCustomizationDialog
from widgets import (
    BrakeThrottleWidget,
    DrsWidget,
    ErsWidget,
    FuelWidget,
    GearRpmWidget,
    LapsComparisonWidget,
    PhantomLapWidget,
    RaceFlagWidget,
    RelativesWidget,
    StandingsWidget,
    SystemClockWidget,
    TimingWidget,
    TrackMapWidget,
    TyresDamageWidget,
    WeatherWidget,
    WidgetManager,
)
from widgets.phantom_lap_widget import write_phantom_debug


TELEMETRY_TIMEOUT_MS = 10_000
PREVIEW_REFRESH_RATE = 20
LOGGER = logging.getLogger(__name__)
F1_25_GAME = "f1_25"
LMU_GAME = "lmu"
IRACING_GAME = "iracing"
GAME_NAMES = {
    F1_25_GAME: "F1 25",
    LMU_GAME: "Le Mans Ultimate",
    IRACING_GAME: "iRacing",
}
GAME_ICON_FILES = {
    F1_25_GAME: "f1_25.png",
    IRACING_GAME: "iracing.png",
    LMU_GAME: "le_mans_ultimate.png",
}
GAME_ICON_WIDTH = 112
GAME_ICON_HEIGHT = 64
WIDGET_CARD_COLUMNS = 3
WIDGET_CARD_HEIGHT = 86
MAIN_WINDOW_BASE_HEIGHT = 220
AVAILABLE_WIDGETS_BY_GAME = {
    F1_25_GAME: {
        "main_preview",
        "fuel_preview",
        "timing_preview",
        "laps_comparison_preview",
        "gear_rpm_preview",
        "standings_preview",
        "relatives_preview",
        "tyres_damage_preview",
        "track_map_preview",
        "weather_preview",
        "race_flag_preview",
        "system_clock_preview",
        "ers_preview",
        "drs_preview",
    },
    LMU_GAME: {
        "main_preview",
        "fuel_preview",
        "timing_preview",
        "laps_comparison_preview",
        "phantom_lap_preview",
        "gear_rpm_preview",
        "standings_preview",
        "relatives_preview",
        "tyres_damage_preview",
        "track_map_preview",
        "weather_preview",
        "system_clock_preview",
    },
    IRACING_GAME: {
        "main_preview",
        "fuel_preview",
        "timing_preview",
        "laps_comparison_preview",
        "standings_preview",
        "relatives_preview",
        "tyres_damage_preview",
        "track_map_preview",
        "weather_preview",
        "system_clock_preview",
        "drs_preview",
    },
}


class MainWindow(QMainWindow):
    """Main application shell."""

    def __init__(
        self,
        layout_manager: LayoutManager | None = None,
        *,
        start_udp_listener: bool = True,
    ) -> None:
        super().__init__()
        self.layout_manager = layout_manager or LayoutManager()
        self.saved_layout = self.layout_manager.load()
        primary_screen = QGuiApplication.primaryScreen()
        self.screen_geometry = (
            primary_screen.geometry()
            if primary_screen is not None
            else QRect(0, 0, 1920, 1080)
        )
        self.event_bus = EventBus()
        self.udp_event_bus = EventBus()
        self.packet_parser = PacketParser(self.udp_event_bus)
        self.telemetry_bridge = TelemetryQtBridge(self)
        self.telemetry_bridge.telemetry_received.connect(
            self._handle_real_telemetry,
            Qt.ConnectionType.QueuedConnection,
        )
        self.telemetry_bridge.diagnostic_received.connect(
            self._handle_telemetry_diagnostic,
            Qt.ConnectionType.QueuedConnection,
        )
        self.udp_event_bus.subscribe(
            TELEMETRY_UPDATED_EVENT,
            self.telemetry_bridge.forward,
        )
        self.udp_event_bus.subscribe(
            TELEMETRY_DIAGNOSTIC_EVENT,
            self.telemetry_bridge.forward_diagnostic,
        )
        self.udp_listener: UdpListener | None = None
        self.lmu_source: LmuTelemetrySource | None = None
        self.iracing_source: IRacingTelemetrySource | None = None
        self.real_telemetry_active = False
        self.preview_mode_active = False
        self.live_overlay_enabled = False
        self.race_flag_active = False
        self.telemetry_state = "IDLE"
        self.telemetry_timeout_timer = QTimer(self)
        self.telemetry_timeout_timer.setSingleShot(True)
        self.telemetry_timeout_timer.setInterval(TELEMETRY_TIMEOUT_MS)
        self.telemetry_timeout_timer.timeout.connect(self._handle_telemetry_timeout)
        self._start_udp_listener_on_launch = start_udp_listener
        self.preview_provider = PreviewProvider(
            self.event_bus,
            refresh_rate=PREVIEW_REFRESH_RATE,
            parent=self,
        )
        self.widget_manager = WidgetManager()
        self.widget_manager.register(BrakeThrottleWidget)
        self.widget_manager.register(DrsWidget)
        self.widget_manager.register(ErsWidget)
        self.widget_manager.register(FuelWidget)
        self.widget_manager.register(TimingWidget)
        self.widget_manager.register(LapsComparisonWidget)
        self.widget_manager.register(PhantomLapWidget)
        write_phantom_debug("main window registered Phantom Lap widget")
        self.widget_manager.register(GearRpmWidget)
        self.widget_manager.register(RaceFlagWidget)
        self.widget_manager.register(StandingsWidget)
        self.widget_manager.register(RelativesWidget)
        self.widget_manager.register(TyresDamageWidget)
        self.widget_manager.register(TrackMapWidget)
        self.widget_manager.register(WeatherWidget)
        self.widget_manager.register(SystemClockWidget)
        self.game_selector: QComboBox | None = None
        self.game_buttons: dict[str, QPushButton] = {}
        self.host_input: QLineEdit | None = None
        self.port_input: QSpinBox | None = None
        self.brake_throttle_checkbox: QCheckBox | None = None
        self.fuel_checkbox: QCheckBox | None = None
        self.timing_checkbox: QCheckBox | None = None
        self.laps_comparison_checkbox: QCheckBox | None = None
        self.phantom_lap_checkbox: QCheckBox | None = None
        self.gear_rpm_checkbox: QCheckBox | None = None
        self.standings_checkbox: QCheckBox | None = None
        self.relatives_checkbox: QCheckBox | None = None
        self.tyres_damage_checkbox: QCheckBox | None = None
        self.track_map_checkbox: QCheckBox | None = None
        self.weather_checkbox: QCheckBox | None = None
        self.race_flag_checkbox: QCheckBox | None = None
        self.system_clock_checkbox: QCheckBox | None = None
        self.ers_checkbox: QCheckBox | None = None
        self.drs_checkbox: QCheckBox | None = None
        self.brake_lock_button: QPushButton | None = None
        self.fuel_lock_button: QPushButton | None = None
        self.timing_lock_button: QPushButton | None = None
        self.laps_comparison_lock_button: QPushButton | None = None
        self.phantom_lap_lock_button: QPushButton | None = None
        self.gear_rpm_lock_button: QPushButton | None = None
        self.standings_lock_button: QPushButton | None = None
        self.relatives_lock_button: QPushButton | None = None
        self.tyres_damage_lock_button: QPushButton | None = None
        self.track_map_lock_button: QPushButton | None = None
        self.weather_lock_button: QPushButton | None = None
        self.race_flag_lock_button: QPushButton | None = None
        self.system_clock_lock_button: QPushButton | None = None
        self.ers_lock_button: QPushButton | None = None
        self.drs_lock_button: QPushButton | None = None
        self.brake_edit_button: QPushButton | None = None
        self.fuel_edit_button: QPushButton | None = None
        self.timing_edit_button: QPushButton | None = None
        self.laps_comparison_edit_button: QPushButton | None = None
        self.phantom_lap_edit_button: QPushButton | None = None
        self.gear_rpm_edit_button: QPushButton | None = None
        self.standings_edit_button: QPushButton | None = None
        self.relatives_edit_button: QPushButton | None = None
        self.tyres_damage_edit_button: QPushButton | None = None
        self.track_map_edit_button: QPushButton | None = None
        self.weather_edit_button: QPushButton | None = None
        self.race_flag_edit_button: QPushButton | None = None
        self.system_clock_edit_button: QPushButton | None = None
        self.ers_edit_button: QPushButton | None = None
        self.drs_edit_button: QPushButton | None = None
        self.widget_rows: dict[str, QWidget] = {}
        self.widget_row_order: list[str] = []
        self.widgets_grid_layout: QGridLayout | None = None
        self.udp_group: QGroupBox | None = None
        self.overlay_window = OverlayWindow(self.screen_geometry)
        self.overlay_window.geometry_changed.connect(
            self._handle_overlay_geometry_changed
        )
        self.preview_button: QPushButton | None = None
        self.live_button: QPushButton | None = None

        self.setWindowTitle("Racing Game Telemetry HUB")
        self.resize(980, 560)
        self.setMinimumSize(840, 460)
        self.setStyleSheet(
            "QWidget#widgetCard {"
            "background: transparent;"
            "border: 1px solid #30363d;"
            "border-radius: 8px;"
            "}"
            "QCheckBox#widgetCardTitle {"
            "font-weight: 700;"
            "}"
            "QGroupBox {"
            "font-weight: 700;"
            "}"
        )

        self.setCentralWidget(self._build_central_widget())
        self._create_overlay_widgets()
        if self.game_selector is not None:
            self.game_selector.currentIndexChanged.connect(
                self._handle_game_changed
            )
        self._sync_preview_vehicle_style()
        self._apply_widget_availability()
        for instance_id in (
            "main_preview",
            "fuel_preview",
            "timing_preview",
            "laps_comparison_preview",
            "phantom_lap_preview",
            "gear_rpm_preview",
            "standings_preview",
            "relatives_preview",
            "tyres_damage_preview",
            "track_map_preview",
            "weather_preview",
            "race_flag_preview",
            "ers_preview",
            "drs_preview",
        ):
            widget = self.widget_manager.get(instance_id)
            if widget is not None:
                self.event_bus.subscribe(
                    TELEMETRY_UPDATED_EVENT,
                    widget.update_data,
                )
                if instance_id == "phantom_lap_preview":
                    write_phantom_debug(
                        "main window subscribed Phantom Lap to telemetry updates"
                    )
        if self._start_udp_listener_on_launch:
            self._start_selected_telemetry_source()
        else:
            self.statusBar().showMessage("Ready")

    def _build_central_widget(self) -> QWidget:
        container = QWidget(self)
        layout = QVBoxLayout(container)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(14)

        game_selector = self._build_hidden_game_selector(container)
        layout.addWidget(game_selector)

        settings = QHBoxLayout()
        settings.setSpacing(16)
        settings.addWidget(self._build_game_group(container))
        right_column = QVBoxLayout()
        right_column.setSpacing(10)
        right_column.addWidget(self._build_widgets_group(container), stretch=1)
        udp_group = self._build_udp_group(container)
        self.udp_group = udp_group
        right_column.addWidget(udp_group)
        settings.addLayout(right_column, stretch=1)
        layout.addLayout(settings, stretch=1)
        layout.addLayout(self._build_actions(container))

        return container

    def _build_hidden_game_selector(self, parent: QWidget) -> QComboBox:
        game_selector = QComboBox(parent)
        game_selector.addItem(GAME_NAMES[F1_25_GAME], F1_25_GAME)
        game_selector.addItem(GAME_NAMES[IRACING_GAME], IRACING_GAME)
        game_selector.addItem(GAME_NAMES[LMU_GAME], LMU_GAME)
        if self.saved_layout is not None:
            index = game_selector.findData(self.saved_layout.game)
            if index >= 0:
                game_selector.setCurrentIndex(index)
        self.game_selector = game_selector
        game_selector.setVisible(False)
        return game_selector

    def _build_game_group(self, parent: QWidget) -> QWidget:
        column = QWidget(parent)
        column.setObjectName("gameIconColumn")
        column.setFixedWidth(GAME_ICON_WIDTH)
        layout = QVBoxLayout(column)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        for game in sorted(GAME_NAMES, key=lambda key: GAME_NAMES[key].casefold()):
            button = QPushButton(column)
            button.setObjectName(f"gameIcon_{game}")
            button.setToolTip(GAME_NAMES[game])
            button.setCheckable(True)
            button.setFixedSize(GAME_ICON_WIDTH, GAME_ICON_HEIGHT)
            button.setIcon(self._game_icon(game))
            button.setIconSize(QSize(GAME_ICON_WIDTH - 16, GAME_ICON_HEIGHT - 12))
            button.clicked.connect(
                lambda checked=False, target=game: self._select_game(target)
            )
            layout.addWidget(button)
            self.game_buttons[game] = button
        layout.addStretch(1)
        self._sync_game_icon_selection()
        return column

    def _build_widgets_group(self, parent: QWidget) -> QGroupBox:
        group = QGroupBox("Widgets", parent)
        layout = QGridLayout(group)
        self.widgets_grid_layout = layout
        layout.setContentsMargins(10, 12, 10, 10)
        layout.setHorizontalSpacing(12)
        layout.setVerticalSpacing(12)

        brake_throttle, brake_edit, brake_lock = self._build_widget_row(
            group,
            "Brake / Throttle",
            BrakeThrottleWidget.widget_id,
            "main_preview",
            self._set_brake_throttle_visible,
            self._set_brake_throttle_locked,
        )
        self.brake_throttle_checkbox = brake_throttle
        self.brake_edit_button = brake_edit
        self.brake_lock_button = brake_lock

        fuel, fuel_edit, fuel_lock = self._build_widget_row(
            group,
            "Fuel",
            FuelWidget.widget_id,
            "fuel_preview",
            self._set_fuel_visible,
            self._set_fuel_locked,
        )
        self.fuel_checkbox = fuel
        self.fuel_edit_button = fuel_edit
        self.fuel_lock_button = fuel_lock

        timing, timing_edit, timing_lock = self._build_widget_row(
            group,
            "Timing",
            TimingWidget.widget_id,
            "timing_preview",
            self._set_timing_visible,
            self._set_timing_locked,
        )
        self.timing_checkbox = timing
        self.timing_edit_button = timing_edit
        self.timing_lock_button = timing_lock

        laps_comparison, laps_comparison_edit, laps_comparison_lock = (
            self._build_widget_row(
                group,
                "Laps Comparison",
                LapsComparisonWidget.widget_id,
                "laps_comparison_preview",
                self._set_laps_comparison_visible,
                self._set_laps_comparison_locked,
            )
        )
        self.laps_comparison_checkbox = laps_comparison
        self.laps_comparison_edit_button = laps_comparison_edit
        self.laps_comparison_lock_button = laps_comparison_lock

        phantom_lap, phantom_lap_edit, phantom_lap_lock = (
            self._build_widget_row(
                group,
                "Phantom Lap",
                PhantomLapWidget.widget_id,
                "phantom_lap_preview",
                self._set_phantom_lap_visible,
                self._set_phantom_lap_locked,
            )
        )
        self.phantom_lap_checkbox = phantom_lap
        self.phantom_lap_edit_button = phantom_lap_edit
        self.phantom_lap_lock_button = phantom_lap_lock

        gear_rpm, gear_rpm_edit, gear_rpm_lock = self._build_widget_row(
            group,
            "Gear / RPM / Speed",
            GearRpmWidget.widget_id,
            "gear_rpm_preview",
            self._set_gear_rpm_visible,
            self._set_gear_rpm_locked,
        )
        self.gear_rpm_checkbox = gear_rpm
        self.gear_rpm_edit_button = gear_rpm_edit
        self.gear_rpm_lock_button = gear_rpm_lock

        standings, standings_edit, standings_lock = self._build_widget_row(
            group,
            "Standings",
            StandingsWidget.widget_id,
            "standings_preview",
            self._set_standings_visible,
            self._set_standings_locked,
        )
        self.standings_checkbox = standings
        self.standings_edit_button = standings_edit
        self.standings_lock_button = standings_lock

        relatives, relatives_edit, relatives_lock = self._build_widget_row(
            group,
            "Relatives",
            RelativesWidget.widget_id,
            "relatives_preview",
            self._set_relatives_visible,
            self._set_relatives_locked,
        )
        self.relatives_checkbox = relatives
        self.relatives_edit_button = relatives_edit
        self.relatives_lock_button = relatives_lock

        tyres_damage, tyres_damage_edit, tyres_damage_lock = (
            self._build_widget_row(
                group,
                "Tyres / Damage",
                TyresDamageWidget.widget_id,
                "tyres_damage_preview",
                self._set_tyres_damage_visible,
                self._set_tyres_damage_locked,
            )
        )
        self.tyres_damage_checkbox = tyres_damage
        self.tyres_damage_edit_button = tyres_damage_edit
        self.tyres_damage_lock_button = tyres_damage_lock

        track_map, track_map_edit, track_map_lock = self._build_widget_row(
            group,
            "Track Map",
            TrackMapWidget.widget_id,
            "track_map_preview",
            self._set_track_map_visible,
            self._set_track_map_locked,
        )
        self.track_map_checkbox = track_map
        self.track_map_edit_button = track_map_edit
        self.track_map_lock_button = track_map_lock

        weather, weather_edit, weather_lock = self._build_widget_row(
            group,
            "Weather",
            WeatherWidget.widget_id,
            "weather_preview",
            self._set_weather_visible,
            self._set_weather_locked,
        )
        self.weather_checkbox = weather
        self.weather_edit_button = weather_edit
        self.weather_lock_button = weather_lock

        race_flag, race_flag_edit, race_flag_lock = self._build_widget_row(
            group,
            "Race Flags",
            RaceFlagWidget.widget_id,
            "race_flag_preview",
            self._set_race_flag_visible,
            self._set_race_flag_locked,
        )
        self.race_flag_checkbox = race_flag
        self.race_flag_edit_button = race_flag_edit
        self.race_flag_lock_button = race_flag_lock

        system_clock, system_clock_edit, system_clock_lock = (
            self._build_widget_row(
                group,
                "System Clock",
                SystemClockWidget.widget_id,
                "system_clock_preview",
                self._set_system_clock_visible,
                self._set_system_clock_locked,
            )
        )
        self.system_clock_checkbox = system_clock
        self.system_clock_edit_button = system_clock_edit
        self.system_clock_lock_button = system_clock_lock

        ers, ers_edit, ers_lock = self._build_widget_row(
            group,
            "ERS",
            ErsWidget.widget_id,
            "ers_preview",
            self._set_ers_visible,
            self._set_ers_locked,
        )
        self.ers_checkbox = ers
        self.ers_edit_button = ers_edit
        self.ers_lock_button = ers_lock

        drs, drs_edit, drs_lock = self._build_widget_row(
            group,
            "DRS",
            DrsWidget.widget_id,
            "drs_preview",
            self._set_drs_visible,
            self._set_drs_locked,
        )
        self.drs_checkbox = drs
        self.drs_edit_button = drs_edit
        self.drs_lock_button = drs_lock

        cards = (
            brake_throttle.parentWidget(),
            fuel.parentWidget(),
            timing.parentWidget(),
            laps_comparison.parentWidget(),
            phantom_lap.parentWidget(),
            gear_rpm.parentWidget(),
            standings.parentWidget(),
            relatives.parentWidget(),
            tyres_damage.parentWidget(),
            track_map.parentWidget(),
            weather.parentWidget(),
            race_flag.parentWidget(),
            system_clock.parentWidget(),
            ers.parentWidget(),
            drs.parentWidget(),
        )
        self.widget_row_order = list(self.widget_rows)
        for index, card in enumerate(cards):
            layout.addWidget(
                card,
                index // WIDGET_CARD_COLUMNS,
                index % WIDGET_CARD_COLUMNS,
            )
        for column in range(WIDGET_CARD_COLUMNS):
            layout.setColumnStretch(column, 1)

        return group

    def _build_widget_row(
        self,
        parent: QWidget,
        label: str,
        widget_id: str,
        instance_id: str,
        visibility_handler,
        lock_handler,
    ) -> tuple[QCheckBox, QPushButton, QPushButton]:
        row = QWidget(parent)
        row.setObjectName("widgetCard")
        row.setMinimumHeight(WIDGET_CARD_HEIGHT)
        row.setMaximumHeight(WIDGET_CARD_HEIGHT)
        row_layout = QVBoxLayout(row)
        row_layout.setContentsMargins(10, 8, 10, 8)
        row_layout.setSpacing(7)

        checkbox = QCheckBox(label, row)
        checkbox.setObjectName("widgetCardTitle")
        checkbox.setChecked(self._saved_widget_visibility(widget_id))
        checkbox.toggled.connect(visibility_handler)

        edit_button = QPushButton("Edit", row)
        edit_button.clicked.connect(
            lambda checked=False, target=instance_id, title=label: self._edit_widget(
                target,
                title,
            )
        )

        lock_button = QPushButton(row)
        lock_button.setCheckable(True)
        lock_button.setChecked(self._saved_widget_locked(widget_id))
        self._update_lock_button(lock_button, lock_button.isChecked())
        lock_button.toggled.connect(lock_handler)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        buttons.addStretch(1)
        buttons.addWidget(edit_button)
        buttons.addWidget(lock_button)
        buttons.addStretch(1)

        row_layout.addWidget(checkbox, alignment=Qt.AlignmentFlag.AlignCenter)
        row_layout.addLayout(buttons)
        self.widget_rows[instance_id] = row
        return checkbox, edit_button, lock_button

    def _build_udp_group(self, parent: QWidget) -> QGroupBox:
        group = QGroupBox("UDP Configuration", parent)
        layout = QFormLayout(group)

        host_input = QLineEdit(self._current_layout().udp_host, group)

        port_input = QSpinBox(group)
        port_input.setRange(1, 65535)
        port_input.setValue(self._current_layout().udp_port)

        self.host_input = host_input
        self.port_input = port_input

        layout.addRow("Host", host_input)
        layout.addRow("Port", port_input)

        return group

    def _create_overlay_widgets(self) -> None:
        definitions = self._widget_definitions()
        for instance_id, widget_class, default_geometry in definitions:
            widget = self.widget_manager.create(
                widget_class.widget_id,
                instance_id=instance_id,
            )
            widget.apply_customization(
                self._saved_widget_customization(widget_class.widget_id)
            )
            saved_geometry = self._saved_widget_geometry(widget_class.widget_id)
            if (
                widget_class is BrakeThrottleWidget
                and saved_geometry is not None
                and saved_geometry.size()
                in (QSize(380, 192), QSize(430, 150), QSize(500, 150))
            ):
                saved_geometry = QRect(
                    saved_geometry.x(),
                    saved_geometry.y(),
                    default_geometry.width(),
                    default_geometry.height(),
                )
            if (
                widget_class is TimingWidget
                and saved_geometry is not None
                and saved_geometry.width() / saved_geometry.height() < 3.0
            ):
                saved_geometry = QRect(
                    saved_geometry.x(),
                    saved_geometry.y(),
                    default_geometry.width(),
                    default_geometry.height(),
                )
            self.overlay_window.add_widget(
                instance_id,
                widget,
                saved_geometry or default_geometry,
            )
            self.overlay_window.set_widget_visible(
                instance_id,
                self._saved_widget_visibility(widget_class.widget_id),
            )
            self.overlay_window.set_widget_locked(
                instance_id,
                self._saved_widget_locked(widget_class.widget_id),
            )

    def _widget_definitions(self):
        return (
            (
                "main_preview",
                BrakeThrottleWidget,
                self._default_brake_geometry(),
            ),
            ("fuel_preview", FuelWidget, self._default_fuel_geometry()),
            ("timing_preview", TimingWidget, self._default_timing_geometry()),
            (
                "laps_comparison_preview",
                LapsComparisonWidget,
                self._default_laps_comparison_geometry(),
            ),
            (
                "phantom_lap_preview",
                PhantomLapWidget,
                self._default_phantom_lap_geometry(),
            ),
            (
                "gear_rpm_preview",
                GearRpmWidget,
                self._default_gear_rpm_geometry(),
            ),
            (
                "standings_preview",
                StandingsWidget,
                self._default_standings_geometry(),
            ),
            (
                "relatives_preview",
                RelativesWidget,
                self._default_relatives_geometry(),
            ),
            (
                "tyres_damage_preview",
                TyresDamageWidget,
                self._default_tyres_damage_geometry(),
            ),
            (
                "track_map_preview",
                TrackMapWidget,
                self._default_track_map_geometry(),
            ),
            (
                "weather_preview",
                WeatherWidget,
                self._default_weather_geometry(),
            ),
            (
                "race_flag_preview",
                RaceFlagWidget,
                self._default_race_flag_geometry(),
            ),
            (
                "system_clock_preview",
                SystemClockWidget,
                self._default_system_clock_geometry(),
            ),
            (
                "ers_preview",
                ErsWidget,
                self._default_ers_geometry(),
            ),
            (
                "drs_preview",
                DrsWidget,
                self._default_drs_geometry(),
            ),
        )

    def _build_actions(self, parent: QWidget) -> QHBoxLayout:
        layout = QHBoxLayout()
        layout.addStretch(1)

        enable_preview = QPushButton("Enable Preview", parent)
        enable_preview.setCheckable(True)
        enable_preview.toggled.connect(self._toggle_overlay)
        self.preview_button = enable_preview

        enable_live = QPushButton("Enable Live Overlay", parent)
        enable_live.setCheckable(True)
        enable_live.toggled.connect(self._toggle_live_overlay)
        self.live_button = enable_live

        save_layout = QPushButton("Save Layout", parent)
        save_layout.clicked.connect(self._save_layout)

        layout.addWidget(enable_preview)
        layout.addWidget(enable_live)
        layout.addWidget(save_layout)

        return layout

    def _game_icon(self, game: str) -> QIcon:
        path = (
            Path(__file__).resolve().parent.parent
            / "images"
            / "games-icon"
            / GAME_ICON_FILES[game]
        )
        return QIcon(str(path))

    def _select_game(self, game: str) -> None:
        if self.game_selector is None:
            return
        index = self.game_selector.findData(game)
        if index >= 0:
            self.game_selector.setCurrentIndex(index)

    def _sync_game_icon_selection(self) -> None:
        selected = self._selected_game()
        for game, button in self.game_buttons.items():
            active = game == selected
            button.setChecked(active)
            effect = button.graphicsEffect()
            if not isinstance(effect, QGraphicsOpacityEffect):
                effect = QGraphicsOpacityEffect(button)
                button.setGraphicsEffect(effect)
            effect.setOpacity(1.0 if active else 0.42)
            button.setStyleSheet(
                "QPushButton {"
                "background: #151b23;"
                f"border: {'2px solid #38bdf8' if active else '1px solid #30363d'};"
                "border-radius: 8px;"
                "padding: 4px;"
                "}"
                "QPushButton:hover {"
                "border: 2px solid #58a6ff;"
                "}"
            )

    def _current_layout(self) -> SimulatorLayout:
        if self.saved_layout is None:
            return SimulatorLayout()
        return self.saved_layout.layout_for_game(self._selected_game())

    def _saved_layout_profiles(self) -> dict[str, SimulatorLayout]:
        if self.saved_layout is None:
            return {}
        if self.saved_layout.layouts:
            return dict(self.saved_layout.layouts)
        return {
            self.saved_layout.game: SimulatorLayout.from_layout_file(
                self.saved_layout
            )
        }

    def _saved_widget_geometry(self, widget_id: str) -> QRect | None:
        layout = self._current_layout()
        if not layout.widgets:
            return None

        for widget_layout in layout.widgets:
            if widget_layout.widget_id == widget_id:
                geometry = QRect(
                    widget_layout.x,
                    widget_layout.y,
                    widget_layout.width,
                    widget_layout.height,
                )
                saved_width = layout.screen_width
                saved_height = layout.screen_height
                if (
                    saved_width > 0
                    and saved_height > 0
                    and (
                        saved_width != self.screen_geometry.width()
                        or saved_height != self.screen_geometry.height()
                    )
                ):
                    geometry = QRect(
                        round(
                            geometry.x()
                            * self.screen_geometry.width()
                            / saved_width
                        ),
                        round(
                            geometry.y()
                            * self.screen_geometry.height()
                            / saved_height
                        ),
                        round(
                            geometry.width()
                            * self.screen_geometry.width()
                            / saved_width
                        ),
                        round(
                            geometry.height()
                            * self.screen_geometry.height()
                            / saved_height
                        ),
                    )
                return geometry

        return None

    def _saved_widget_visibility(self, widget_id: str) -> bool:
        layout = self._current_layout()
        if not layout.widgets:
            return True

        for widget_layout in layout.widgets:
            if widget_layout.widget_id == widget_id:
                return widget_layout.visible

        return True

    def _saved_widget_locked(self, widget_id: str) -> bool:
        layout = self._current_layout()
        if not layout.widgets:
            return False

        for widget_layout in layout.widgets:
            if widget_layout.widget_id == widget_id:
                return widget_layout.locked

        return False

    def _saved_widget_customization(self, widget_id: str) -> dict:
        layout = self._current_layout()
        if not layout.widgets:
            return {}

        for widget_layout in layout.widgets:
            if widget_layout.widget_id == widget_id:
                return dict(widget_layout.customization)

        return {}

    def _apply_saved_layout_for_selected_game(self) -> None:
        layout = self._current_layout()
        if self.host_input is not None:
            self.host_input.setText(layout.udp_host)
        if self.port_input is not None:
            self.port_input.setValue(layout.udp_port)

        for instance_id, widget_class, default_geometry in self._widget_definitions():
            widget_id = widget_class.widget_id
            geometry = self._saved_widget_geometry(widget_id)
            if (
                widget_class is TimingWidget
                and geometry is not None
                and geometry.width() / geometry.height() < 3.0
            ):
                geometry = QRect(
                    geometry.x(),
                    geometry.y(),
                    default_geometry.width(),
                    default_geometry.height(),
                )
            self.overlay_window.set_widget_geometry(
                instance_id,
                geometry or default_geometry,
            )
            widget = self.widget_manager.get(instance_id)
            if widget is not None:
                widget.apply_customization(
                    self._saved_widget_customization(widget_id)
                )

            visible = self._saved_widget_visibility(widget_id)
            locked = self._saved_widget_locked(widget_id)
            checkbox = self.widget_rows[instance_id].findChild(QCheckBox)
            if checkbox is not None:
                checkbox.setChecked(visible)
            lock_button = self._lock_button_for_instance(instance_id)
            if lock_button is not None:
                lock_button.setChecked(locked)
                self._update_lock_button(lock_button, locked)
            self.overlay_window.set_widget_locked(instance_id, locked)

    def _lock_button_for_instance(self, instance_id: str) -> QPushButton | None:
        return {
            "main_preview": self.brake_lock_button,
            "fuel_preview": self.fuel_lock_button,
            "timing_preview": self.timing_lock_button,
            "laps_comparison_preview": self.laps_comparison_lock_button,
            "phantom_lap_preview": self.phantom_lap_lock_button,
            "gear_rpm_preview": self.gear_rpm_lock_button,
            "standings_preview": self.standings_lock_button,
            "relatives_preview": self.relatives_lock_button,
            "tyres_damage_preview": self.tyres_damage_lock_button,
            "track_map_preview": self.track_map_lock_button,
            "weather_preview": self.weather_lock_button,
            "race_flag_preview": self.race_flag_lock_button,
            "system_clock_preview": self.system_clock_lock_button,
            "ers_preview": self.ers_lock_button,
            "drs_preview": self.drs_lock_button,
        }.get(instance_id)

    def _save_layout(self) -> None:
        geometry = self.overlay_window.widget_geometry("main_preview")
        if geometry is None:
            return

        game = "f1_25"
        if self.game_selector is not None:
            game = str(self.game_selector.currentData())

        udp_host = "127.0.0.1"
        if self.host_input is not None:
            udp_host = self.host_input.text()

        udp_port = 20777
        if self.port_input is not None:
            udp_port = self.port_input.value()

        simulator_layout = SimulatorLayout(
            refresh_rate=60,
            udp_host=udp_host,
            udp_port=udp_port,
            screen_width=self.screen_geometry.width(),
            screen_height=self.screen_geometry.height(),
            widgets=[
                WidgetLayout(
                    widget_id=BrakeThrottleWidget.widget_id,
                    x=geometry.x(),
                    y=geometry.y(),
                    width=geometry.width(),
                    height=geometry.height(),
                    visible=self._brake_throttle_visible(),
                    locked=self._brake_throttle_locked(),
                    customization=self._widget_customization("main_preview"),
                ),
                self._fuel_widget_layout(),
                self._timing_widget_layout(),
                self._laps_comparison_widget_layout(),
                self._phantom_lap_widget_layout(),
                self._gear_rpm_widget_layout(),
                self._standings_widget_layout(),
                self._relatives_widget_layout(),
                self._tyres_damage_widget_layout(),
                self._track_map_widget_layout(),
                self._weather_widget_layout(),
                self._race_flag_widget_layout(),
                self._system_clock_widget_layout(),
                self._ers_widget_layout(),
                self._drs_widget_layout(),
            ],
        )
        layouts = self._saved_layout_profiles()
        layouts[game] = simulator_layout
        layout_file = LayoutFile(
            game=game,
            refresh_rate=simulator_layout.refresh_rate,
            udp_host=simulator_layout.udp_host,
            udp_port=simulator_layout.udp_port,
            screen_width=simulator_layout.screen_width,
            screen_height=simulator_layout.screen_height,
            widgets=list(simulator_layout.widgets),
            layouts=layouts,
        )

        if game == F1_25_GAME and not self._apply_udp_configuration(
            udp_host,
            udp_port,
        ):
            return

        try:
            self.layout_manager.save(layout_file)
        except OSError as error:
            LOGGER.exception("Unable to save layout")
            self.statusBar().showMessage(f"Unable to save layout: {error}")
            return

        self.saved_layout = layout_file
        self.statusBar().showMessage("Layout saved")

    def _apply_udp_configuration(self, host: str, port: int) -> bool:
        host = host.strip()
        if not host:
            self.statusBar().showMessage("UDP host cannot be empty")
            return False

        current_listener = self.udp_listener
        if (
            current_listener is not None
            and current_listener.is_running
            and current_listener.host == host
            and current_listener.port == port
        ):
            return True

        previous_configuration: tuple[str, int] | None = None
        if current_listener is not None:
            previous_configuration = (current_listener.host, current_listener.port)
            current_listener.stop()

        replacement = UdpListener(host, port, self.packet_parser.process)
        try:
            replacement.start()
        except OSError as error:
            LOGGER.exception("Unable to apply UDP configuration")
            self.statusBar().showMessage(f"UDP configuration failed: {error}")
            self._restore_udp_listener(previous_configuration)
            return False

        self.udp_listener = replacement
        self.real_telemetry_active = False
        self.telemetry_timeout_timer.stop()
        if self.preview_mode_active:
            self.telemetry_state = "PREVIEW"
            self.preview_provider.start()
        elif self.live_overlay_enabled:
            self.telemetry_state = "WAITING_FOR_DATA"
            self.overlay_window.hide()
        else:
            self.telemetry_state = "IDLE"
        LOGGER.info("UDP configuration changed to %s:%s", host, replacement.bound_port)
        return True

    def _restore_udp_listener(
        self,
        configuration: tuple[str, int] | None,
    ) -> None:
        if configuration is None:
            self.udp_listener = None
            return

        host, port = configuration
        listener = UdpListener(host, port, self.packet_parser.process)
        try:
            listener.start()
        except OSError:
            LOGGER.exception("Unable to restore previous UDP configuration")
            self.udp_listener = None
            return
        self.udp_listener = listener

    def _toggle_overlay(self, enabled: bool) -> None:
        if enabled:
            if self.live_button is not None and self.live_button.isChecked():
                self.live_button.setChecked(False)
            self.preview_mode_active = True
            self.live_overlay_enabled = False
            self.real_telemetry_active = False
            self.telemetry_timeout_timer.stop()
            self.telemetry_state = "PREVIEW"
            self._sync_preview_vehicle_style()
            self.preview_provider.start()
            self.preview_provider.publish_snapshot()
            self.overlay_window.set_widget_visible(
                "race_flag_preview",
                self._race_flag_visible()
                and self._widget_is_available("race_flag_preview"),
            )
            self._show_overlay()
            return

        self.preview_mode_active = False
        self.preview_provider.stop()
        if not self.live_overlay_enabled:
            self.overlay_window.hide()
            self.telemetry_state = "IDLE"

        if self.preview_button is not None:
            self.preview_button.setText("Enable Preview")
        self.statusBar().showMessage("Overlay preview disabled")

    def _show_overlay(self) -> None:
        self.overlay_window.show_overlay()
        if self.preview_button is not None:
            self.preview_button.setText("Disable Preview")
        self.statusBar().showMessage(
            "Overlay preview enabled - drag unlocked widgets to position them"
        )

    def _toggle_live_overlay(self, enabled: bool) -> None:
        if enabled:
            if self.preview_button is not None and self.preview_button.isChecked():
                self.preview_button.setChecked(False)
            self.preview_mode_active = False
            self.live_overlay_enabled = True
            self.real_telemetry_active = False
            self.preview_provider.stop()
            self.telemetry_timeout_timer.stop()
            self.telemetry_state = "WAITING_FOR_DATA"
            self.overlay_window.hide()
            if self.live_button is not None:
                self.live_button.setText("Disable Live Overlay")
            game_name = GAME_NAMES.get(self._selected_game(), "game")
            self.statusBar().showMessage(
                f"Live overlay enabled - waiting for {game_name} telemetry"
            )
            return

        self.live_overlay_enabled = False
        self.real_telemetry_active = False
        self.telemetry_timeout_timer.stop()
        if not self.preview_mode_active:
            self.overlay_window.hide()
            self.telemetry_state = "IDLE"
        if self.live_button is not None:
            self.live_button.setText("Enable Live Overlay")
        self.statusBar().showMessage("Live overlay disabled")

    @Slot(str, QRect)
    def _handle_overlay_geometry_changed(
        self,
        instance_id: str,
        geometry: QRect,
    ) -> None:
        self.statusBar().showMessage(
            f"{instance_id}: {geometry.x()}, {geometry.y()} "
            f"({geometry.width()} x {geometry.height()})"
        )

    def _default_brake_geometry(self) -> QRect:
        return QRect(
            40,
            max(40, self.screen_geometry.height() - 210),
            570,
            150,
        )

    def _default_fuel_geometry(self) -> QRect:
        return QRect(
            max(40, self.screen_geometry.width() - 340),
            40,
            300,
            140,
        )

    def _default_timing_geometry(self) -> QRect:
        return QRect(
            max(40, round((self.screen_geometry.width() - 760) / 2)),
            240,
            760,
            150,
        )

    def _default_laps_comparison_geometry(self) -> QRect:
        return QRect(
            max(40, round((self.screen_geometry.width() - 520) / 2)),
            405,
            520,
            240,
        )

    def _default_phantom_lap_geometry(self) -> QRect:
        return QRect(
            max(40, round((self.screen_geometry.width() - 640) / 2)),
            405,
            640,
            260,
        )

    def _default_gear_rpm_geometry(self) -> QRect:
        return QRect(
            max(40, round((self.screen_geometry.width() - 430) / 2)),
            max(40, self.screen_geometry.height() - 210),
            430,
            150,
        )

    def _default_standings_geometry(self) -> QRect:
        return QRect(
            40,
            40,
            590,
            360,
        )

    def _default_relatives_geometry(self) -> QRect:
        return QRect(
            max(40, self.screen_geometry.width() - 300),
            440,
            260,
            260,
        )

    def _default_tyres_damage_geometry(self) -> QRect:
        return QRect(
            max(40, self.screen_geometry.width() - 540),
            max(40, self.screen_geometry.height() - 460),
            500,
            420,
        )

    def _default_track_map_geometry(self) -> QRect:
        return QRect(
            max(40, self.screen_geometry.width() - 340),
            210,
            300,
            300,
        )

    def _default_weather_geometry(self) -> QRect:
        return QRect(
            max(40, self.screen_geometry.width() - 340),
            530,
            300,
            190,
        )

    def _default_race_flag_geometry(self) -> QRect:
        return QRect(
            max(40, round((self.screen_geometry.width() - 430) / 2)),
            40,
            430,
            110,
        )

    def _default_system_clock_geometry(self) -> QRect:
        return QRect(
            max(40, self.screen_geometry.width() - 280),
            40,
            240,
            72,
        )

    def _default_ers_geometry(self) -> QRect:
        return QRect(
            40,
            max(40, self.screen_geometry.height() - 340),
            150,
            300,
        )

    def _default_drs_geometry(self) -> QRect:
        return QRect(
            max(40, self.screen_geometry.width() - 160),
            max(40, self.screen_geometry.height() - 180),
            120,
            120,
        )

    def _set_brake_throttle_visible(self, visible: bool) -> None:
        self.overlay_window.set_widget_visible(
            "main_preview",
            visible and self._widget_is_available("main_preview"),
        )

    def _brake_throttle_visible(self) -> bool:
        if self.brake_throttle_checkbox is None:
            return True
        return self.brake_throttle_checkbox.isChecked()

    def _set_brake_throttle_locked(self, locked: bool) -> None:
        self._set_widget_locked(
            "main_preview",
            self.brake_lock_button,
            locked,
        )

    def _brake_throttle_locked(self) -> bool:
        return bool(
            self.brake_lock_button and self.brake_lock_button.isChecked()
        )

    def _set_fuel_visible(self, visible: bool) -> None:
        self.overlay_window.set_widget_visible("fuel_preview", visible)

    def _fuel_visible(self) -> bool:
        if self.fuel_checkbox is None:
            return True
        return self.fuel_checkbox.isChecked()

    def _fuel_widget_layout(self) -> WidgetLayout:
        geometry = self.overlay_window.widget_geometry("fuel_preview")
        if geometry is None:
            raise RuntimeError("Fuel widget is not available in the overlay.")

        return WidgetLayout(
            widget_id=FuelWidget.widget_id,
            x=geometry.x(),
            y=geometry.y(),
            width=geometry.width(),
            height=geometry.height(),
            visible=self._fuel_visible(),
            locked=self._fuel_locked(),
            customization=self._widget_customization("fuel_preview"),
        )

    def _set_fuel_locked(self, locked: bool) -> None:
        self._set_widget_locked(
            "fuel_preview",
            self.fuel_lock_button,
            locked,
        )

    def _fuel_locked(self) -> bool:
        return bool(self.fuel_lock_button and self.fuel_lock_button.isChecked())

    def _set_timing_visible(self, visible: bool) -> None:
        self.overlay_window.set_widget_visible("timing_preview", visible)

    def _timing_visible(self) -> bool:
        if self.timing_checkbox is None:
            return True
        return self.timing_checkbox.isChecked()

    def _timing_widget_layout(self) -> WidgetLayout:
        geometry = self.overlay_window.widget_geometry("timing_preview")
        if geometry is None:
            raise RuntimeError("Timing widget is not available in the overlay.")

        return WidgetLayout(
            widget_id=TimingWidget.widget_id,
            x=geometry.x(),
            y=geometry.y(),
            width=geometry.width(),
            height=geometry.height(),
            visible=self._timing_visible(),
            locked=self._timing_locked(),
            customization=self._widget_customization("timing_preview"),
        )

    def _edit_widget(self, instance_id: str, title: str) -> None:
        widget = self.widget_manager.get(instance_id)
        if widget is None:
            return
        dialog = WidgetCustomizationDialog(widget, title, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.statusBar().showMessage(f"{title} appearance updated")

    def _widget_customization(self, instance_id: str) -> dict:
        widget = self.widget_manager.get(instance_id)
        return widget.customization() if widget is not None else {}

    def _set_timing_locked(self, locked: bool) -> None:
        self._set_widget_locked(
            "timing_preview",
            self.timing_lock_button,
            locked,
        )

    def _timing_locked(self) -> bool:
        return bool(
            self.timing_lock_button and self.timing_lock_button.isChecked()
        )

    def _set_laps_comparison_visible(self, visible: bool) -> None:
        self.overlay_window.set_widget_visible(
            "laps_comparison_preview",
            visible and self._widget_is_available("laps_comparison_preview"),
        )

    def _laps_comparison_visible(self) -> bool:
        if self.laps_comparison_checkbox is None:
            return True
        return self.laps_comparison_checkbox.isChecked()

    def _laps_comparison_widget_layout(self) -> WidgetLayout:
        geometry = self.overlay_window.widget_geometry("laps_comparison_preview")
        if geometry is None:
            raise RuntimeError(
                "Laps comparison widget is not available in the overlay."
            )

        return WidgetLayout(
            widget_id=LapsComparisonWidget.widget_id,
            x=geometry.x(),
            y=geometry.y(),
            width=geometry.width(),
            height=geometry.height(),
            visible=self._laps_comparison_visible(),
            locked=self._laps_comparison_locked(),
            customization=self._widget_customization("laps_comparison_preview"),
        )

    def _set_laps_comparison_locked(self, locked: bool) -> None:
        self._set_widget_locked(
            "laps_comparison_preview",
            self.laps_comparison_lock_button,
            locked,
        )

    def _laps_comparison_locked(self) -> bool:
        return bool(
            self.laps_comparison_lock_button
            and self.laps_comparison_lock_button.isChecked()
        )

    def _set_phantom_lap_visible(self, visible: bool) -> None:
        self.overlay_window.set_widget_visible(
            "phantom_lap_preview",
            visible and self._widget_is_available("phantom_lap_preview"),
        )

    def _phantom_lap_visible(self) -> bool:
        if self.phantom_lap_checkbox is None:
            return True
        return self.phantom_lap_checkbox.isChecked()

    def _phantom_lap_widget_layout(self) -> WidgetLayout:
        geometry = self.overlay_window.widget_geometry("phantom_lap_preview")
        if geometry is None:
            raise RuntimeError(
                "Phantom lap widget is not available in the overlay."
            )

        return WidgetLayout(
            widget_id=PhantomLapWidget.widget_id,
            x=geometry.x(),
            y=geometry.y(),
            width=geometry.width(),
            height=geometry.height(),
            visible=self._phantom_lap_visible(),
            locked=self._phantom_lap_locked(),
            customization=self._widget_customization("phantom_lap_preview"),
        )

    def _set_phantom_lap_locked(self, locked: bool) -> None:
        self._set_widget_locked(
            "phantom_lap_preview",
            self.phantom_lap_lock_button,
            locked,
        )

    def _phantom_lap_locked(self) -> bool:
        return bool(
            self.phantom_lap_lock_button
            and self.phantom_lap_lock_button.isChecked()
        )

    def _set_gear_rpm_visible(self, visible: bool) -> None:
        self.overlay_window.set_widget_visible("gear_rpm_preview", visible)

    def _gear_rpm_visible(self) -> bool:
        if self.gear_rpm_checkbox is None:
            return True
        return self.gear_rpm_checkbox.isChecked()

    def _gear_rpm_widget_layout(self) -> WidgetLayout:
        geometry = self.overlay_window.widget_geometry("gear_rpm_preview")
        if geometry is None:
            raise RuntimeError("Gear/RPM widget is not available in the overlay.")

        return WidgetLayout(
            widget_id=GearRpmWidget.widget_id,
            x=geometry.x(),
            y=geometry.y(),
            width=geometry.width(),
            height=geometry.height(),
            visible=self._gear_rpm_visible(),
            locked=self._gear_rpm_locked(),
            customization=self._widget_customization("gear_rpm_preview"),
        )

    def _set_gear_rpm_locked(self, locked: bool) -> None:
        self._set_widget_locked(
            "gear_rpm_preview",
            self.gear_rpm_lock_button,
            locked,
        )

    def _gear_rpm_locked(self) -> bool:
        return bool(
            self.gear_rpm_lock_button
            and self.gear_rpm_lock_button.isChecked()
        )

    def _set_standings_visible(self, visible: bool) -> None:
        self.overlay_window.set_widget_visible("standings_preview", visible)

    def _standings_visible(self) -> bool:
        if self.standings_checkbox is None:
            return True
        return self.standings_checkbox.isChecked()

    def _standings_widget_layout(self) -> WidgetLayout:
        geometry = self.overlay_window.widget_geometry("standings_preview")
        if geometry is None:
            raise RuntimeError("Standings widget is not available in the overlay.")
        return WidgetLayout(
            widget_id=StandingsWidget.widget_id,
            x=geometry.x(),
            y=geometry.y(),
            width=geometry.width(),
            height=geometry.height(),
            visible=self._standings_visible(),
            locked=self._standings_locked(),
            customization=self._widget_customization("standings_preview"),
        )

    def _set_standings_locked(self, locked: bool) -> None:
        self._set_widget_locked(
            "standings_preview",
            self.standings_lock_button,
            locked,
        )

    def _standings_locked(self) -> bool:
        return bool(
            self.standings_lock_button
            and self.standings_lock_button.isChecked()
        )

    def _set_relatives_visible(self, visible: bool) -> None:
        self.overlay_window.set_widget_visible("relatives_preview", visible)

    def _relatives_visible(self) -> bool:
        if self.relatives_checkbox is None:
            return True
        return self.relatives_checkbox.isChecked()

    def _relatives_widget_layout(self) -> WidgetLayout:
        geometry = self.overlay_window.widget_geometry("relatives_preview")
        if geometry is None:
            raise RuntimeError("Relatives widget is not available in the overlay.")
        return WidgetLayout(
            widget_id=RelativesWidget.widget_id,
            x=geometry.x(),
            y=geometry.y(),
            width=geometry.width(),
            height=geometry.height(),
            visible=self._relatives_visible(),
            locked=self._relatives_locked(),
            customization=self._widget_customization("relatives_preview"),
        )

    def _set_relatives_locked(self, locked: bool) -> None:
        self._set_widget_locked(
            "relatives_preview",
            self.relatives_lock_button,
            locked,
        )

    def _relatives_locked(self) -> bool:
        return bool(
            self.relatives_lock_button
            and self.relatives_lock_button.isChecked()
        )

    def _set_tyres_damage_visible(self, visible: bool) -> None:
        self.overlay_window.set_widget_visible("tyres_damage_preview", visible)

    def _tyres_damage_visible(self) -> bool:
        if self.tyres_damage_checkbox is None:
            return True
        return self.tyres_damage_checkbox.isChecked()

    def _tyres_damage_widget_layout(self) -> WidgetLayout:
        geometry = self.overlay_window.widget_geometry("tyres_damage_preview")
        if geometry is None:
            raise RuntimeError(
                "Tyres/damage widget is not available in the overlay."
            )
        return WidgetLayout(
            widget_id=TyresDamageWidget.widget_id,
            x=geometry.x(),
            y=geometry.y(),
            width=geometry.width(),
            height=geometry.height(),
            visible=self._tyres_damage_visible(),
            locked=self._tyres_damage_locked(),
            customization=self._widget_customization("tyres_damage_preview"),
        )

    def _set_tyres_damage_locked(self, locked: bool) -> None:
        self._set_widget_locked(
            "tyres_damage_preview",
            self.tyres_damage_lock_button,
            locked,
        )

    def _tyres_damage_locked(self) -> bool:
        return bool(
            self.tyres_damage_lock_button
            and self.tyres_damage_lock_button.isChecked()
        )

    def _set_track_map_visible(self, visible: bool) -> None:
        self.overlay_window.set_widget_visible(
            "track_map_preview",
            visible and self._widget_is_available("track_map_preview"),
        )

    def _track_map_visible(self) -> bool:
        if self.track_map_checkbox is None:
            return True
        return self.track_map_checkbox.isChecked()

    def _track_map_widget_layout(self) -> WidgetLayout:
        geometry = self.overlay_window.widget_geometry("track_map_preview")
        if geometry is None:
            raise RuntimeError("Track map widget is not available in the overlay.")
        return WidgetLayout(
            widget_id=TrackMapWidget.widget_id,
            x=geometry.x(),
            y=geometry.y(),
            width=geometry.width(),
            height=geometry.height(),
            visible=self._track_map_visible(),
            locked=self._track_map_locked(),
            customization=self._widget_customization("track_map_preview"),
        )

    def _set_track_map_locked(self, locked: bool) -> None:
        self._set_widget_locked(
            "track_map_preview",
            self.track_map_lock_button,
            locked,
        )

    def _track_map_locked(self) -> bool:
        return bool(
            self.track_map_lock_button
            and self.track_map_lock_button.isChecked()
        )

    def _set_weather_visible(self, visible: bool) -> None:
        self.overlay_window.set_widget_visible(
            "weather_preview",
            visible and self._widget_is_available("weather_preview"),
        )

    def _weather_visible(self) -> bool:
        if self.weather_checkbox is None:
            return True
        return self.weather_checkbox.isChecked()

    def _weather_widget_layout(self) -> WidgetLayout:
        geometry = self.overlay_window.widget_geometry("weather_preview")
        if geometry is None:
            raise RuntimeError("Weather widget is not available in the overlay.")
        return WidgetLayout(
            widget_id=WeatherWidget.widget_id,
            x=geometry.x(),
            y=geometry.y(),
            width=geometry.width(),
            height=geometry.height(),
            visible=self._weather_visible(),
            locked=self._weather_locked(),
            customization=self._widget_customization("weather_preview"),
        )

    def _set_weather_locked(self, locked: bool) -> None:
        self._set_widget_locked(
            "weather_preview",
            self.weather_lock_button,
            locked,
        )

    def _weather_locked(self) -> bool:
        return bool(
            self.weather_lock_button
            and self.weather_lock_button.isChecked()
        )

    def _set_race_flag_visible(self, visible: bool) -> None:
        self.overlay_window.set_widget_visible(
            "race_flag_preview",
            visible
            and self._widget_is_available("race_flag_preview")
            and (
                self.preview_mode_active
                or not self.live_overlay_enabled
                or self.race_flag_active
            ),
        )

    def _race_flag_visible(self) -> bool:
        if self.race_flag_checkbox is None:
            return True
        return self.race_flag_checkbox.isChecked()

    def _race_flag_widget_layout(self) -> WidgetLayout:
        geometry = self.overlay_window.widget_geometry("race_flag_preview")
        if geometry is None:
            raise RuntimeError("Race flag widget is not available in the overlay.")
        return WidgetLayout(
            widget_id=RaceFlagWidget.widget_id,
            x=geometry.x(),
            y=geometry.y(),
            width=geometry.width(),
            height=geometry.height(),
            visible=self._race_flag_visible(),
            locked=self._race_flag_locked(),
            customization=self._widget_customization("race_flag_preview"),
        )

    def _set_race_flag_locked(self, locked: bool) -> None:
        self._set_widget_locked(
            "race_flag_preview",
            self.race_flag_lock_button,
            locked,
        )

    def _race_flag_locked(self) -> bool:
        return bool(
            self.race_flag_lock_button
            and self.race_flag_lock_button.isChecked()
        )

    def _set_system_clock_visible(self, visible: bool) -> None:
        self.overlay_window.set_widget_visible(
            "system_clock_preview",
            visible and self._widget_is_available("system_clock_preview"),
        )

    def _system_clock_visible(self) -> bool:
        if self.system_clock_checkbox is None:
            return True
        return self.system_clock_checkbox.isChecked()

    def _system_clock_widget_layout(self) -> WidgetLayout:
        geometry = self.overlay_window.widget_geometry("system_clock_preview")
        if geometry is None:
            raise RuntimeError("System clock widget is not available.")
        return WidgetLayout(
            widget_id=SystemClockWidget.widget_id,
            x=geometry.x(),
            y=geometry.y(),
            width=geometry.width(),
            height=geometry.height(),
            visible=self._system_clock_visible(),
            locked=self._system_clock_locked(),
            customization=self._widget_customization("system_clock_preview"),
        )

    def _set_system_clock_locked(self, locked: bool) -> None:
        self._set_widget_locked(
            "system_clock_preview",
            self.system_clock_lock_button,
            locked,
        )

    def _system_clock_locked(self) -> bool:
        return bool(
            self.system_clock_lock_button
            and self.system_clock_lock_button.isChecked()
        )

    def _set_ers_visible(self, visible: bool) -> None:
        self.overlay_window.set_widget_visible("ers_preview", visible)

    def _ers_visible(self) -> bool:
        if self.ers_checkbox is None:
            return True
        return self.ers_checkbox.isChecked()

    def _ers_widget_layout(self) -> WidgetLayout:
        geometry = self.overlay_window.widget_geometry("ers_preview")
        if geometry is None:
            raise RuntimeError("ERS widget is not available in the overlay.")
        return WidgetLayout(
            widget_id=ErsWidget.widget_id,
            x=geometry.x(),
            y=geometry.y(),
            width=geometry.width(),
            height=geometry.height(),
            visible=self._ers_visible(),
            locked=self._ers_locked(),
            customization=self._widget_customization("ers_preview"),
        )

    def _set_ers_locked(self, locked: bool) -> None:
        self._set_widget_locked(
            "ers_preview",
            self.ers_lock_button,
            locked,
        )

    def _ers_locked(self) -> bool:
        return bool(
            self.ers_lock_button
            and self.ers_lock_button.isChecked()
        )

    def _set_drs_visible(self, visible: bool) -> None:
        self.overlay_window.set_widget_visible(
            "drs_preview",
            visible and self._widget_is_available("drs_preview"),
        )

    def _drs_visible(self) -> bool:
        if self.drs_checkbox is None:
            return True
        return self.drs_checkbox.isChecked()

    def _drs_widget_layout(self) -> WidgetLayout:
        geometry = self.overlay_window.widget_geometry("drs_preview")
        if geometry is None:
            raise RuntimeError("DRS widget is not available in the overlay.")
        return WidgetLayout(
            widget_id=DrsWidget.widget_id,
            x=geometry.x(),
            y=geometry.y(),
            width=geometry.width(),
            height=geometry.height(),
            visible=self._drs_visible(),
            locked=self._drs_locked(),
            customization=self._widget_customization("drs_preview"),
        )

    def _set_drs_locked(self, locked: bool) -> None:
        self._set_widget_locked(
            "drs_preview",
            self.drs_lock_button,
            locked,
        )

    def _drs_locked(self) -> bool:
        return bool(
            self.drs_lock_button
            and self.drs_lock_button.isChecked()
        )

    def _set_widget_locked(
        self,
        instance_id: str,
        button: QPushButton | None,
        locked: bool,
    ) -> None:
        self._update_lock_button(button, locked)
        try:
            self.overlay_window.set_widget_locked(instance_id, locked)
        except KeyError:
            pass

    @staticmethod
    def _update_lock_button(
        button: QPushButton | None,
        locked: bool,
    ) -> None:
        if button is not None:
            button.setText("Locked" if locked else "Lock")

    def _start_udp_listener(self) -> None:
        layout = self._current_layout()
        self.udp_listener = UdpListener(
            layout.udp_host,
            layout.udp_port,
            self.packet_parser.process,
        )
        try:
            self.udp_listener.start()
        except OSError as error:
            LOGGER.exception("Unable to start UDP listener")
            self.statusBar().showMessage(f"UDP unavailable: {error}")
            return

        self.statusBar().showMessage(
            f"Listening for F1 25 telemetry on "
            f"{layout.udp_host}:{self.udp_listener.bound_port}"
        )

    def _start_lmu_source(self) -> None:
        self.lmu_source = LmuTelemetrySource(self.telemetry_bridge.forward)
        self.lmu_source.start()
        self.statusBar().showMessage(
            "Waiting for Le Mans Ultimate shared-memory telemetry"
        )

    def _start_iracing_source(self) -> None:
        self.iracing_source = IRacingTelemetrySource(
            self.telemetry_bridge.forward
        )
        self.iracing_source.start()
        self.statusBar().showMessage(
            "Waiting for iRacing shared-memory telemetry"
        )

    def _start_selected_telemetry_source(self) -> None:
        self._stop_telemetry_sources()
        selected_game = self._selected_game()
        if selected_game == LMU_GAME:
            self._start_lmu_source()
        elif selected_game == IRACING_GAME:
            self._start_iracing_source()
        else:
            self._start_udp_listener()

    def _stop_telemetry_sources(self) -> None:
        if self.udp_listener is not None:
            self.udp_listener.stop()
            self.udp_listener = None
        if self.lmu_source is not None:
            self.lmu_source.stop()
            self.lmu_source = None
        if self.iracing_source is not None:
            self.iracing_source.stop()
            self.iracing_source = None

    def _selected_game(self) -> str:
        if self.game_selector is None:
            return F1_25_GAME
        return str(self.game_selector.currentData())

    @Slot(int)
    def _handle_game_changed(self, _index: int = -1) -> None:
        self.real_telemetry_active = False
        self.telemetry_timeout_timer.stop()
        self.overlay_window.hide()
        self._sync_game_icon_selection()
        self._sync_preview_vehicle_style()
        self._apply_saved_layout_for_selected_game()
        self._apply_widget_availability()
        if self._start_udp_listener_on_launch:
            self._start_selected_telemetry_source()
        if self.preview_mode_active:
            self._show_overlay()
        elif self.live_overlay_enabled:
            self.telemetry_state = "WAITING_FOR_DATA"

    def _sync_preview_vehicle_style(self) -> None:
        self.preview_provider.set_vehicle_style(
            "touring"
            if self._selected_game() in {IRACING_GAME, LMU_GAME}
            else "formula"
        )

    def _widget_is_available(self, instance_id: str) -> bool:
        available = AVAILABLE_WIDGETS_BY_GAME.get(
            self._selected_game(),
            set(),
        )
        return instance_id in available

    def _apply_widget_availability(self) -> None:
        available = AVAILABLE_WIDGETS_BY_GAME.get(
            self._selected_game(),
            set(),
        )
        for instance_id, row in self.widget_rows.items():
            is_available = instance_id in available
            row.setVisible(is_available)
            checkbox = row.findChild(QCheckBox)
            checked = checkbox.isChecked() if checkbox is not None else True
            self.overlay_window.set_widget_visible(
                instance_id,
                is_available and checked,
            )
        if self.udp_group is not None:
            self.udp_group.setVisible(self._selected_game() == F1_25_GAME)
        if self.widgets_grid_layout is not None:
            visible_index = 0
            for instance_id in self.widget_row_order:
                row = self.widget_rows[instance_id]
                if row.isHidden():
                    continue
                self.widgets_grid_layout.addWidget(
                    row,
                    visible_index // WIDGET_CARD_COLUMNS,
                    visible_index % WIDGET_CARD_COLUMNS,
                )
                visible_index += 1
            self._sync_main_window_height(visible_index)

    def _sync_main_window_height(self, visible_widget_count: int) -> None:
        rows = max(
            1,
            (visible_widget_count + WIDGET_CARD_COLUMNS - 1)
            // WIDGET_CARD_COLUMNS,
        )
        grid_height = rows * WIDGET_CARD_HEIGHT + max(0, rows - 1) * 12
        game_height = len(GAME_NAMES) * GAME_ICON_HEIGHT + (
            max(0, len(GAME_NAMES) - 1) * 10
        )
        desired_height = max(
            460,
            MAIN_WINDOW_BASE_HEIGHT + max(grid_height, game_height),
        )
        self.setMinimumHeight(desired_height)
        if self.height() < desired_height:
            self.resize(self.width(), desired_height)

    @Slot(object)
    def _handle_real_telemetry(self, telemetry: TelemetryData) -> None:
        if not self.live_overlay_enabled:
            return

        if not telemetry.session_active or telemetry.game_paused:
            self.real_telemetry_active = False
            self.telemetry_timeout_timer.stop()
            self.telemetry_state = (
                "PAUSED" if telemetry.game_paused else "WAITING_FOR_SESSION"
            )
            self.overlay_window.hide()
            self.event_bus.publish(TELEMETRY_UPDATED_EVENT, telemetry)
            self.statusBar().showMessage(
                "Game paused - overlay hidden"
                if telemetry.game_paused
                else (
                    f"Waiting for an active "
                    f"{GAME_NAMES.get(self._selected_game(), 'game')} session"
                )
            )
            return

        self.race_flag_active = telemetry.race_flag.active
        self.overlay_window.set_widget_visible(
            "race_flag_preview",
            self._race_flag_visible()
            and self._widget_is_available("race_flag_preview")
            and self.race_flag_active,
        )
        self.overlay_window.set_widget_visible(
            "drs_preview",
            self._drs_visible()
            and self._widget_is_available("drs_preview")
            and telemetry.drs.supported,
        )

        if not self.real_telemetry_active:
            self.real_telemetry_active = True
            self.telemetry_state = "LIVE"
            self.overlay_window.show_overlay()
            game_name = GAME_NAMES.get(self._selected_game(), "game")
            self.statusBar().showMessage(
                f"Receiving live {game_name} telemetry"
            )
            LOGGER.info("Live %s telemetry detected", game_name)

        self.telemetry_timeout_timer.start()
        self.event_bus.publish(TELEMETRY_UPDATED_EVENT, telemetry)

    @Slot(object)
    def _handle_telemetry_diagnostic(
        self,
        diagnostic: TelemetryDiagnostic,
    ) -> None:
        log_method = LOGGER.warning if diagnostic.active else LOGGER.info
        log_method("%s: %s", diagnostic.code, diagnostic.message)
        self.statusBar().showMessage(diagnostic.message)

    def _handle_telemetry_timeout(self) -> None:
        if not self.live_overlay_enabled or not self.real_telemetry_active:
            return

        self.real_telemetry_active = False
        self.telemetry_state = "WAITING_FOR_DATA"
        self.overlay_window.hide()
        self.statusBar().showMessage("WAITING_FOR_DATA - telemetry timeout")
        LOGGER.warning(
            "F1 25 telemetry timeout after %.3f seconds",
            self.telemetry_timeout_timer.interval() / 1000,
        )

    def closeEvent(self, event: QCloseEvent) -> None:
        self.preview_provider.stop()
        self.telemetry_timeout_timer.stop()
        self._stop_telemetry_sources()
        if self.overlay_window is not None:
            self.overlay_window.close()
        super().closeEvent(event)
