# Opel Monitor Center

Independent implementation inspired by the public [OPL Monitor function overview](https://www.oplmonitor.eu/en/) and its [App Store listing](https://apps.apple.com/de/app/opl-monitor/id1559105523). No proprietary code or diagnostic definitions are copied.

## DPF Monitor
Import complete positive SAE Mode 01 responses or explicitly read a documented standard engine endpoint (Linux SocketCAN, 7E0/7E8). Reads follow PID support bitmaps up to 80 and query only advertised DPF PIDs 7A, 7B, 7C and 8B, up to five rounds. Decode pressure, temperature and supported regeneration information according to the public [J1979 PID reference](https://www.dashlogic.com/docs/technical/obdii_pids). Unsupported fields remain unknown. Normalized regeneration trigger is not necessarily soot loading; average regeneration distance is not distance since the last regeneration. No forced regeneration or emissions modifications. B20DTH-specific PID availability is unverified. The new live reader requires SocketCAN; BLE hardware is not supported by this reader.

## Module DTC reports
Import positive UDS 59 02 responses by declared module and export an aggregate report with DTC status flags. Alternatively explicitly read a single documented physical endpoint using 19 02 FF. Module labels are user declarations, not automatic detection. Missing/negative replies never mean zero faults. Results are limited to the requested response scope. No automatic discovery, fault clearing, or safety-system actuation.

## HMI
Plan rear camera, touchpad, theme, startup logo and language changes from a valid original Personalization Studio backup. The user must confirm HMI 2.5, IO5/IO6 and installed hardware. Only documented choices are accepted; original values are preserved as undo hints. This does not write or enable equipment. Older Navi600/900 compatibility is only a research reference.

## Oil service
Record the date and observed odometer after an actual oil change. No ECU oil-life reset is performed.

Other published OPL features (vehicle access, theft protection removal, moving-video unlock, physical window commands) remain reference-only or not implemented. Existing dashboards, diagnostics and Experience tools remain independent. SDK: `from opel_decode.api import OpelMonitor`.
