import json
import subprocess
import unittest
from unittest.mock import patch

from tools.benchmark_public_runtime import probe


class TestPublicBenchmark(unittest.TestCase):
    def test_benchmark_only_invokes_public_example(self):
        output = json.dumps({"usable_dates": 0, "observations": [{"scene_id": "SYNTHETIC"}]})
        with patch("tools.benchmark_public_runtime.subprocess.run",
                   return_value=subprocess.CompletedProcess([], 0, stdout=output)) as run:
            result = probe("test", "2026-12-05", "2026-12-05")
        self.assertIn("--public-example", run.call_args.args[0])
        self.assertNotIn("--geojson", run.call_args.args[0])
        self.assertEqual(result["status"], "readable")
        self.assertEqual(result["usable_dates"], 0)

    def test_timeout_never_becomes_success_or_zero(self):
        with patch("tools.benchmark_public_runtime.subprocess.run",
                   side_effect=subprocess.TimeoutExpired([], 95)):
            result = probe("test", "2026-12-05", "2026-12-05")
        self.assertEqual(result["status"], "timeout")
        self.assertIsNone(result["usable_dates"])
        self.assertEqual(result["scenes"], [])
