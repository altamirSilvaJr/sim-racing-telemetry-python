# Processed F1 Car Asset

Assets derived from `../f1car.png` for dynamic painting in telemetry widgets.

- `f1car-outline.png`: transparent neutral-white line drawing.
- `masks/tyre_*.png`: filled masks for individual tyre temperatures.
- `masks/wing_front_*.png`: independent front-wing damage masks.
- `masks/wing_rear.png`: rear-wing damage mask.
- `masks/floor_*.png`: left and right body/floor damage masks.
- `manifest.json`: component names and relative asset paths.

All images use the original `1254x1254` coordinate system. Paint colored
masks first and the outline last. Scale every layer to the same target
rectangle while preserving its aspect ratio.

Regenerate the assets with:

```powershell
.venv\Scripts\python -B tools\process_f1car_asset.py
```
