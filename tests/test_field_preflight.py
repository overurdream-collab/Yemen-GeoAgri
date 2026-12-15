import contextlib
import copy
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from field_preflight import MAX_BYTES, inspect_geometry, main
from pipeline import DEMO


class FieldPreflightTest(unittest.TestCase):
    def test_without_authorization_never_stats_or_reads_file(self):
        with patch.object(Path, "stat", side_effect=AssertionError("file touched")), \
             contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as cm:
            main(["private.geojson", "--sample-small-grid"])
        self.assertEqual(cm.exception.code, 2)

    def test_hole_subtracts_geometry_area(self):
        geom = copy.deepcopy(DEMO)
        geom["coordinates"].append([[44.269, 15.423], [44.269, 15.424],
                                    [44.270, 15.424], [44.270, 15.423], [44.269, 15.423]])
        a = inspect_geometry(DEMO)["area_m2_approx"]
        b = inspect_geometry(geom)["area_m2_approx"]
        self.assertGreater(b, 0)
        self.assertLess(b, a)
        self.assertAlmostEqual((a - b) / a, 1 / 9, places=4)

    def test_small_grid_sampling_reports_geometry_only(self):
        def box(edge):
            x, y = DEMO["coordinates"][0][0]
            return {"type": "Polygon", "coordinates": [[
                [x, y], [x+edge, y], [x+edge, y+edge], [x, y+edge], [x, y]]]}
        with patch("socket.create_connection", side_effect=AssertionError("network")), \
             patch("pipeline.discover_page", side_effect=AssertionError("catalog")):
            a = inspect_geometry(box(.00030), include_small_grid=True)["small_grid_10m"]
            b = inspect_geometry(box(.00050), include_small_grid=True)["small_grid_10m"]
        self.assertEqual(a["alignments_tested"], 16)
        self.assertEqual(a["alignments_with_at_least_30_candidate_pixels"], 0)
        self.assertLess(a["sampled_candidate_pixels_max"], 30)
        self.assertGreater(b["alignments_with_at_least_30_candidate_pixels"], 0)
        self.assertLess(b["alignments_with_at_least_30_candidate_pixels"], 16)

    def test_large_grid_skips_and_default_unchanged(self):
        self.assertNotIn("small_grid_10m", inspect_geometry(DEMO))
        result = inspect_geometry(DEMO, include_small_grid=True)
        self.assertEqual(result["small_grid_10m"]["status"], "not_sampled_extent_over_200m")
        self.assertEqual(result["scene_coverage"], "not_checked")

    def test_rejects_reversed_coordinate_order(self):
        bad = copy.deepcopy(DEMO)
        bad["coordinates"] = [[[y, x] for x, y in bad["coordinates"][0]]]
        with self.assertRaises(ValueError):
            inspect_geometry(bad)

    def test_large_file_fails_without_disclosing_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "private-record.geojson"
            p.write_bytes(b" " * (MAX_BYTES + 1))
            err = io.StringIO()
            with contextlib.redirect_stderr(err), self.assertRaises(SystemExit) as cm:
                main([str(p), "--local-review-authorized"])
            self.assertEqual(cm.exception.code, 2)
            self.assertNotIn(p.name, err.getvalue())

    def test_connectors_not_called_and_output_has_only_summary(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "input.geojson"
            p.write_text(json.dumps({"type": "Feature", "geometry": DEMO,
                                     "properties": {"owner": "PRIVATE-SENTINEL"}}))
            out = io.StringIO()
            with patch("socket.create_connection", side_effect=AssertionError("network")), \
                 patch("pipeline.discover_page", side_effect=AssertionError("catalog")), \
                 contextlib.redirect_stdout(out):
                self.assertEqual(main([str(p), "--local-review-authorized"]), 0)
            result = json.loads(out.getvalue())
            self.assertEqual(result["scene_coverage"], "not_checked")
            self.assertEqual(result["owner_consent"], "not_verified_by_tool")
            self.assertNotIn("PRIVATE-SENTINEL", out.getvalue())
            self.assertNotIn("44.268", out.getvalue())
            self.assertNotIn(str(p), out.getvalue())
            self.assertAlmostEqual(result["nominal_pixel_areas_10m"],
                                   4 * result["nominal_pixel_areas_20m"], delta=.3)

    def test_malformed_geometry_does_not_log_coordinates(self):
        geometry = {"type": "Polygon", "coordinates": [[[44.1, 15.1], [44.2, 15.2],
                      [44.2, 15.1], [44.1, 15.2], [44.1, 15.1]]]}
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "private-invalid.geojson"
            p.write_text(json.dumps(geometry), encoding="utf-8")
            run = subprocess.run([sys.executable, "field_preflight.py", str(p),
                                  "--local-review-authorized"], capture_output=True, text=True)
            self.assertEqual(run.returncode, 2)
            self.assertEqual(run.stdout, "")
            self.assertNotIn("44.", run.stderr)
            self.assertNotIn(p.name, run.stderr)
            self.assertIn("تعذر التحقق", run.stderr)

    def test_cli_public_fixture(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "example.geojson"
            p.write_text(json.dumps(DEMO), encoding="utf-8")
            run = subprocess.run([sys.executable, "field_preflight.py", str(p),
                                  "--local-review-authorized"], capture_output=True,
                                 text=True, check=True)
            self.assertEqual(json.loads(run.stdout)["status"], "geometry_valid")
            self.assertEqual(run.stderr, "")


if __name__ == "__main__":
    unittest.main()
