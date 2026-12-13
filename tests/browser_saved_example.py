"""Verify the saved Broadbalk example using a real Chromium browser.

Start app.py locally, then run with a Python environment containing Playwright.
"""
import hashlib
import json
import os
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


def main():
    origin = os.environ.get("GEOAGRI_TEST_ORIGIN", "http://127.0.0.1:8080")
    host = urlsplit(origin)
    assert host.scheme == "http" and host.hostname in {"localhost", "127.0.0.1"}
    synthetic = {
        "type": "Polygon",
        "coordinates": [[[44.1, 15.1], [44.11, 15.1], [44.11, 15.11],
                         [44.1, 15.11], [44.1, 15.1]]],
    }
    external = []
    analysis = []

    def route_requests(route):
        if not route.request.url.startswith(origin + "/"):
            external.append(route.request.url)
            route.abort()
        elif route.request.url == origin + "/api/analyze":
            analysis.append(route.request.post_data_json)
            route.fulfill(json={"observations": [], "study_kind": "field"})
        else:
            route.continue_()

    with sync_playwright() as playwright:
        options = {"executable_path": os.environ["CHROMIUM_BIN"]} if "CHROMIUM_BIN" in os.environ else {}
        browser = playwright.chromium.launch(**options)
        page = browser.new_page(viewport={"width": 320, "height": 900},
                                service_workers="block")
        page.route("**/*", route_requests)
        page.goto(origin)
        details = page.locator("#broadbalk-example")
        summary = details.locator("summary")
        results = page.locator("#observations")
        image = details.locator("img")
        expect(image).to_be_hidden()
        with page.expect_response("**/broadbalk-2025-06-19.png") as response:
            summary.click()
        png = response.value
        assert png.ok and png.headers["content-type"] == "image/png"
        assert hashlib.sha256(png.body()).hexdigest() == "ed5609b8ea0382576b3e191456cd77187933aff12f0ab72dceae9990561b2ad1"
        expect(image).to_be_visible()
        page.wait_for_function("document.querySelector('#broadbalk-example img').naturalWidth === 976")
        expect(details).to_contain_text("خارج اليمن")
        expect(details).to_contain_text("٠٫٤٠٨٣")
        expect(details).to_contain_text("٥٧٣ من ٥٧٣")
        expect(details).to_contain_text("١٫٧٥٪")
        expect(details).to_contain_text("Contains modified Copernicus Sentinel data 2025.")
        expect(results).to_be_empty()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        if os.environ.get("GEOAGRI_TEST_SCREENSHOT"):
            page.screenshot(path=os.environ["GEOAGRI_TEST_SCREENSHOT"], full_page=True)
        assert analysis == []

        page.select_option("#mode", "field")
        expect(image).to_be_hidden()
        expect(results).to_be_empty()
        page.locator("#file").set_input_files({
            "name": "synthetic.geojson",
            "mimeType": "application/geo+json",
            "buffer": json.dumps(synthetic).encode(),
        })
        expect(page.locator("#boundary-preview")).to_be_visible()
        submit = page.locator("button[type=submit]")
        submit.click()
        expect(page.locator("#status")).to_contain_text("موافقة صاحب المزرعة")
        assert analysis == []
        page.check("#consent")
        with page.expect_response("**/api/analyze"):
            submit.click()
        assert len(analysis) == 1 and analysis[0]["geojson"] == synthetic
        assert analysis[0]["mode"] == "field" and analysis[0]["consent"] is True
        expect(results).to_be_empty()
        assert not external, external
        browser.close()
    print("PASS 320 px: real local PNG, evidence/attribution, zero external requests, isolated private-field results and consent")


if __name__ == "__main__":
    main()
