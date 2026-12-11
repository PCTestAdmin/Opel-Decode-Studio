# Opel Decode Studio SDK 1.0

The distribution is `opel-decode-studio` and the public import is `opel_decode.api`. Python 3.10+; no Streamlit required.

## Installation

```bash
python -m pip install git+https://github.com/PCTestAdmin/Opel-Decode-Studio.git
```

From a local checkout: `python -m pip install .`. To build distributable files locally: install `build`, then run `python -m build`. PyPI publication is not configured.

## Offline example

```python
from opel_decode.api import OpelIPC, analyze_can

ipc = OpelIPC("Insignia A UDD")
# Synthetic identification example, not real Opel firmware data.
identity = ipc.import_identity("62 F188 53\n62 F189 31\n62 F191 48")
print(ipc.fingerprint(identity))
print(analyze_can("can0 123#0102"))
```

For an authorized XML definition, call `ipc.inspect_xml(raw_bytes)`. To compare its declared metadata against an original identity record, call `ipc.assess(raw_bytes, identity=identity, rpos=b"UDD", rpos_complete=False)`. A declaration match is not a verified coding definition. RPO input is an explicit list or supported XML format; arbitrary binary BLD and proprietary rules are not interpreted.

## CLI

```bash
opel-decode --version
opel-decode models
opel-decode ipc-catalog --profile "Insignia A UDD"
opel-decode ipc-xml ipc.xml
opel-decode ipc-assess ipc.xml --identity ipc_identity.json --rpos rpos.txt
```

All CLI commands are offline and output JSON (except version/help). `--rpos-complete` requires an independently documented complete RPO list.

## Live and recorded data

`PhysicalEndpoint(interface, rx, tx)` accepts explicitly documented physical CAN IDs only. `OpelIPC.read_baseline(endpoint, alias=..., confirmed=True, backend="library")` requires independently documented DID support, a suitable configured Linux SocketCAN interface and a safely parked vehicle with engine off. The kernel backend is also available. This is experimental read-only acquisition, not an ECU backup or recovery procedure. No Vgate IPC compatibility is claimed. Use `compare_baselines` for repeated-read reports and `compare_recorded` for recorded-response snapshots; never treat differences as write instructions.

## API surface

- `OpelIPC`: catalog, references, adapter_references, import_identity, fingerprint, inspect_xml, inspect_recorded_xml, compare_xml, import_rpos, assess, inspect_response, recorded_blocks, compare_recorded, read_baseline, compare_baselines.
- `models()`, `vehicle_profile()`, `analyze_can()`, `analyze_diagnostics()`, `analyze_binary()`.
- `API_VERSION`: version of the public interface, independent of application version.

Reports are JSON-compatible dictionaries; preserve the originals locally and treat hashes as integrity checks, not authentication. No writing, security unlocking, firmware flashing or automatic restoration is implemented. No real vehicle verification is implied by virtual CAN tests.
