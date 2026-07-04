"""Registry and lifecycle manager for telemetry widgets."""

from __future__ import annotations

from collections.abc import Iterator

from PySide6.QtWidgets import QWidget

from widgets.base_widget import BaseWidget


class WidgetManager:
    """Create and track widgets through their simulator-agnostic IDs."""

    def __init__(self) -> None:
        self._registry: dict[str, type[BaseWidget]] = {}
        self._instances: dict[str, BaseWidget] = {}

    def register(self, widget_class: type[BaseWidget]) -> None:
        """Register a widget class by its widget_id."""
        widget_id = widget_class.widget_id
        if not widget_id:
            raise ValueError("Widget classes must define a widget_id.")

        self._registry[widget_id] = widget_class

    def create(
        self,
        widget_id: str,
        *,
        parent: QWidget | None = None,
        instance_id: str | None = None,
    ) -> BaseWidget:
        """Create a registered widget and track the instance."""
        widget_class = self._registry.get(widget_id)
        if widget_class is None:
            raise KeyError(f"Widget is not registered: {widget_id}")

        tracked_id = instance_id or widget_id
        if tracked_id in self._instances:
            raise ValueError(f"Widget instance already exists: {tracked_id}")

        widget = widget_class(parent)
        self._instances[tracked_id] = widget
        return widget

    def remove(self, instance_id: str) -> BaseWidget | None:
        """Detach a tracked widget instance from the UI and schedule deletion."""
        widget = self._instances.pop(instance_id, None)
        if widget is None:
            return None

        widget.setParent(None)
        widget.deleteLater()
        return widget

    def get(self, instance_id: str) -> BaseWidget | None:
        """Return a tracked widget instance by ID."""
        return self._instances.get(instance_id)

    def __iter__(self) -> Iterator[BaseWidget]:
        return iter(self._instances.values())
