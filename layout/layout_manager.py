"""Read and write layout JSON files."""

from __future__ import annotations

import json
import logging
from pathlib import Path

from layout.models import LayoutFile


DEFAULT_LAYOUT_PATH = Path("config/layout.json")
LOGGER = logging.getLogger(__name__)


class LayoutManager:
    """Persist overlay layouts on the local filesystem."""

    def __init__(self, layout_path: Path | str = DEFAULT_LAYOUT_PATH) -> None:
        self.layout_path = Path(layout_path)

    def load(self) -> LayoutFile | None:
        """Load a layout file, returning None when it does not exist yet."""
        if not self.layout_path.exists():
            return None

        try:
            with self.layout_path.open("r", encoding="utf-8") as file:
                data = json.load(file)
            return LayoutFile.from_dict(data)
        except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError):
            LOGGER.exception("Unable to load layout from %s", self.layout_path)
            return None

    def save(self, layout_file: LayoutFile) -> None:
        """Write a layout file as formatted JSON."""
        self.layout_path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = self.layout_path.with_suffix(
            f"{self.layout_path.suffix}.tmp"
        )
        with temporary_path.open("w", encoding="utf-8") as file:
            json.dump(layout_file.to_dict(), file, indent=2)
            file.write("\n")
        temporary_path.replace(self.layout_path)
        LOGGER.info("Layout saved to %s", self.layout_path)
