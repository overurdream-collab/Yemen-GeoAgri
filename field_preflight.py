"""Validate a locally authorized field file without contacting an imagery source."""
import argparse
import json
import math
from pathlib import Path
import stat

from osgeo import gdal, osr
from pipeline import field, _footprint

MAX_BYTES = 65_536


def sample_small_grid(geom, bounds, source):
    """Sample possible raster alignments; none is a confirmed Sentinel scene."""
    west, south, east, north = bounds
    zone = int(((west + east) / 2 + 180) // 6) + 1
    metric = osr.SpatialReference()
    metric.ImportFromEPSG(32600 + zone)
    metric.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    polygon = geom.Clone()
    if polygon.Transform(osr.CoordinateTransformation(source, metric)) != 0:
        raise ValueError("Grid transform failed")
    west, east, south, north = polygon.GetEnvelope()
    if max(east - west, north - south) > 200:
        return {"status": "not_sampled_extent_over_200m"}
    counts = []
    for x_phase in (0, 2.5, 5, 7.5):
        for y_phase in (0, 2.5, 5, 7.5):
            left = 10 * math.floor((west - x_phase) / 10) + x_phase
            top = 10 * math.ceil((north - y_phase) / 10) + y_phase
            w = max(1, math.ceil((east - left) / 10))
            h = max(1, math.ceil((top - south) / 10))
            grid = _footprint(polygon, metric, (left, 10, 0, top, 0, -10), w, h)
            counts.append(int(grid.sum()))
    return {
        "status": "sampled",
        "pixel_width_m": 10,
        "alignments_tested": len(counts),
        "sampled_candidate_pixels_min": min(counts),
        "sampled_candidate_pixels_max": max(counts),
        "alignments_with_at_least_30_candidate_pixels": sum(n >= 30 for n in counts),
        "note_ar": "محاذاة تجريبية فقط؛ لا تثبت عدد خلايا المشهد الفعلي أو صلاحيتها.",
    }


def inspect_geometry(data, *, include_small_grid=False):
    geom, bounds = field(data)
    source, equal_area = osr.SpatialReference(), osr.SpatialReference()
    source.ImportFromEPSG(4326)
    equal_area.ImportFromEPSG(6933)
    source.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    equal_area.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    grid = sample_small_grid(geom, bounds, source) if include_small_grid else None
    if geom.Transform(osr.CoordinateTransformation(source, equal_area)) != 0:
        raise ValueError("Area transform failed")
    area_m2 = geom.GetArea()
    if not math.isfinite(area_m2) or area_m2 <= 0:
        raise ValueError("Geometry area must be positive")
    return {
        "status": "geometry_valid",
        "area_m2_approx": round(area_m2, 1),
        "nominal_pixel_areas_10m": round(area_m2 / 100, 1),
        "nominal_pixel_areas_20m": round(area_m2 / 400, 1),
        "scene_coverage": "not_checked",
        "owner_consent": "not_verified_by_tool",
        "note_ar": "تقدير هندسي فقط، وليس عدد البكسلات الصالحة أو إثباتًا لحدود الملكية.",
        **({"small_grid_10m": grid} if include_small_grid else {}),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="فحص حدود الحقل محليًا دون إرسالها إلى مصدر الصور.")
    parser.add_argument("geojson", type=Path)
    parser.add_argument("--local-review-authorized", action="store_true",
                        help="يؤكد إذن مراجعة الملف محليًا فقط، لا إذن إرساله")
    parser.add_argument("--sample-small-grid", action="store_true",
                        help="يفحص حساسية حدود القطع الصغيرة لمحاذاة شبكة ١٠ أمتار محليًا")
    args = parser.parse_args(argv)
    if not args.local_review_authorized:
        parser.exit(2, "يلزم إذن مراجعة الملف محليًا قبل قراءته. لم يُفتح الملف.\n")
    try:
        if not stat.S_ISREG(args.geojson.stat().st_mode):
            raise ValueError("Not a regular file")
        with args.geojson.open("rb") as handle:
            raw = handle.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ValueError("File too large")
        gdal.PushErrorHandler("CPLQuietErrorHandler")
        try:
            result = inspect_geometry(json.loads(raw), include_small_grid=args.sample_small_grid)
        finally:
            gdal.PopErrorHandler()
    except (OSError, ValueError, TypeError, RuntimeError, RecursionError):
        parser.exit(2, "تعذر التحقق من الملف: يلزم GeoJSON صالح داخل نطاق اليمن ولا يتجاوز ٦٤ كيلوبايت.\n")
    print(json.dumps(result, ensure_ascii=False, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
