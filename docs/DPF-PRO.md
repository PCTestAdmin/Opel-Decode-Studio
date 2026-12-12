# DPF Monitor Pro (5.3)

Open **Opel Monitor Center → DPF Monitor Pro**. Select/import your diesel profile or enter a private alias for the declared Insignia A MY2017. Close other OBD applications, scan for the iCar Pro BLE adapter, select it, confirm the standard physical engine endpoint and safely parked vehicle with appropriate ventilation, then start a 15–300 second recording. The requested 2–15 second interval is the pause between polling rounds; actual sample timing is recorded. The adapter disconnects at session end. Never operate the application while driving.

The owner's successful iCar Pro / OPL Monitor test is evidence of third-party adapter/vehicle compatibility, not a hardware validation of this implementation. The existing BLE/ELM parser expects a supported GATT serial profile and standard normal-addressed 11-bit CAN. Unsupported response formats stop the session.

## Read-only measurements
- Standard SAE J1979 support bitmap discovery; DPF PIDs 7A, 7B, 7C, 8B and available coolant, RPM, ECU voltage and oil temperature.
- Direct regeneration status, normalized regeneration trigger, pressure, temperatures and average time/distance between regenerations if supported. The normalized trigger is not a direct soot percentage.
- Optional, explicitly enabled community candidates for declared Insignia A MY2016/2017: 22 3039 (reported distance since regeneration) and 22 336A (raw soot candidate byte). Source: https://insignia-club.pl/viewtopic.php?p=206043 and https://www.ydiclportal.insignia-club.pl/viewtopic.php?p=208212 . Reports conflict on support and scaling; these are not verified B20DTH measurements. Unsupported candidates are removed from polling; other invalid replies stop the session. No arbitrary request console or forced regeneration.
- Standard definition reference: https://www.dashlogic.com/docs/technical/obdii_pids .

## History and events
During acquisition the interface updates the latest measured values and displays in-app notifications for observed standard regeneration status changes. Missing/unsupported status is unknown. A gap over 30 seconds never counts as a completed regeneration. Duration is the observed active span, not necessarily the full event. Start already active and end-of-recording while active are separate cases. No cross-recording episode merge and no background or phone notifications.

Keep up to 50 recordings per profile within the session; export JSON history to retain it and reimport it later. Export individual samples as CSV. Raw data and profile hashes are integrity evidence, not proof of authenticity. Keep vehicle reports private.

## Python SDK
```python
from opel_decode.api import OpelMonitor, vehicle_profile
# async context; use the actual adapter address from vgate_ble.scan()
profile = vehicle_profile("Insignia A", 2017, "diesel", "my-car")
# report = await OpelMonitor.record_dpf_ble(address, profile, confirmed=True)
# summary = OpelMonitor.analyze_dpf_recording(report["samples"])
# history = OpelMonitor.dpf_history(profile, [report])
```

This feature does not reset DPF counters, start forced regeneration, modify emissions systems or change ECU configuration. Vehicle hardware testing and verification of proprietary signals remain outstanding.
