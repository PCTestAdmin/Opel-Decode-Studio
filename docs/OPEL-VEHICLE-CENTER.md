# Opel Vehicle Center (4.0)

This workspace is exclusively for Opel vehicle profiles. The model catalogue covers generations of Insignia, Astra, Corsa, Vectra, Zafira, Meriva, Mokka and additional Opel families, including commercial vehicles. The final Other Opel entry covers unlisted models. Manufacturer, model, model year, powertrain, private vehicle alias and documented standard physical OBD endpoint form the saved profile. Non-Opel profiles and unknown model entries are rejected. The SHA-256 checksum detects accidental profile changes, not actual vehicle identity. Standard OBD protocols themselves are not brand-specific and cannot establish the connected manufacturer's identity.

## Generic OBD health

Import complete positive service responses without transport headers or use the explicitly approved Vgate BLE read-only path. The path requires documented classical 11-bit CAN addressing (physical request 7E0–7E7, response request+8, 250 or 500 kbit/s) and a suitable safely parked vehicle, engine off and ignition on. No automatic bus scanning or OEM-specific services are added. It queries supported PID bitmaps through 60 hex, emissions readiness (01 01), and stored, pending and permanent emissions DTCs (03, 07, 0A). Missing responses remain unknown. A negative response or malformed data ends the scan with an issue; earlier valid responses remain available. No codes are erased. This is not a full vehicle scan or official emissions inspection.

Older Opel models may use other protocols and newer vehicles may require different addressing or diagnostics; selecting a model does not verify support. Battery-electric vehicles have no live emissions scan in this workspace. The separate Insignia A UDD customization and gesture workspaces remain unchanged and do not apply automatically to other models.

## Comparison and signal library

Compare two reports with identical profile fingerprints; interpreted fields are recomputed from raw stored responses. Missing code lists cannot be compared. A disappeared code is not proof of repair. Save a DBC inventory linked to your selected profile and the original file hash; the inventory does not validate signal meanings or convert proprietary coding definitions. Use only your own authorized DBC. Save exported data privately.

German/English UI; technical values remain unchanged. No manufacturer-specific configuration data is bundled, and no model has been physically validated through this release.

References: [Opel models](https://www.opel.de/tools/konfigurieren.html), [OBD readiness PID 01](https://obd2pid.com/pids/01-01).
