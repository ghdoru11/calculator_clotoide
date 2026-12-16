"""Interfață Streamlit pentru motorul analitic de clotoide v2.3.
Aliniată la Diaconu, Dicu & Răcănel și planșele de trasare 1:200.
"""
from __future__ import annotations

import base64
import csv
import io
import json
import math
import zipfile
from dataclasses import asdict
from typing import Any

import streamlit as st

import clotoida_engine as engine
from dxf_export import build_dxf_bytes
from excel_export import build_excel_bytes
from plot_trasare import render_trasare_svg
from table_views import render_html


def dataframe(rows: list[dict]) -> None:
    st.dataframe(rows, use_container_width=True, hide_index=True)


def render_svg_in_streamlit(svg_markup: str) -> None:
    """Randeaza SVG-ul prin data URI base64 (imun la filtrarea HTML/DOMPurify din Streamlit)."""
    b64 = base64.b64encode(svg_markup.encode("utf-8")).decode("ascii")
    st.markdown(
        f'<div style="width:100%;overflow-x:auto;background:#ffffff;padding:6px;border-radius:4px;">'
        f'<img src="data:image/svg+xml;base64,{b64}" alt="Detaliu grafic de trasare" '
        f'style="display:block;width:100%;max-width:1120px;height:auto;margin:0 auto;"/></div>',
        unsafe_allow_html=True,
    )


def as_rows(values: dict) -> list[dict]:
    etichete = {
        "delta_g": "αc - unghi total la centru (g)",
        "delta_total_g": "αc - unghi total la centru (g)",
        "U_g": "U - unghi la vârf (g)",
        "delta_arc_central_g": "α′c - unghiul arcului intermediar (g)",
        "C_arc_central_m": "C′ - lungimea arcului intermediar (m)",
        "p_m": "Δ - strămutarea cercului (m)",
        "delta_m": "Δ - strămutarea cercului (m)",
        "k_m": "x′₀ (k) - abscisa centrului cercului (m)",
        "T_total_m": "T (OiV) - tangenta totală (m)",
        "B_total_m": "B - bisectoarea totală (m)",
        "delta1": "δ₁ - strămutare, clotoidă de bază",
    }

    def fmt(value: Any) -> str:
        if value is None:
            return "-"
        if isinstance(value, bool):
            return "Da" if value else "Nu"
        if isinstance(value, float):
            return f"{value:.6f}" if math.isfinite(value) else str(value)
        return str(value)

    return [{"Element": etichete.get(key, key), "Valoare": fmt(value)} for key, value in values.items()]


def csv_table_bytes(rows: list[dict]) -> bytes:
    if not rows:
        return b""
    buf = io.StringIO(newline="")
    writer = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)
    return ("\ufeff" + buf.getvalue()).encode("utf-8")


def html_document(
    tables: dict[str, list[dict]],
    mode: str,
    meta_by_table: dict[str, dict[str, Any]],
    svg_markup: str,
) -> str:
    body_tables = "".join(
        render_html(name, rows, mode, meta=meta_by_table.get(name))
        for name, rows in tables.items()
    )
    return (
        '<!DOCTYPE html><html lang="ro"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        "<title>Detaliu și tabele de trasare</title>"
        "<style>body{font-family:Arial,Helvetica,sans-serif;margin:20px;background:#fff;color:#111827;}"
        ".svg-box{margin:16px 0 24px;}</style></head><body>"
        f'<div class="svg-box">{svg_markup}</div>'
        + body_tables
        + "</body></html>"
    )


def as_archive(
    summary: dict,
    tables: dict[str, list[dict]],
    mode: str,
    meta_by_table: dict[str, dict[str, Any]],
    svg_markup: str,
    xlsx_bytes: bytes,
    dxf_bytes: bytes,
) -> bytes:
    raw = io.BytesIO()
    with zipfile.ZipFile(raw, mode="w", compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("detaliu_si_tabele_trasare.dxf", dxf_bytes)
        z.writestr("tabele_trasare.xlsx", xlsx_bytes)
        z.writestr("detaliu_trasare.svg", svg_markup.encode("utf-8"))
        z.writestr("raport_trasare.html", html_document(tables, mode, meta_by_table, svg_markup).encode("utf-8"))
        z.writestr("rezultate.json", json.dumps(summary, ensure_ascii=False, indent=2, default=str))
        for name, rows in tables.items():
            z.writestr(f"{name}.csv", csv_table_bytes(rows))
    return raw.getvalue()


st.set_page_config(page_title="Calculator curbe rutiere", page_icon="📐", layout="wide")
st.title("Calculator curbe rutiere")
st.caption("Motor analitic v2.3 · Diaconu, Dicu & Răcănel · Unghiuri în grade centezimale (g) · Lungimi în metri")

mode = st.radio(
    "Tipul racordării",
    [
        "CLC (Clotoidă - Arc - Clotoidă)",
        "Arc de cerc",
        "CC (Clotoidă - Clotoidă)",
        "Clotoidă simplă",
    ],
    horizontal=True,
)

col_opt1, col_opt2, col_opt3 = st.columns([2.2, 2.0, 1.5])
with col_opt1:
    mod_puncte = st.radio(
        "Determinarea picheților",
        ["Automat - Anexa I", "Automat - Analitic continuu", "Manual"],
        horizontal=True,
    )
with col_opt2:
    if mode.startswith("CLC"):
        tip_unghi = st.radio(
            "Unghi introdus",
            [
                "αc - unghi total la centru (g)",
                "α′c - unghiul arcului intermediar (g)",
                "U - unghi la vârf (g)",
            ],
            horizontal=True,
        )
    elif mode != "Clotoidă simplă":
        tip_unghi = st.radio(
            "Unghi introdus",
            ["αc - unghi la centru (g)", "U - unghi la vârf (g)"],
            horizontal=True,
        )
    else:
        tip_unghi = None
with col_opt3:
    if mode in {"CLC (Clotoidă - Arc - Clotoidă)", "Arc de cerc"}:
        jumatate_arc = st.checkbox("Jumătate de arc (până la B)", value=True)
    else:
        jumatate_arc = True
    if mode != "Arc de cerc" and "Anexa I" in mod_puncte:
        aliniaza_hi = st.checkbox(
            "Aliniază capătul Hi la linia Anexei I",
            value=False,
            help="Rotunjește superior t₀ la multiplu de 0.005 (reproduce tabelele manuale din carte, ex. Curba 2 cu α₀ = 30.7503g).",
        )
    else:
        aliniaza_hi = False
    scara_dxf = st.selectbox(
        "Scară text/tabele DXF (geometrie 1:1 în metri)",
        options=[100, 200, 500, 1000],
        index=1,
        format_func=lambda s: f"1:{s}",
    )

with st.form("parameters"):
    c1, c2, c3 = st.columns(3)
    with c1:
        default_R = 40.0 if mode.startswith("CLC") else (185.0 if mode == "Arc de cerc" else 60.0)
        R = st.number_input("Raza R (m)", min_value=0.001, value=default_R, step=1.0, format="%.4f")

    if mode in {"CLC (Clotoidă - Arc - Clotoidă)", "Clotoidă simplă"}:
        with c2:
            default_L = 28.12 if mode.startswith("CLC") else 36.0
            L = st.number_input("Lungimea clotoidei L (m)", min_value=0.001, value=default_L, step=1.0, format="%.4f")
    else:
        L = None

    if mode != "Clotoidă simplă":
        with c3:
            if tip_unghi and tip_unghi.startswith("U"):
                default_U = 164.8758 if mode == "Arc de cerc" else 106.0344
                unghi_val = st.number_input(
                    "Unghiul la vârf U (g)",
                    min_value=0.001,
                    max_value=199.999,
                    value=default_U,
                    format="%.4f",
                )
            elif tip_unghi and tip_unghi.startswith("α′c"):
                unghi_val = st.number_input(
                    "Unghiul arcului intermediar α′c (g)",
                    min_value=0.001,
                    max_value=399.999,
                    value=49.2220,
                    format="%.4f",
                )
            else:
                default_ac = 35.1242 if mode == "Arc de cerc" else 93.9656
                max_ac = 199.999 if mode.startswith("CC") else 399.999
                unghi_val = st.number_input(
                    "Unghiul total la centru αc (g)",
                    min_value=0.001,
                    max_value=max_ac,
                    value=default_ac,
                    format="%.4f",
                )
    else:
        unghi_val = None

    if mod_puncte == "Manual":
        m1, m2 = st.columns(2)
        with m1:
            n_cl_manual = int(st.number_input("Nr. intervale pe clotoidă", min_value=1, max_value=200, value=6, step=1))
        with m2:
            n_arc_manual = int(st.number_input("Nr. intervale pe arc", min_value=1, max_value=200, value=4, step=1))
    else:
        n_cl_manual = None
        n_arc_manual = None

    submit = st.form_submit_button("Calculează și generează graficul", use_container_width=True)

if submit:
    try:
        summary: dict[str, Any] = {}
        tables: dict[str, list[dict]] = {}
        meta_by_table: dict[str, dict[str, Any]] = {}

        cl_mod = "anexa1" if "Anexa I" in mod_puncte else "analitic"
        mod_arc = "jumatate" if jumatate_arc else "complet"

        if mode == "Arc de cerc":
            assert unghi_val is not None
            if tip_unghi and tip_unghi.startswith("U"):
                U_g: float | None = float(unghi_val)
                delta = engine.delta_din_U(U_g)
            else:
                delta = float(unghi_val)
                U_g = (200.0 - delta) if delta < 200.0 else None

            rad = engine.gon_to_rad(delta)
            C_total = R * rad
            summary = {
                "tip": mode,
                "R_m": R,
                "U_g": U_g,
                "delta_g": delta,
                "alpha_c_rad": rad,
                "tangenta_T_m": R * math.tan(rad / 2.0) if delta < 200.0 else None,
                "bisectoare_B_m": R * (1.0 / math.cos(rad / 2.0) - 1.0) if delta < 200.0 else None,
                "coarda_m": 2.0 * R * math.sin(rad / 2.0),
                "lungime_arc_C_m": C_total,
            }
            n_half = engine.numar_intervale_arc(R, C_total)
            n_arc = n_arc_manual if n_arc_manual is not None else (n_half if mod_arc == "jumatate" else 2 * n_half)
            arc_pts = engine.tabel_arc_cerc_simplu(R, delta, n_arc, mod_arc=mod_arc)
            tables["arc_cerc"] = [asdict(p) for p in arc_pts]
            if mod_arc == "complet" and n_arc % 2 == 0:
                tables["arc_cerc"][n_arc // 2]["pichet"] = "B"
            side_items: list[tuple[str, Any, int]] = [
                ("Numărul de picheți n =", n_arc, 0),
                ("R (m) =", R, 2),
            ]
            if U_g is not None:
                side_items.append(("U (g) =", U_g, 4))
            side_items.extend([
                ("αc (g) =", delta, 4),
                ("αc (rad) =", rad, 5),
            ])
            meta_by_table["arc_cerc"] = {
                "heading": "Curbă - Arc de cerc",
                "C_total_m": C_total,
                "side_items": side_items,
            }

        elif mode.startswith("CLC"):
            assert L is not None and unghi_val is not None
            pozitii = (
                engine.pozitii_automate_clotoida(R, L, mod=cl_mod, aliniaza_hi=aliniaza_hi)
                if n_cl_manual is None
                else None
            )
            n_cl = (len(pozitii) - 1) if pozitii is not None else n_cl_manual
            assert n_cl is not None
            cl_points = engine.tabel_trasare(R, L, n_cl, distante_m=pozitii)
            hi_pt = cl_points[-1]
            alfa0_eff = hi_pt.alfa_g

            if tip_unghi and tip_unghi.startswith("U"):
                U_g = float(unghi_val)
                delta = engine.delta_din_U(U_g)
            elif tip_unghi and tip_unghi.startswith("α′c"):
                delta = float(unghi_val) + 2.0 * alfa0_eff
                U_g = (200.0 - delta) if delta < 200.0 else None
            else:
                delta = float(unghi_val)
                U_g = (200.0 - delta) if delta < 200.0 else None

            delta_arc_g = delta - 2.0 * alfa0_eff
            if delta_arc_g <= 0.0:
                raise ValueError(
                    f"Cele două clotoide consumă 2·α₀ = {2.0 * alfa0_eff:.4f}g ≥ αc ({delta:.4f}g). "
                    "Introduceți αc > 2·α₀ (sau selectați 'α′c - unghiul arcului intermediar')."
                )

            C_central = math.pi * R * delta_arc_g / 200.0
            n_half_arc = engine.numar_intervale_arc(R, C_central)
            n_arc = (
                n_arc_manual
                if n_arc_manual is not None
                else (n_half_arc if mod_arc == "jumatate" else 2 * n_half_arc)
            )

            summary = engine.elemente_anexe(R_m=R, L_m=L, delta_g=delta)
            a0_rad = engine.gon_to_rad(alfa0_eff)
            k_eff = hi_pt.x_m - R * math.sin(a0_rad)
            p_eff = hi_pt.y_m - R * (1.0 - math.cos(a0_rad))
            geom_std = delta < 200.0
            d_half = engine.gon_to_rad(delta / 2.0)
            summary["geometrie_CLC"] = {
                "R_m": R,
                "L_clotoida_m": L,
                "A_m": engine.modul_clotoida(R, L),
                "alfa0_g": alfa0_eff,
                "delta_total_g": delta,
                "U_g": U_g,
                "delta_arc_central_g": delta_arc_g,
                "C_arc_central_m": C_central,
                "lungime_totala_m": 2.0 * L + C_central,
                "k_m": k_eff,
                "p_m": p_eff,
                "T_total_m": (k_eff + (R + p_eff) * math.tan(d_half)) if geom_std else None,
                "B_total_m": ((R + p_eff) / math.cos(d_half) - R) if geom_std else None,
                "geometrie_varf_standard": geom_std,
            }
            tables["clotoida_intrare"] = [asdict(p) for p in cl_points]
            tables["arc_central_Oi_0_0"] = [
                asdict(p)
                for p in engine.tabel_arc_central_clc(
                    R, L, delta, n_arc, mod_arc=mod_arc, eticheta_capat="Hi", hi_point=hi_pt
                )
            ]
            meta_by_table["clotoida_intrare"] = {
                "heading": "Curbă - Clotoidă",
                "capat_label": "Hi",
                "origine_label": "Oi",
            }
            meta_by_table["arc_central_Oi_0_0"] = {
                "heading": "Curbă - Arc de cerc intermediar",
                "capat_label": "Hi",
                "origine_label": "Oi",
                "side_items": [
                    ("α₀ (g c cc) =", alfa0_eff, 4),
                    ("α′c (g) =", delta_arc_g, 4),
                    ("αc total (g) =", delta, 4),
                    ("n =", n_arc, 0),
                    ("R (m) =", R, 2),
                    ("α₀ (rad) =", a0_rad, 5),
                    ("C′ total (m) =", C_central, 2),
                ],
            }

        elif mode.startswith("CC"):
            assert unghi_val is not None
            if tip_unghi and tip_unghi.startswith("U"):
                U_cc = float(unghi_val)
                delta = engine.delta_din_U(U_cc)
            else:
                delta = float(unghi_val)
                U_cc = 200.0 - delta
            cc_res = engine.caz2_ll_simetrica(U_cc, R)
            L_calc = float(cc_res["L_fiecare_m"])
            pozitii = (
                engine.pozitii_automate_clotoida(R, L_calc, mod=cl_mod, aliniaza_hi=aliniaza_hi)
                if n_cl_manual is None
                else None
            )
            n_cl = (len(pozitii) - 1) if pozitii is not None else n_cl_manual
            assert n_cl is not None
            summary = engine.elemente_anexe(R_m=R, L_m=L_calc)
            summary["geometrie_CC"] = {k: v for k, v in cc_res.items() if k != "tabel_clotoida"}
            tables["clotoida"] = [
                asdict(p) for p in engine.tabel_trasare(R, L_calc, n_cl, distante_m=pozitii)
            ]
            meta_by_table["clotoida"] = {
                "heading": "Curbă - Clotoidă (Racordare CC simetrică)",
                "capat_label": "H",
                "origine_label": "Oi",
                "side_items": [
                    ("R (m) =", R, 2),
                    ("U (g) =", U_cc, 4),
                    ("αc (g) =", delta, 4),
                    ("α₀ (g) =", float(cc_res["alfa0_g"]), 4),
                    ("L (m) =", L_calc, 2),
                    ("T = OiV (m) =", float(cc_res["T_total_m"]), 2),
                ],
            }

        elif mode == "Clotoidă simplă":
            assert L is not None
            summary = engine.elemente_anexe(R_m=R, L_m=L)
            pozitii = (
                engine.pozitii_automate_clotoida(R, L, mod=cl_mod, aliniaza_hi=aliniaza_hi)
                if n_cl_manual is None
                else None
            )
            n_cl = (len(pozitii) - 1) if pozitii is not None else n_cl_manual
            assert n_cl is not None
            tables["clotoida"] = [
                asdict(p) for p in engine.tabel_trasare(R, L, n_cl, distante_m=pozitii)
            ]
            real = summary["clotoida_reala"]
            meta_by_table["clotoida"] = {
                "heading": "Curbă - Clotoidă",
                "capat_label": "Hi",
                "origine_label": "Oi",
                "side_items": [
                    ("R (m) =", R, 2),
                    ("L (m) =", L, 2),
                    ("α₀ (g) =", float(real["alfa0_g"]), 4),
                    ("x′₀ (m) =", float(real["k_m"]), 2),
                    ("Δ (m) =", float(real["p_m"]), 3),
                ],
            }

        first_meta = next(iter(meta_by_table.values()), {})
        svg_markup = render_trasare_svg(
            mode,
            summary,
            tables,
            capat_label=first_meta.get("capat_label", "Hi"),
            origine_label=first_meta.get("origine_label", "Oi"),
        )
        xlsx_bytes = build_excel_bytes(mode, summary, tables, meta_by_table)
        dxf_bytes = build_dxf_bytes(
            mode,
            summary,
            tables,
            meta_by_table,
            scale_denom=int(scara_dxf),
            capat_label=first_meta.get("capat_label", "Hi"),
            origine_label=first_meta.get("origine_label", "Oi"),
        )

        st.session_state["result"] = {
            "mode": mode,
            "summary": summary,
            "tables": tables,
            "meta": meta_by_table,
            "svg": svg_markup,
            "xlsx": xlsx_bytes,
            "dxf": dxf_bytes,
        }

    except (ValueError, ArithmeticError, OverflowError) as exc:
        st.error(str(exc))

result = st.session_state.get("result")
if result is not None:
    saved_mode = result["mode"]
    summary = result["summary"]
    tables = result["tables"]
    meta_by_table = result["meta"]
    svg_markup = result["svg"]
    xlsx_bytes = result["xlsx"]
    dxf_bytes = result["dxf"]

    st.subheader("Detaliu grafic de trasare")
    render_svg_in_streamlit(svg_markup)

    st.subheader("Tabele de trasare")
    for name, rows in tables.items():
        heading = meta_by_table.get(name, {}).get("heading", name.replace("_", " "))
        with st.expander(f"{heading} ({len(rows)} picheți)", expanded=True):
            st.markdown(
                render_html(name, rows, saved_mode, meta=meta_by_table.get(name)),
                unsafe_allow_html=True,
            )

    d1, d2, d3, d4 = st.columns(4)
    with d1:
        st.download_button(
            "Descarcă CAD (.dxf) - detaliu + tabele",
            data=dxf_bytes,
            file_name="detaliu_si_tabele_trasare.dxf",
            mime="application/dxf",
            use_container_width=True,
        )
    with d2:
        st.download_button(
            "Descarcă Excel (.xlsx) - format planșă",
            data=xlsx_bytes,
            file_name="tabele_trasare.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
        )
    with d3:
        st.download_button(
            "Descarcă graficul (.svg)",
            data=svg_markup.encode("utf-8"),
            file_name="detaliu_trasare.svg",
            mime="image/svg+xml",
            use_container_width=True,
        )
    with d4:
        st.download_button(
            "Descarcă pachet complet (.zip)",
            data=as_archive(summary, tables, saved_mode, meta_by_table, svg_markup, xlsx_bytes, dxf_bytes),
            file_name="elemente_trasare_curbe.zip",
            mime="application/zip",
            use_container_width=True,
        )

    st.subheader("Elemente principale")
    if saved_mode == "Arc de cerc":
        dataframe(as_rows(summary))
    else:
        if "geometrie_CLC" in summary:
            with st.expander("Racordare CLC", expanded=True):
                dataframe(as_rows(summary["geometrie_CLC"]))
        if "geometrie_CC" in summary:
            with st.expander("Racordare CC (Clotoidă - Clotoidă)", expanded=True):
                dataframe(as_rows(summary["geometrie_CC"]))
        with st.expander("Clotoida reală", expanded=True):
            dataframe(as_rows(summary["clotoida_reala"]))
        with st.expander("Anexa I - clotoida de bază (A = 1)", expanded=False):
            dataframe(as_rows(summary["clotoida_baza_A_1"]))
        with st.expander("Anexa II - rapoarte independente de A", expanded=False):
            dataframe(as_rows(summary["rapoarte_anexa_II"]))
