# Custom Shortcut Studio (4.4)

This workspace is for **virtual menu replay** from recorded Opel CAN traffic. It does not activate a physical IPC menu, alter cruise control, transmit CAN messages, or implement an in-car runtime.

## Workflow

1. Use Steering Button Learner to build observed profiles for buttons (e.g. SET, RES, OK). Include separate training/control captures. Profiles are observational, not OEM definitions.
2. Load two to twelve profiles belonging to the same private vehicle alias. The workspace defaults to SET/RES when those exact labels are present; otherwise the first two labels are selected. Choose one to three buttons per opening and closing combination. Identical combinations and subset overlaps are rejected.
3. Choose separate hold durations between one and five seconds (default two). Export/import the JSON shortcut profile, which binds exact button-profile hashes and includes an integrity checksum.
4. Upload a timestamped candump and authorized matching DBC. Map the six documented guards: light switch OFF=1, ignition ON=1, cruise active=0, parking brake engaged=1, speed=0 km/h, engine speed=0 rpm. These meanings require independent documentation.
5. The virtual engine requires all signals to be fresh within 0.5 seconds, a full release before arming, and exactly the selected pressed buttons. Incompatible additional presses, conflicting samples, signal expiry, missing guards or loss of safe conditions close/reset the virtual menu. The end of capture closes the virtual menu. The replay shows time, event, reason, and source line. Export the replay and its capture/DBC fingerprints for local review.

The collision check covers only imported profiles, not every original steering-wheel feature or vehicle behavior. Host-arrival timing from BLE is not reliable CAN timing. The separate Live-Tastenbeobachtung and Linux SocketCAN views reuse the existing bounded observation tools, not live shortcut execution. Learn and test only while safely parked. The existing IPC Gesture Lab remains available.

No firmware-specific temporary menu command has been verified for Insignia A UDD. No autonomous vehicle accessory, permanent recoding, original cruise-control suppression or automatic recovery is implemented. An actual vehicle integration requires validated hardware, firmware, signal definitions and a safe supported menu interface.