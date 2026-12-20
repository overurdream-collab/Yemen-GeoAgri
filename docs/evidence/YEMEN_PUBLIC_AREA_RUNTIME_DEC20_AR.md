# اختبار مساحة الرصد والزمن · عينة اليمن العامة · ٢٠ ديسمبر ٢٠٢٦

اختبار رصد فعلي في ثلاثة مربعات تعليمية متداخلة حول مركز `DEMO`، لا تمثل حدود مزارع أو أملاكًا خاصة. وسّعنا ضلع الصندوق بالدرجات من 0.003 إلى 0.010 ثم 0.030 دون مسّ شيفرة التطبيق أو خفض حد الجودة. اخترنا يوم ١٧ ديسمبر قبل تشغيل الاختبار. المصدر Earth Search `sentinel-2-c1-l2a`، المشهد `S2A_T38PMC_20261217T073425_L2A`.

استُخدمت نسخ مطابقة لبصمات Git من الالتزام `192211c39c0afea127826ad49d22e73f594d49f5`:
- pipeline.py: `fb3650913f8de21bc75ceae4bf5e09d0844f33bc`
- core.py: `831378699758578001ffee9a142015bec4483718`

Linux، Python النظام، GDAL 3.10.3، NumPy 2.2.4، عملية Python مستقلة لكل طلب. لم نتعمد تغيير ظروف الشبكة أو التخزين الوسيط. الزمن يشمل الكتالوج وقراءة النوافذ وحساب المؤشر ولكنه لا يتضمن زمن بدء Python/import، وتعبئة التقرير أو مراجعة المشغّل.

| ضلع الصندوق | مساحة تقريبية من عدد البكسلات (هكتار) | صالح/داخل القناع | الزمن (ث) | CPU عملية (ث) | أقصى RSS (MiB) | الحالة |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| 0.003° | 10.77 | 1,077/1,077 | 16.354 | 0.222 | 80.41 | صالح |
| 0.010° | 118.69 | 11,799/11,869 | 12.916 | 0.169 | 80.53 | صالح |
| 0.030° | — | — | 5.760 | 0.064 | 67.43 | تعذرت القراءة؛ لا رقم |
| 0.030° إعادة واحدة | 1,068.04 | 95,114/106,804 | 11.974 | 0.214 | 90.46 | صالح؛ قراءة مباشرة لمرشح مطابق |

المساحات تقريبية على شبكة ١٠ أمتار (البكسل 100 م²)، وليست مسحًا عقاريًا. أول طلب للمربع الأكبر أعاد `candidates_unreadable`، وسبب الفشل غير محدد. إعادة واحدة ناجحة جلبت المشهد ذاته عبر `discover` ثم `process_scene`. لم نضف إعادة طلب تلقائية. لا دليل على أن المساحة هي سبب الفشل. لا نستنتج زمن إنتاج أو موثوقية من أربع محاولات ولا نقارن مؤشرات المساحات المختلفة كأنها تغير موسمي.

**القرار:** تتحمل النواة عينة تعليمية على شبكة تتجاوز ١٠٠ ألف بكسل دون خفض عتبة الجودة. لا دليل هنا لشراء خادم أكبر. الأولوية لقياس انتظام القراءة في أكثر من يوم واتصال، ثم قطعة واحدة بعد الإذن والحدود. فشل المصدر يحتاج توضيحًا، لا نتيجة بديلة أو صفرًا وهميًا. لا تحليل لمزرعة الصماد.

Contains modified Copernicus Sentinel data 2026.

## المخرجات الخام

```json
{
  "runs": [
    {
      "degrees_per_side": 0.003,
      "elapsed_seconds": 16.354,
      "cpu_seconds": 0.222,
      "max_rss_kib": 82340,
      "result": {
        "mode": "live",
        "outcome": "usable",
        "candidates_returned": 1,
        "skipped_assets_or_coverage": 0,
        "candidate_failure_counts": {
          "incomplete_raster_extent": 0,
          "read_or_validation_unconfirmed": 0
        },
        "observations": [
          {
            "scene_id": "S2A_T38PMC_20261217T073425_L2A",
            "datetime": "2026-12-17T07:45:24.932000Z",
            "tile_cloud_percent": 0,
            "source": "Sentinel-2 L2A / Earth Search",
            "field_pixels": 1077,
            "valid_pixels": 1077,
            "coverage": 1,
            "status": "usable",
            "median_ndvi": 0.21163012392754998,
            "p10": 0.08348777550042584,
            "p90": 0.5541841314215563,
            "quality": {
              "minimum_valid_pixels": 30,
              "minimum_coverage": 0.7,
              "below_minimum_pixels": false,
              "below_minimum_coverage": false
            },
            "date": "2026-12-17"
          }
        ],
        "usable_dates": 1,
        "target_usable_dates": 3,
        "catalog_has_more": true,
        "note": "Screening only. Dates have independent pixel masks; this is not pixel-matched change or a diagnosis."
      }
    },
    {
      "degrees_per_side": 0.01,
      "elapsed_seconds": 12.916,
      "cpu_seconds": 0.169,
      "max_rss_kib": 82460,
      "result": {
        "mode": "live",
        "outcome": "usable",
        "candidates_returned": 1,
        "skipped_assets_or_coverage": 0,
        "candidate_failure_counts": {
          "incomplete_raster_extent": 0,
          "read_or_validation_unconfirmed": 0
        },
        "observations": [
          {
            "scene_id": "S2A_T38PMC_20261217T073425_L2A",
            "datetime": "2026-12-17T07:45:24.932000Z",
            "tile_cloud_percent": 0,
            "source": "Sentinel-2 L2A / Earth Search",
            "field_pixels": 11869,
            "valid_pixels": 11799,
            "coverage": 0.9941,
            "status": "usable",
            "median_ndvi": 0.16749821810406273,
            "p10": 0.07881253229022533,
            "p90": 0.4870736179834962,
            "quality": {
              "minimum_valid_pixels": 30,
              "minimum_coverage": 0.7,
              "below_minimum_pixels": false,
              "below_minimum_coverage": false
            },
            "date": "2026-12-17"
          }
        ],
        "usable_dates": 1,
        "target_usable_dates": 3,
        "catalog_has_more": true,
        "note": "Screening only. Dates have independent pixel masks; this is not pixel-matched change or a diagnosis."
      }
    },
    {
      "degrees_per_side": 0.03,
      "elapsed_seconds": 5.76,
      "cpu_seconds": 0.064,
      "max_rss_kib": 69052,
      "result": {
        "mode": "live",
        "outcome": "candidates_unreadable",
        "candidates_returned": 1,
        "skipped_assets_or_coverage": 1,
        "candidate_failure_counts": {
          "incomplete_raster_extent": 0,
          "read_or_validation_unconfirmed": 1
        },
        "observations": [],
        "usable_dates": 0,
        "target_usable_dates": 3,
        "catalog_has_more": true,
        "note": "Screening only. Dates have independent pixel masks; this is not pixel-matched change or a diagnosis."
      }
    }
  ],
  "final": {
    "elapsed_seconds": 11.974,
    "cpu_seconds": 0.214,
    "max_rss_kib": 92636,
    "result": {
      "scene_id": "S2A_T38PMC_20261217T073425_L2A",
      "datetime": "2026-12-17T07:45:24.932000Z",
      "tile_cloud_percent": 0,
      "source": "Sentinel-2 L2A / Earth Search",
      "field_pixels": 106804,
      "valid_pixels": 95114,
      "coverage": 0.8905,
      "status": "usable",
      "median_ndvi": 0.10724744876082666,
      "p10": 0.05024014965423575,
      "p90": 0.34294204451952787,
      "quality": {
        "minimum_valid_pixels": 30,
        "minimum_coverage": 0.7,
        "below_minimum_pixels": false,
        "below_minimum_coverage": false
      }
    }
  }
}
```

## إعادة الاختبار

مع بيئة GDAL وتبعيات التطبيق، استخدم المركز العلني `44.2695,15.4235` ونصف ضلع لكل قيمة من `0.003,0.010,0.030` لتكوين مضلع WGS84 مستطيل، وشغّل `pipeline.run(polygon,'2026-12-17','2026-12-17')` في عملية منفصلة. لا تستخدم حدودًا خاصة دون الموافقة. تُسجّل المدة من `time.monotonic()` والـCPU من `time.process_time()` وRSS من `resource.getrusage(resource.RUSAGE_SELF).ru_maxrss` في Linux. إعادة القراءة ليست نجاح الطلب الأول؛ دوّن المحاولتين إن حصل رفض.
