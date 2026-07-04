"""Build the pre-rendered touring-car outline and color masks."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw


TYRE_RECTS = {
    "tyre_front_left": (128, 254, 229, 451),
    "tyre_front_right": (795, 254, 896, 451),
    "tyre_rear_left": (128, 980, 229, 1180),
    "tyre_rear_right": (795, 980, 896, 1180),
}

# LMU documents these as eight locations around the car without naming the
# indices. Keeping numbered masks preserves the official array order.
BODY_POLYGONS = {
    "body_0": [(285, 62), (739, 62), (778, 225), (682, 390), (342, 390), (246, 225)],
    "body_1": [(739, 62), (795, 245), (773, 512), (682, 390), (778, 225)],
    "body_2": [(682, 390), (773, 512), (790, 845), (670, 875), (610, 540)],
    "body_3": [(670, 875), (790, 845), (800, 1218), (672, 1320), (570, 1080)],
    "body_4": [(352, 1080), (672, 1080), (672, 1320), (512, 1410), (352, 1320)],
    "body_5": [(234, 845), (354, 875), (454, 1080), (352, 1320), (224, 1218)],
    "body_6": [(251, 512), (342, 390), (414, 540), (354, 875), (234, 845)],
    "body_7": [(285, 62), (246, 225), (342, 390), (251, 512), (229, 245)],
}


def build_asset(source_path: Path, output_directory: Path) -> None:
    source = Image.open(source_path).convert("RGBA")
    output_directory.mkdir(parents=True, exist_ok=True)
    masks_directory = output_directory / "masks"
    masks_directory.mkdir(parents=True, exist_ok=True)

    # The generated source contains a white body. Convert its dark technical
    # lines into a white-alpha overlay so colored masks remain visible below.
    outline = Image.new("RGBA", source.size, (255, 255, 255, 0))
    source_pixels = source.load()
    outline_pixels = outline.load()
    for y in range(source.height):
        for x in range(source.width):
            red, green, blue, alpha = source_pixels[x, y]
            if alpha == 0:
                continue
            if green > red + 40 and green > blue + 40:
                continue
            luminance = (red * 299 + green * 587 + blue * 114) // 1000
            line_alpha = min(alpha, max(0, (225 - luminance) * 5))
            if line_alpha:
                outline_pixels[x, y] = (245, 247, 250, line_alpha)
    outline.save(output_directory / "touring-car-outline.png")

    for name, rect in TYRE_RECTS.items():
        mask = Image.new("RGBA", source.size, (255, 255, 255, 0))
        ImageDraw.Draw(mask).rounded_rectangle(
            rect,
            radius=20,
            fill=(255, 255, 255, 255),
        )
        mask.save(masks_directory / f"{name}.png")

    for name, polygon in BODY_POLYGONS.items():
        mask = Image.new("RGBA", source.size, (255, 255, 255, 0))
        ImageDraw.Draw(mask).polygon(polygon, fill=(255, 255, 255, 210))
        mask.save(masks_directory / f"{name}.png")

    manifest = {
        "source": "../touring-car-source.png",
        "size": {"width": source.width, "height": source.height},
        "orientation": "front_at_top",
        "outline": "touring-car-outline.png",
        "components": {
            name: {"file": f"masks/{name}.png", "kind": "tyre"}
            for name in TYRE_RECTS
        }
        | {
            name: {"file": f"masks/{name}.png", "kind": "damage"}
            for name in BODY_POLYGONS
        },
    }
    (output_directory / "manifest.json").write_text(
        json.dumps(manifest, indent=2),
        encoding="utf-8",
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    build_asset(args.input, args.out)


if __name__ == "__main__":
    main()
