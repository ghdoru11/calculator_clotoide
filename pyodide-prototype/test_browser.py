from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright
import os

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
server = ThreadingHTTPServer(("127.0.0.1", 8765), SimpleHTTPRequestHandler)
thread = Thread(target=server.serve_forever, daemon=True)
thread.start()

try:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.on("console", lambda msg: print(f"BROWSER {msg.type}: {msg.text}") if msg.type == "error" else None)
        page.on("pageerror", lambda exc: print(f"PAGE ERROR: {exc}"))
        page.goto("http://127.0.0.1:8765", wait_until="domcontentloaded", timeout=30000)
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
            raise SystemExit("Pyodide smoke test failed.")
        browser.close()
finally:
    server.shutdown()
