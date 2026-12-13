# Opel Decode Studio

**Automotive diagnostics. IPC analysis. Safe change documentation.**

Version 5.4.0 · Studio Edition | Python 3.10+ | Deutsch / English | Local-first

An Opel-only workbench for authorized diagnostics across model generations, with a dedicated Insignia A UDD workflow.

[Download latest version](https://github.com/PCTestAdmin/Opel-Decode-Studio/archive/refs/heads/main.zip) | [Build status](https://github.com/PCTestAdmin/Opel-Decode-Studio/actions)

---

## Explore the workbench

- **New workspace design** – grouped navigation, searchable workspace selector, dashboard shortcuts, consistent graphite/teal styling and a redesigned UDD connection workflow.

- **Opel Monitor Center** - DPF Monitor Pro BLE recording, regeneration status and history, standard DPF readback/import, module DTC reports and explicit endpoint reads, HMI change planning and oil service records.

- **Opel Experience Studio** - session garage, 16-track light timeline, reusable vehicle modes, BCM research and project compatibility checks. ECU Passport, Coding Detective and Scenario Lab are included.

- **Opel Vehicle Center** - model profiles, emissions readiness, DTC comparison and DBC inventories.
- **Opel Personalization Studio** - Basic/Expert planning, module evidence backups, original/desired/after comparison and a screen-only individual lamp sequence editor.
- **Opel Coding Database** - 18 source-linked IPC parameters, XML definition inspection, research references and recorded DID block backup/comparison and experimental documented SocketCAN baseline acquisition using python-can / can-isotp / udsoncan; XML/RPO definition inventory and identity compatibility evidence.
- **CAN & Diagnostics** - CAN/DBC, OBD-II, UDS and ISO-TP decoding.
- **Instrument Cluster Lab** - recorded dashboard signals and binary analysis.
- **OPC & UDD Menu Studio** - inspect and plan hidden menu options.
- **BLE Workshop Pro** - Vgate iCar Pro discovery and signal recording.
- **IPC Safety Vault** - before/after evidence, original values and revision history.
- **IPC Evidence Lab** - named XML comparisons and AES-256-GCM encrypted archives.
- **Custom Shortcut Studio** - configurable learned button chords, hold durations, collision checks and virtual replay.
- **IPC Gesture Lab** - offline SET/RES shortcut recognition from documented recordings.
- **Steering Button Learner** - repeated press/release correlation, control recordings, offline replay and experimental live observation.
- **Live Steering & Virtual IPC** - experimental BLE and bounded Linux listen-only observation, virtual SET/RES replay and UDD readiness.
- **CAN Flight Recorder** - timing profiles, session comparisons and signal events.

## Quick start

1. Install Python 3.10 or later.
2. Download and extract the project.
3. Windows: run `start-windows.bat`. Linux/macOS: run `sh start-linux.sh`.
4. Open http://127.0.0.1:8501 and choose **Sprache / Language**. Use the dashboard shortcuts or the grouped sidebar to open a workspace.

## Python SDK

Install the SDK without the GUI: `python -m pip install git+https://github.com/PCTestAdmin/Opel-Decode-Studio.git`.
Import `OpelIPC` from `opel_decode.api`, or use the `opel-decode` command-line tool.

## Documentation

- [DPF Monitor Pro](docs/DPF-PRO.md)
- [Monitor Center](docs/MONITOR.md)
- [Innovation Lab](docs/INNOVATION.md)
- [Experience Edition](docs/EXPERIENCE.md)
- [Light sequence editor](docs/LIGHT-SEQUENCES.md)
- [Python SDK and CLI](docs/SDK.md)
- [Coding Database](docs/CODING-DATABASE.md)
- [Personalization Studio](docs/PERSONALIZATION.md)
- [Opel Vehicle Center](docs/OPEL-VEHICLE-CENTER.md)
- [Installation and user guide](docs/USER-GUIDE.md)
- [Safety Vault and OPC customization](docs/IPC-SAFETY.md)
- [Vgate BLE and Insignia UDD](docs/BLE-AND-UDD.md)
- [Evidence Lab and encrypted archives](docs/EVIDENCE-LAB.md)
- [Custom Shortcut Studio](docs/SHORTCUT-STUDIO.md)
- [Gesture Lab and signal requirements](docs/GESTURE-LAB.md)
- [Steering Button Learner](docs/BUTTON-LEARNER.md)
- [CAN Flight Recorder](docs/FLIGHT-RECORDER.md)
- [Standalone HTML edition](docs/LEGACY.md)

## Safety first

**Read-only.** Actual IPC coding, full ECU configuration backup and automatic recovery are not implemented. Target vehicle hardware has not been validated. Keep independent backups and never commit private vehicle data.

Independent project. Not affiliated with Opel or Stellantis.
