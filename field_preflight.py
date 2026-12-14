"""Validate a locally authorized field file without contacting an imagery source."""
import argparse
import json
import math
from pathlib import Path
import stat

from osgeo import gdal, osr
from pipeline import field

MAX_BYTES = 65_536


def inspect_geometry(data):
    geom, _ = field(data)
    source, equal_area = osr.SpatialReference(), osr.SpatialReference()
    source.ImportFromEPSG(4326)
    equal_area.ImportFromEPSG(6933)
    source.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    equal_area.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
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
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="فحص حدود الحقل محليًا دون إرسالها إلى مصدر الصور.")
    parser.add_argument("geojson", type=Path)
    parser.add_argument("--local-review-authorized", action="store_true",
                        help="يؤكد إذن مراجعة الملف محليًا فقط، لا إذن إرساله")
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
            result = inspect_geometry(json.loads(raw))
        finally:
            gdal.PopErrorHandler()
    except (OSError, ValueError, TypeError, RuntimeError, RecursionError):
        parser.exit(2, "تعذر التحقق من الملف: يلزم GeoJSON صالح داخل نطاق اليمن ولا يتجاوز ٦٤ كيلوبايت.\n")
    print(json.dumps(result, ensure_ascii=False, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
