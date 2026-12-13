"""Run the loopback pilot as documented, without any satellite requests."""
import hashlib
import json
from pathlib import Path
import select
import subprocess
import sys
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[1]
LOCAL = build_opener(ProxyHandler({}))


def require(condition, detail):
    if not condition:
        raise RuntimeError(detail)


def fetch(origin, route, body=None, *, binary=False):
    kwargs = {}
    if body is not None:
        kwargs["data"] = json.dumps(body).encode()
        kwargs["headers"] = {"Origin": origin, "Content-Type": "application/json"}
    request = Request(origin + route, **kwargs)
    try:
        with LOCAL.open(request, timeout=5) as response:
            data = response.read()
            return response.status, response.headers, data if binary else data.decode("utf-8")
    except HTTPError as response:
        with response:
            return response.code, response.headers, response.read().decode("utf-8")


def main():
    with subprocess.Popen(
        [sys.executable, "-B", str(ROOT / "app.py"), "--port", "0"],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    ) as app:
        try:
            require(bool(select.select([app.stdout], [], [], 10)[0]), "App startup timed out")
            start_line = app.stdout.readline().strip()
            prefix = "Yemen GeoAgri: http://127.0.0.1:"
            require(start_line.startswith(prefix), f"Invalid app startup: {start_line}")
            port = int(start_line.removeprefix(prefix))
            require(1 <= port <= 65535, "No usable local port")
            origin = f"http://127.0.0.1:{port}"

            code, headers, body = fetch(origin, "/")
            require(code == 200, "Local Arabic page unavailable")
            require(headers["Cache-Control"] == "no-store", "Local response should not be cached")
            for label in (
                '<html lang="ar" dir="rtl">',
                "منطقة تعليمية عامة",
                "لدي إذن صاحب المزرعة",
                "ليس لتشخيص",
            ):
                require(label in body, "Missing Arabic/pilot guardrail text")
            for route in ("/app.js", "/style.css"):
                require(fetch(origin, route)[0] == 200, f"Missing asset: {route}")
            code, headers, data = fetch(origin, "/broadbalk-2025-06-19.png", binary=True)
            require(code == 200 and headers["Content-Type"] == "image/png",
                    "Saved offline example unavailable")
            expected = "ed5609b8ea0382576b3e191456cd77187933aff12f0ab72dceae9990561b2ad1"
            require(hashlib.sha256(data).hexdigest() == expected, "Offline example checksum mismatch")
            code, headers, body = fetch(
                origin, "/api/analyze", {"mode": "field", "consent": False}
            )
            require(code == 400 and "يلزم إذن" in json.loads(body)["error"],
                    "Missing explicit rejection before satellite lookup")
            require(headers["Cache-Control"] == "no-store", "API response should not be cached")
            print("PASS local app startup, RTL Arabic shell, saved PNG checksum, and no analysis without consent.")
        finally:
            app.terminate()
            try:
                app.wait(timeout=5)
            except subprocess.TimeoutExpired:
                app.kill()
                app.wait()


if __name__ == "__main__":
    main()
