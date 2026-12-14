import json
from pathlib import Path
import unittest

from public_ndmi_report import render


class PublicReportTest(unittest.TestCase):
    def setUp(self):
        origin = Path(__file__).resolve().parents[1]
        self.record = json.loads((origin / "docs/evidence/YEMEN_NDMI_RECHECK_RESULTS.json")
                                 .read_text(encoding="utf-8"))

    def test_archive_and_note(self):
        report = render(self.record)
        for text in ("0.049356", "0.050676", "0.062084", "الصماد", "ليس تشخيصًا"):
            self.assertIn(text, report)
        self.assertEqual(report.count("256 / 256"), 3)

    def test_below_threshold_is_explicit(self):
        self.record["observations"][0].update(
            field_pixels=3003, valid_pixels=2102, coverage=0.7,
            status="insufficient_data", p10=None, median_ndmi=None, p90=None)
        self.record["usable_dates"] = 2
        report = render(self.record)
        self.assertIn("أقل من 70%", report)
        self.assertIn("محجوب", report)
        self.assertNotIn("0.049356", report)

    def test_private_profile_is_not_exported(self):
        self.record["study_kind"] = "private"
        with self.assertRaises(ValueError):
            render(self.record)
