# CAN Flight Recorder (3.1)

A local, bilingual, read-only analysis workspace for existing CAN recordings. It does not record live traffic, send frames, or control the vehicle. The default synthetic cluster example is not an Opel signal map.

## Timing profile

Load a classical candump text recording (up to 4 MiB and 100,000 frames). The workspace rejects parser errors. It groups frames by interface and arbitration ID, with standard and extended IDs kept separate. It reports frame counts, observed payload lengths, mean observed message frequency, median and maximum inter-frame intervals, and intervals longer than three times the median. Timing requires valid ordered timestamps; zero-span traces have no calculable frequency. Long intervals are descriptive observations, not proof of missing messages or a bus fault.

## Session comparison

Load a second recording to compare common and exclusive channels, frame counts, frequency differences and observed payload lengths. Matching identifiers do not establish matching vehicle configurations or operating conditions. Interface names must match for the channels to be compared. The comparison does not align two traces in absolute time.

## Signals and events

Load a matching authorized DBC for physical signal decoding (the synthetic demo includes its own DBC). Choose one explicitly decoded signal, a user-defined upper or lower threshold, and the maximum allowable gap between samples. The event list distinguishes threshold entry, exit, a gap, and a condition already observed active at the start or after a gap. It never interpolates across missing observations. Thresholds are not manufacturer specifications. The display shows recorded points, a threshold line and up to 100 event markers; the event report retains the first 500 events and the complete count. Export the selected signal as CSV and the analysis with original file hashes as JSON.

Keep recordings and exported evidence private. No automatic ECU coding or fault diagnosis is available.
