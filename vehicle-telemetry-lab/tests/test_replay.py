import json
import subprocess
from pathlib import Path

base = Path(__file__).resolve().parents[1]
exe = str(base / "build" / "telemetry-lab")
result = subprocess.run([exe, str(base / "fixtures" / "synthetic.csv")],
                        check=True, capture_output=True, text=True)
items = [json.loads(line) for line in result.stdout.splitlines()]
assert len(items) == 5, items
assert items[0] == {"speed_kmh": 30.0, "temperature_c": 25.0, "sequence": 254}, items[0]
assert items[-1] == {
    "accepted": 4, "malformed": 1, "unknown": 1, "rejected": 1,
    "duplicate": 1, "gap_events": 1, "rollback": 1, "stale_gaps": 1,
    "evicted": 0, "retained": 4,
}
missing = subprocess.run([exe, str(base / "fixtures" / "nonexistent.csv")],
                         capture_output=True, text=True)
assert missing.returncode == 2
print("Synthetic CLI replay and invalid path tests passed")
