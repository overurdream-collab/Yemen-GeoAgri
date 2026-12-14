"""Render a portable Arabic Markdown report from verified public NDMI evidence."""
import argparse
import json
from pathlib import Path

from verify_public_ndmi_evidence import verify


def render(record):
    summary = verify(record)
    lines = [
        "# تقرير رصد طيفي: عينة يمنية عامة",
        "",
        "**هذا التقرير ليس لمزرعة الشهيد صالح الصماد ولا لقطعة خاصة.**",
        "",
        f"- الفترة (UTC): {summary['first_date']} إلى {summary['last_date']}.",
        "- المصدر: Sentinel-2 L2A عبر Earth Search، بدقة أصلية 20 مترًا.",
        "- المؤشر: NDMI من B8A وB11. حد العرض: 30 بكسل صالحًا وتغطية 70% على الأقل.",
        f"- المشاهد الصالحة: {summary['usable_dates']} من {summary['observations']} في الأرشيف.",
        "",
        "| التاريخ | المشهد | البكسلات الصالحة / الكلية | التغطية | وسيط NDMI |",
        "| --- | --- | ---: | ---: | ---: |",
    ]
    for row in record["observations"]:
        n, k = row["field_pixels"], row["valid_pixels"]
        coverage = "—" if not n else (
            "أقل من 70%" if 10*k < 7*n and round(100*k/n, 2) >= 70
            else f"{100*k/n:.2f}%")
        median = (f"{row['median_ndmi']:.6f}" if row["status"] == "usable"
                  else "محجوب: بيانات غير كافية")
        lines.append(f"| {row['date']} | `{row['scene_id']}` | {k} / {n} | "
                     f"{coverage} | {median} |")
    lines += [
        "",
        "أُنشئ من أرشيف عام متحقق منه دون اتصال أو إعادة جلب صور. قد تختلف البكسلات "
        "الصالحة بين الأيام؛ لا يمثل اختلاف الوسطاء قياسًا للتغير في البكسلات نفسها.",
        "هذا رصد طيفي، وليس تشخيصًا للمحصول أو قياسًا مباشرًا لرطوبة التربة أو توصية ري.",
    ]
    return "\n".join(lines) + "\n"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("evidence", type=Path)
    args = p.parse_args()
    try:
        report = render(json.loads(args.evidence.read_text(encoding="utf-8")))
    except (OSError, ValueError) as exc:
        p.exit(1, f"Could not render public evidence: {exc}\n")
    # Render only after the entire archive passes validation.
    print(report, end="")


if __name__ == "__main__":
    main()
