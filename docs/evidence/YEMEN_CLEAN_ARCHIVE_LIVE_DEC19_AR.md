# إعادة تشغيل المرشح من أرشيف نظيف على صور يمنية عامة

في ١٩ ديسمبر ٢٠٢٦، استُخرجت نسخة جديدة من الالتزام `146a0c34d7d138340c6f3797fa319af851cff75f` عبر `git archive --format=tar`، دون ملفات العمل المحلية أو مجلد Git. بصمة SHA-256 للأرشيف: `a040aa32115f425acd908f2a0d6c40f5832eab31e5fcc671cf97eaacaa719086`. Python 3.13.5 وGDAL 3.10.3.

- نجح `/usr/bin/python3 -B tests/operator_delivery.py`: إقلاع محلي، الواجهة العربية واتجاهها، بصمة الصورة المحفوظة، ورفض تحليل الحقل دون إذن. فُحصت الأدلة المؤرشفة أيضًا.
- جلب كلٌّ من الطرفية والخادم المحلي الصور الفعلية بصورة منفصلة من Earth Search للعينة التعليمية العامة نفسها، للفترة ٥–١٠ ديسمبر. تطابقت الاستجابتان بجميع الحقول بعد استبعاد `study_kind` الذي يضيفه HTTP. نجحت قراءة المشاهد الثلاثة المرشحة في هذه المحاولة، ولا يعني ذلك أن الفهرس كامل أو أن المصدر متاح دائمًا.

| المشهد | صالح / إجمالي | وسيط NDVI |
| --- | ---: | ---: |
| `S2C_T38PMC_20261205T074131_L2A` | 1077 / 1077 | 0.2227390180878553 |
| `S2A_T38PMC_20261207T074425_L2A` | 1077 / 1077 | 0.219814241486068 |
| `S2B_T38PMC_20261210T074051_L2A` | 1077 / 1077 | 0.22758212488902044 |

Contains modified Copernicus Sentinel data 2026. المقارنة هنا بين طريقتين لتشغيل الكود ذاته، وليست معايرة مستقلة. لا تثبت القيم تغيرًا في البكسلات المشتركة، أو صحة المحصول، أو ملاءمة الري. لم نحلل مزرعة الصماد أو أي حدود خاصة. لم يُعَد اختبار Chromium على هذه النسخة لغياب ملف تشغيله؛ نجاح HTTP ليس إثباتًا لإعادة اختبار واجهة المتصفح. المرشح محلي ولم يُنشر كخدمة.

## إعادة الفحص

من أرشيف الالتزام المحدد، شغّل `/usr/bin/python3 -B app.py --port 18119` في نافذة، ثم من نافذة أخرى:

```sh
/usr/bin/python3 -B pipeline.py --public-example --start 2026-12-05 --end 2026-12-10 > cli.json
curl -fsS --max-time 150 -H 'Origin: http://127.0.0.1:18119' \
  -H 'Content-Type: application/json' \
  -d '{"mode":"public-example","start":"2026-12-05","end":"2026-12-10"}' \
  http://127.0.0.1:18119/api/analyze > http.json
/usr/bin/python3 - <<'PY'
import json
from pathlib import Path
cli = json.loads(Path("cli.json").read_text())
http = json.loads(Path("http.json").read_text())
assert http.pop("study_kind") == "public-example"
assert cli == http
assert http["outcome"] == "usable"
assert http["usable_dates"] == http["candidates_returned"] == 3
assert http["skipped_assets_or_coverage"] == 0
assert all(o["valid_pixels"] == o["field_pixels"] == 1077 for o in http["observations"])
PY
```

إذا تعذرت القراءة في محاولة أخرى، احتفظ بنتيجة التعذر ولا تستبدلها بالأرقام التاريخية.
