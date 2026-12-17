"""Render a local-only Arabic NDVI report from whitelisted analysis fields."""
from datetime import date, datetime, timezone
from math import isfinite
import re

SCENE = re.compile(r"S2[A-D]_T[0-9]{2}[A-Z]{3}_[0-9]{8}T[0-9]{6}_L2A")


def render_field_report(result):
    if result.get("mode") != "live" or result.get("study_kind") != "field":
        raise ValueError("A live private-field result is required")
    rows = result.get("observations")
    if not isinstance(rows, list) or len(rows) > 6:
        raise ValueError("Invalid observation list")
    lines = [
        "# تقرير رصد الغطاء النباتي للقطعة",
        "", "**خاص للمراجعة المحلية. لا يُنشر أو يُشارك دون إذن.**", "",
        "المصدر: Sentinel-2 L2A عبر Earth Search. المؤشر NDVI على شبكة ١٠ أمتار.",
        "لا تظهر القيم إلا مع ٣٠ بكسل صالحًا وتغطية ٧٠٪ على الأقل.",
        "",
        "| تاريخ الالتقاط (UTC) | معرّف المشهد | بكسلات صالحة / كلية | التغطية | وسيط NDVI |",
        "| --- | --- | ---: | ---: | ---: |",
    ]
    seen, usable = set(), 0
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Invalid observation")
        day = date.fromisoformat(row["date"]).isoformat()
        acquired = datetime.fromisoformat(row["datetime"])
        scene = row["scene_id"]
        if (day in seen or acquired.tzinfo is None
                or acquired.astimezone(timezone.utc).date().isoformat() != day
                or not isinstance(scene, str) or not SCENE.fullmatch(scene)
                or scene.split("_")[2][:8] != day.replace("-", "")):
            raise ValueError("Invalid acquisition provenance")
        seen.add(day)
        k, n = row["valid_pixels"], row["field_pixels"]
        if type(k) is not int or type(n) is not int or not 0 <= k <= n <= 5_000_000:
            raise ValueError("Invalid pixel count")
        allowed = k >= 30 and 10 * k >= 7 * n
        if row["status"] != ("usable" if allowed else "insufficient_data"):
            raise ValueError("Untrusted quality status")
        vals = [row[key] for key in ("p10", "median_ndvi", "p90")]
        if allowed:
            if not all(type(v) in (int, float) and isfinite(v) and -1 <= v <= 1 for v in vals):
                raise ValueError("Invalid NDVI")
            if not vals[0] <= vals[1] <= vals[2]:
                raise ValueError("Invalid percentile order")
            label = f"{vals[1]:.6f}"
            usable += 1
        else:
            if any(v is not None for v in vals):
                raise ValueError("Unexpected index below quality gate")
            reasons = []
            if k < 30:
                reasons.append("عدد بكسلات غير كافٍ")
            if n == 0 or 10 * k < 7 * n:
                reasons.append("تغطية غير كافية")
            label = "محجوب: " + "؛ ".join(reasons)
        pct = "غير متاحة" if not n else (
            "أقل من 70%" if not allowed and 10 * k < 7 * n and round(100 * k / n, 2) >= 70
            else f"{100 * k / n:.2f}%")
        lines.append(f"| {day} | `{scene}` | {k} / {n} | {pct} | {label} |")
    if type(result.get("usable_dates")) is not int or result["usable_dates"] != usable:
        raise ValueError("Invalid usable-date count")
    if not rows:
        empty_messages = {
            "no_catalog_candidates": "لم يرجع فهرس الصور مشهدًا مرشحًا في الفترة",
            "candidates_unreadable": "وجدنا مرشحات، لكن تعذرت قراءة مشهد يغطي القطعة كاملة",
        }
        outcome = result.get("outcome")
        default = "لم يُسترجع مشهد قابل للعرض في البحث المحدود"
        message = empty_messages.get(outcome, default) if isinstance(outcome, str) else default
        lines.append(f"| — | — | — | — | {message} |")
    lines += ["", f"التواريخ الصالحة: {usable} من {len(rows)} في هذه النتيجة.",
              "عينة البحث محدودة ولا تثبت عدم وجود صور أخرى.",
              "أقنعة البكسلات قد تختلف بين الأيام. الرصد ليس تشخيصًا أو توصية زراعية.",
              "لا يُعدّ هذا التقرير قبولًا ميدانيًا دون مراجعة المفوّض للقطعة والنتيجة."]
    if seen:
        lines += [""] + [f"Contains modified Copernicus Sentinel data {year}"
                          for year in sorted({day[:4] for day in seen})]
    return "\n".join(lines) + "\n"
