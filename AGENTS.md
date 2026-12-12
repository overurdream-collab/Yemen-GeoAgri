# Agent operating rules

Official repository: Yemen-GeoAgri. Read README and docs/PROJECT_STATE.md before changing code. Work on independent branches; never merge to main or deploy without owner approval. No paid services or external outreach without approval.

## Execution
DISCOVER → RESEARCH → VALIDATE → SCORE → PRIORITIZE → DESIGN → TEST → BUILD. Prioritize reproducible real-data analysis and safety over feature count. Record commit, commands, results and limitations; distinguish implemented, tested and independently verified. Never claim another agent ran without evidence.

## Privacy and scientific validity
Public repository: never commit private field boundaries, identities, consent records, credentials or private analysis outputs. Obtain explicit owner permission before sending bounding boxes to external catalogs. Use public educational areas or synthetic fixtures for tests; label them accurately. Preserve provenance, acquisition date, scale/offset, cloud mask, valid pixel counts and coverage. Reject insufficient data; never replace failed observations with synthetic results. NDVI/NDMI are indicators, not diagnoses or precise irrigation prescriptions.

## Acceptance gates (targets, not achievements)
- Days 1–7: reproducible public Sentinel-2 observation with source item ID, calibration, mask, coverage and test evidence; document coverage/licensing before adding other sources.
- Days 8–14: NDVI and NDMI with explicit spatial resolution, alignment and denominator handling; tests for clouds, missing bands, invalid geometry, small fields and partial coverage.
- Days 15–30: Arabic local MVP with field boundaries, time series, provenance and clear insufficient-data states; privacy and mobile usability checks.
- Days 31–60: target 20 consenting farms, with private consent records and field observations; report actual counts only.
- Days 61–90: measure operating costs and target 10 paying customers; distinguish interest, trials and verified payments.

Before each PR run existing unittest and pytest commands in README where dependencies permit. Record unavailable tests explicitly. Do not publish farm data in logs or screenshots. Update project state with evidence and next action.
