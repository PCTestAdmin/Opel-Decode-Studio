# IPC Gesture Lab (3.0)

This is a recorded-data gesture recognizer, not a feature installed in the original UDD. It cannot change the actual cluster menu, cruise control, lights or any other vehicle system. No CAN traffic is transmitted. No verified Insignia signal mappings or UDD gesture firmware are provided.

## Intended virtual behavior

- Hold SET for two seconds to open; hold RES for two seconds to close.
- Light switch OFF, ignition ON, parking brake applied, zero vehicle speed and zero engine RPM, cruise inactive.
- A complete release of both buttons is required before a new action. Simultaneous buttons, missing/conflicting signals, stale samples, a recording gap or lost safety conditions invalidate a gesture and close an open virtual menu.
- All eight documented signal channels must be present. Each channel must be refreshed at least every 0.5 seconds, and timestamps must be nondecreasing. These conservative thresholds are design choices for offline evaluation, not verified vehicle timing. Event-driven/sparse logs may not qualify.
- Never turn off vehicle lights while driving to operate a menu.

## Use

Load a timestamped candump recording and the matching authorized DBC. Assign eight unique channels, confirming each binary signal is documented as 0/1 with the displayed meaning; speed must use km/h and RPM must use rpm or 1/min. The tool does not guess IDs, invert undocumented flags or derive switch states from unknown bytes. Parser/decoder errors block analysis. Export detected events, mapped channels and the hashes of both input files as JSON.

A detected event is only an interpretation of the supplied recording; its timestamp is the point at which the condition was observed, not an assurance of continuous vehicle state between samples. Capture termination does not imply the last state is still current. No validated real-time interlock is claimed.

For a real OEM display implementation, verified IPC firmware/menu-navigation support and a safe supported integration path would be required. OPL Monitor documents activation of existing hidden options, not arbitrary hotkey programming: https://www.oplmonitor.eu/en/
