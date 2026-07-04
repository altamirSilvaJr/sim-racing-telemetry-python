from __future__ import annotations

import json
from pathlib import Path
import unittest

from PIL import Image


ASSET_ROOT = (
    Path(__file__).resolve().parent.parent
    / "images"
    / "icons"
    / "f1car-processed"
)


class F1CarAssetsTest(unittest.TestCase):
    def test_outline_and_component_masks_are_transparent_and_aligned(self) -> None:
        manifest = json.loads(
            (ASSET_ROOT / "manifest.json").read_text(encoding="ascii")
        )
        expected_size = (
            manifest["size"]["width"],
            manifest["size"]["height"],
        )
        asset_paths = [
            ASSET_ROOT / manifest["outline"],
            *(
                ASSET_ROOT / component["file"]
                for component in manifest["components"].values()
            ),
        ]

        self.assertEqual(manifest["orientation"], "front_at_top")
        self.assertGreaterEqual(len(manifest["components"]), 9)
        for asset_path in asset_paths:
            with Image.open(asset_path) as image:
                self.assertEqual(image.mode, "RGBA")
                self.assertEqual(image.size, expected_size)
                alpha = image.getchannel("A")
                self.assertEqual(alpha.getextrema()[0], 0)
                self.assertGreater(alpha.getextrema()[1], 0)


if __name__ == "__main__":
    unittest.main()
