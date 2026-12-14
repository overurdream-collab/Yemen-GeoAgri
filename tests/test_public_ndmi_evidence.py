import copy
import json
from pathlib import Path
import subprocess
import sys
import unittest

from verify_public_ndmi_evidence import verify


ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "docs/evidence/YEMEN_NDMI_RECHECK_RESULTS.json"


class EvidenceTest(unittest.TestCase):
    def setUp(self):
        self.record = json.loads(EVIDENCE.read_text(encoding="utf-8"))

    def test_public_archive(self):
        self.assertEqual(verify(self.record), {
            "scope": "archived_public_example_quality_only",
            "observations": 3, "usable_dates": 3,
            "first_date": "2026-12-05", "last_date": "2026-12-10"
        })

    def test_cli_reads_only_archive(self):
        proc = subprocess.run([sys.executable, str(ROOT / "verify_public_ndmi_evidence.py"),
                               str(EVIDENCE)], capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(proc.stdout)["usable_dates"], 3)

    def test_exact_threshold_not_rounded_display(self):
        row = self.record["observations"][0]
        row.update(field_pixels=3003, valid_pixels=2102, coverage=0.7)
        with self.assertRaisesRegex(ValueError, "exact coverage"):
            verify(self.record)
        row.update(status="insufficient_data", p10=None, median_ndmi=None, p90=None)
        self.record["usable_dates"] = 2
        self.assertEqual(verify(self.record)["usable_dates"], 2)

    def test_exactly_seventy_percent_is_usable(self):
        self.record["observations"][0].update(field_pixels=50, valid_pixels=35, coverage=0.7)
        self.assertEqual(verify(self.record)["usable_dates"], 3)

    def test_small_crop_cannot_show_number_even_with_full_coverage(self):
        self.record["observations"][0].update(
            field_pixels=29, valid_pixels=29, status="insufficient_data")
        with self.assertRaisesRegex(ValueError, "exposed an index"):
            verify(self.record)

    def test_rejects_invalid_evidence(self):
        for patch, reason in (
            ({"scene_id":self.record["observations"][1]["scene_id"]}, "date"),
            ({"datetime": "2026-12-05T07:45:25"}, "capture date"),
            ({"coverage":0.99}, "coverage"),
            ({"valid_pixels":True}, "pixel"),
            ({"median_ndmi":float("nan")}, "percentiles"),
            ({"p10":0.8}, "percentiles"),
            ({"p90":2}, "percentiles"),
        ):
            with self.subTest(patch=patch), self.assertRaisesRegex(ValueError, reason):
                case = copy.deepcopy(self.record)
                case["observations"][0].update(patch)
                verify(case)

    def test_rejects_mislabeled_profile_and_count(self):
        for patch, reason in (({"study_kind":"private"}, "profile"),
                              ({"native_resolution_m":10}, "profile"),
                              ({"usable_dates":2}, "usable_dates")):
            with self.subTest(patch=patch), self.assertRaisesRegex(ValueError, reason):
                verify({**self.record, **patch})


if __name__ == "__main__":
    unittest.main()
