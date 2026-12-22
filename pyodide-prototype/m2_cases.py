"""M2 qualification harness: execute original app.py submit block, not copied formulas."""
from pathlib import Path
import ast, json, hashlib, sys, platform, traceback

def run(root, output):
    root, output = Path(root), Path(output)
    sys.path.insert(0, str(root))
    import openpyxl, et_xmlfile
    app = root / 'app.py'
    module = ast.parse(app.read_text(encoding="utf-8"))
    selected = [n for n in module.body if isinstance(n, (ast.Import, ast.ImportFrom, ast.FunctionDef))
                and not (isinstance(n, ast.Import) and any(a.name == 'streamlit' for a in n.names))]
    submit, = [n for n in module.body if isinstance(n, ast.If) and isinstance(n.test, ast.Name) and n.test.id == 'submit']
    prelude = compile(ast.Module(body=selected, type_ignores=[]), str(app), 'exec')
    run_submit = compile(ast.Module(body=[submit], type_ignores=[]), str(app), 'exec')

    class FakeStreamlit:
        def __init__(self): self.session_state = {}
        def error(self, msg): raise RuntimeError(msg)

    simple = "Clotoidă simplă"
    cc = "CC (Clotoidă - Clotoidă)"
    clc = "CLC (Clotoidă - Arc - Clotoidă)"
    arc = "Arc de cerc"
    annex = "Automat - Anexa I"
    analytic = "Automat - Analitic continuu"
    manual = "Manual"
    CASES = [
        ("simple-manual", simple, 60., 36., None, None, manual, False, True, 100, 6, 4),
        ("simple-analytic", simple, 25., 36., None, None, analytic, False, True, 200, 6, 4),
        ("simple-aligned", simple, 100., 53.0444, None, None, annex, True, True, 500, 6, 4),
        ("simple-dense", simple, 2500., 180., None, None, manual, False, True, 1000, 200, 4),
        ("cc-manual", cc, 60., None, 120., "U", manual, False, True, 200, 8, 4),
        ("cc-analytic", cc, 80., None, 93.9656, "αc", analytic, False, True, 100, 6, 4),
        ("cc-aligned", cc, 60., None, 120., "U", annex, True, True, 500, 6, 4),
        ("cc-annex-short", cc, 1000., None, 5., "αc", annex, False, True, 1000, 6, 4),
        ("arc-half-auto-U", arc, 185., None, 164.8758, "U", annex, False, True, 100, 6, 4),
        ("arc-full-manual", arc, 55., None, 49.58174, "αc", manual, False, False, 200, 6, 8),
        ("arc-reflex-full", arc, 300., None, 245., "αc", analytic, False, False, 500, 6, 4),
        ("arc-short-half", arc, 1000., None, 1., "αc", analytic, False, True, 1000, 6, 4),
        ("clc-half-annex", clc, 40., 28.12, 106.0344, "U", annex, False, True, 200, 6, 4),
        ("clc-full-manual", clc, 60., 36., 118.93055, "αc", manual, False, False, 100, 6, 8),
        ("clc-aligned-central", clc, 100., 53.0444, 49.222, "α′c", annex, True, False, 500, 6, 4),
        ("clc-reflex-full", clc, 25., 24., 205.5445, "αc", analytic, False, False, 1000, 6, 4),
        ("simple-aligned-offgrid", simple, 60., 36., None, None, annex, True, True, 200, 6, 4),
        ("clc-aligned-offgrid", clc, 60., 36., 118.93055, "αc", annex, True, False, 200, 6, 4),
    ]
    report = {"python": platform.python_version(), "openpyxl": openpyxl.__version__, "sources": {},
              "cases": {}, "errors": {}}
    for path in ('app.py','clotoida_engine.py','table_views.py','dxf_export.py','excel_export.py','plot_trasare.py'):
        report["sources"][path] = hashlib.sha256((root/path).read_bytes()).hexdigest()
    report["cases_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    output.mkdir(parents=True, exist_ok=True)
    for name, mode, R, L, angle, kind, sampling, aligned, half, scale, ncl, narc in CASES:
        try:
            st = FakeStreamlit()
            ns = {"st": st}
            exec(prelude, ns)
            ns.update(submit=True, mode=mode, R=R, L=L, unghi_val=angle, tip_unghi=kind,
                      mod_puncte=sampling, aliniaza_hi=aligned, jumatate_arc=half, scara_dxf=scale,
                      n_cl_manual=ncl if sampling==manual else None,
                      n_arc_manual=narc if sampling==manual else None)
            exec(run_submit, ns)
            r = st.session_state["result"]
            bundle = ns["as_archive"](r["summary"],r["tables"],mode,r["meta"],r["svg"],r["xlsx"],r["dxf"])
            case_dir = output / name
            case_dir.mkdir(exist_ok=True)
            data = {"dxf":r["dxf"], "xlsx":r["xlsx"], "svg":r["svg"].encode("utf-8"), "zip":bundle}
            for ext, raw in data.items(): (case_dir/f"export.{ext}").write_bytes(raw)
            (case_dir/"result.json").write_text(json.dumps({k:r[k] for k in ("summary","tables","meta")},ensure_ascii=False,allow_nan=False),encoding="utf-8")
            report["cases"][name] = {"mode":mode,"scale":scale,"aligned":aligned,"half":half,"R":R,
                                     "sizes":{ext:len(raw) for ext,raw in data.items()}}
        except Exception:
            report["errors"][name] = traceback.format_exc()
    (output/"generation.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print("M2 generated",len(report["cases"]),"cases; errors:",report["errors"])
    return report

if __name__ == "__main__":
    run(Path(__file__).resolve().parents[1], Path(__file__).resolve().parents[1]/".m2-results/native")
