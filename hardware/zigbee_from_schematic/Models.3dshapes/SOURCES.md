# 3D model sources

The following models came with the supplied project libraries. Rev A uses project-relative links and corrects the placement of the three-pole terminal model.

- `ESP32-C6-WROOM-1.step` — Espressif Systems, official ESP32-C6-WROOM-1 model:
  https://www.espressif.com/sites/default/files/3dmodel/ESP32-C6-WROOM-1.STEP
- `Infineon_PG-TDSON-8-U04.step` — official KiCad Packages3D `TDSON-8-1.step`, matching the Infineon PG-TDSON-8-U04 package used by BSC014N04LS:
  https://gitlab.com/kicad/libraries/kicad-packages3D
- `Degson_DG350-3.5-02P.step` — DEGSON manufacturer CAD for DG350-3.5-02P, used as the mechanical equivalent of WJ350-3.5-02P:
  https://www.degson.com/content/details_552_879199.html
- `Degson_DG350-3.5-03P.step` — DEGSON manufacturer CAD for DG350-3.5-03P, used as the mechanical equivalent of WJ350-3.5-03P:
  https://www.degson.com/content/details_552_879198.html
- `Degson_DG350-3.5-02P.wrl` and `Degson_DG350-3.5-03P.wrl` — display models mechanically derived from the two DEGSON STEP files above. Their geometry is unchanged; green housing and metallic screw/pin materials were assigned locally for KiCad's 3D viewer. The same-basename STEP files remain the source of mechanical geometry and can be used for STEP export.
- `Mini360_MP2307.step` — user-contributed Mini360 assembly by Andres Ramirez, downloaded as STEP AP214 from 3D ContentCentral:
  https://www.3dcontentcentral.com/download-model.aspx?catalogid=171&id=1235463

Manufacturer and upstream library rights remain with their respective owners. Verify redistribution terms before publishing the binary CAD files outside this project.

## Rev A additions

The standard resistor, ceramic and tantalum capacitor, LED, vertical header, SOT-23, SOT-23-5 and TO-252 STEP files come from the installed KiCad 10.0 libraries. See the [KiCad library licence](https://www.kicad.org/libraries/license/). The same libraries supplied the corresponding standard footprints and the M3 mounting hole.

Mini360_Leads.step was generated for this design. It shows four illustrative 0.5 mm wire legs spanning a 2 mm assembly gap. The module model has an approximately 16 mm longitudinal hole spacing. The supplied land pattern specifies 15.30 mm. Check the physical part before fabrication. The model of the ESP32-C6-WROOM-1 represents the DOIT module approximately.
