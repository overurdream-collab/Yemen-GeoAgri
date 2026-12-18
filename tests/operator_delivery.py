"""One command to check the offline operator handoff, before using private fields."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from operator_smoke import ROOT, main as smoke


def run(relative_path, *args):
    return subprocess.run(
        [sys.executable, "-B", str(ROOT / relative_path), *args],
        cwd=ROOT, capture_output=True, text=True, timeout=12, check=False,
    )


def require(condition, msg):
    if not condition:
        raise RuntimeError(msg)


def main():
    node = shutil.which("node")
    require(node is not None, "Node.js is required for the offline live-web attribution regression")
    smoke()
    attribution = subprocess.run(
        [node, str(ROOT / "tests" / "test_live_attribution.cjs")],
        cwd=ROOT, capture_output=True, text=True, timeout=12, check=False,
    )
    require(attribution.returncode == 0,
            "Live-web attribution regression failed; run node tests/test_live_attribution.cjs")
    archived = run("verify_public_yemen_evidence.py")
    require(archived.returncode == 0, "Archived public evidence did not pass consistency checks")
    evidence = json.loads(archived.stdout)
    require(evidence["distinct_scenes"] > 0, "Archived public evidence is empty")

    # Deliberately generated outline, not a field record from an owner.
    fixture = {
        "type": "Feature",
        "properties": {"owner": "NEVER_PRINT_THIS_TEST_MARKER"},
        "geometry": {"type": "Polygon", "coordinates": [[[44.268, 15.422],
            [44.2683, 15.422], [44.2683, 15.4223], [44.268, 15.4223], [44.268, 15.422]]]},
    }
    with tempfile.TemporaryDirectory(prefix="geoagri-delivery-") as tmp:
        sample = Path(tmp) / "synthetic-outline.geojson"
        sample.write_text(json.dumps(fixture), encoding="utf-8")
        blocked = run("field_preflight.py", str(sample), "--sample-small-grid")
        require(blocked.returncode == 2 and not blocked.stdout and
                "لم يُفتح الملف" in blocked.stderr, "Missing local consent gate")
        accepted = run("field_preflight.py", str(sample),
                       "--local-review-authorized", "--sample-small-grid")
        require(accepted.returncode == 0, "Local geometry preflight failed")
        summary = json.loads(accepted.stdout)
        grid = summary["small_grid_10m"]
        require(summary["scene_coverage"] == "not_checked" and
                summary["owner_consent"] == "not_verified_by_tool" and
                grid["alignments_tested"] == 16 and
                grid["alignments_with_at_least_30_candidate_pixels"] == 0,
                "Misleading output for deliberately small outline")
        require(all(marker not in accepted.stdout + accepted.stderr for marker in
                    ("NEVER_PRINT_THIS_TEST_MARKER", "44.268", "15.422", str(sample))),
                "Preflight reported more than the permitted summary")
    print(json.dumps({"offline_operator_handoff": "pass", "public_evidence": evidence,
                      "live_web_attribution": "pass (archived public observations)",
                      "small_outline": "16 alignments, no claim of satellite coverage",
                      "field_pilot": "not tested"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
