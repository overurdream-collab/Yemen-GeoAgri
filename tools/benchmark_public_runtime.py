"""Measure bounded live runtime on the built-in public Yemen example only."""
import json
from pathlib import Path
import resource
import subprocess
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
CASES = (
    ("single_clear", "2026-12-05", "2026-12-05"),
    ("single_cloudy", "2026-11-10", "2026-11-10"),
    ("three_date_window", "2026-12-05", "2026-12-10"),
)


def probe(label, start, end):
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    clock = perf_counter()
    result = None
    status = "execution_error"
    try:
        run = subprocess.run(
            [sys.executable, "pipeline.py", "--public-example", "--start", start, "--end", end],
            cwd=ROOT, capture_output=True, text=True, timeout=95, check=True,
        )
        result = json.loads(run.stdout)
        status = "readable" if result["observations"] else "no_readable_observation"
    except subprocess.TimeoutExpired:
        status = "timeout"
    except (subprocess.CalledProcessError, OSError, ValueError, TypeError, KeyError):
        pass
    wall = perf_counter() - clock
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    return {
        "case": label, "start": start, "end": end, "status": status,
        "wall_s": round(wall, 3),
        "cpu_s": round(after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime, 3),
        "usable_dates": result["usable_dates"] if result else None,
        "scenes": [r["scene_id"] for r in result["observations"]] if result else [],
    }


if __name__ == "__main__":
    print(json.dumps({"scope": "Built-in public Yemen example; serial, fresh process per case",
                      "measurements": [probe(*case) for case in CASES]}, indent=2))
