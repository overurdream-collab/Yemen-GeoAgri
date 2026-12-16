# NDMI calibration gate — 2026-12-16

Status: research evidence only; Yemen scene retrieval and pixel validation pending.

Sources: https://github.com/Element84/earth-search/blob/main/docs/collections/sentinel-2-l2a.md ; https://docs.copernicuslac.terradue.com/pre-processing/optical-calibration/ ; https://github.com/Element84/earth-search/issues/71 (reported metadata inconsistencies, not independently reproduced).

Use B8A (nir08) and B11 (swir16), native 20 m, and SCL. Earth Search v1 asset raster:bands supplies scale and offset; apply reflectance = DN * scale + offset only once. Do not assume all scenes share calibration. Do not silently resolve contradictory metadata.

Acceptance checklist:
- Retrieve public-example STAC item; record collection, item ID, UTC acquisition, asset keys, source license and calibration metadata. No private boundaries.
- Verify asset band identities, CRS, affine transform, dimensions and nodata against actual COG headers. Reject grid mismatch.
- Cross-check calibration against original product metadata and provider conversion semantics; if unresolved, mark NDMI unavailable, preserve independently validated NDVI.
- Read bounded public-area windows; record valid pixel count and cloud/nodata exclusions. Compare a small sample against independently calculated reflectance and NDMI. Record tolerance and actual differences.
- No disease, nutrient or precise irrigation inference. No claim of real-scene validation until evidence exists.

Provider documentation establishes expected metadata semantics, not Yemen coverage or usable pixels. No live raster tests executed for this note.
