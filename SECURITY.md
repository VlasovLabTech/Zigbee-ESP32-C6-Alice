# Security policy

## Supported versions

ZigbeeDevices is currently a beta project. Only the latest commit on `main` and
the most recent beta release are considered for security fixes. No released
hardware design is currently supported.

## Reporting a vulnerability privately

Use **Security → Advisories → Report a vulnerability** in this GitHub
repository. Please do not open a public issue for a problem that could:

- energize an output without an intentional command;
- leave an output active after a reset or corrupted state restore;
- expose Zigbee network data, credentials, or stable private identifiers;
- enable unsafe flashing of an unverified device or serial port.

Include the smallest reproducible description, affected commit/version,
hardware and coordinator models, expected behavior, observed behavior, and a
sanitized log. Do not send network keys, full flash/NVS dumps, credentials, or
personal data.

Please allow up to seven days for an initial response. The project will attempt
to coordinate disclosure after a fix or mitigation is available.

## Safety scope

The current repository validates firmware and low-voltage development-board
behavior only. It does not certify a relay, MOSFET stage, LED-strip controller,
or mains-powered product. Electrical safety findings are welcome, but published
source files are not a substitute for engineering review, testing, or product
certification.
