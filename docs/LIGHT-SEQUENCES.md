# Light sequence editor

Open **Opel Personalization Studio → Lichtsequenz-Editor**. Choose a template or custom sequence. Each step selects any combination of 16 logical lamps independently, with 100–5000 ms duration in 50 ms increments. An empty selection is a pause. Set 1–8 repetitions (maximum total 30 seconds), play/pause/scrub the schematic, or export and reopen a JSON project.

The editor is a local screen-only preview. It does not activate real lights, provide a BCM firmware definition, or produce CAN commands. Individual physical outputs, brightness control, trigger support and legal on-vehicle use are not established. The final preview state turns all displayed lamps off; this is not a real vehicle restore operation.

Python SDK:

```python
from opel_decode.api import OpelLighting
lights = OpelLighting()
project = lights.build_sequence([
    {"duration_ms": 400, "lamps": ["indicator_fl"]},
    {"duration_ms": 400, "lamps": ["indicator_fr"]},
], repeat=3)
print(lights.sequence_timeline(project))
print(lights.sample_sequence(project, 400))
```

Project hashes detect accidental changes, not authenticity. Import rejects unknown channels, malformed timing, changed integrity metadata and executable fields. Presets are illustrative and are not OEM coding values.

References: [BimmerCode supported functions](https://bimmercode.app/vehicles/f32/), [HappyLightShow manual](https://de.readkong.com/page/handbuch-happylightshow-4455250). Neither supplies a validated, reusable Insignia A MY2017 BCM output mapping or a supported arbitrary sequence write procedure.
