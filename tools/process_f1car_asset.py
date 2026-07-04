"""Create transparent and component-mask assets from images/icons/f1car.png."""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter


ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "images" / "icons" / "f1car.png"
OUTPUT = ROOT / "images" / "icons" / "f1car-processed"
MASKS = OUTPUT / "masks"

COMPONENTS = {
    "tyre_front_left": {
        "kind": "tyre",
        "shape": "rounded_rectangle",
        "box": (389, 254, 488, 414),
        "radius": 25,
    },
    "tyre_front_right": {
        "kind": "tyre",
        "shape": "rounded_rectangle",
        "box": (765, 254, 865, 414),
        "radius": 25,
    },
    "tyre_rear_left": {
        "kind": "tyre",
        "shape": "rounded_rectangle",
        "box": (387, 994, 488, 1161),
        "radius": 24,
    },
    "tyre_rear_right": {
        "kind": "tyre",
        "shape": "rounded_rectangle",
        "box": (764, 994, 865, 1161),
        "radius": 24,
    },
    "wing_front_left": {
        "kind": "damage",
        "shape": "polygon",
        "points": (
            (409, 226),
            (414, 124),
            (589, 49),
            (616, 49),
            (616, 91),
            (588, 92),
            (588, 153),
            (526, 205),
        ),
    },
    "wing_front_right": {
        "kind": "damage",
        "shape": "polygon",
        "points": (
            (638, 49),
            (665, 49),
            (841, 124),
            (846, 226),
            (728, 205),
            (666, 153),
            (666, 92),
            (638, 91),
        ),
    },
    "wing_rear": {
        "kind": "damage",
        "shape": "polygon",
        "points": (
            (487, 1068),
            (767, 1068),
            (767, 1138),
            (750, 1138),
            (750, 1190),
            (687, 1188),
            (687, 1211),
            (568, 1211),
            (568, 1188),
            (503, 1190),
            (503, 1138),
            (487, 1138),
        ),
    },
    "floor_left": {
        "kind": "damage",
        "shape": "polygon",
        "points": (
            (438, 645),
            (470, 550),
            (577, 501),
            (579, 560),
            (548, 595),
            (548, 743),
            (588, 939),
            (548, 1060),
            (462, 976),
            (437, 835),
        ),
    },
    "floor_right": {
        "kind": "damage",
        "shape": "polygon",
        "points": (
            (677, 501),
            (784, 550),
            (816, 645),
            (817, 835),
            (792, 976),
            (706, 1060),
            (666, 939),
            (706, 743),
            (706, 595),
            (675, 560),
        ),
    },
}


def _transparent_outline(source: Image.Image) -> Image.Image:
    rgb = source.convert("RGB")
    output = Image.new("RGBA", rgb.size, (255, 255, 255, 0))
    alpha = Image.new("L", rgb.size)
    source_pixels = rgb.load()
    alpha_pixels = alpha.load()
    for y in range(rgb.height):
        for x in range(rgb.width):
            red, green, blue = source_pixels[x, y]
            chroma = max(0, green - max(red, blue))
            alpha_pixels[x, y] = min(255, round(chroma * 1.35))
    alpha = alpha.filter(ImageFilter.GaussianBlur(0.25))
    output.putalpha(alpha)
    return output


def _component_mask(
    size: tuple[int, int],
    component: dict,
) -> Image.Image:
    scale = 4
    canvas = Image.new("L", (size[0] * scale, size[1] * scale), 0)
    draw = ImageDraw.Draw(canvas)
    if component["shape"] == "rounded_rectangle":
        box = tuple(round(value * scale) for value in component["box"])
        draw.rounded_rectangle(
            box,
            radius=component["radius"] * scale,
            fill=255,
        )
    elif component["shape"] == "polygon":
        points = [
            (round(x * scale), round(y * scale))
            for x, y in component["points"]
        ]
        draw.polygon(points, fill=255)
    else:
        for polygon in component["polygons"]:
            points = [
                (round(x * scale), round(y * scale))
                for x, y in polygon
            ]
            draw.polygon(points, fill=255)
    canvas = canvas.resize(size, Image.Resampling.LANCZOS)
    mask = Image.new("RGBA", size, (255, 255, 255, 0))
    mask.putalpha(canvas)
    return mask


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    MASKS.mkdir(parents=True, exist_ok=True)
    source = Image.open(SOURCE)
    outline = _transparent_outline(source)
    outline.save(OUTPUT / "f1car-outline.png")

    manifest_components = {}
    for name, component in COMPONENTS.items():
        filename = f"{name}.png"
        _component_mask(source.size, component).save(MASKS / filename)
        manifest_components[name] = {
            "file": f"masks/{filename}",
            "kind": component["kind"],
        }

    manifest = {
        "source": "../f1car.png",
        "size": {"width": source.width, "height": source.height},
        "orientation": "front_at_top",
        "outline": "f1car-outline.png",
        "components": manifest_components,
    }
    (OUTPUT / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n",
        encoding="ascii",
    )


if __name__ == "__main__":
    main()
