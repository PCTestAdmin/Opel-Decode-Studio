# BLE and UDD connectivity

## Vgate BLE Workshop Pro (2.4)

New workspace: **Vgate BLE Workshop Pro**. Select the local Vgate iCar Pro BLE adapter. Standard engine OBD recording requires a confirmed classical 11-bit CAN/500 kbit/s physical engine diagnostic endpoint (7E0 request, 7E8 response). Do not use this mode while driving. The adapter opens a single session for discovery and recording, then disconnects. It queries standard Mode 01 support bitmaps (00/20/40, following advertised continuation), selects only supported and allowlisted sensor requests, verifies response ID, length and PID, and records up to 20 rounds of 1–5 signals within a 35-second recording budget (excluding adapter setup and final in-flight request). Stops on unexpected or missing responses; partial data remains visible. No arbitrary request console or writes.

14 implemented generic sensor conversions include RPM, coolant, vehicle speed, manifold absolute pressure, barometric pressure, oil temperature, control module voltage, fuel level/rate, and more. Manifold pressure is not gauge boost; control module voltage is not a direct battery-terminal measurement. CSV/JSON export, per-signal charts and an evidence matrix show what the engine ECU advertised or actually returned. An available engine PID **never** proves an IPC page can be enabled.

IPC identity comparison imports two existing identification JSON snapshots, verifies the hashes, compares individual DIDs, and flags missing, ambiguous or differing values. It cannot determine configuration equality. The UDD customizer remains write-disabled. Neither OPL Monitor's UDD configuration mapping nor a verified recovery path is available; its official site lists vLinker MC and OBDLink MX+ for dashboard customization, not the iCar Pro. See https://www.oplmonitor.eu/en/ .

New regression tests cover support bitmaps, sensor math, partial results, identity comparison and mocked read-only ELM recording. Real hardware has not been tested.

## Insignia A UDD Customizer (2.4)

Target: Insignia A, 2017, UDD 4.2-inch cluster, 2.0 CDTI 170 PS. Target adapter: Vgate iCar Pro Bluetooth 4.0 (BLE). OPL Monitor documents UDD dashboard options but does not publish an exact UDD firmware-specific coding schema: https://www.oplmonitor.eu/en/ . This module is independent, not an OPL Monitor implementation.

The new dashboard workspace can import complete recorded UDS identification responses, load an integrity-checked identification snapshot, or perform live identification reads over a preconfigured Linux SocketCAN interface (kernel ISO-TP support required). Live mode requires confirmed physical IPC request/response CAN IDs and the correct bus from vehicle-specific documentation. No IDs, pinouts, bitrates or bus settings are guessed. It sends only allowlisted standard identification reads, not configuration writes, security access, session changes or resets. The BLE path below also works with a supported local Bluetooth stack; other serial adapters use the import path.

Select desired additional DIC display pages and export a request document with hardware/software evidence and explicit compatibility blockers. Feature selections are requests, not a confirmed UDD feature list. No ECU coding bytes are generated. The SHA-256 snapshot covers identification data only, not a complete restorable configuration backup. A valid hash verifies integrity, not origin.

**Writing remains unavailable** until the specific IPC hardware/software combination, configuration definitions, full readback/backup and recovery process, and adapter write path are independently verified and tested. Real hardware has not been tested. Do not send unknown configuration data to the cluster.

Reference for the transport: https://kernel.org/doc/html/latest/networking/iso15765-2.html

### Vgate iCar Pro BLE 4.0

Install or update GUI dependencies with `python -m pip install ".[gui]"` (the start scripts do this automatically). Run the dashboard locally, not through GitHub Pages or a remote server. Select **Insignia A UDD Customizer → Vgate iCar Pro BLE 4.0**. Plug in and wake the adapter, turn on Bluetooth, close other OBD apps, scan and select the adapter (often IOS-Vlink). Click the adapter test; it reports the detected BLE service, ELM firmware response and supply voltage. This test does not send CAN requests. Known BLE serial service profiles are detected by characteristic UUID and actual notify/write capabilities, not assumed by name alone.

The optional IPC identification mode requires independently documented physical request/response CAN IDs and a confirmed 250/500 kbit/s classical 11-bit normal-addressed bus available on the adapter's standard CAN pins. No automatic bus scanning or guessed IPC IDs. Only allowlisted hardware/software identification DIDs are sent. Responses are validated by CAN header and ISO-TP sequence. Unexpected formats, errors and timeouts terminate the read. The Vgate may not reach the Insignia's IPC network; no alternative bus or proprietary GM addressing support is claimed. No coding, mileage changes or configuration writes are implemented.

Tested in the regression suite with mock BLE data; actual Vgate hardware and your vehicle have not been tested. A successful adapter test does not prove IPC access. BLE needs local OS Bluetooth support; Docker/remote hosting do not automatically provide host Bluetooth. On Windows run the app directly, with Bluetooth enabled and no other app connected to the dongle.

References: [Bleak](https://bleak.readthedocs.io/en/stable/), [Vgate BLE profile example](https://github.com/marius-coding/obd2_tool/blob/main/docs/BLE_CONNECTION.md), [ELM command reference](https://www.scandoc.de/de/develop/elm327.html).

