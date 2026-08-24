# ESP32-C6 Zigbee Multi-Channel Light Controller

[![Firmware build](https://github.com/VlasovLabTech/ZigbeeDevices/actions/workflows/build.yml/badge.svg)](https://github.com/VlasovLabTech/ZigbeeDevices/actions/workflows/build.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Target: ESP32-C6](https://img.shields.io/badge/target-ESP32--C6-blue.svg)](https://www.espressif.com/en/products/socs/esp32-c6)
[![Status: beta](https://img.shields.io/badge/status-beta-orange.svg)](ROADMAP.md)

Open-source Zigbee 3.0 end-device firmware for an ESP32-C6 multi-channel light
controller. A single ESP32-C6 exposes several standard Home Automation light
endpoints, stores their state locally, and controls them without Wi-Fi,
Bluetooth, MQTT, a cloud API, or a second microcontroller.

The current repository is a firmware-first development platform. It includes a
verified one-channel On/Off Light MVP, a configurable multi-channel firmware,
safe serial diagnostics, repeatable build/upload scripts, and hardware design
notes for a future low-voltage controller PCB.

> [!IMPORTANT]
> The diagnostic firmware does **not** drive external loads. The future power
> stage and PCB have not been built or validated. Do not connect mains voltage,
> relays, MOSFET power stages, or LED strips to the development board based only
> on this repository.

## Project status

| Capability | Status |
|---|---|
| ESP32-C6 Zigbee End Device | Verified on hardware |
| Standard endpoint 1 On/Off Light | Discovered and controlled through a Yandex Zigbee hub |
| Default `2 On/Off + 1 Dimmable + 1 RGB` profile | Builds and passes local serial/state tests |
| Extended `5 On/Off + 4 Dimmable + 1 RGB` profile | Builds and passes local serial/state tests |
| Rejoin and NVS state restore after a normal reboot | Verified on hardware |
| Fresh hub discovery of the multi-channel profiles | Not yet verified |
| External GPIO/PWM output backend | Not implemented |
| Custom power PCB | Planned; no production-ready design is included |

Only observed results are marked as verified. A successful build is not treated
as evidence of hub compatibility or electrical safety. See the
[compatibility matrix](docs/compatibility.md) and [bring-up log](docs/bringup.md)
for the detailed evidence.

The project is independent and is not affiliated with Espressif, Yandex, or
any smart-home vendor.

This is a `0.1.0-beta.1` pre-release. Interfaces, endpoint profiles, and setup
steps may change before the first stable release.

## Why this project exists

Many DIY Zigbee controllers either expose only one channel, require an
additional MCU, or depend on Wi-Fi and a local server. ZigbeeDevices explores a
simpler architecture:

- one ESP32-C6 as the only programmable controller;
- standard Zigbee Home Automation light device types;
- multiple stable endpoints on one physical device;
- no application-layer vendor-specific protocol;
- local output state and flash-backed persistence;
- a replaceable output backend so Zigbee logic is independent from the future
  power electronics.

## Supported firmware targets

| Build target | Zigbee endpoints | Intended use |
|---|---|---|
| `smoke` | None | Verify the on-board WS2812-family RGB LED |
| `mvp` | 1 × On/Off Light | Smallest known-working Zigbee device |
| `universal` | 2 × On/Off, 1 × Dimmable, 1 × Color Dimmable | Default development profile |
| `universal-large` | 5 × On/Off, 4 × Dimmable, 1 × Color Dimmable | Experimental endpoint-limit profile |

The default endpoint map is deliberately stable:

| Endpoint | Zigbee HA device type | Function |
|---:|---|---|
| 1–2 | On/Off Light (`0x0100`) | Independent switched channels |
| 3 | Dimmable Light (`0x0101`) | On/off plus brightness |
| 4 | Color Dimmable Light (`0x0102`) | On/off, brightness, and RGB color |

The extended preset uses endpoints 1–5 for On/Off lights, 6–9 for dimmable
lights, and endpoint 10 for the RGB light. Each preset has its own model ID and
state fingerprint. Changing the endpoint map requires a new model ID, a new
fingerprint, and fresh Zigbee pairing.

## Architecture

```mermaid
flowchart LR
    Controller["App / voice assistant"] <-->|Zigbee 3.0| Hub["Zigbee coordinator"]
    Hub <-->|Standard HA clusters| C6["ESP32-C6 end device"]
    C6 --> Endpoints["Light endpoints"]
    Endpoints --> Queue["Non-blocking command queue"]
    Queue --> State["DeviceState"]
    State --> Output["OutputManager"]
    State --> NVS["StateStore / NVS"]
    Output --> Diagnostic["Serial + on-board RGB LED"]
    Output -. future .-> PCB["GPIO / PWM power PCB"]
```

Zigbee callbacks only enqueue compact commands. The Arduino main loop owns the
device state, applies output changes, and saves a delayed snapshot to NVS. This
keeps flash writes and output work out of the Zigbee stack callback, coalesces
rapid brightness changes, and allows the physical output implementation to be
replaced independently.

See [architecture](docs/architecture.md) and
[state persistence](docs/state-persistence.md) for implementation details.

## Hardware

### Tested development board

- `nanoESP32-C6 V1.0/V1711` by MuseLab or a compatible clone;
- `ESP32-C6-WROOM-1-N16` module with 16 MiB flash;
- native USB Serial/JTAG and CH343 USB-UART interfaces;
- WS2812-family on-board RGB LED on schematic signal GPIO8.

The one-channel MVP should also be portable to other ESP32-C6 boards after
checking the board definition, flash size, USB behavior, and RGB LED pin.

Some revision 1.0 boards reportedly have RGB LED power/component faults. A
dark on-board LED does not by itself prove that Zigbee failed: check the serial
callback log and use a low-voltage external LED with a suitable resistor when
necessary.

### Future controller PCB

The repository contains design notes for a low-voltage multi-channel PWM
controller, but no released PCB design yet. Before hardware files can be called
production-ready, the project still needs a complete schematic, component
selection, ERC/DRC, current-path and connector calculations, thermal analysis,
EMC review, fault analysis, and measurements on a physical prototype.

Read [hardware architecture](docs/hardware.md),
[PWM controller context](docs/led-current-controller-context.md), and
[safety requirements](docs/safety.md) before experimenting with external loads.

## Quick start on Windows

### Prerequisites

- Windows PowerShell 7 or Windows PowerShell 5.1;
- Python 3 with the `py` launcher;
- a data-capable USB cable;
- an ESP32-C6 development board;
- a Zigbee coordinator that can permit new devices to join.

Clone the repository and install the project-local toolchain:

```powershell
git clone https://github.com/VlasovLabTech/ZigbeeDevices.git
Set-Location ZigbeeDevices
.\scripts\setup.ps1
```

The setup script installs Arduino CLI 1.5.0 under `.tools/`, Arduino-ESP32
3.3.10 under `.arduino/`, and esptool 5.3.1 in `.venv/`. These directories are
ignored by Git and do not modify the system-wide Arduino configuration.

Build every published target:

```powershell
.\scripts\build.ps1 -Target smoke
.\scripts\build.ps1 -Target mvp
.\scripts\build.ps1 -Target universal
.\scripts\build.ps1 -Target universal-large
```

### Identify the board before upload

Never guess a COM port from an old note. Compare the live Windows device list
before and after connecting the board, then run a read-only identification:

```powershell
.\.venv\Scripts\python.exe -m serial.tools.list_ports -v
.\.venv\Scripts\python.exe -m esptool --port COMxx chip-id
```

Continue only when esptool explicitly reports `ESP32-C6`. The upload helper
performs the same check and refuses to flash any other chip:

```powershell
.\scripts\upload.ps1 -Target universal -Port COMxx
.\scripts\monitor.ps1 -Port COMxx
```

The serial monitor runs at 115200 baud with DTR and RTS disabled. On native USB
Serial/JTAG, asserting both lines can leave the ESP32-C6 in ROM download mode.

For manual Arduino CLI commands on Linux or macOS, use the pinned versions and
FQBN shown in [the CI workflow](.github/workflows/build.yml). Cross-platform
helper scripts are planned but are not included yet.

## Configuration

Ordinary firmware configuration is intentionally limited to
[`UserConfig.h`](firmware/universal_zigbee_device/UserConfig.h):

```cpp
#define ZD_PROFILE ZD_PROFILE_2_ONOFF_1_DIMMABLE_1_RGB
#define ZD_OUTPUT_BACKEND ZD_OUTPUT_BACKEND_DIAGNOSTIC
#define ZD_RESTORE_LIGHTS ZD_RESTORE_LAST
```

- `ZD_PROFILE` selects the stable endpoint preset.
- `ZD_OUTPUT_BACKEND` selects the physical output implementation. Only the
  safe diagnostic backend is currently released.
- `ZD_RESTORE_LIGHTS` chooses whether a normal restart restores the last light
  state or forces all channels off.

No network keys, MAC addresses, Wi-Fi credentials, or cloud credentials belong
in this file. See the complete [configuration guide](docs/configuration.md).

## Commissioning, pairing, and local diagnostics

On every boot, the firmware calls `Zigbee.begin()`:

- with no saved Zigbee network, the Espressif stack starts network steering and
  the device searches for a coordinator that currently permits joining;
- with valid saved network state, the device attempts to rejoin that network
  and does not present itself as a new device to another coordinator;
- the `zigbee-reset` serial command clears only Zigbee membership and restarts
  commissioning;
- the `factory-reset` serial command clears Zigbee membership and, in the
  universal firmware, the saved application state.

There is currently no physical pairing/reset button workflow. A user-friendly
hold-button action is planned for the custom PCB; assigning the development
board's BOOT pin without board-specific validation would be unsafe. For this
beta, re-pairing requires a serial connection.

The standard On/Off MVP has been found by one tested Yandex Zigbee hub. Other
Yandex hub/Station models are expected to use the same permit-join flow, but
universal compatibility has not yet been demonstrated and is intentionally not
claimed.

1. Build and upload `mvp` for the smallest first test, or `universal` for the
   default multi-channel profile.
2. Open the serial monitor and wait for Zigbee commissioning/network-steering
   messages.
3. Enable permit-join on the Zigbee coordinator.
4. Verify discovery and each endpoint separately.
5. Reboot and power-cycle the board, then verify rejoin and state restoration.

The universal firmware also provides local serial commands:

```text
help
status
set onoff 1 on
set dim 1 on 128
set rgb on 255 40 0 180
save-now
reboot
all-off
state-reset
zigbee-reset
factory-reset
```

`state-reset` clears only saved output state. `zigbee-reset` clears only Zigbee
network membership. `factory-reset` clears both. Do not post full flash/NVS
dumps or logs containing Zigbee network identifiers in a public issue.

## Repository layout

```text
firmware/
  led_smoke_test/             On-board RGB LED test
  zigbee_on_off_light/        Verified one-endpoint MVP
  universal_zigbee_device/    Configurable multi-endpoint firmware
scripts/                      Setup, build, upload, and monitor helpers
docs/                         Architecture, testing, hardware, and safety notes
.github/                      CI and contribution templates
```

Generated binaries, downloaded tools, temporary research material, private
work notes, and local hardware identifiers are intentionally excluded by
`.gitignore`.

Machine-specific tool paths may be overridden in `.local/settings.ps1` using
the variables defined by [`scripts/paths.ps1`](scripts/paths.ps1). The entire
`.local/` directory is ignored so personal paths and private work notes cannot
be committed accidentally.

## Documentation

- [Build, upload, and testing](docs/build-and-test.md)
- [Architecture](docs/architecture.md)
- [Configuration](docs/configuration.md)
- [State persistence](docs/state-persistence.md)
- [Firmware requirements](docs/firmware-requirements.md)
- [Observed hardware bring-up](docs/bringup.md)
- [Compatibility matrix](docs/compatibility.md)
- [Troubleshooting](docs/troubleshooting.md)
- [Hardware architecture](docs/hardware.md)
- [Safety](docs/safety.md)
- [Roadmap](ROADMAP.md)

Some detailed engineering notes are currently written in Russian. The README,
contribution flow, security policy, and source-code comments are available in
English; documentation translation is tracked as follow-up work.

## Contributing

Bug reports, hub compatibility results, documentation improvements, and tested
hardware contributions are welcome. Please read [CONTRIBUTING.md](CONTRIBUTING.md)
before opening an issue or pull request. Reports must separate observed results
from assumptions and must not contain credentials, network keys, stable device
identifiers, or private logs.

## Security

Do not use a public issue for a vulnerability that could unexpectedly energize
a load, corrupt stored state, or expose Zigbee network data. Follow the private
reporting process in [SECURITY.md](SECURITY.md).

## License

The original source code and documentation in this repository are released
under the [MIT License](LICENSE). External tools and libraries are not bundled
with the repository and retain their own licenses. A dedicated hardware license
may be added when PCB design files are first published.
