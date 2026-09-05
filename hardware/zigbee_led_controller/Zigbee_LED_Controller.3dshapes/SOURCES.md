# 3D model sources

These files were downloaded as ready-made models. No model geometry was created for this project.

- `ESP32-C6-WROOM-1.step` — Espressif Systems, official ESP32-C6-WROOM-1 model:
  https://www.espressif.com/sites/default/files/3dmodel/ESP32-C6-WROOM-1.STEP
- `Infineon_PG-TDSON-8-U04.step` — official KiCad Packages3D `TDSON-8-1.step`, matching the Infineon PG-TDSON-8-U04 package used by BSC014N04LS:
  https://github.com/KiCad/kicad-packages3D/blob/master/Package_TO_SOT_SMD.3dshapes/TDSON-8-1.step
- `Degson_DG350-3.5-02P.step` — DEGSON manufacturer CAD for DG350-3.5-02P, used as the mechanical equivalent of WJ350-3.5-02P:
  https://www.degson.com/content/details_552_879199.html
- `Degson_DG350-3.5-03P.step` — DEGSON manufacturer CAD for DG350-3.5-03P, used as the mechanical equivalent of WJ350-3.5-03P:
  https://www.degson.com/content/details_552_879198.html
- `Degson_DG350-3.5-02P.wrl` and `Degson_DG350-3.5-03P.wrl` — display models mechanically derived from the two DEGSON STEP files above. Their geometry is unchanged; green housing and metallic screw/pin materials were assigned locally for KiCad's 3D viewer. The same-basename STEP files remain the source of mechanical geometry and can be used for STEP export.
- `Mini360_MP2307.step` — user-contributed Mini360 assembly by Andres Ramirez, downloaded as STEP AP214 from 3D ContentCentral:
  https://www.3dcontentcentral.com/download-model.aspx?catalogid=171&id=1235463

Manufacturer and upstream library rights remain with their respective owners. Verify redistribution terms before publishing the binary CAD files outside this project.
