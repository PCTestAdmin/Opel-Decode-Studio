# Opel Decode Studio 2.7

Local automotive diagnostics and IPC analysis for Opel vehicles.

## Features

- CAN and DBC decoding, OBD-II and UDS analysis
- Instrument cluster replay and binary inspection
- Insignia A UDD menu customization preparation
- Vgate iCar Pro BLE diagnostics
- Before/after comparison and persistent local Safety Vault

## Quick start

Install Python 3.10 or later. On Windows run start-windows.bat. On Linux or macOS run start-linux.sh with sh.

The local dashboard opens at http://127.0.0.1:8501.

[Download current version](https://github.com/PCTestAdmin/Opel-Decode-Studio/archive/refs/heads/main.zip)

## Documentation

- [Installation and user guide](docs/USER-GUIDE.md)
- [IPC Safety Vault, history and OPC menu studio](docs/IPC-SAFETY.md)
- [Vgate BLE and Insignia UDD](docs/BLE-AND-UDD.md)
- [Standalone HTML edition](docs/LEGACY.md)

## Important

Read-only diagnostics and documentation. Actual IPC coding, automatic ECU configuration backup and restoration are not implemented. Hardware has not been validated on the target vehicle. Save independent copies of local audit data. Do not commit private vehicle data.

Independent project; not affiliated with Opel or Stellantis.
