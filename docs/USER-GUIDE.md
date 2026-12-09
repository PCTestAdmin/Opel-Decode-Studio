# User guide

## Language / Sprache (2.8)

Select **Sprache / Language** in the sidebar: Deutsch or English. Navigation, primary controls, menu labels, safety notices and selected sensor names are localized. The choice applies to the current session. Technical fields, raw diagnostic values, JSON/CSV schemas, low-level exception messages and the legacy standalone HTML edition retain their original format. Some unkeyed widgets may reset when changing language; save evidence before switching. Adding languages: extend `opel_decode/i18n.py` and the language selector, and test the presentation without modifying stored values.


## Quick start (Python 3.10+)

Windows: run `start-windows.bat`. Linux/macOS: `sh start-linux.sh`. Both create a virtual environment and install the GUI dependencies.

Manual installation:

```sh
python -m venv .venv
# Activate .venv for your OS, then:
python -m pip install ".[gui,dev]"
python -m streamlit run app.py
```

Open http://127.0.0.1:8501. The dashboard binds to localhost by default. Dependencies need internet access during installation; the tool processes files locally afterwards.

## New in 2.1 – Instrument Cluster Lab

- Virtual speedometer, RPM, coolant and fuel gauges with indicator states, from a recorded CAN log and a matching user-supplied DBC.
- Seek by capture line, manually assign signals, view source lines and signal timelines; CSV/JSON export.
- Decode complete single-DID UDS 62 identification responses: part number, hardware/software numbers and versions, serial number, VIN syntax. Printable ASCII candidates are explicitly not verified OEM interpretations.
- Reassemble recorded identification messages from an explicitly selected response CAN ID, including ISO-TP multi-frame responses.
- Read-only Tacho/EEPROM dump fingerprints, SHA-256, entropy chart, ASCII strings and aggregate comparison. No proprietary EEPROM layout, mileage reconstruction or adjustment, immobilizer/security access, or writes.
- Synthetic example: select **Instrument Cluster Lab** in the Streamlit sidebar and enable the demo. Demo CAN IDs and DBC are NOT real Opel mappings.

CLI:

```sh
opel-decode cluster-id "62 F187 44 45 4D 4F"
opel-decode cluster-log examples/cluster_demo.log --response-id 456
opel-decode cluster-dump authorized_dump.bin
```

UDS identifier names: [py-uds DID reference](https://uds.readthedocs.io/en/v5.0.0/pages/knowledge_base/did.html). DBC decoding: [cantools](https://cantools.readthedocs.io/en/stable/). Exact IPC signal layouts and ECU addresses require documentation for the specific model, year, platform and cluster. Only already captured or authorized data; no live bus traffic.

## Workspaces

| Workspace | Features |
|---|---|
| CAN / DBC Studio | candump import, ID statistics, real DBC parsing and decoding via cantools, signal scaling/units, interactive graphs, CSV/JSON |
| Diagnostics | ISO-TP normal-addressing reassembly, sequence and timestamp-gap checks, generic OBD PID and DTC decoding, UDS DTC status mask |
| Binary Lab | 32 MiB/file, SHA-256, CRC32, byte histogram, Shannon/block entropy, printable ASCII strings, hex viewer, offset-based diff |
| Offline edition | Existing FIN/VIN, Opel pedal-test ECN, generic DTC/PID, ISO-TP and binary tools in index.html, no install required |

The demo DBC and log are **synthetic**, not real Opel signal definitions. Provide a correct DBC for the specific vehicle/network. DBC decoding uses the open-source [cantools](https://cantools.readthedocs.io/en/stable/) library, including endian and multiplexed signals defined in the DBC.

## CLI

```sh
opel-decode can examples/demo.log --dbc examples/demo.dbc
opel-decode diag examples/demo.log
opel-decode payload "41 0C 1A F8"
opel-decode binary firmware.bin --block 4096
opel-decode diff original.bin comparison.bin
```

CLI output is JSON. The CLI and dashboard share the same Python analysis engine.

## Docker

```sh
docker build -t opel-decode-studio .
docker run --rm -p 127.0.0.1:8501:8501 opel-decode-studio
```

Do not expose an unauthenticated dashboard publicly. No data is sent to a cloud service by the app; exports can contain vehicle data and should be handled privately.

## Tests

```sh
python -m pip install ".[gui,dev]"
python -m pytest
node test.cjs
```

Python regression suite includes a genuine cantools DBC test, ISO-TP sequence and timeout checks, PID math, binary entropy/diff, input validation. The browser edition has its prior 28 checks. Python integration and GUI tests require the listed dependencies. No vehicle hardware validation has been performed.

## Limitations

- Classical CAN compact candump only; no CAN FD, remote/error frames or extended ISO-TP addressing. Maximum log 4 MiB and 100,000 frames. DBC maximum 2 MiB. Signal decode maximum 200,000 rows. Errors may be display-capped.
- ISO-TP only standard 7E8–7EF and extended 18DAF1xx response IDs. Default gap threshold is 2 s between frames of a transfer, not a full ISO-TP timing conformance test.
- No proprietary Opel database or automatic ECU/map identification. Binary analysis is byte-level, not a firmware parser; generic CRC32 is not an ECU checksum. Diff compares equal offsets, not aligned sections.
- Optional live read-only identification over Linux SocketCAN or compatible Vgate BLE; no flashing, security access, coding, immobilizer or emission changes. Not a substitute for professional diagnosis.
- The Python dashboard needs a local Python process or a properly configured server; GitHub Pages can serve only the standalone HTML edition.

Independent project; not affiliated with Opel or Stellantis. Use only authorized data.

---

