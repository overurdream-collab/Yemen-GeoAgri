import contextlib
import copy
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import pipeline
from private_field_report import render_field_report


def fixture():
    path = Path(__file__).resolve().parents[1] / "docs/evidence/YEMEN_CLOUD_QUALITY_RESULTS.json"
    rows = json.loads(path.read_text(encoding="utf-8"))["observations"]
    # Public observations mock a private result. No private input exists in tests.
    return dict(mode="live", study_kind="field", observations=rows, usable_dates=1,
                private_owner="PRIVATE_OWNER", coordinates=pipeline.DEMO, note="PRIVATE_NOTE")


class PrivateReportTests(unittest.TestCase):
    def test_verified_public_observations_render_with_private_exclusions(self):
        rendered = render_field_report(fixture())
        self.assertIn("0.233713", rendered)
        self.assertEqual(rendered.count("محجوب:"), 3)
        self.assertEqual(rendered.count("Contains modified Copernicus Sentinel data 2026"), 1)
        for value in ("PRIVATE_OWNER", "PRIVATE_NOTE", "44.268"):
            self.assertNotIn(value, rendered)

    def test_attribution_uses_all_displayed_acquisition_years(self):
        record = fixture()
        earlier = copy.deepcopy(record["observations"][0])
        earlier.update(date="2025-07-10",
                       datetime=earlier["datetime"].replace("2026-", "2025-", 1),
                       scene_id=earlier["scene_id"].replace("_2026", "_2025", 1))
        record["observations"].append(earlier)
        lines = [line for line in render_field_report(record).splitlines()
                 if line.startswith("Contains modified Copernicus Sentinel data")]
        self.assertEqual(lines, ["Contains modified Copernicus Sentinel data 2025",
                                 "Contains modified Copernicus Sentinel data 2026"])

    def test_rejects_public_result_and_inconsistent_counts(self):
        record = fixture()
        with self.assertRaises(ValueError):
            render_field_report(dict(record, study_kind="public-example"))
        row = record["observations"][0]
        row["median_ndvi"] = 0
        with self.assertRaises(ValueError):
            render_field_report(record)

    def test_boundary_percentage_is_not_rounded_up(self):
        record = fixture()
        record["observations"][0].update(field_pixels=3003, valid_pixels=2102)
        self.assertIn("أقل من 70%", render_field_report(record))

    def test_invalid_provenance_fails_closed(self):
        record = fixture()
        for key, value in (("scene_id", "unsafe|text"), ("datetime", "2025-07-10T00:00Z")):
            bad = copy.deepcopy(record)
            bad["observations"][0][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                render_field_report(bad)

    def test_no_scene_is_not_zero_ndvi(self):
        report = render_field_report(dict(fixture(), observations=[], usable_dates=0))
        self.assertIn("لم يُسترجع مشهد", report)
        self.assertNotIn("0.000000", report)
        self.assertNotIn("Contains modified Copernicus Sentinel data", report)

    def test_empty_reason_is_selected_from_fixed_messages(self):
        record = dict(fixture(), observations=[], usable_dates=0)
        self.assertIn("لم يرجع فهرس", render_field_report(dict(record, outcome="no_catalog_candidates")))
        self.assertIn("تعذرت قراءة", render_field_report(dict(record, outcome="candidates_unreadable")))
        self.assertNotIn("private-detail", render_field_report(dict(record, outcome="private-detail")))
        self.assertIn("لم يُسترجع", render_field_report(dict(record, outcome=[])))

    def test_cli_never_reads_field_without_consent(self):
        with patch.object(Path, "open", side_effect=AssertionError("read before consent")), \
             patch.object(Path, "stat", side_effect=AssertionError("stat before consent")), \
             contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            pipeline.main(["--geojson","private.geojson","--private-report",
                           "--start","2026-08-01","--end","2026-08-02"])

    def test_cli_report_mode_with_fixture(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "private.geojson"
            file.write_text(json.dumps(pipeline.DEMO))
            out = io.StringIO()
            with patch("pipeline.run", return_value=fixture()) as run, contextlib.redirect_stdout(out):
                pipeline.main(["--geojson",str(file),"--private-report","--consent-to-source",
                               "--start","2026-07-10","--end","2026-11-10"])
            run.assert_called_once_with(pipeline.DEMO,"2026-07-10","2026-11-10")
            self.assertIn("تقرير رصد الغطاء النباتي",out.getvalue())
            self.assertNotIn(str(file),out.getvalue())
            self.assertIn("Contains modified Copernicus Sentinel data 2026", out.getvalue())
