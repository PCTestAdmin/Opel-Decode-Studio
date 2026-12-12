# Innovation Lab (5.1)

Open Opel Experience Studio, select or create a vehicle profile, and choose one of the three workspaces.

## ECU Passport

Import an IPC live baseline and/or BCM identity report for an Insignia A MY2017. Confirm they belong to the selected vehicle. The BCM read option uses the existing experimental read-only SDK on a documented physical Linux SocketCAN endpoint; it requires explicit confirmation of endpoint and DID support. No automatic discovery or actuator tests. Save the original reports in a local passport, or compare it to an older passport. Missing reports remain unknown. User-declared vehicle association and hashes do not authenticate the physical ECU. Do not share passports publicly: they contain original vehicle data.

## Coding Detective

Import five Personalization Studio module backups in A1/B1/A2/B2/A3 order. A is the original setting, B an alternate setting for one supported comfort/display feature. Make changes only through an independently supported vehicle menu or authorized tool. Restore the original setting at the end of the experiment. Keep all other settings unchanged. The tool checks vehicle profile, module, hardware and software labels, timestamps, choices and source integrity, then identifies named parameters whose observed values repeat in an A/B pattern. Other changes and missing/inconsistent fields are reported as confounders. Identical source files cannot substantiate contradictory normalized observations. Even an isolated association does not establish causality or a writable firmware field. No guessed offsets or write instructions.

## Scenario Lab

Load an Experience project containing a light design. Test its conceptual trigger with normal completion, movement, ignition-on, unknown state, repeat trigger or a blocked start. The results are simulated events and virtual lamp states, not measured vehicle states. Unknown or invalid simulated state cancels playback; output ends at replay completion. This is not a real vehicle safety controller.

## SDK

`from opel_decode.api import OpelInnovation`

Methods: `passport`, `verify_passport`, `compare_passports`, `detective`, `scenario`.

All reports are non-executable. No ECU coding, live trigger listener, actuator control or automatic restoration is introduced.
