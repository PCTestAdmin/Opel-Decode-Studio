# Steering Button Learner (3.2)

## Goal

Correlate a single physical steering-wheel button with repeated changes in recorded CAN data. This is a read-only research tool, not a verified Opel decoder or a way to control the original IPC.

## Five independent recordings

While safely parked, engine off and parking brake applied, keep other controls and vehicle state unchanged. Record the same interface and network in each phase:

1. Button released.
2. Button held.
3. Button released.
4. Same button held again.
5. Button released again.

Upload five classical candump recordings or use the experimental BLE capture path. Select one tested button label, e.g. SET or RES. The label is an annotation, not an automatically identified button. The algorithm compares equal interface/ID/payload length groups with at least three frames in every phase. It considers only bits stable within each recording, matching across all rest phases and matching across both press phases with opposite rest/press values. It cannot recognize every event-only, multiplexed or multi-bit encoding. Correlated candidates may be unrelated to the button; use independent hold and release recordings to check them. A candidate is not a DBC definition or a validated OEM mapping. A control recording can be classified as rest-pattern, press-pattern, mixed or insufficient. No automatic transfer to Gesture Lab or vehicle coding.

## Experimental Vgate BLE capture

The implementation uses only adapter AT setup and monitoring commands, with a confirmed classical 11-bit CAN bitrate (250 or 500 kbit/s), auto-formatting/flow-control disabled, explicit silent mode requested and a four-second monitoring window. Unsupported commands, early monitor termination, buffer overflow or unexpected data discard the capture. The parser accepts only supported raw frame formatting. No diagnostic requests are issued. Bluetooth notification arrival times are not CAN timestamps; the logs intentionally contain none. They cannot establish accurate gesture hold times.

An OK from AT CSM1 is not proof of actual electrical silence. The iCar Pro firmware and accessible vehicle network have not been independently validated. Only use the live path after a suitable independent bench check of silent operation and correct bus. The iCar Pro may not receive the GM body network carrying the steering controls. If so, use authorized recordings from a suitable listen-only interface on the correct network. Do not probe arbitrary networks or change bitrate while connected to an unknown bus.

## Limits

No transmission of CAN frames, no writing to the IPC, no vehicle control, no automatic menu activation. No live continuous detector; each capture is a short independent observation. Do not operate the tool while driving. Keep logs private.

References: [ELM-compatible monitor commands](https://www.scandoc.de/de/develop/elm327.html), [Vgate iCar Pro product information](https://vgatemall.com/products-detail/i-9?products=9).

## Reusable button profiles and replay (3.3)

After the five-phase learning process, select a candidate. In the profile section supply a private vehicle alias (not a VIN) and three additional independently recorded logs: target released, target held, and only a different button held. The selected candidate must reproduce in the training data and match all three expected control patterns. Exact duplicate control file hashes are rejected. Different hashes alone cannot establish independent acquisition; the user must verify provenance and comparable conditions. The other button test excludes only that tested condition, not every possible confounder. The resulting JSON profile stores the label, alias, candidate fields, capture hashes, control results, and an integrity checksum. The checksum is not a signature, and the profile does not include raw recordings; save those separately if reproducibility matters.

Open **Steering Button Replay**, load up to 12 saved profiles with the same vehicle alias, then load a new independent candump recording. Duplicate button labels and profiles sharing the same bit are rejected. The workspace reports observed press/release transitions, initial observations, and (for fully timestamped, nondecreasing captures) stale signals after 0.5 seconds and observed press-to-release intervals. A held button at capture start is not treated as a new press. Untimestamped BLE captures support sequence-only analysis, with no hold-time or freshness calculation. The last observation is not the current physical state. Export up to 5,000 events as CSV or JSON; the complete event count is retained. The timestamp and freshness rules are conservative offline design choices, not validated vehicle interlocks.

Neither a profile nor replay results establish an OEM mapping, true continuous hold duration, or safe menu navigation. No automatic Gesture Lab binding, live continuous detection, CAN transmission or IPC writes are implemented.

## Live Steering & Virtual IPC (3.4)

Load saved profiles in the new workspace. The experimental BLE observation mode updates the button table during a single four-to-eight-second monitoring window. It processes complete monitor lines and reports host arrival time only, not hardware CAN timestamps. Observations are provisional until the bounded capture completes; malformed output, overflow, early stop or disconnect invalidates the run. A host-arrival gap exceeding 0.5 seconds invalidates that button state. All states become unknown after the monitoring window. This is not a continuous background service and cannot determine reliable physical hold durations. Independent bench verification of silent adapter operation and correct bus remains mandatory; the iCar Pro is not hardware validated.

Virtual menu replay combines two distinct learned button profiles with six separately documented DBC guard channels (light switch off, ignition, cruise inactive, parking brake, speed and RPM) in the same timestamped capture. Select the SET and RES profiles explicitly and confirm guard signal definitions. The existing two-second gesture and freshness checks are applied to recorded signals only; missing/invalid evidence blocks replay. A timeline slider shows whether the local virtual menu was open or closed at a detected event. This does not control the original cluster. No live gesture-triggered ECU command is generated. Actual UDD menu activation/navigation remains unavailable without verified OEM support and a validated integration path.

## Longer Linux observation and UDD readiness (3.5)

The Linux SocketCAN mode receives existing classical CAN frames for a selected duration of 10–300 seconds, stopping earlier at 100,000 frames. A compatible independently bench-verified physical listen-only interface must already be configured on the correct bus. The software never configures the bitrate, changes link state or sends frames. It queries iproute2 JSON controller state before reception and periodically during the window; unexpected or unsupported controller states fail closed. Driver-reported listen-only mode is not proof of electrical silence. Profile interface identifiers must match the capture interface. This is not a continuous background daemon, hardware timestamps or a validated safety interlock. The Vgate BLE path remains a separate experimental four-to-eight-second mode. The interface check and the UDD readiness checklist do not authorize any writing.

Original UDD menu navigation and configuration are still unimplemented. OPL Monitor lists vLinker MC or OBDLink MX+ for dashboard activation, not iCar Pro. See https://www.oplmonitor.eu/en/ and https://docs.kernel.org/networking/can.html. Actual IPC identification, documented firmware-specific navigation, appropriate bus and adapter, and validated full configuration backup/recovery require physical evidence.
