# Experience Edition

Open **Opel Experience Studio** in the sidebar. Save or import an Opel vehicle profile in My Garage. The active profile is stored in the current Streamlit session; download the JSON profile to keep it between sessions. Creating a profile is not vehicle discovery.

- **Experience Profiles**: choose OPC Experience, Night Edition, Comfort Mode, Show Mode or Custom. Select desired features, optionally attach the current vehicle's light project and a conceptual trigger. Export a non-executable JSON project.
- **Light Designer Pro**: edit a Boolean grid of 16 individual logical lamp tracks, up to 32 slots, 100–5000 ms per slot, up to eight repeats and 30 seconds total. Play the visual model, export the light sequence or attach it to the active vehicle profile.
- **BCM Explorer**: historical MY2014 diagnostic listing and XML file references, distinguishing separately listed lamps, grouped tests and undocumented channels. These listings do not identify physical actuator addresses or prove MY2017 compatibility.
- **Compatibility Center**: validates project integrity and profile association and lists the requested modules, lamp evidence and unresolved firmware/write/recovery requirements. No trigger listener, automatic scan, write commands or real lighting control.

Python API: import `OpelExperience` from `opel_decode.api`. Its methods are `build`, `verify`, `readiness`, `capability_catalog`, and `from_tracks`. Existing light sequence JSON files remain compatible with the earlier light sequence editor. Project and vehicle profile hashes detect corruption, not authenticity.

No proprietary BCM files are included. Keep vehicle profile aliases and original data private. The garage and profile controls in this release are scoped to Experience Studio, not a global persistent database. Existing IPC evidence and recovery planning tools remain available separately. Real coding, actuator control, hardware-specific firmware validation and automatic recovery remain unimplemented.
