# Yemen GeoAgri | مراقب الحقل

نسخة محلية تجريبية لمراقبة الغطاء النباتي باستخدام صور Sentinel‑2 L2A الحقيقية. تبدأ بمنطقة تعليمية عامة، ويمكن تحليل ملف حدود مزرعة بعد موافقة صاحبها. لا يشخّص التطبيق الآفات أو نقص المياه أو يتنبأ بالمحصول.

## التشغيل (Linux / Windows عبر WSL2)

على Ubuntu أو Debian ثبت باقات Python المتوافقة مع GDAL الموجود في التوزيعة:

```bash
sudo apt-get update
sudo apt-get install --no-install-recommends python3-gdal python3-numpy python3-pytest
/usr/bin/python3 app.py
```

افتح `http://127.0.0.1:8080`. اضغط **جلب صور حقيقية وتحليلها** لتحليل المثال العام، أو اختر ملف GeoJSON من نوع Polygon/MultiPolygon/Feature في WGS84 (خط الطول، خط العرض). وضع المزرعة يتطلب موافقة صاحبها وإذن مشاركة الصندوق المحيط مع مصدر البحث. الخادم يستمع على localhost فقط؛ **لا تنشر هذه النسخة على الإنترنت**.

### التشغيل من الطرفية

```bash
/usr/bin/python3 pipeline.py --public-example --start 2026-11-20 --end 2026-12-11
/usr/bin/python3 catalog.py --public-example 2026-11-20 2026-12-11
/usr/bin/python3 -m unittest discover -s tests -p test_pipeline.py -v
/usr/bin/python3 -m unittest discover -s tests -p test_catalog.py -v
/usr/bin/python3 -m pytest -q tests/test_core.py
```

استخدم خيارَي `--geojson /private/path/field.geojson --consent-to-source` بدلاً من `--public-example` فقط بعد الحصول على الإذن. الأمر `demo.py` القديم اصطناعي لأغراض اختبار الحساب، وليس بديلًا عن التحليل الحقيقي. أداة الكتالوج `catalog.py` تعرض الصفحة الأولى من المشاهد المرشّحة دون حساب المؤشر. لاستخدامها مع حقل خاص، افترض أن لديك إذن المالك ثم استخدم `catalog.py /private/path/field.geojson 2026-11-20 2026-12-11 --consent-to-source`. لا يُقرأ الملف بدون الخيار، ولا تصل إلى الكتالوج إلا إحداثيات الصندوق المحيط.

### ما يفعله المسار الحقيقي

- يسترجع صفحة محدودة من Earth Search ويقرأ نوافذ COG من B04/B08/SCL. ليس بحثًا تاريخيًا كاملاً، ولا يدّعي أن التاريخ الظاهر هو أحدث رصد متاح خارج الصفحة.
- يستخدم معاملات التحويل الصريحة من STAC؛ يحوّل SCL إلى شبكة الأحمر بأقرب جار ويقص المضلع الفعلي. المشهد الذي لا يغطي كامل الحقل هندسيًا يُستبعد؛ لا يوجد دمج بلاطات بعد.
- يستبعد السحب والظلال والمياه وNoData، ويعرض الوسيط والنسب المئوية فقط مع 30 بكسل صالحًا و70% تغطية على الأقل. العتبات تجريبية وغير معتمدة زراعيًا.
- لا يحفظ التطبيق الحدود؛ يرسل الصندوق المحيط إلى كتالوج Earth Search. لا تنسخ نتائج/حدود مزرعة حقيقية إلى GitHub أو قنوات عامة. المصدر قد يحتفظ بطلبات الشبكة وفق سياساته.
- لا يعرض نتيجة اصطناعية عند فشل الاتصال. لا توجد حسابات أو قاعدة بيانات أو استضافة أو تنبيهات في هذه الخطوة.

المصادر: [Earth Search](https://github.com/Element84/earth-search) · [Copernicus Sentinel-2 documentation](https://documentation.dataspace.copernicus.eu/Data/Sentinel2.html). سجل العمل في [docs/PROJECT_STATE.md](docs/PROJECT_STATE.md).
