import { loadPyodide } from "https://cdn.jsdelivr.net/pyodide/v0.27.7/full/pyodide.mjs";

const button = document.querySelector("#run");
const status = document.querySelector("#status");
const output = document.querySelector("#output");
let pyodidePromise;

export async function getRuntime() {
  if (!pyodidePromise) {
    pyodidePromise = loadPyodide();
  }
  return pyodidePromise;
}

button.addEventListener("click", async () => {
  button.disabled = true;
  status.textContent = "Se inițializează Python în browser…";
  output.textContent = "";
  try {
    const pyodide = await getRuntime();
    status.textContent = "Se încarcă motorul matematic…";
    const response = await fetch("./clotoida_engine.py", { cache: "no-store" });
    if (!response.ok) throw new Error(`Nu am putut încărca motorul Python (HTTP ${response.status}).`);
    const source = await response.text();
    pyodide.FS.writeFile("/home/pyodide/clotoida_engine.py", source);
    pyodide.runPython("import sys; sys.path.insert(0, '/home/pyodide')");
    status.textContent = "Se execută verificările…";
    const result = await pyodide.runPythonAsync(`
import json
import math
from dataclasses import asdict
import clotoida_engine as engine

checks = {}

# Clotoidă simplă: poziții automate și tabel de trasare.
positions = engine.pozitii_automate_clotoida(60.0, 36.0, mod="anexa1")
clothoid_points = engine.tabel_trasare(60.0, 36.0, len(positions) - 1, distante_m=positions)
assert len(clothoid_points) >= 2
assert math.isclose(clothoid_points[0].s_m, 0.0, abs_tol=1e-9)
assert math.isclose(clothoid_points[-1].s_m, 36.0, abs_tol=1e-6)
checks["clotoida"] = {
    "status": "PASS",
    "puncte": len(clothoid_points),
    "capăt_s_m": clothoid_points[-1].s_m,
    "alfa0_g": clothoid_points[-1].alfa_g
}

# Arc de cerc: tabel de trasare.
arc_points = engine.tabel_arc_cerc_simplu(55.0, 49.58174, 5, mod_arc="jumatate")
assert len(arc_points) == 6
checks["arc_de_cerc"] = {
    "status": "PASS",
    "puncte": len(arc_points),
    "lungime_arc_m": arc_points[-1].c_m
}

# CLC: clotoidă de intrare + arc central.
R, L, delta = 60.0, 36.0, 118.93055
clc_positions = engine.pozitii_automate_clotoida(R, L, mod="anexa1")
clc_points = engine.tabel_trasare(R, L, len(clc_positions) - 1, distante_m=clc_positions)
hi = clc_points[-1]
clc_arc = engine.tabel_arc_central_clc(R, L, delta, 8, mod_arc="jumatate", hi_point=hi)
assert len(clc_points) >= 2 and len(clc_arc) >= 2
checks["clc"] = {
    "status": "PASS",
    "puncte_clotoida": len(clc_points),
    "puncte_arc_central": len(clc_arc),
    "alfa0_g": hi.alfa_g,
    "lungime_totala_clotoida_arc_clotoida_m": 2.0 * L + clc_arc[-1].c_m
}

# CC: două clotoide simetrice.
cc = engine.caz2_ll_simetrica(120.0, 60.0)
assert float(cc["L_fiecare_m"]) > 0
checks["cc"] = {
    "status": "PASS",
    "L_fiecare_m": float(cc["L_fiecare_m"]),
    "alfa0_g": float(cc["alfa0_g"])
}

# Elemente analitice și valori finite.
annex = engine.elemente_anexe(R_m=60.0, L_m=36.0)
assert isinstance(annex, dict) and len(annex) > 0
checks["elemente_anexa"] = {"status": "PASS", "chei_rezultat": len(annex)}

json.dumps(checks, ensure_ascii=False, allow_nan=False)
`);
    output.textContent = result;
    status.textContent = "Toate verificările prototipului au trecut.";
  } catch (error) {
    console.error(error);
    output.textContent = error?.stack || String(error);
    status.textContent = "Test eșuat – vezi detaliile.";
  } finally {
    button.disabled = false;
  }
});
