"""Verify provenance and quality invariants in archived PUBLIC Yemen NDMI JSON.
This is not satellite reprocessing or field validation.
"""
import argparse
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import re


SCENE = re.compile(r"^S2[A-Z]_T[0-9]{2}[A-Z]{3}_(\d{8})T\d{6}_L2A$")
PROFILE = {
    "mode": "live",
    "study_kind": "public-example",
    "product": "NDMI_B8A_B11",
    "source": "Sentinel-2 L2A / Earth Search",
    "native_resolution_m": 20,
    "minimum_valid_pixels": 30,
    "minimum_coverage": 0.7,
}
METRICS = ("p10", "median_ndmi", "p90")


def verify(record):
    if not isinstance(record, dict) or any(
        type(record.get(key)) is not type(value) or record[key] != value
        for key, value in PROFILE.items()
    ):
        raise ValueError("not the public native-grid NDMI profile")
    observations = record.get("observations")
    if not isinstance(observations, list) or not observations:
        raise ValueError("no archived observations")
    dates, scenes = [], set()
    usable = 0
    for i, row in enumerate(observations, 1):
        def require(ok, reason):
            if not ok:
                raise ValueError(f"row {i}: {reason}")

        require(isinstance(row, dict), "invalid row")
        scene = row.get("scene_id")
        match = SCENE.fullmatch(scene) if isinstance(scene, str) else None
        require(match is not None and scene not in scenes, "invalid or repeated scene")
        try:
            dt = datetime.fromisoformat(row["datetime"])
            capture = dt.astimezone(timezone.utc) if dt.tzinfo is not None else None
        except (TypeError, ValueError, KeyError, OverflowError) as exc:
            raise ValueError(f"row {i}: invalid capture time") from exc
        date = row.get("date")
        require(capture is not None and capture.date().isoformat() == date
                and capture.strftime("%Y%m%d") == match[1],
                "capture date, scene and reported date disagree")
        require(not dates or dates[-1] < date, "dates must be unique and ordered")
        n, k = row.get("field_pixels"), row.get("valid_pixels")
        require(type(n) is int and type(k) is int and 0 <= k <= n,
                "invalid pixel counts")
        ratio = k / n if n else 0
        coverage = row.get("coverage")
        require(type(coverage) in (int, float)
                and coverage == round(ratio, 4), "coverage disagrees with pixel counts")
        good = k >= 30 and 10 * k >= 7 * n
        require(row.get("status") == ("usable" if good else "insufficient_data"),
                "quality status disagrees with exact coverage")
        require(all(key in row for key in METRICS), "missing metric fields")
        values = [row[key] for key in METRICS]
        if good:
            require(all(type(x) in (int, float) and -1 <= x <= 1 and math.isfinite(x)
                        for x in values) and values == sorted(values),
                    "nonfinite, out-of-range or misordered percentiles")
            usable += 1
        else:
            require(all(x is None for x in values), "insufficient data exposed an index")
        dates.append(date)
        scenes.add(scene)
    require_count = record.get("usable_dates")
    if type(require_count) is not int or require_count != usable:
        raise ValueError("usable_dates disagrees with rows")
    return {"scope": "archived_public_example_quality_only",
            "observations": len(dates), "usable_dates": usable,
            "first_date": dates[0], "last_date": dates[-1]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence", type=Path)
    args = parser.parse_args()
    try:
        result = verify(json.loads(args.evidence.read_text(encoding="utf-8")))
    except (OSError, ValueError) as exc:
        parser.exit(1, f"INVALID PUBLIC EVIDENCE: {exc}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
