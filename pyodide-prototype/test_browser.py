"""Existing UI smoke + fail-closed native/Pyodide differential qualification."""
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from threading import Thread
from functools import partial
from hashlib import sha256
from playwright.sync_api import sync_playwright
from m1_cases import collect_cases
import json
import math
import os
import platform
import sys

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent
# Import the authoritative original modules, not the copy in the prototype.
sys.path.insert(0, str(REPO))
import clotoida_engine as engine
import table_views as views

ABS_TOL = 1e-10
REL_TOL = 1e-12
OUT = REPO / ".m1-results"


def write_json(name, data):
    OUT.mkdir(exist_ok=True)
    (OUT / name).write_text(json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2) + "\n",
                            encoding="utf-8")


def compare(expected, actual):
    """Compare every leaf, including exact types, labels, nulls and HTML strings."""
    stats = {"float_count": 0, "exact_count": 0, "max_abs_error": 0.,
             "max_abs_error_path": None, "max_tolerance_fraction": 0.,
             "mismatch_count": 0, "mismatches": []}

    def mismatch(path, reason):
        stats["mismatch_count"] += 1
        if len(stats["mismatches"]) < 50:
            stats["mismatches"].append({"path": path, "reason": reason})

    def visit(a, b, path):
        if type(a) is not type(b):
            mismatch(path, f"type {type(a).__name__} != {type(b).__name__}")
        elif isinstance(a, dict):
            if a.keys() != b.keys():
                mismatch(path, f"key mismatch: {sorted(a.keys() ^ b.keys())}")
            for key in sorted(a.keys() & b.keys()):
                visit(a[key], b[key], f"{path}.{key}")
        elif isinstance(a, list):
            if len(a) != len(b):
                mismatch(path, f"length {len(a)} != {len(b)}")
            for i, (x, y) in enumerate(zip(a, b)):
                visit(x, y, f"{path}[{i}]")
        elif isinstance(a, float):
            stats["float_count"] += 1
            if not (math.isfinite(a) and math.isfinite(b)):
                mismatch(path, "non-finite float")
                return
            diff = abs(a-b)
            if diff > stats["max_abs_error"]:
                stats["max_abs_error"] = diff
                stats["max_abs_error_path"] = path
            tolerance = max(ABS_TOL, REL_TOL * max(abs(a), abs(b)))
            stats["max_tolerance_fraction"] = max(stats["max_tolerance_fraction"], diff/tolerance)
            if not math.isclose(a, b, abs_tol=ABS_TOL, rel_tol=REL_TOL):
                mismatch(path, f"{a!r} != {b!r}; diff={diff:g}; tolerance={tolerance:g}")
        else:
            stats["exact_count"] += 1
            if a != b:
                mismatch(path, f"exact mismatch: {str(a)[:160]!r} != {str(b)[:160]!r}")

    visit(expected, actual, "cases")
    return stats


def main():
    if Path(engine.__file__).resolve() != REPO / "clotoida_engine.py":
        raise RuntimeError(f"Wrong native engine: {engine.__file__}")
    digest = sha256((REPO / "clotoida_engine.py").read_bytes()).hexdigest()
    if sha256((ROOT / "clotoida_engine.py").read_bytes()).hexdigest() != digest:
        raise RuntimeError("Prototype engine differs from the original")
    native = {
        "python": platform.python_version(),
        "engine_sha256": digest,
        "table_views_sha256": sha256((REPO / "table_views.py").read_bytes()).hexdigest(),
        "cases_sha256": sha256((ROOT / "m1_cases.py").read_bytes()).hexdigest(),
        "cases": json.loads(json.dumps(collect_cases(engine, views), allow_nan=False)),
    }
    if len(native["cases"]) != 90 or native["cases"]["selftest"]["numar_teste"] != 14:
        raise RuntimeError("Unexpected M1 case/selftest count; review the matrix")
    write_json("native.json", native)

    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=REPO))
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with sync_playwright() as p:
            executable = os.environ.get("CHROMIUM_EXECUTABLE")
            browser = p.chromium.launch(headless=True, **({"executable_path": executable} if executable else {}))
            page = browser.new_page()
            page.on("console", lambda msg: print(f"BROWSER {msg.type}: {msg.text}") if msg.type == "error" else None)
            page.on("pageerror", lambda exc: print(f"PAGE ERROR: {exc}"))
            page.goto(f"http://127.0.0.1:{server.server_port}/pyodide-prototype/",
                      wait_until="domcontentloaded", timeout=30000)
            # Retain the original button-driven smoke test.
            page.get_by_role("button", name="Rulează testele motorului").click()
            page.wait_for_function(
                "() => document.querySelector('#status').textContent.includes('Toate verificările') || document.querySelector('#status').textContent.includes('Test eșuat')",
                timeout=240000,
            )
            status = page.locator("#status").inner_text()
            result = page.locator("#output").inner_text()
            print("STATUS:", status)
            print("RESULT:", result)
            if "Toate verificările prototipului au trecut." not in status:
                raise RuntimeError("Pyodide smoke test failed")

            # Same browser runtime, same loaded engine; pass JSON as text to
            # preserve Python's float/int representation rather than JS numbers.
            raw = page.evaluate("""
                async () => {
                  const { getRuntime } = await import('./app.js');
                  const py = await getRuntime();
                  for (const [url, name] of [
                    ['./m1_cases.py', 'm1_cases.py'],
                    ['../table_views.py', 'table_views.py']
                  ]) {
                    const response = await fetch(url, {cache: 'no-store'});
                    if (!response.ok) throw Error(url + ': HTTP ' + response.status);
                    py.FS.writeFile('/home/pyodide/' + name,
                                    new Uint8Array(await response.arrayBuffer()));
                  }
                  return await py.runPythonAsync(`
import hashlib, json, platform
from pathlib import Path
import pyodide
import clotoida_engine as engine
import table_views as views
from m1_cases import collect_cases
json.dumps({
    "python": platform.python_version(),
    "pyodide": pyodide.__version__,
    "engine_sha256": hashlib.sha256(Path(engine.__file__).read_bytes()).hexdigest(),
    "table_views_sha256": hashlib.sha256(Path(views.__file__).read_bytes()).hexdigest(),
    "cases_sha256": hashlib.sha256(Path("/home/pyodide/m1_cases.py").read_bytes()).hexdigest(),
    "cases": collect_cases(engine, views),
}, ensure_ascii=False, allow_nan=False)
`);
                }
            """)
            actual = json.loads(raw)
            actual["chromium"] = browser.version
            browser.close()
            write_json("pyodide.json", actual)
    finally:
        server.shutdown()
        server.server_close()
        thread.join()

    stats = compare(native["cases"], actual["cases"])
    matching_sources = all(native[key] == actual[key]
                           for key in ("engine_sha256", "table_views_sha256", "cases_sha256"))
    version_ok = actual["pyodide"] == "0.27.7"
    report = {
        "status": "PASS" if matching_sources and version_ok and not stats["mismatch_count"] else "FAIL",
        "matching_sources": matching_sources, "runtime_version_ok": version_ok,
        "native_python": native["python"], "browser_python": actual["python"],
        "pyodide": actual["pyodide"], "chromium": actual["chromium"],
        "engine_sha256": digest, "case_count": len(native["cases"]),
        "browser_case_count": len(actual["cases"]),
        "abs_tol": ABS_TOL, "rel_tol": REL_TOL, **stats,
    }
    write_json("comparison.json", report)
    print("M1:", json.dumps(report, ensure_ascii=False, indent=2))
    if report["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
