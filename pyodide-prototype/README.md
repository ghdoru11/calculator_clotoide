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
