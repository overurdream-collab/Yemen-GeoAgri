# مقارنة مشهدَي ١٥ و١٧ ديسمبر على البكسلات المشتركة
عينة تعليمية يمنية عامة؛ ليست مزرعة الصماد أو نتيجة ميدانية. أعيدت قراءة بيانات Sentinel‑2 عبر Earth Search من أرشيف الالتزام `e6a371c186bf290ea882c36d150804cf747e0dde` باستعمال Python النظام وGDAL 3.10.3.

- البكسلات النظيفة المشتركة: ١٬٠٧٧ من ١٬٠٧٧. تطابقت الشبكة والقناع وفق بوابة المقارنة.
- وسيط فروق NDVI بكسلًا ببكسل (١٧ ناقص ١٥ ديسمبر): **−0.0039029122454075915**. هذه ليست عملية طرح وسيطَي المشهدين.
- لا نعتبر الفرق دليلًا على تدهور المحصول أو حالة الري. الاختبار لا يثبت عتبة دلالة أو صحة الرصد الميداني.
- [مخرجات القراءة](YEMEN_RECENT_COMMON_PIXELS_DEC19.json). Contains modified Copernicus Sentinel data 2026.

إعادة التحقق، للعينة العامة المحددة فقط:

```sh
GDAL_HTTP_TIMEOUT=12 /usr/bin/python3 -B - <<'PY'
import json
from tools.public_common_pixels import compare, retrieve
a = retrieve('2026-12-15', 'S2C_T38PMC_20261215T074150_L2A')
b = retrieve('2026-12-17', 'S2A_T38PMC_20261217T073425_L2A')
print(json.dumps(compare(a, b), indent=2, allow_nan=False))
PY
/usr/bin/python3 -B -m unittest discover -s tests -p test_public_common_pixels.py
```
