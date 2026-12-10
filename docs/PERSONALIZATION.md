# Opel Personalization Studio (4.1)

A BimmerCode-inspired **offline** workflow for Opel only. Select an Opel model and one of six logical module categories: IPC, BCM, HMI, DDM, PDM or HVAC. These are organizational categories, not an installed-module discovery result or confirmed ECU topology. The 18-feature catalogue distinguishes public provider hints from research goals. OPL Monitor documents DIC extra pages for Insignia A/B, Astra J/K and Zafira C and some display personalization for HMI 2.5 IO5/IO6. Exact firmware, equipment and coding parameters remain unverified. Comfort, lighting, mirror and climate options are research goals, not available vehicle functions. No safety-system deactivation, arbitrary writes or security-access implementation.

## Workflow

1. Export an Opel vehicle profile from Opel Vehicle Center.
2. Obtain an authorized original module configuration export and its actual hardware/software identifiers. Keep the original file unchanged.
3. Create an app-specific JSON array of records from independently documented parameter definitions and original values. Each record has parameter (unique string), original (string), choices (list of documented strings including original), feature (catalogue identifier or null). The downloadable example is synthetic, not an Opel definition. The app does not extract or authenticate these mappings from the source file.
4. In Original sichern, load the profile, original file and normalized record list. Save the backup JSON locally before planning. It contains the original file byte-for-byte in Base64, the observed records, hardware/software labels, timestamp and SHA-256 integrity checks. It is not encrypted, not a signature and not a complete restorable ECU backup. Keep independent copies and do not upload private files to GitHub.
5. In Basic, mapped features appear with understandable labels; Expert shows documented raw parameter names. Only supplied choices can be selected. Export a non-executable work order showing original, desired and manual reversal hints. No ECU write is sent.
6. For comparison, create a separate backup from independently obtained later evidence. Load the original and after backup in Nachher vergleichen and set the intended changes. The engine rejects differing vehicle/module identities and newer observations that contradict the same source file. Missing or differently defined fields are unresolved. Original values of comparable changed fields are retained for manual review. Matching metadata does not authenticate a physical ECU.

The input limit is 2 MiB for original files and 256 parameter records. JSON backup import is bounded and duplicate keys are rejected. The existing IPC Safety Vault and .odsafe archive are separate workflows; this new module backup is not automatically stored in either. No actual coding, automatic module discovery, automatic recovery or adapter validation is implemented.

References: [BimmerCode workflow](https://bimmercode.app/manual/), [OPL dashboard options](https://oplmonitor.eu/en/index.php?option=udccombo&view=extra), [OPL infotainment options](https://oplmonitor.eu/en/).
