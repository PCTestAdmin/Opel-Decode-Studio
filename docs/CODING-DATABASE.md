# Opel Coding Database (4.3)

A read-only source-linked research catalogue with eighteen named IPC parameters and three reported data identifiers (00A1, 00A3, 00A5).

## Provenance and applicability

- [Insignia B forum, GMPROG report, 2 December 2022](https://www.insignia-b-forum.de/forum/thread/2228-tacho-informationen-mit-gmprog-freischalten/): author reports a 2019 Insignia B with P16 IPC V3. Eight listed functions were reportedly activated; the maintenance menu was not tested, and the G-force default behavior is reported separately; the design variant attempt did not produce the desired logo. These are owner reports, not verified factory definitions.
- [Eight-inch Insignia A XML report](https://www.scribd.com/document/1029129797/Manually-Activate-Some-of-the-Menus-and-Pocket-Gauges): four named display definitions, reported on an eight-inch unit, organized under the UHS research profile. The exact firmware/part number is unspecified. Applicability to the 4.2-inch UDD is unknown.

No parameter has been verified against the target vehicle or a complete firmware-specific layout. No byte offsets, write values, security-access keys or executable coding payloads are generated. Source references are not endorsements of external programming instructions.

## Workspace

1. Select the research profile. Filter the catalogue by DID, name or reported profile. UDD has no source-profile matches and no verified firmware definition.
2. Optionally upload an existing UDD identification snapshot. Its integrity and hardware/software fields are checked; they are attached as evidence only, not treated as a verified layout match.
3. XML Explorer reads an authorized UTF-8 XML export, recognizes exact parameter names including ParameterName children, and reports explicit values, source DID context, duplicates and ambiguous entries. Nested configuration definitions, default values and interpretation tables are not current readback. A direct value is still an unauthenticated file observation, not proof of actual ECU state.
4. XML Comparison compares named fields only when each file has one explicit value and matching DID context. Original references are retained for observed differences, not verified ECU rollback data. Neither file identity nor physical vehicle identity is established by matching names.
5. DID Explorer inspects an already recorded complete positive response (62 + DID + data). It identifies the block, displays opaque data and its SHA-256, and lists source hints without decoding unknown offsets. No live requests are issued.

Limits: XML up to 2 MiB, 30,000 nodes, 3,000 matches; DTD/entity declarations rejected. Exported JSON contains private evidence; save locally. The previous IPC Safety Vault and Personalization Studio remain available independently. Actual vehicle coding and automatic recovery remain unimplemented.


## Deep Research additions (4.3)

Six newly indexed names: P_MAINTENANCE_DUE_MENU_PRESENT, P_NG_GFORCE_MENU_DEFAULT, P_AFE_STATISTICS_MENU_PRESENT, P_COMPASS_DISPLAY_MENU_PRESENT, P_HUD_ROADSIGN_PAGE_ENABLE, P_DIC_SPEED_CURVE_MENU_ENABLED. The three UHS research entries from the [UHS project discussion](https://www.cameraloops.ru/forums/topic/3426-a-basic-ipc-project-ive-been-toying-with/) have an unspecified vehicle model, not an asserted Insignia A match. GMPROG entry numbers are list identifiers, not byte offsets. Hardware/software/calibration identifiers remain unknown.

The Research references tab includes the [MY16+ UDD XML family listing](https://www.cameraloops.ru/files/category/14-ipc-files/) for 39094184.xml / setup 10009872, the [IPC variant guide](https://www.fwlabs.co.uk/docs/guides/identifying-modules), links to BCM/HMI research, historical Astra H/Corsa D CAN projects, and the OPL Monitor adapter restriction. The XML itself is not bundled or validated against the target. Reported logo variants are retained as separate observations by profile, never as defaults for Insignia A UDD.

The Astra J 2014 reference comparison analyzes the published ECO and Performance XML defaults from [this discussion](https://www.cameraloops.ru/forums/topic/2685-astra-j-2014-ipc-calibration-needed/) only under the Astra J research profile. These are not real readbacks and cannot be loaded as recorded-block backups through the reference feature.

DID original backup accepts one to three complete recorded positive UDS responses for 00A1/00A3/00A5, with a private alias and user-supplied hardware/software labels. Each block retains exact hex data, length and SHA-256; the snapshot includes its own timestamp and hash. DID block comparison checks matching labels/profile, later snapshot time, and integrity. Missing blocks and differing lengths are flagged; equal-length blocks are compared byte by byte. No bit meaning is inferred. The labels and timestamps are not independent proof of ECU identity or acquisition time. The snapshot is unencrypted, not a complete restorable ECU backup, and has no write or automatic recovery path.

XML now also recognizes ModificationItem IDREF and explicitly named parameter defaults and bit lengths as definition evidence, not current values. This is still a limited importer, not a full native SPS2 schema implementation.

## Experimental live baseline acquisition

The new DID-Live-Auslesung view can read the three research DIDs twice, bracketed by matching hardware/software identification, via a documented physical Linux ISO-TP endpoint. All six DIDs and the correct bus must be independently documented before use. It stops at any negative, unexpected, missing or inconsistent response. Only complete matching observations are exported. No automatic discovery, session change, security access, reset or write. The target vehicle and hardware have not been tested; iCar Pro BLE is not approved for this path. Comparing two baselines requires equal target, alias, endpoint and observed identity fields. This is not a full ECU backup or recovery procedure.

For actual customization today, [OPL Monitor](https://www.oplmonitor.eu/en/) lists the UDD dashboard option and requires its supported vLinker MC or OBDLink MX+ interface. [ForgePoint](https://fwlabs.co.uk/docs/guides/using-forgepoint) documents module configuration and backup workflows; verify exact vehicle and module support with the vendor. These are separate tools, not integrated writing backends. No public, verified UDD firmware definition or supported integration API was established.

## XML & RPO compatibility (4.5)

Open Opel Coding Database → XML- & RPO-Kompatibilität. Import an authorized XML definition and an IPC identification or repeated-read baseline JSON. Optionally import explicit three-character RPO codes as a text list or a recognizable XML BuildRecord; opaque native .bld formats are not decoded. VINs are not included in the exported RPO list. The inventory records explicit DID context, named fields, default values, bit-length hints, choices and RPO hints. It does not interpret opaque GM rule expressions or infer field offsets.

The project-local neutral schema is only a reference preview: an ipc-definition root with schema="1", profile and optional raw f188/f189/f191 declarations; parameter children with name, did and optional default; rule children with all/none RPO lists and a value. Even an exact declared identity match never grants writing. Vendor XML and reference defaults are not vehicle readback. The original XML's hash and the observed identity fingerprint are bound to the report; a hash is not authenticity proof. A successful repeated read is not a full ECU backup.

The DID-Live-Auslesung mode now offers a python-can / can-isotp / udsoncan backend in addition to kernel ISO-TP. Both require an independently documented physical Linux SocketCAN endpoint and support for every requested DID. The library adapter permits only the six baseline read DIDs and stops on negative, malformed, missing or mismatching responses. No automatic discovery, session switching or programming. The virtual-bus tests do not establish physical vehicle compatibility.

Upstream dependencies: [python-can](https://github.com/hardbyte/python-can) (LGPL-3.0), [can-isotp](https://github.com/pylessard/python-can-isotp) (MIT), [udsoncan](https://github.com/pylessard/python-udsoncan) (MIT). No third-party GM files or OBDb signal definitions are copied into this repository. Research listings and owner-reported identifiers are not authoritative calibration definitions. [OBDb Insignia](https://github.com/OBDb/VauxhallOpel-Insignia) is an external research source only; importing or redistributing its data would require appropriate CC BY-SA attribution and licensing. SET/RES and light-switch signals still require target-specific recordings. Vgate iCar Pro BLE remains for its documented standard CAN operations; OPL Monitor's adapter compatibility does not establish an Opel Decode Studio write path.
