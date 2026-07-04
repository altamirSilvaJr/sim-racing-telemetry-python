"""Independent top-level windows used to render overlay widgets."""

from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, Qt, Signal, QObject
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QLayout, QVBoxLayout, QWidget


class _OverlayItemWindow(QWidget):
    geometry_changed = Signal(QRect)
    RESIZE_MARGIN = 20
    MINIMUM_WIDTH = 120
    MINIMUM_HEIGHT = 80

    def __init__(
        self,
        widget: QWidget,
        geometry: QRect,
        screen_geometry: QRect,
    ) -> None:
        super().__init__(None)
        self._screen_geometry = QRect(screen_geometry)
        self._drag_origin: QPoint | None = None
        self._start_geometry: QRect | None = None
        self._resizing = False
        self._locked = False
        self._widget = widget

        self.setWindowFlags(
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)

        layout = QVBoxLayout(self)
        layout.setSizeConstraint(QLayout.SizeConstraint.SetNoConstraint)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(widget)
        widget.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

        self.set_screen_geometry(geometry)

    @property
    def locked(self) -> bool:
        return self._locked

    def screen_geometry(self) -> QRect:
        geometry = self.geometry()
        return QRect(
            geometry.x() - self._screen_geometry.x(),
            geometry.y() - self._screen_geometry.y(),
            geometry.width(),
            geometry.height(),
        )

    def set_screen_geometry(self, geometry: QRect) -> None:
        bounded = self._bounded_geometry(geometry)
        self.setGeometry(
            self._screen_geometry.x() + bounded.x(),
            self._screen_geometry.y() + bounded.y(),
            bounded.width(),
            bounded.height(),
        )
        layout = self.layout()
        if layout is not None:
            layout.activate()

    def set_locked(self, locked: bool) -> None:
        if self._locked == locked:
            return
        was_visible = self.isVisible()
        self._locked = locked
        self.setWindowFlag(Qt.WindowType.WindowTransparentForInput, locked)
        if was_visible:
            self.show()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if not self._locked and event.button() == Qt.MouseButton.LeftButton:
            self._drag_origin = event.globalPosition().toPoint()
            self._start_geometry = self.screen_geometry()
            self._resizing = self._is_resize_position(event.position().toPoint())
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if (
            not self._locked
            and self._drag_origin is not None
            and self._start_geometry is not None
            and event.buttons() & Qt.MouseButton.LeftButton
        ):
            delta = event.globalPosition().toPoint() - self._drag_origin
            if self._resizing:
                geometry = self._proportional_resize_geometry(
                    self._start_geometry,
                    delta,
                )
            else:
                geometry = QRect(
                    self._start_geometry.topLeft() + delta,
                    self._start_geometry.size(),
                )
            self.set_screen_geometry(geometry)
            self.geometry_changed.emit(self.screen_geometry())
            event.accept()
            return

        if not self._locked:
            resize_position = self._is_resize_position(event.position().toPoint())
            self.setCursor(
                Qt.CursorShape.SizeFDiagCursor
                if resize_position
                else Qt.CursorShape.SizeAllCursor
            )
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_origin = None
            self._start_geometry = None
            self._resizing = False
        super().mouseReleaseEvent(event)

    def enterEvent(self, event) -> None:
        if not self._locked:
            self.setCursor(Qt.CursorShape.SizeAllCursor)
        super().enterEvent(event)

    def _is_resize_position(self, position: QPoint) -> bool:
        if (
            position.x() >= self.width() - self.RESIZE_MARGIN
            and position.y() >= self.height() - self.RESIZE_MARGIN
        ):
            return True

        resize_handle_rect = getattr(self._widget, "resize_handle_rect", None)
        return bool(
            callable(resize_handle_rect)
            and resize_handle_rect().contains(position)
        )

    def _proportional_resize_geometry(
        self,
        start_geometry: QRect,
        delta: QPoint,
    ) -> QRect:
        width_scale = (start_geometry.width() + delta.x()) / start_geometry.width()
        height_scale = (
            start_geometry.height() + delta.y()
        ) / start_geometry.height()
        scale = (
            width_scale
            if abs(width_scale - 1.0) >= abs(height_scale - 1.0)
            else height_scale
        )

        minimum_scale = max(
            self.MINIMUM_WIDTH / start_geometry.width(),
            self.MINIMUM_HEIGHT / start_geometry.height(),
        )
        maximum_scale = min(
            (self._screen_geometry.width() - start_geometry.x())
            / start_geometry.width(),
            (self._screen_geometry.height() - start_geometry.y())
            / start_geometry.height(),
        )
        scale = min(max(scale, minimum_scale), maximum_scale)

        return QRect(
            start_geometry.x(),
            start_geometry.y(),
            round(start_geometry.width() * scale),
            round(start_geometry.height() * scale),
        )

    def _bounded_geometry(self, geometry: QRect) -> QRect:
        width = min(self._screen_geometry.width(), max(1, geometry.width()))
        height = min(self._screen_geometry.height(), max(1, geometry.height()))
        x = max(0, min(geometry.x(), self._screen_geometry.width() - width))
        y = max(0, min(geometry.y(), self._screen_geometry.height() - height))
        return QRect(x, y, width, height)


class OverlayWindow(QObject):
    """Manage independently movable overlay widget windows."""

    geometry_changed = Signal(str, QRect)

    def __init__(self, screen_geometry: QRect) -> None:
        super().__init__()
        self._screen_geometry = QRect(screen_geometry)
        self._windows: dict[str, _OverlayItemWindow] = {}
        self._widget_visibility: dict[str, bool] = {}
        self._visible = False

    def add_widget(
        self,
        instance_id: str,
        widget: QWidget,
        geometry: QRect,
    ) -> None:
        if instance_id in self._windows:
            raise ValueError(f"Overlay widget already exists: {instance_id}")

        window = _OverlayItemWindow(widget, geometry, self._screen_geometry)
        window.geometry_changed.connect(
            lambda changed, widget_id=instance_id: self.geometry_changed.emit(
                widget_id,
                changed,
            )
        )
        self._windows[instance_id] = window
        self._widget_visibility[instance_id] = True

    def widget_geometry(self, instance_id: str) -> QRect | None:
        window = self._windows.get(instance_id)
        return window.screen_geometry() if window is not None else None

    def set_widget_geometry(self, instance_id: str, geometry: QRect) -> None:
        window = self._require_window(instance_id)
        window.set_screen_geometry(geometry)

    def set_widget_visible(self, instance_id: str, visible: bool) -> None:
        window = self._require_window(instance_id)
        self._widget_visibility[instance_id] = visible
        if visible and self._visible:
            window.show()
        else:
            window.hide()

    def set_widget_locked(self, instance_id: str, locked: bool) -> None:
        self._require_window(instance_id).set_locked(locked)

    def is_widget_locked(self, instance_id: str) -> bool:
        return self._require_window(instance_id).locked

    def show_overlay(self) -> None:
        self._visible = True
        for instance_id, window in self._windows.items():
            if self._widget_visibility[instance_id]:
                window.show()
            else:
                window.hide()

    def hide(self) -> None:
        self._visible = False
        for window in self._windows.values():
            window.hide()

    def close(self) -> None:
        self._visible = False
        for window in self._windows.values():
            window.close()

    def isVisible(self) -> bool:
        return self._visible

    def _require_window(self, instance_id: str) -> _OverlayItemWindow:
        window = self._windows.get(instance_id)
        if window is None:
            raise KeyError(f"Overlay widget does not exist: {instance_id}")
        return window
