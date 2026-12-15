"""Audit the archived public Yemen NDVI evidence offline; no imagery is re-read."""
import json
from pathlib import Path
from math import isfinite
import re

EVIDENCE = Path(__file__).resolve().parent / "docs" / "evidence"
FILES = ("YEMEN_CLOUD_QUALITY_RESULTS.json", "YEMEN_LIVE_CALIBRATION_RESULTS.json",
         "YEMEN_COMMON_PIXELS_RESULTS.json", "YEMEN_SMALL_WINDOWS_RESULTS.json")
SCENE = re.compile(r"S2[A-Z]_T38PMC_20\d{6}T\d{6}_L2A")


def check(ok, label):
    if not ok:
        raise ValueError(label)


def integer(v, upper):
    return type(v) is int and 0 <= v <= upper


def number(v, low, high):
    return type(v) in (int, float) and isfinite(v) and low <= v <= high


def eligible(n, total):
    return n >= 30 and 10 * n >= 7 * total


def audit(cloud, calibration, common, windows):
    for d in (cloud, common, windows):
        check(d["study_kind"] == "public-example", "expected archived public evidence")
    scenes = {}
    for row in [*cloud["observations"], *calibration["public_example"]["observations"]]:
        scene = row["scene_id"]
        check(isinstance(scene, str) and SCENE.fullmatch(scene), "unexpected scene")
        check(scene[11:19] == row["date"].replace("-", ""), "scene/date mismatch")
        n, total = row["valid_pixels"], row["field_pixels"]
        check(total == 1077 and integer(n, total), "scene pixel count")
        check(number(row["coverage"], 0, 1) and abs(row["coverage"] - n/total) <= .000050001,
              "scene coverage")
        passed = eligible(n, total)
        check(row["status"] == ("usable" if passed else "insufficient_data"), "scene quality status")
        vals = [row[k] for k in ("p10", "median_ndvi", "p90")]
        check(all(number(v, -1, 1) for v in vals) and vals == sorted(vals) if passed else
              all(v is None for v in vals), "scene NDVI missing or leaked")
        if scene in scenes:
            check(scenes[scene] == n, "duplicate scene count mismatch")
        scenes[scene] = n
    check(bool(scenes) and bool(common["comparisons"]) and bool(windows["observations"]),
          "empty evidence section")
    pair_ids, window_ids = set(), set()
    for row in common["comparisons"]:
        a, b = row["previous_scene"], row["current_scene"]
        check(a in scenes and b in scenes and a[11:19] < b[11:19] and
              (a, b) not in pair_ids, "unmatched or repeated comparison")
        pair_ids.add((a, b))
        n, total = row["common_pixels"], row["field_pixels"]
        check(total == 1077 and integer(n, min(scenes[a], scenes[b])) and
              n >= max(0, scenes[a] + scenes[b] - total), "impossible overlap")
        passed = eligible(n, total)
        check(row["status"] == ("comparable" if passed else "insufficient_common_pixels"), "pair quality status")
        v = row["median_pixel_delta_ndvi"]
        check(number(v, -2, 2) if passed else v is None, "pair delta missing or leaked")
    window_count = 0
    for obs in windows["observations"]:
        scene = obs["scene_id"]
        check(scene in scenes and scene not in window_ids and
              obs["valid_in_example"] == scenes[scene] and obs["pixels_in_example"] == 1077,
              "window reference scene mismatch")
        window_ids.add(scene)
        check(sorted(w["size_m"] for w in obs["windows"]) == [30, 50, 60, 100], "window sizes")
        for w in obs["windows"]:
            n, width = w["pixels_per_window"], w["size_m"]
            check(n == (width//10)**2, "window grid size")
            nw, ok, peak = w["overlapping_windows"], w["usable_windows"], w["max_valid_pixels"]
            check(integer(nw, 1077) and nw > 0 and integer(ok, nw) and
                  integer(peak, min(n, scenes[scene])), "window pixel count")
            check(bool(ok) == eligible(peak, n), "window count conflicts with best coverage")
            if scenes[scene] == 1077:
                check(peak == n and ok == (nw if eligible(n, n) else 0), "clear scene window mismatch")
            span = w["usable_ndvi_range"]
            check(isinstance(span, list) and len(span) == 2 and
                  all(number(v, -1, 1) for v in span) and span[0] <= span[1] if ok else
                  span is None, "window NDVI missing or leaked")
            window_count += 1
    return {"distinct_scenes": len(scenes), "comparisons": len(pair_ids),
            "window_summaries": window_count, "scope": "archived public evidence only"}


if __name__ == "__main__":
    print(json.dumps(audit(*(json.loads((EVIDENCE / name).read_text(encoding="utf-8")) for name in FILES))))
