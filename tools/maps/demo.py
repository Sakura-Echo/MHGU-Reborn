"""Write small, game-independent map-field examples."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from map_quality import terrain_relief, water_ripple, bounded_displacement

out = Path(__file__).with_name("demo-output")
out.mkdir(exist_ok=True)
payload = {}
for zone in (2, 6):
    relief = bounded_displacement(terrain_relief(16, 12, zone, 0.12), 0.12)
    ripple = water_ripple(16, 12, phase=zone * 0.41, stream=zone == 6)
    payload[str(zone)] = {
        "relief_min": min(map(min, relief)),
        "relief_max": max(map(max, relief)),
        "ripple_min": min(map(min, ripple)),
        "ripple_max": max(map(max, ripple)),
    }
(out / "fields.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
print(out / "fields.json")
