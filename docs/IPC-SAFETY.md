# IPC safety and menu customization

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

