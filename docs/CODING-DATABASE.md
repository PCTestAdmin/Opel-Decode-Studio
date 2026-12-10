# Opel Coding Database (4.2)

A read-only source-linked research catalogue with twelve named IPC parameters and three reported data identifiers (00A1, 00A3, 00A5).

## Provenance and applicability

- [Insignia B forum, GMPROG report, 2 December 2022](https://www.insignia-b-forum.de/forum/thread/2228-tacho-informationen-mit-gmprog-freischalten/): author reports a 2019 Insignia B with P16 IPC V3. Eight listed functions were reportedly activated; the design variant attempt did not produce the desired logo. These are owner reports, not verified factory definitions.
- [Eight-inch Insignia A XML report](https://www.scribd.com/document/1029129797/Manually-Activate-Some-of-the-Menus-and-Pocket-Gauges): three named gauge definitions, reported on an eight-inch unit, organized under the UHS research profile. The exact firmware/part number is unspecified. Applicability to the 4.2-inch UDD is unknown.

No parameter has been verified against the target vehicle or a complete firmware-specific layout. No byte offsets, write values, security-access keys or executable coding payloads are generated. Source references are not endorsements of external programming instructions.

## Workspace

1. Select the research profile. Filter the catalogue by DID, name or reported profile. UDD has no source-profile matches and no verified firmware definition.
2. Optionally upload an existing UDD identification snapshot. Its integrity and hardware/software fields are checked; they are attached as evidence only, not treated as a verified layout match.
3. XML Explorer reads an authorized UTF-8 XML export, recognizes exact parameter names including ParameterName children, and reports explicit values, source DID context, duplicates and ambiguous entries. Nested configuration definitions, default values and interpretation tables are not current readback. A direct value is still an unauthenticated file observation, not proof of actual ECU state.
4. XML Comparison compares named fields only when each file has one explicit value and matching DID context. Original references are retained for observed differences, not verified ECU rollback data. Neither file identity nor physical vehicle identity is established by matching names.
5. DID Explorer inspects an already recorded complete positive response (62 + DID + data). It identifies the block, displays opaque data and its SHA-256, and lists source hints without decoding unknown offsets. No live requests are issued.

Limits: XML up to 2 MiB, 30,000 nodes, 3,000 matches; DTD/entity declarations rejected. Exported JSON contains private evidence; save locally. The previous IPC Safety Vault and Personalization Studio remain available independently. Actual vehicle coding and automatic recovery remain unimplemented.
