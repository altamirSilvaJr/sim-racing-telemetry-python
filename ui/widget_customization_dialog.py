"""Dialog for editing telemetry widget appearance."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFrame,
    QColorDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from widgets import BaseWidget


COLOR_LABELS = {
    "background_color": "Background",
    "text_color": "Text",
    "throttle_line_color": "Throttle line",
    "brake_line_color": "Brake line",
    "fuel_bar_color": "Fuel bar",
    "positive_delta_color": "Positive delta",
    "negative_delta_color": "Negative delta",
    "rpm_low_color": "Low RPM",
    "rpm_mid_color": "Medium RPM",
    "rpm_high_color": "Shift warning",
    "fastest_lap_color": "Session fastest",
    "personal_best_color": "Personal best",
    "best_value_color": "Best values",
    "lap_behind_color": "Cars laps behind",
    "lap_ahead_color": "Cars laps ahead",
    "row_even_color": "Even row",
    "row_odd_color": "Odd row",
    "player_row_color": "Player row",
    "row_separator_color": "Row separator",
    "position_background_color": "Position background",
    "position_text_color": "Position text",
    "driver_text_color": "Driver text",
    "gap_text_color": "Gap text",
    "header_text_color": "Header text",
    "map_color": "Track line",
    "map_outline_color": "Track outline",
    "player_color": "Player marker",
    "weather_accent_color": "Weather accent",
    "reference_throttle_color": "Reference throttle",
    "current_throttle_color": "Current throttle",
    "reference_brake_color": "Reference brake",
    "current_brake_color": "Current brake",
    "reference_speed_color": "Reference speed",
    "current_speed_color": "Current speed",
    "gear_color": "Gear",
    "cursor_color": "Progress cursor",
}

STANDINGS_COLUMN_LABELS = {
    "position": "Position",
    "driver": "Driver",
    "tyre": "Tyre",
    "team": "Car",
    "gap": "Gap",
    "fastest": "Fastest lap",
    "last": "Last lap",
    "lap_delta_0": "L-1",
    "lap_delta_1": "L-2",
    "lap_delta_2": "L-3",
    "pit_stop": "Pit stop",
    "penalty": "Penalty",
}

BRAKE_THROTTLE_SIZE_SETTINGS = (
    ("graph_width", "Graph width", 120, 520),
    ("throttle_width", "Throttle column width", 32, 120),
    ("throttle_bar_width", "Throttle bar width", 8, 48),
    ("brake_width", "Brake column width", 32, 120),
    ("brake_bar_width", "Brake bar width", 8, 48),
    ("gear_size", "Gear size", 36, 160),
    ("rpm_led_size", "LED size", 4, 28),
    ("rpm_led_spacing", "LED spacing", 0, 36),
    ("rpm_led_height", "LED row height", 8, 56),
    ("rpm_led_margin", "LED inner margin", 0, 48),
    ("steering_size", "Steering wheel size", 36, 160),
    ("speed_width", "Speed width", 50, 180),
    ("speed_font_size", "Speed font size", 8, 36),
)

BOOLEAN_LABELS = {
    "show_border": "Show border",
    "temperature_fahrenheit": "Temperature in Fahrenheit",
    "show_title": "Title",
    "show_graph": "Input graph",
    "show_throttle": "Throttle",
    "show_brake": "Brake",
    "show_gear": "Gear",
    "show_rpm_leds": "RPM LEDs",
    "show_steering": "Steering wheel",
    "show_speed": "Speed",
    "show_track_name": "Track name",
    "show_driver": "Driver",
    "show_tyre": "Tyre",
    "show_gap": "Gap",
    "show_fastest_lap": "Fastest lap",
    "show_last_lap": "Last lap",
    "show_lap_deltas": "Last 3 lap comparisons",
    "show_pit_stop": "Pit stop",
    "keep_updating_map": "Keep updating saved map",
    "update_map_only_with_faster_lap": "Update only with faster valid lap",
    "show_weather_forecast": "Forecast",
    "auto_save_reference": "Auto-save valid reference lap",
}

INTEGER_SETTINGS = {
    "leader_rows": ("Rows below leader", 0, 20, ""),
    "player_rows": ("Rows around player", 0, 10, ""),
    "other_class_rows": ("Rows from other classes", 0, 20, ""),
    "relative_rows_ahead": ("Cars ahead", 1, 5, ""),
    "relative_rows_behind": ("Cars behind", 1, 5, ""),
    "relative_row_height": ("Row height", 18, 80, " px"),
    "relative_position_width": ("Position width", 24, 120, " px"),
    "relative_header_font_size": ("Header text size", 8, 48, " px"),
    "relative_position_font_size": ("Position text size", 8, 48, " px"),
    "relative_driver_font_size": ("Driver text size", 8, 48, " px"),
    "relative_gap_font_size": ("Gap text size", 8, 48, " px"),
    "relative_gap_width": ("Gap width", 36, 160, " px"),
    "relative_gap_decimals": ("Gap decimals", 0, 4, ""),
    "row_height": ("Row height", 24, 80, " px"),
    "marker_size": ("Car marker size", 7, 40, " px"),
    "visible_laps": ("Displayed laps", 3, 10, ""),
    "lap_graph_width": ("Graph width", 320, 1400, " px"),
}

BRAKE_THROTTLE_SIZE_SETTINGS_BY_KEY = {
    key: (label, minimum, maximum)
    for key, label, minimum, maximum in BRAKE_THROTTLE_SIZE_SETTINGS
}

STANDINGS_VISIBILITY_KEYS = {
    "driver": "show_driver",
    "tyre": "show_tyre",
    "gap": "show_gap",
    "fastest": "show_fastest_lap",
    "last": "show_last_lap",
    "lap_delta_0": "show_lap_deltas",
    "pit_stop": "show_pit_stop",
}


class WidgetCustomizationDialog(QDialog):
    """Edit widget colors and specialized appearance settings."""

    def __init__(
        self,
        widget: BaseWidget,
        title: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.widget = widget
        self._original = widget.customization()
        self._values = widget.customization()
        self.color_buttons: dict[str, QPushButton] = {}
        self.boolean_controls: dict[str, QCheckBox] = {}
        self.integer_controls: dict[str, QSpinBox] = {}
        self.form_rows: list[str] = []
        self._added_controls: set[str] = set()
        self.component_separators: list[QFrame] = []

        self.setWindowTitle(f"Edit {title}")
        self.setModal(True)
        self.setMinimumWidth(360)

        root = QVBoxLayout(self)
        form_widget = QWidget(self)
        form = QFormLayout(form_widget)
        form.setHorizontalSpacing(18)
        form.setVerticalSpacing(10)

        self._add_color_control(form, "background_color")
        self._add_color_control(form, "text_color")

        opacity_row = QWidget(self)
        opacity_layout = QHBoxLayout(opacity_row)
        opacity_layout.setContentsMargins(0, 0, 0, 0)
        self.opacity_slider = QSlider(Qt.Orientation.Horizontal, opacity_row)
        self.opacity_slider.setRange(0, 100)
        self.opacity_slider.setValue(int(self._values["background_opacity"]))
        self.opacity_value = QLabel(
            f"{self.opacity_slider.value()}%",
            opacity_row,
        )
        self.opacity_value.setMinimumWidth(38)
        self.opacity_value.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.opacity_slider.valueChanged.connect(self._set_opacity)
        opacity_layout.addWidget(self.opacity_slider, stretch=1)
        opacity_layout.addWidget(self.opacity_value)
        form.addRow("Opacity", opacity_row)
        self.form_rows.append("Opacity")
        self._added_controls.add("background_opacity")
        self.line_width_spin = None

        self._add_boolean_control(form, "show_border")
        self._add_brake_throttle_controls(form)
        self._add_standings_controls(form)
        self._add_remaining_controls(form)

        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(form_widget)
        root.addWidget(scroll, stretch=1)
        self.resize(440, 680)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
            | QDialogButtonBox.StandardButton.RestoreDefaults,
            parent=self,
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        restore = buttons.button(
            QDialogButtonBox.StandardButton.RestoreDefaults
        )
        restore.clicked.connect(self.restore_defaults)
        root.addWidget(buttons)

    def _add_color_control(self, form: QFormLayout, key: str) -> None:
        if key not in self._values or key in self._added_controls:
            return
        button = QPushButton(self)
        button.clicked.connect(
            lambda checked=False, color_key=key: self._pick_color(color_key)
        )
        self.color_buttons[key] = button
        self._update_color_button(key)
        form.addRow(COLOR_LABELS[key], button)
        self.form_rows.append(COLOR_LABELS[key])
        self._added_controls.add(key)

    def _add_boolean_control(self, form: QFormLayout, key: str) -> None:
        if key not in self._values or key in self._added_controls:
            return
        control = QCheckBox(self)
        control.setChecked(bool(self._values[key]))
        control.toggled.connect(
            lambda checked, setting=key: self._set_value(setting, checked)
        )
        self.boolean_controls[key] = control
        form.addRow(BOOLEAN_LABELS[key], control)
        self.form_rows.append(BOOLEAN_LABELS[key])
        self._added_controls.add(key)

    def _add_integer_control(
        self,
        form: QFormLayout,
        key: str,
        label: str,
        minimum: int,
        maximum: int,
        *,
        suffix: str = "",
        special_value_text: str = "",
    ) -> None:
        if key not in self._values or key in self._added_controls:
            return
        control = QSpinBox(self)
        control.setRange(minimum, maximum)
        if suffix:
            control.setSuffix(suffix)
        if special_value_text:
            control.setSpecialValueText(special_value_text)
        control.setValue(int(self._values[key]))
        control.valueChanged.connect(
            lambda value, setting=key: self._set_value(setting, value)
        )
        self.integer_controls[key] = control
        if key == "line_width":
            self.line_width_spin = control
        form.addRow(label, control)
        self.form_rows.append(label)
        self._added_controls.add(key)

    def _add_component_separator(
        self,
        form: QFormLayout,
        name: str,
        keys: tuple[str, ...],
    ) -> None:
        has_control = any(
            key in self._values and key not in self._added_controls
            for key in keys
        )
        if not has_control:
            return
        separator = QFrame(self)
        separator.setObjectName("componentSeparator")
        separator.setFrameShape(QFrame.Shape.HLine)
        separator.setFrameShadow(QFrame.Shadow.Plain)
        separator.setStyleSheet("color: #30363d; background: transparent;")
        form.addRow(separator)
        self.component_separators.append(separator)
        self.form_rows.append(f"-- {name} --")

    def _add_brake_throttle_controls(self, form: QFormLayout) -> None:
        self._add_component_separator(form, "Title", ("show_title",))
        self._add_boolean_control(form, "show_title")
        for name, visible_key, size_keys, color_key in (
            ("Graph", "show_graph", ("graph_width",), None),
            (
                "Throttle",
                "show_throttle",
                ("throttle_width", "throttle_bar_width"),
                "throttle_line_color",
            ),
            (
                "Brake",
                "show_brake",
                ("brake_width", "brake_bar_width"),
                "brake_line_color",
            ),
            ("Gear", "show_gear", ("gear_size",), None),
            (
                "RPM LEDs",
                "show_rpm_leds",
                (
                    "rpm_led_size",
                    "rpm_led_spacing",
                    "rpm_led_height",
                    "rpm_led_margin",
                ),
                None,
            ),
            ("Steering wheel", "show_steering", ("steering_size",), None),
            ("Speed", "show_speed", ("speed_width",), None),
        ):
            separator_keys = (visible_key, *size_keys)
            if color_key:
                separator_keys = (*separator_keys, color_key)
            self._add_component_separator(form, name, separator_keys)
            self._add_boolean_control(form, visible_key)
            for size_key in size_keys:
                label, minimum, maximum = BRAKE_THROTTLE_SIZE_SETTINGS_BY_KEY[
                    size_key
                ]
                self._add_integer_control(
                    form,
                    size_key,
                    label,
                    minimum,
                    maximum,
                    suffix=" px",
                )
            if visible_key == "show_graph":
                self._add_integer_control(
                    form,
                    "line_width",
                    "Line width",
                    1,
                    8,
                    suffix=" px",
                )
            if color_key:
                self._add_color_control(form, color_key)
            if visible_key == "show_speed":
                label, minimum, maximum = BRAKE_THROTTLE_SIZE_SETTINGS_BY_KEY[
                    "speed_font_size"
                ]
                self._add_integer_control(
                    form,
                    "speed_font_size",
                    label,
                    minimum,
                    maximum,
                    suffix=" px",
                )

    def _add_standings_controls(self, form: QFormLayout) -> None:
        for key in ("leader_rows", "player_rows", "other_class_rows", "row_height"):
            if key in INTEGER_SETTINGS:
                label, minimum, maximum, suffix = INTEGER_SETTINGS[key]
                self._add_integer_control(
                    form,
                    key,
                    label,
                    minimum,
                    maximum,
                    suffix=suffix,
                )

        for column, label in STANDINGS_COLUMN_LABELS.items():
            visible_key = STANDINGS_VISIBILITY_KEYS.get(column)
            separator_keys = (
                f"column_width_{column}",
                f"item_scale_{column}",
            )
            if visible_key:
                separator_keys = (*separator_keys, visible_key)
            self._add_component_separator(form, label, separator_keys)
            if visible_key:
                self._add_boolean_control(form, visible_key)
            self._add_integer_control(
                form,
                f"column_width_{column}",
                f"{label} column width",
                0,
                300,
                suffix=" px",
                special_value_text="Auto",
            )
            self._add_integer_control(
                form,
                f"item_scale_{column}",
                f"{label} item size",
                50,
                200,
                suffix="%",
            )

    def _add_remaining_controls(self, form: QFormLayout) -> None:
        for name, keys in (
            ("Fuel bar", ("fuel_bar_color",)),
            ("Timing delta", ("positive_delta_color", "negative_delta_color")),
            (
                "RPM colors",
                ("rpm_low_color", "rpm_mid_color", "rpm_high_color"),
            ),
            (
                "Lap highlights",
                ("fastest_lap_color", "personal_best_color", "best_value_color"),
            ),
            ("Laps comparison", ("visible_laps",)),
            (
                "Relative rows",
                (
                    "row_even_color",
                    "row_odd_color",
                    "player_row_color",
                    "row_separator_color",
                    "relative_row_height",
                ),
            ),
            (
                "Relative position",
                (
                    "position_background_color",
                    "position_text_color",
                    "relative_position_width",
                    "relative_position_font_size",
                ),
            ),
            (
                "Relative driver",
                ("driver_text_color", "relative_driver_font_size"),
            ),
            (
                "Relative gap",
                (
                    "gap_text_color",
                    "relative_gap_width",
                    "relative_gap_font_size",
                    "relative_gap_decimals",
                ),
            ),
            (
                "Relative header",
                ("header_text_color", "relative_header_font_size"),
            ),
            ("Relative lap colors", ("lap_behind_color", "lap_ahead_color")),
            ("Temperature unit", ("temperature_fahrenheit",)),
            (
                "Track map",
                (
                    "map_color",
                    "map_outline_color",
                    "player_color",
                    "lap_behind_color",
                    "lap_ahead_color",
                    "marker_size",
                    "show_track_name",
                    "keep_updating_map",
                    "update_map_only_with_faster_lap",
                ),
            ),
            (
                "Weather",
                ("weather_accent_color", "show_weather_forecast"),
            ),
            (
                "Phantom lap",
                (
                    "lap_graph_width",
                    "reference_throttle_color",
                    "current_throttle_color",
                    "reference_brake_color",
                    "current_brake_color",
                    "reference_speed_color",
                    "current_speed_color",
                    "gear_color",
                    "cursor_color",
                    "auto_save_reference",
                ),
            ),
        ):
            self._add_component_separator(form, name, keys)
            for key in keys:
                if key in COLOR_LABELS:
                    self._add_color_control(form, key)
                elif key in BOOLEAN_LABELS:
                    self._add_boolean_control(form, key)
                elif key in INTEGER_SETTINGS:
                    label, minimum, maximum, suffix = INTEGER_SETTINGS[key]
                    self._add_integer_control(
                        form,
                        key,
                        label,
                        minimum,
                        maximum,
                        suffix=suffix,
                    )

        for key in BOOLEAN_LABELS:
            self._add_boolean_control(form, key)

        for key, (label, minimum, maximum, suffix) in INTEGER_SETTINGS.items():
            self._add_integer_control(
                form,
                key,
                label,
                minimum,
                maximum,
                suffix=suffix,
            )

    def _pick_color(self, key: str) -> None:
        selected = QColorDialog.getColor(
            QColor(self._values[key]),
            self,
            COLOR_LABELS[key],
        )
        if selected.isValid():
            self.set_color(key, selected.name())

    def set_color(self, key: str, color: str) -> None:
        if key not in self.color_buttons or not QColor(color).isValid():
            return
        self._set_value(key, QColor(color).name())
        self._update_color_button(key)

    def _set_opacity(self, value: int) -> None:
        self.opacity_value.setText(f"{value}%")
        self._set_value("background_opacity", value)

    def _set_value(self, key: str, value) -> None:
        self._values[key] = value
        self.widget.apply_customization(self._values)

    def _update_color_button(self, key: str) -> None:
        color = QColor(self._values[key])
        text_color = "#000000" if color.lightness() > 145 else "#ffffff"
        button = self.color_buttons[key]
        button.setText(color.name().upper())
        button.setStyleSheet(
            f"background-color: {color.name()}; color: {text_color};"
        )

    def restore_defaults(self) -> None:
        defaults = self.widget.customization_defaults()
        for key in self.color_buttons:
            self._values[key] = defaults[key]
            self._update_color_button(key)
        self.opacity_slider.setValue(int(defaults["background_opacity"]))
        if self.line_width_spin is not None:
            self.line_width_spin.setValue(int(defaults["line_width"]))
        for key, control in self.boolean_controls.items():
            control.setChecked(bool(defaults[key]))
        for key, control in self.integer_controls.items():
            control.setValue(int(defaults[key]))
        self.widget.apply_customization(self._values)

    def reject(self) -> None:
        self.widget.apply_customization(self._original)
        super().reject()
