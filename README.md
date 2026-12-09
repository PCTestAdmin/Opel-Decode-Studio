# ⚡ Opel Decode Studio 2.7

A local automotive data workbench for read-only diagnostics and binary forensics. **Python engine + Streamlit dashboard + CLI + standalone offline edition.**

## IPC Safety Vault (2.7)

New workspace **IPC Safety Vault** stores an original menu snapshot and requested states in a local SQLite database. The database survives dashboard restarts. On Windows the default location is `%LOCALAPPDATA%/OpelDecodeStudio/audit.sqlite3`; on other systems it is `~/.local/share/OpelDecodeStudio/audit.sqlite3`. The app uses transactions, full SQLite synchronization, append-only update/delete triggers, unique case IDs, ordered revision hashes and an expected-head check to reject stale concurrent updates. Every read verifies the event chain. Each new independently captured snapshot is appended; originals and desired states are never replaced through the app.

Export an independent JSON archive before any external work and after each new observation. Import verifies the archive, event sequence and head hash and refuses to overwrite an existing different case. An optional externally retained head hash detects missing/replaced history relative to that reference. A local hash chain is **not** a digital signature, and an attacker with filesystem control can rewrite it; independent backups are necessary. The DB is not encrypted. Newly created POSIX files/directories request restricted permissions; Windows relies on the user profile ACL. Use only a trusted local single-user installation. Container deployments need a persistent volume for the data directory. Private exports and the DB should never be committed to GitHub.

Strict manual reversal hints are withheld if original or after evidence is incomplete, manual rather than documented readback, mismatched hardware/software, conflicting or missing raw values, duplicate parameter assignments, missing observations, or a state changes without a corresponding raw value change. Hardware/software equality and a vehicle alias do not authenticate the physical IPC. Even a clean comparison is only a manual review aid. The existing Before/After workspace remains a less strict documentation tool. No coding, direct ECU configuration readout, or automatic restoration is implemented. An independently verified firmware-specific coding schema and tested recovery path remain prerequisites.

Eight regression tests cover persistence, export/import, corruption, stale writes, wrong vehicle aliases, append-only triggers, inconsistent raw values, incomplete originals and readback order. Save copies outside the original computer for actual disaster recovery.

## IPC Before / After & Undo (2.6)

New workspace **IPC Vorher / Nachher & Undo**. Record menu states and optional exact documented parameter names and raw values from an authorized diagnostic export or direct observation. Create a timestamped baseline **before** external coding, save its JSON file locally, then independently capture a second snapshot after the work. The baseline is copied and not overwritten by editing desired values; imported snapshots are SHA-256 integrity checked. Hashes do not prove source authenticity. No vehicle write or automatic ECU configuration read is implemented.

The comparison shows original, desired and subsequently observed states separately. Exact raw values are retained as text, not converted to coding bytes. Differing values and unrequested changes (when a desired-state list exists) are flagged; missing, contradictory or non-comparable evidence remains unknown. Compare optional hardware/software identification and use the same private vehicle alias. The reversal work order lists documented original states for changed records; raw reversal hints require the same named parameter and both values. Conflicting identification blocks the reversal list; missing identification requires manual review. Save the original, after snapshot and complete change journal separately. Session state alone is not durable.

These are evidence and manual recovery notes, not a complete restorable ECU backup or an executable coding file. Do not assume a manual observation proves successful programming. The exact UDD coding map, supported adapter/transport, real configuration readback and tested recovery path are still required before any programming implementation. Keep vehicle-specific files private; common default export names are gitignored, but renamed copies are not automatically protected.

Tests cover exact raw-value preservation, independent snapshots, integrity checks, unknown originals, identity conflicts, nonmatching parameters and unintended changes.

## OPC & UDD Menu Studio (2.5)

A focused workflow for the Insignia A 2017, UDD 4.2-inch cluster and 2.0 CDTI. The workspace audits 21 desired menu/display features in four categories, compares explicitly observed and desired states, accepts an optional IPC identification snapshot, and exports a human-readable service work order. Unknown or conflicting states remain explicit.

Optional XML inspection accepts an authorized UTF-8 export up to 2 MiB. It recognizes three exact named parameter hints published for other GM variants and reads explicit named values only; defaults, unknown fields and bit positions are not interpreted. DTD/entity declarations are rejected. The inspection is NOT a verified GM XML parser, nor evidence that a parameter applies to this UDD firmware. No modified XML or ECU coding file is produced.

Sources:
- https://www.oplmonitor.eu/en/ — UDD dashboard option support and adapter restrictions.
- https://opelbordcomputer.de/insignia_a.php — facelift feature examples, including OPC menus, equipment dependencies and diesel oil-temperature display caveat.
- https://www.insignia-b-forum.de/forum/thread/2228-tacho-informationen-mit-gmprog-freischalten/ — parameter names from a different vehicle generation, used only as search hints.

**Actual activation is not implemented.** The 2017 UDD firmware mapping and verified complete backup/recovery path are missing; OPL Monitor does not list iCar Pro for dashboard activation. No other vehicle's offsets or write commands are reused. The requested options are not guaranteed compatible. New tests cover explicit values, defaults, conflicts, malformed XML and plan validation.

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

## Legacy offline edition (v1.0)

# Opel Decode Studio 1.0

Offline-Datenlabor für Opel-Enthusiasten und Automotive-Entwickler. Eine eigenständige HTML-Datei ohne externe Abhängigkeiten.

## Start

`index.html` herunterladen und in einem aktuellen Browser öffnen. Alternativ im Projektordner `python -m http.server 8000` ausführen und localhost:8000 öffnen. SHA-256 benötigt Web Crypto in einem unterstützten sicheren Browser-Kontext. Es gibt keinen Server, keinen Upload von Fahrzeugdaten und keine Live-Verbindung.

## Module und Beispiele

| Modul | Beispiel | Erwartetes Ergebnis |
|---|---|---|
| ECN | ECN 030101 | P0301, Suffix 01 |
| DTC | C1 23 | U0123 |
| FIN | 1M8GDM9AXKP042788 (generischer Testvektor) | Prüfziffer X stimmt |
| OBD | 41 0C 1A F8 | 1726 1/min |
| OBD | 41 05 7B | 83 °C |
| OBD | 41 42 36 B0 | 14 V |
| DTC CAN | 43 02 03 01 C1 23 | P0301, U0123 |
| UDS | 59 02 FF 12 34 56 09 | Roh-DTC 12 34 56, failed + confirmed |
| CAN | (1.000) can0 7E8#04410C1AF8000000 | 1726 1/min |

- **ECN/DTC:** Batch-Eingabe, zwei DTC-Hexbytes, 17 ausgewählte generische Beschreibungen; unbekannte Codes bleiben unbekannt. ECN-Pedaltest-Format ausgewählter älterer Opel. Suffix bleibt roh.
- **FIN:** Formatprüfung, ausgewählte historische Opel-WMI, VIN-Struktur, rechnerische Prüfziffer. Kein Modell-, Motor-, Baujahr- oder Ausstattungslookup. Ältere europäische VIN können abweichen; kein Echtheitsnachweis.
- **OBD/UDS:** 19 generische Mode-01-PIDs, DTC-Listen (CAN mit Zählbyte / Legacy ohne Zählbyte), Mode-09-FIN, UDS-59-02-Statusflags unter Berücksichtigung der Availability-Maske. Unbekannte Nutzdaten werden roh angezeigt.
- **CAN/ISO-TP:** candump-Kompaktformat, klassische CAN-Frames mit normaler Adressierung; Standardantwort-IDs 7E8–7EF und erweiterte Antwort-IDs 18DAF1xx. Andere IDs werden nur gezählt. Reassembly mit Sequenzprüfung je Interface und CAN-ID; keine Zeitüberschreitungsprüfung. Keine CAN-FD-, Extended-Addressing- oder proprietäre Signaldecoder-Unterstützung. Messwertdiagramm nach ID/PID; Zeitschiene nur bei monotonen Zeitstempeln. Loglimit 2 Mio. Zeichen; Tabelle zeigt bis zu 300 Antworten, JSON enthält alle dekodierten Antworten; Fehlermeldungen auf 200 begrenzt.
- **Binary Lab:** bis zu 32 MiB je Datei, SHA-256 (wenn verfügbar), Shannon-Entropie, Byteverteilung (00/FF/verschiedene Werte), Hex-/ASCII-Ansicht und Vergleich gleicher Dateioffsets einschließlich Längenunterschieden. Kein Alignment verschobener Daten, keine Firmware- oder Kennfeld-Erkennung, keine Schreibfunktionen.

Alle Module arbeiten lokal. JSON-Export des letzten Ergebnisses kann FIN oder andere private Daten enthalten; vor dem Teilen prüfen.

## Tests

Mit installiertem Node.js: `node test.cjs`. Die Tests extrahieren die reine Decoder-Kernfunktion aus index.html. 28 Assertions wurden bei Erstellung ausgeführt. Die UI wurde nicht in einem realen Browser oder mit Fahrzeughardware getestet.

## Referenzen

- OBD-II PID-Formeln und DTC-Struktur: https://icanhack.nl/knowledge-base/diagnostics/obd-ii/
- CAN-DTC-Zählbyte: https://phprell.github.io/obd-diag/api/protocol.html
- ECN-Pedaltest-Beispiel: https://www.motor-talk.de/forum/faq-fehlercode-auslesen-t3767842.html
- FIN-Struktur: https://eur-lex.europa.eu/eli/reg_impl/2021/535/oj/eng
- Historische WMI-Zuordnungen: https://vehiclesdb.com/vin-decoder/opel

Unabhängiges Projekt, nicht mit Opel oder Stellantis verbunden. Keine Herstellerdiagnose, keine Sicherheitsfreigabe und kein Ersatz für eine Werkstatt. Fehlercodes allein belegen keinen Bauteildefekt.
