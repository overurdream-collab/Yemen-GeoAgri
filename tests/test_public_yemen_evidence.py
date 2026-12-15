import json
import unittest
from unittest.mock import patch

from verify_public_yemen_evidence import EVIDENCE, FILES, audit


class YemenEvidenceAuditTest(unittest.TestCase):
    def setUp(self):
        self.data = [json.loads((EVIDENCE / f).read_text(encoding="utf-8")) for f in FILES]

    def test_archived_evidence_without_network(self):
        with patch("socket.socket", side_effect=AssertionError("unexpected network")):
            result = audit(*self.data)
        self.assertEqual(result["distinct_scenes"], 7)
        self.assertEqual(result["comparisons"], 2)
        self.assertEqual(result["window_summaries"], 8)

    def test_clouded_pair_cannot_claim_overlap(self):
        self.data[2]["comparisons"][1]["common_pixels"] = 1
        with self.assertRaisesRegex(ValueError, "impossible overlap"):
            audit(*self.data)

    def test_small_clear_window_cannot_publish_ndvi(self):
        self.data[3]["observations"][0]["windows"][0]["usable_ndvi_range"] = [0, 0]
        with self.assertRaisesRegex(ValueError, "window NDVI"):
            audit(*self.data)

    def test_rounded_coverage_cannot_hide_difference(self):
        self.data[0]["observations"][0]["coverage"] = .1
        with self.assertRaisesRegex(ValueError, "scene coverage"):
            audit(*self.data)

    def test_window_counts_must_agree_with_parent_scene(self):
        self.data[3]["observations"][0]["valid_in_example"] -= 1
        with self.assertRaisesRegex(ValueError, "window reference"):
            audit(*self.data)
