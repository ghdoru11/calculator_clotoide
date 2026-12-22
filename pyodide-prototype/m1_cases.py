"""Shared M1 cases. No dependency other than the original calculation modules."""
from dataclasses import asdict
import math


def collect_cases(engine, views):
    e = engine
    cases = {}

    def add(name, value):
        if name in cases:
            raise AssertionError(f"duplicate case: {name}")
        cases[name] = value

    def clothoid(R, L, sampling, cap="Hi"):
        if sampling == "manual":
            points = e.tabel_trasare(R, L, 6)
        elif sampling == "manual-dense":
            points = e.tabel_trasare(R, L, 200)
        else:
            positions = e.pozitii_automate_clotoida(
                R, L, mod="analitic" if sampling == "analytic" else "anexa1",
                aliniaza_hi=sampling == "aligned")
            points = e.tabel_trasare(R, L, len(positions) - 1, distante_m=positions)
        rows = [asdict(p) for p in points]
        A, displayed_rows = views.clothoid_table_rows(rows, capat_label=cap)
        return points, {
            "positions_m": [p.s_m for p in points],
            "points": rows,
            "display_A_m": A,
            "display_rows": displayed_rows,
            "table_html": views.clothoid_html(rows, capat_label=cap),
        }

    # Existing smoke witnesses plus published selftest witnesses, varied sampling.
    add("selftest", e.selftest())
    for R, L in [(60., 36.), (25., 36.), (100., 53.0444), (2500., 180.)]:
        for sampling in ("manual", "analytic", "annex", "aligned"):
            _, data = clothoid(R, L, sampling)
            add(f"clothoid/{R}/{L}/{sampling}", {
                "inputs": [R, L, sampling],
                "result": asdict(e.rezultat_clotoida(R, L)),
                "annex": e.elemente_anexe(R_m=R, L_m=L),
                "table": data,
            })
    _, dense = clothoid(60., 36., "manual-dense")
    add("clothoid/dense-200", dense)

    # Circle: angle supplied directly or as U, half/full, auto/manual,
    # including a reflex arc and both directions supported by the engine.
    for R, value, angle_kind in [(55., 49.58174, "delta"),
                                 (185., 164.8758, "U"),
                                 (300., 245., "delta")]:
        delta = e.delta_din_U(value) if angle_kind == "U" else value
        rad = e.gon_to_rad(delta)
        C = R * rad
        for mode in ("jumatate", "complet"):
            for count in ("auto", "manual"):
                n_half = e.numar_intervale_arc(R, C)
                n = (n_half if mode == "jumatate" else 2*n_half) if count == "auto" else 5
                direction = "dreapta" if count == "manual" else "stanga"
                rows = [asdict(p) for p in e.tabel_arc_cerc_simplu(R, delta, n, mode, direction)]
                # Match midpoint label used by the Streamlit app.
                if mode == "complet" and n % 2 == 0:
                    rows[n//2]["pichet"] = "B"
                add(f"arc/{R}/{angle_kind}/{mode}/{count}", {
                    "inputs": [R, value, angle_kind, mode, count, direction],
                    "summary": {
                        "R_m": R, "delta_g": delta, "alpha_c_rad": rad,
                        "U_g": (200. - delta) if delta < 200. else None,
                        "tangenta_T_m": R*math.tan(rad/2) if delta < 200. else None,
                        "bisectoare_B_m": R*(1/math.cos(rad/2)-1) if delta < 200. else None,
                        "coarda_m": 2*R*math.sin(rad/2), "lungime_arc_C_m": C,
                    },
                    "points": rows,
                    "table_html": views.simple_arc_html(rows, C_total_m=C),
                })

    # CLC: actual Hi (including Annex I grid alignment), angular input modes,
    # half/full central arcs, standard/reflex, and manual/automatic sampling.
    for R, L, value, kind in [(60., 36., 118.93055, "delta"),
                              (40., 28.12, 106.0344, "U"),
                              (25., 24., 205.5445, "delta"),
                              (100., 53.0444, 49.222, "central")]:
        for sampling in ("manual", "analytic", "annex", "aligned"):
            points, data = clothoid(R, L, sampling)
            hi = points[-1]
            delta = (e.delta_din_U(value) if kind == "U" else
                     value + 2*hi.alfa_g if kind == "central" else value)
            central_g = delta - 2*hi.alfa_g
            C = math.pi*R*central_g/200
            a = e.gon_to_rad(hi.alfa_g)
            k = hi.x_m - R*math.sin(a)
            p = hi.y_m - R*(1-math.cos(a))
            d_half = e.gon_to_rad(delta/2)
            for mode in ("jumatate", "complet"):
                n_half = e.numar_intervale_arc(R, C)
                n = 8 if sampling == "manual" else (n_half if mode == "jumatate" else 2*n_half)
                rows = [asdict(p) for p in e.tabel_arc_central_clc(
                    R, L, delta, n, mod_arc=mode, hi_point=hi)]
                add(f"clc/{R}/{kind}/{sampling}/{mode}", {
                    "inputs": [R, L, value, kind, sampling, mode],
                    "standard_case": e.caz1_clc_simetrica(delta, R, L),
                    "annex": e.elemente_anexe(R_m=R, L_m=L, delta_g=delta),
                    "effective_geometry": {
                        "R_m": R, "L_clotoida_m": L, "A_m": e.modul_clotoida(R, L),
                        "alfa0_g": hi.alfa_g, "delta_total_g": delta,
                        "U_g": 200.-delta if delta < 200 else None,
                        "delta_arc_central_g": central_g, "C_arc_central_m": C,
                        "lungime_totala_m": 2*L+C, "k_m": k, "p_m": p,
                        "T_total_m": k+(R+p)*math.tan(d_half) if delta < 200 else None,
                        "B_total_m": (R+p)/math.cos(d_half)-R if delta < 200 else None,
                        "geometrie_varf_standard": delta < 200,
                    },
                    "entry": data, "central_points": rows,
                    "central_table_html": views.clc_arc_html(rows),
                })

    for R, value, kind in [(60., 120., "U"), (80., 93.9656, "delta"),
                            (1000., 5., "delta")]:
        U = value if kind == "U" else 200.-value
        cc = e.caz2_ll_simetrica(U, R)
        L = cc["L_fiecare_m"]
        for sampling in ("manual", "analytic", "annex", "aligned"):
            _, data = clothoid(R, L, sampling, cap="H")
            add(f"cc/{R}/{kind}/{sampling}", {
                "inputs": [R, value, kind, sampling], "case": cc,
                "annex": e.elemente_anexe(R_m=R, L_m=L), "table": data,
            })

    for key, kwargs in [
        ("alpha", {"alfa0_g": 100.}), ("t-0.82", {"t": .82}),
        ("t-0.3", {"t": .3}), ("t-1.2", {"t": 1.2}),
        ("t-1.205", {"t": 1.205}), ("ratio-R", {"raport_L_R": .6, "R_m": 60.}),
        ("ratio-L", {"raport_L_R": .6, "L_m": 36.}),
        ("infeasible-clc", {"R_m": 60., "L_m": 36., "delta_g": 10.}),
    ]:
        add(f"annex/{key}", e.elemente_anexe(**kwargs))

    # Verify rejection, never accept a pair of silent successes.
    def rejects(name, call):
        try:
            call()
        except ValueError as exc:
            add("negative/" + name, {"exception": type(exc).__name__, "message": str(exc)})
        else:
            raise AssertionError("Expected ValueError: " + name)

    rejects("radius", lambda: e.rezultat_clotoida(0., 36.))
    rejects("length", lambda: e.rezultat_clotoida(60., -1.))
    rejects("arc-angle", lambda: e.tabel_arc_cerc_simplu(60., 400., 5))
    rejects("clc-no-arc", lambda: e.tabel_arc_central_clc(60., 36., 10., 4))
    rejects("cc-angle", lambda: e.caz2_ll_simetrica(200., 60.))
    rejects("interval-count", lambda: e.tabel_trasare(60., 36., 0))
    rejects("annex-conflict", lambda: e.elemente_anexe(t=.3, raport_L_R=.5))
    rejects("annex-incompatible", lambda: e.elemente_anexe(raport_L_R=.6, R_m=60., L_m=37.))
    return cases
