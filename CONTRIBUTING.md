# Contributing to ZigbeeDevices

Thank you for helping improve the firmware, documentation, compatibility data,
or future hardware. This project is still in beta, so precise evidence is more
valuable than broad compatibility claims.

## Before opening an issue

1. Search existing issues and the [troubleshooting guide](docs/troubleshooting.md).
2. Record the firmware version or commit, exact board model/revision, Zigbee
   coordinator model, and the profile you tested.
3. Separate what you directly observed from what you inferred.
4. Remove Zigbee network keys, PAN IDs, IEEE/MAC addresses, serial-port names,
   credentials, personal data, and unrelated log content.

Never upload a full flash/NVS dump. Report a possible security or unsafe-output
issue through the private process described in [SECURITY.md](SECURITY.md).

## Firmware changes

Build all affected targets before submitting a pull request:

```powershell
.\scripts\setup.ps1
.\scripts\build.ps1 -Target smoke
.\scripts\build.ps1 -Target mvp
.\scripts\build.ps1 -Target universal
.\scripts\build.ps1 -Target universal-large
```

If a change modifies the number or type of endpoints, it must also update:

- the Zigbee model ID;
- the configuration fingerprint used for NVS validation;
- the endpoint tables and compatibility documentation;
- the pairing/migration instructions.

Zigbee callbacks must remain non-blocking. Do not write flash or perform slow
output operations directly in a callback.

## Compatibility reports

Use the compatibility issue template and report discovery, On/Off, brightness,
color, rejoin, restart, and physical power-cycle results separately. A device
appearing in an app is not proof that every endpoint works.

## Hardware contributions

State the voltage, current, load type, board revision, test equipment, and test
conditions. A proposed schematic is not a validated power design. Do not claim
mains or high-current safety without the corresponding calculations, layout
review, protection analysis, and physical measurements.

## Pull requests

- Keep changes focused and explain why they are needed.
- Update documentation when behavior changes.
- Include build results and clearly identify any hardware tests not performed.
- Do not commit generated binaries, downloaded tools, private work notes, or
  local machine/device identifiers.

By contributing, you agree that your contribution may be distributed under the
repository's MIT License.
