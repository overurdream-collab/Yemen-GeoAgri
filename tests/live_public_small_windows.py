"""Measure size/position sensitivity on one real public grid, not farm accuracy."""
import argparse
import json
from statistics import median

import numpy as np

import pipeline

SCENES = {
    "2026-08-02": "S2B_T38PMC_20260802T074356_L2A",
    "2026-07-10": "S2A_T38PMC_20260710T074437_L2A",
}
SIZES = (3, 5, 6, 10)


def summarize(ndvi, footprint, size):
    rows, cols = footprint.shape
    all_windows = [ndvi[y:y+size, x:x+size].ravel().tolist()
                   for y in range(rows-size+1) for x in range(cols-size+1)
                   if footprint[y:y+size, x:x+size].all()]
    counts, values = [], []
    for window in all_windows:
        clear = [v for v in window if np.isfinite(v)]
        counts.append(len(clear))
        if len(clear) >= 30 and 10*len(clear) >= 7*len(window):
            values.append(median(clear))
    return {"size_m": 10*size, "pixels_per_window": size**2,
            "overlapping_windows": len(counts), "usable_windows": len(values),
            "max_valid_pixels": max(counts, default=0),
            "usable_ndvi_range": [min(values), max(values)] if values else None}


def replay(day, item_id):
    candidates = [item for item in pipeline.discover(pipeline.DEMO, day, day)
                  if item["id"] == item_id]
    if len(candidates) != 1:
        raise RuntimeError(f"Expected exactly one pinned scene for {day}")
    obs, ndvi, mask, _, gt = pipeline._read_scene_grid(
        pipeline.DEMO, candidates[0], pipeline._remote_asset)
    if (gt[1], gt[5]) != (10, -10):
        raise RuntimeError("Expected 10 m grid")
    return {"scene_id": item_id, "valid_in_example": obs["valid_pixels"],
            "pixels_in_example": obs["field_pixels"],
            "windows": [summarize(ndvi, mask, n) for n in SIZES]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--day", choices=SCENES, action="append")
    days = parser.parse_args().day or list(SCENES)
    print(json.dumps({"study_kind": "public-example",
                      "observations": [replay(day, SCENES[day]) for day in days]},
                     indent=2, allow_nan=False))
