"""Replay public Yemen scenes against a separate scalar NDVI quality check."""
import json
from collections import Counter
from math import isclose, isfinite
from statistics import median

import pipeline
from core import analyze


def replay(day, scene_id, expect_usable):
    """Run the normal public pipeline for one acquisition day and match its scene."""
    masks = {}

    def check(red, nir, scl, mask):
        counts, usable = Counter(), []
        for r, n, cls, inside in zip(red.flat, nir.flat, scl.flat, mask.flat):
            if not inside:
                continue
            counts[int(cls)] += 1
            if cls in (4, 5) and isfinite(r) and isfinite(n) and r >= 0 and n >= 0 and r + n > 0:
                usable.append((n - r) / (r + n))
        total = sum(counts.values())
        eligible = len(usable) >= 30 and 10 * len(usable) >= 7 * total
        out, grid = analyze(red, nir, scl, mask)
        assert (out["field_pixels"], out["valid_pixels"]) == (total, len(usable))
        assert (out["status"] == "usable") == eligible
        if eligible:
            assert isclose(out["median_ndvi"], median(usable), rel_tol=0, abs_tol=1e-12)
        else:
            assert all(out[k] is None for k in ("median_ndvi", "p10", "p90"))
        masks["current"] = dict(scl_counts=dict(sorted(counts.items())), oracle_eligible=eligible)
        return out, grid

    def process(area, item):
        if item["id"] != scene_id:
            raise ValueError("This replay is pinned to the documented scene")
        result = pipeline.process_scene(area, item)
        return {**result, **masks.pop("current")}

    saved_analyze = pipeline.analyze
    try:
        pipeline.analyze = check
        run = pipeline.run(pipeline.DEMO, day, day, scene_processor=process)
    finally:
        pipeline.analyze = saved_analyze
    assert len(run["observations"]) == 1, f"{scene_id}: source missing or unreadable"
    observation = run["observations"][0]
    assert observation["scene_id"] == scene_id
    assert (observation["status"] == "usable") == expect_usable
    return observation


CASES = [
    ("2026-07-10", "S2A_T38PMC_20260710T074437_L2A", False),
    ("2026-08-02", "S2B_T38PMC_20260802T074356_L2A", True),
    ("2026-08-12", "S2B_T38PMC_20260812T074332_L2A", False),
    ("2026-11-10", "S2B_T38PMC_20261110T073820_L2A", False),
]

if __name__ == "__main__":
    observations = [replay(*case) for case in CASES]
    print(json.dumps({"study_kind": "public-example", "native_resolution_m": 10,
                      "observations": observations}, indent=2, allow_nan=False))
