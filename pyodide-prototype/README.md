# Pyodide engine smoke test

This is an isolated browser-side feasibility prototype. It does not replace or modify the Streamlit application.

## What it tests

- Loading the existing `clotoida_engine.py` in Pyodide 0.27.7.
- Automatic station positions and clothoid table generation.
- Simple circular-arc table generation.
- CLC clothoid and central-arc generation.
- Symmetric CC calculation.
- Analytic annex output serialization.

All calculations run in the visitor's browser after the Pyodide runtime is loaded. No Python server is required.

## Run locally

Serve this directory over HTTP (ES modules and fetch do not work reliably from `file://`):

```bash
python -m http.server 8000
```

Open `http://localhost:8000`.

## Deploy a preview

Create a Cloudflare Pages project connected to this repository and set:

- Production branch: leave unchanged; use a preview deployment for `experiment/pyodide-smoke-test`.
- Build command: none.
- Build output directory: `pyodide-prototype`.

The public Streamlit deployment and the repository's `main` branch remain unchanged.

## M1 — Native Python versus browser Pyodide

The existing smoke test is retained. The same browser session also runs the shared
`m1_cases.py` matrix against the prototype engine, while native Python executes the
same cases against the repository-root engine. The runner checks SHA-256 identity
of the engine, shared test definitions and original table formatter in both runtimes.

- 90 scenarios: 17 simple clothoid, 12 circular arc, 32 CLC, 12 CC,
  8 analytical Annex I/II, 8 rejection cases and the existing 14-check selftest.
- Manual (including 200 intervals), analytical and Annex I sampling, Hi alignment;
  standard/reflex arcs, half/full arcs, alternative angular inputs.
- Full recursively compared results: station lists, all point fields,
  intermediate results, geometric summaries, table rows and HTML, and errors.
- Floats must be finite and satisfy
  `abs(a-b) <= max(1e-10, 1e-12 * max(abs(a), abs(b)))`.
  Dictionary keys, list lengths/order, types, integers, booleans, nulls and
  strings must match exactly. Negative cases must raise ValueError.
- The criterion is numerical **runtime equivalence**, not independent
  validation of every engineering formula or export.

From the repository root:

```bash
python -m pip install playwright
python -m playwright install --with-deps chromium
python pyodide-prototype/test_browser.py
```

This runs an ephemeral local HTTP server; Chromium loads Pyodide 0.27.7.
Native and Pyodide JSON plus the comparison report are written to
`.m1-results/` and retained by CI as the `m1-native-pyodide-results` artifact.
A mismatch or runtime failure exits nonzero. No production deployment is made.
DXF/XLSX/SVG file generation/downloads are deliberately deferred to M2.

### Sandbox preflight (2026-12-22)

Before the browser CI run, the same matrix executed under native CPython 3.12.16
and Pyodide 0.27.7 (Python 3.12.7) in Node.js WebAssembly: all 90 cases matched;
27,223 floating-point and 4,430 exact comparisons, zero mismatches;
maximum absolute numeric difference 1.4210854715202004e-14.
Source hashes agreed. Local Chromium was unavailable (missing executable;
browser download blocked), so this is not browser qualification.

## M2 — Export qualification (native and Chromium)

The M2 harness executes the original `app.py` submit block with Streamlit UI
stubbed; this is a test adapter, not production UI code. It runs 18 cases across
the four supported calculation modes, including half/full/reflex arcs, manual,
analytic and Annex I stationing, off-grid endpoint alignment, and a dense
200-interval table. All four DXF text scales are exercised.

- Pyodide 0.27.7 loads OpenPyXL 3.1.5 and et_xmlfile 2.0.0 from pure-Python
  wheels served locally; no alternative spreadsheet engine is needed.
- The verifier uses ezdxf to open/audit DXF, checks actual geometry including
  sampled clothoid vertices, arc radii/angles/endpoints, and picket coordinates.
- It parses SVG XML and verifies projected pickets and curve endpoints,
  opens XLSX and compares values, merged cells, styles, and sheet properties,
  and checks ZIP members, CSV, JSON, HTML, and embedded export payloads.
- All 72 Blob downloads are activated by actual Chromium clicks and checked
  byte-for-byte, with a fresh browser context per case.
- DXF and SVG must be byte-identical across runtimes; XLSX is compared
  semantically (ZIP metadata can differ). Sources and the case matrix must
  have matching SHA-256 hashes.

From the repository root, after installing Playwright/Chromium as above:

```bash
python -m pip install openpyxl==3.1.5 et-xmlfile==2.0.0 ezdxf==1.4.5
python -m pip download --only-binary=:all: --no-deps -d .local-wasm/wheels openpyxl==3.1.5 et-xmlfile==2.0.0
npm install --prefix .local-wasm --ignore-scripts --no-audit --no-fund pyodide@0.27.7
python pyodide-prototype/test_m2_browser.py
```

Set `CHROMIUM_EXECUTABLE` only if using an alternative local Chromium binary.
The runner fails on generation, content, geometry, runtime or download
mismatches and retains evidence in `.m2-results/`. CI uploads this directory.

### SVG regression correction

A pre-existing mismatch was witnessed in simple clothoid and symmetric CC:
Annex I alignment moves Hi off nominal L, but the SVG red polyline stopped
at nominal L. The fix samples through the actual Hi station using the
unchanged nominal A = sqrt(R*L), and uses actual endpoint annotations as in
the DXF renderer. Unaligned and CLC plots are preserved. In the corrected
sandbox run all 18 cases and 72 downloads passed, with all DXF payloads and
calculation results unchanged from the baseline. This is scoped export and
runtime qualification, not an exhaustive engineering validation or a
production deployment.
