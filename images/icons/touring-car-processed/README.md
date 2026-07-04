# Touring car asset

Pre-rendered top-view closed-cockpit car used by the LMU tyre and damage
widget. The source image was generated for this project and is kept at
`../touring-car-source.png`.

Regenerate the outline and masks from the project root:

```powershell
.venv\Scripts\python tools\process_touring_car_asset.py `
  --input images\icons\touring-car-source.png `
  --out images\icons\touring-car-processed
```

The car is oriented with its front at the top. Body masks retain the numeric
order of LMU's `mDentSeverity[8]` array because the official header does not
assign semantic names to those positions.
